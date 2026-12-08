"""固定时间、隔离任务库的数据洞察 v2 统计契约。"""
import argparse
import datetime as dt
import io
import json
import os
from pathlib import Path
from unittest import mock

from test_core import PinsTestCase, pins
import insights


class TestInsights(PinsTestCase):
    now = dt.datetime(2026, 9, 10, 12)

    def task(self, **kwargs):
        kwargs.setdefault('created', '2026-09-07 08:00:00')
        kwargs.setdefault('repo_url', 'https://example.test/pins.git')
        return self.make_task(**kwargs)

    def collect(self, **kwargs):
        return insights.collect(pins, now=self.now, **kwargs)

    def test_weekly_union_is_rolling_seven_days_and_independent_of_range(self):
        parent = self.task(status='done', created='2026-09-01 08:00', done_at='2026-09-04 10:00')
        child = self.task(status='archived', parent=parent, done_at='2026-09-08 10:00')
        self.task(status='backlog', created='2026-09-10 08:00', repo_url='https://e.test/alpha.git')
        self.task(status='doing', created='2026-08-01', started_at='2026-09-05 08:00')
        old_doing=self.task(status='doing', created='2026-08-01', started_at='2026-08-02')
        missing_start=self.task(status='doing', created='2026-08-01')
        self.task(status='done', created='2026-08-01', done_at='2026-09-03 23:59:59')
        self.task(status='idea', done_at='2026-09-09')
        self.task(status='archived', kind='idea', done_at='2026-09-09')
        a,b = self.collect(range_value='7'),self.collect(range_value='90')
        self.assertEqual(a['weekly'], b['weekly'])
        w=a['weekly']
        self.assertEqual((w['start'],w['end'],w['n'],w['done'],w['doing'],w['sub']), ('2026-09-04','2026-09-10',6,2,3,1))
        self.assertEqual([r['k'] for r in w['repos']],['pins','alpha'])
        self.assertEqual([r['id'] for r in w['repos'][0]['items']][:2],[child,parent])
        ids={r['id'] for g in w['repos'] for r in g['items']}
        self.assertTrue({old_doing,missing_start}<=ids)
        self.assertEqual(self.collect(repo='alpha')['weekly']['doing'],0)
        self.assertEqual(self.collect(repo='pins')['weekly']['doing'],3)
        self.assertEqual(insights.fmt_duration(3600),'1.0小时')
        self.assertEqual(insights.fmt_duration(60),'1.0分钟')
        self.assertEqual(insights.fmt_duration(86400),'1.0天')
        self.assertNotIn('活跃父子组',a['report_text'])
        self.assertIn('完成 2 条',a['report_text'])

    def test_ongoing_without_progress_section_is_included(self):
        tid=self.task(status='doing',created='2026-08-01',body='只有描述，没有日志章节。')
        d=self.collect()
        self.assertEqual(d['weekly']['doing'],1)
        self.assertEqual(d['weekly']['repos'][0]['items'][0]['id'],tid)

    def test_completion_predicate_inference_missing_invalid_and_alias(self):
        # 看板 move 与紧接的会话绑定属于同一轮，取最早的开始；bare `start` 与带详情的同样识别。
        body='## 进度日志\n- 2026-09-07 09:00 board: move · backlog → doing\n- 2026-09-07 09:00 codex-cli: start\n'
        self.task(status='done',done_at='2026-09-07 10:00',body=body,owner_tool='claude-code')
        self.task(status='done',done_at='2026-09-07 10:00',body='## 进度日志\n- 2026-09-07 07:00 codex-cli: start · 开始\n',owner_tool='claude-code-cli')
        missing=self.task(status='done',done_at='2026-09-07 10:00')
        invalid=self.task(status='done',done_at='2026-09-07 10:00',started_at='2026-09-08 10:00')
        self.task(status='doing',done_at='2026-09-07 10:00',started_at='2026-09-10 10:00')
        self.task(status='archived',archived_at='2026-09-07 10:00')
        d=self.collect()
        self.assertEqual(d['count']['done_n'],4)
        self.assertEqual([d['dur'][k] for k in ('inferred_n','no_start_n','invalid_cycle_n','reopened_n')],[2,1,1,0])
        self.assertEqual(d['dur']['cycle'],{'n':2,'mean':2,'p50':2,'p90':None,'p95':None})
        self.assertEqual(d['agent']['by_tool']['claude-cli']['n'],2)
        self.assertEqual({r['id']:r['kind'] for r in d['dur']['issues']},{missing:'missing_start',invalid:'invalid_cycle'})
        self.assertEqual(self.collect(repo='absent')['dur']['issues'],[])

    def test_bare_events_are_parsed_like_detailed_ones(self):
        body='## 进度日志\n- 2026-09-07 08:00 claude-code: start\n- 2026-09-07 08:30 claude-code: done\n- 2026-09-08 08:00 codex-cli: archived\n- 2026-09-08 09:00 board: 归档说明\n'
        _,text=pins.read_task(self.task(status='archived',done_at='2026-09-07 08:30:20',archived_at='2026-09-08 08:00',body=body))
        self.assertEqual([(e['kind'],e['text']) for e in insights.events(pins,text)],[('start',''),('done',''),('archived',''),('','board: 归档说明')])
        self.assertEqual(insights.events(pins,'## 进度日志\n- 2026-09-07 08:00 claude-code: start（session=x）\n')[0]['kind'],'start')
        d=self.collect(range_value='7')
        self.assertEqual(d['dur']['cycle']['n'],1)
        self.assertAlmostEqual(d['dur']['cycle']['p50'],(30*60+20)/3600)
        self.assertEqual(d['dur']['issues'],[])
        self.assertEqual({r['date']:r['n'] for r in d['count']['calendar']}['2026-09-07'],1)

    def test_cycle_pairs_same_round_and_reruns_do_not_open_new_round(self):
        # 三轮开始/完成（p-26sp）：耗时取最后一轮，不把首次开始和最后完成硬配对；重复绑定不开新轮。
        body=('## 进度日志\n- 2026-09-07 08:00 claude-code-cli: start\n- 2026-09-07 08:10 claude-code-cli: done\n'
              '- 2026-09-07 09:00 claude-code-cli: start\n- 2026-09-07 09:05 claude-code-cli: start · session=again\n- 2026-09-07 09:20 claude-code-cli: done\n'
              '- 2026-09-07 10:00 board: move · done → doing\n- 2026-09-07 10:00 claude-code-cli: start\n- 2026-09-07 10:02 claude-code-cli: done\n')
        multi=self.task(status='done',done_at='2026-09-07 10:02:30',body=body)
        # 完成后恢复会话续做、再次交付但没有重新进入 doing（p-93rw）：视为同一轮的再次完成。
        redone=self.task(status='done',started_at='2026-09-07 08:00:00',done_at='2026-09-08 08:00:00',
                         body='## 进度日志\n- 2026-09-07 08:00:00 board: move · backlog → doing\n- 2026-09-07 08:30:00 codex-cli: done\n- 2026-09-07 09:00:00 codex-cli: resume · 成功\n- 2026-09-08 08:00:00 codex-cli: done\n')
        # 看板打回待办再重新拖入：中断上一轮，开始时间取第二次进入 doing（p-wych）。
        back=self.task(status='done',started_at='2026-09-07 09:00:00',done_at='2026-09-07 09:30:00',
                       body='## 进度日志\n- 2026-09-07 08:00:00 board: move · backlog → doing\n- 2026-09-07 08:05:00 board: backlog · doing → backlog\n- 2026-09-07 09:00:00 board: move · backlog → doing\n')
        rows={r['id']:r for r in insights.records(pins,now=self.now)}
        self.assertEqual(rows[multi]['cycle'],150)
        self.assertEqual(rows[multi]['start'],dt.datetime(2026,9,7,8))
        self.assertTrue(rows[multi]['rework'])
        self.assertEqual(rows[redone]['cycle'],24*3600)
        self.assertFalse(rows[redone]['rework'])
        self.assertEqual(rows[back]['cycle'],1800)
        self.assertEqual(rows[back]['start'],dt.datetime(2026,9,7,8))
        self.assertEqual(self.collect(range_value='7')['dur']['issues'],[])

    def test_reopen_without_second_completion_keeps_finished_round(self):
        # p-wjyh：完成后切换工具重开、再归档；started_at 晚于 done_at 但分属两轮，不是倒序异常。
        body=('## 进度日志\n- 2026-09-06 18:39:35 board: move · backlog → doing\n- 2026-09-06 18:39:57 codex-cli: start · session=a\n'
              '- 2026-09-07 09:30:32 codex-cli: done\n- 2026-09-07 09:42:58 claude-code-cli: switch · 成功 · session=b\n'
              '- 2026-09-07 09:44:35 claude-code-cli: start · session=b\n- 2026-09-09 08:47:02 claude-code-cli: archived\n')
        tid=self.task(status='archived',started_at='2026-09-07 09:44:35',done_at='2026-09-07 09:30:32',archived_at='2026-09-09 08:47:02',body=body)
        d=self.collect(range_value='7')
        self.assertEqual(d['dur']['cycle']['n'],1)
        self.assertAlmostEqual(d['dur']['cycle']['p50'],(dt.datetime(2026,9,7,9,30,32)-dt.datetime(2026,9,6,18,39,35)).total_seconds()/3600)
        self.assertEqual(d['dur']['issues'],[{'id':tid,'title':'标题','kind':'reopened'}])
        self.assertEqual((d['dur']['reopened_n'],d['dur']['invalid_cycle_n'],d['dur']['rework_n']),(1,0,1))
        self.assertEqual(d['dur']['top'][0]['id'],tid)

    def test_missing_start_distinguishes_migration_from_parent_auto_done(self):
        migrated=self.task(status='archived',created='2026-08-22',done_at='2026-09-07 10:21:22',archived_at='2026-09-08',
                           body='## 进度日志\n- 2026-09-07 10:21 pins: maintenance · 数据迁移：由 checklist 子项转为独立任务\n')
        parent=self.task(status='done',created='2026-09-06 09:29',done_at='2026-09-07 15:48:18',
                         body='## 进度日志\n- 2026-09-07 15:48 user: milestone · 子任务全部完成，自动 → done\n')
        aggregated=self.task(status='done',done_at='2026-09-07 19:33:04',
                             body='## 进度日志\n- 2026-09-07 17:25 pins: aggregate · 子任务 p-x「a」开工（claude-code）\n- 2026-09-07 19:33 pins: aggregate · 子任务 p-x「a」完成：ok\n')
        with_child=self.task(status='done',done_at='2026-09-07 12:00')
        self.task(status='done',parent=with_child,started_at='2026-09-07 08:00',done_at='2026-09-07 11:00')
        d=self.collect(range_value='7')
        self.assertEqual({r['id']:r['kind'] for r in d['dur']['issues']},
                         {migrated:'missing_start',parent:'parent_no_start',aggregated:'parent_no_start',with_child:'parent_no_start'})
        self.assertEqual((d['dur']['no_start_n'],d['dur']['cycle']['n']),(4,1))
        self.assertIsNone(next(r for r in insights.records(pins,now=self.now) if r['id']==migrated)['start'])

    def test_calendar_deduplicates_task_activity_and_excludes_system_events(self):
        body='''## 进度日志
- 2026-09-07 08:00 codex-cli: start · 开始
- 2026-09-07 09:00 codex-cli: resume · 恢复
- 2026-09-07 10:00 codex-cli: milestone · 进展
- 2026-09-08 08:00 pins: maintenance · 系统清理
- 2026-09-08 09:00 pins: aggregate · 子任务完成
- 2026-09-09 10:00 pins: delivery · 已交付
- 2026-09-11 10:00 codex-cli: milestone · 未来
'''
        tid=self.task(status='doing',body=body)
        pins.append_chat(tid,[{'kind':'say','ts':'2026-09-07T11:00:00','text':'同一天'},{'kind':'say','ts':'2026-09-10T10:00:00','text':'新的一天'}])
        self.task(body='## 进度日志\n- 2026-09-07 08:00 pins: move · backlog → doing\n')
        cal={r['date']:r['n'] for r in self.collect(range_value='7')['count']['calendar']}
        self.assertEqual([cal['2026-09-'+d] for d in ('07','08','09','10')],[2,0,1,1])

    def test_doing_snapshot_is_end_of_day_and_repo_counts_use_current_state(self):
        self.task(status='done',started_at='2026-09-06 10:00',done_at='2026-09-08 10:00')
        self.task(status='doing',started_at='2026-09-07 16:00')
        self.task(status='archived',started_at='2026-09-06 10:00',archived_at='2026-09-08 12:00')
        self.task(status='backlog',started_at='2026-09-06 10:00')
        d=self.collect(range_value='7');days={r['date']:r for r in d['count']['daily']}
        self.assertEqual(days['2026-09-07']['doing'],3)
        self.assertEqual(days['2026-09-08']['doing'],1)
        self.assertEqual(days['2026-09-08']['done'],1)
        self.assertEqual(d['count']['repos'],[{'k':'pins','doing':1,'done':1}])

    def test_midnight_snapshot_uses_half_open_work_interval(self):
        self.task(status='done',started_at='2026-09-07 08:00',done_at='2026-09-08 00:00')
        self.task(status='doing',started_at='2026-09-08 00:00')
        self.task(status='doing',started_at='2026-09-10 12:00')
        self.task(status='doing',started_at='2026-09-11 00:00')
        days={r['date']:r for r in self.collect(range_value='7')['count']['daily']}
        self.assertEqual(days['2026-09-07']['doing'],1)
        self.assertEqual(days['2026-09-07']['done'],0)
        self.assertEqual(days['2026-09-08']['done'],1)
        self.assertEqual(days['2026-09-10']['doing'],2)

    def test_percentiles_and_rolling_window_include_pre_range_completions(self):
        self.assertEqual(insights.stats([1,2,3,4,5]),{'n':5,'mean':3,'p50':3,'p90':4.6,'p95':4.8})
        self.assertEqual(insights.stats([0,None,-1,float('nan')])['p50'],0)
        for day,hours in ((1,1),(2,2),(3,3),(4,4),(5,5)):
            done=dt.datetime(2026,9,day,12)
            self.task(status='done',done_at=str(done),started_at=str(done-dt.timedelta(hours=hours)))
        d=self.collect(range_value='7')
        self.assertEqual(d['count']['done_n'],2)
        days={r['date']:r for r in d['dur']['cycle_trend']}
        self.assertEqual(days['2026-09-05']['n'],5)
        self.assertEqual(days['2026-09-05']['p95'],4.8)
        self.assertEqual(days['2026-09-10']['n'],2)
        self.assertIsNone(days['2026-09-10']['p90'])
        self.assertEqual(d['range']['unit'],'day')
        self.assertEqual(sum(r['h'] for r in d['dur']['pie_repo']),9)

    def test_agent_resume_switch_counts_tasks_once_with_final_owner(self):
        history='''## 进度日志
- 2026-09-07 10:00 codex-cli: resume · 1
- 2026-09-08 10:00 codex-cli: resume · 2
- 2026-09-08 10:00 codex-cli: switch · claude-code → codex-cli
- 2026-09-09 10:00 codex-cli: switch · again
- 2026-09-09 11:00 board: move · done → doing
'''
        self.task(status='done',started_at='2026-09-07',done_at='2026-09-09 12:00',owner_tool='codex-cli',body=history)
        self.task(status='doing',started_at='2026-09-08',owner_tool='codex-cli')
        self.task(status='doing',started_at='2026-08-08',owner_tool='claude-code',body=history)
        d=self.collect(range_value='7');a=d['agent']
        self.assertEqual((a['started_n'],a['resume_n'],a['switch_n']),(2,1,1))
        self.assertEqual((a['resume_rate'],a['switch_rate']),(.5,.5))
        self.assertEqual(a['by_tool'],{'codex-cli':{'n':2,'resume':1,'switch':1}})
        self.assertEqual(d['dur']['rework_rate'],1)

    def test_task_turns_use_completion_window_but_round_duration_uses_say_time(self):
        tid=self.task(status='done',done_at='2026-09-09',started_at='2026-08-01')
        other=self.task(status='doing',started_at='2026-09-01')
        pins.append_chat(tid,[{'kind':'say','ts':'2026-08-01T09:00:00','text':'旧输入'}, {'kind':'reply','ts':'2026-08-01T09:01:00','text':'旧答复'},
                             {'kind':'say','ts':'2026-09-07T10:00:00','text':'新输入'}, {'kind':'reply','ts':'2026-09-07T10:02:00','text':'初答'}, {'kind':'reply','ts':'2026-09-07T10:05:00','text':'末答'},
                             {'kind':'say','ts':'2026-09-10T10:00:00','text':'未回复'}])
        pins.append_chat(other,[{'kind':'say','ts':'2026-09-08T09:00:00','text':'进行中'}, {'kind':'reply','ts':'2026-09-08T09:01:00','text':'答复'}])
        d=self.collect(range_value='7')['turns']
        self.assertEqual(d['all']['p50'],3)
        self.assertEqual(d['all']['n'],1)
        self.assertEqual(d['top'][0]['id'],tid)
        self.assertEqual(d['dur_all']['n'],2)
        self.assertEqual(d['dur_all']['p50'],180)

    def test_legacy_fallback_repo_filter_and_absent_repo(self):
        tid=self.task(status='done',done_at='2026-09-08',body='## 进度日志\n- 2026-09-07 09:00 codex-cli: update · 用户输入：修复\n')
        self.task(status='done',done_at='2026-09-08',repo_url='')
        d=self.collect(repo='pins')
        self.assertEqual(d['turns']['all']['p50'],pins.count_user_turns(*pins.read_task(tid)))
        self.assertEqual(d['turns']['legacy_n'],1)
        self.assertEqual(sum(day['n'] for day in d['count']['calendar']),0)
        self.assertEqual(self.collect(repo='未分配')['totals']['tasks'],1)
        empty=self.collect(repo='missing')
        self.assertEqual(empty['weekly']['n'],0)
        self.assertIsNone(empty['dur']['cycle']['p50'])

    def test_local_repository_grouping_matches_board_and_report(self):
        host = self.task(repo_url='', worktree='/removed/DemoApp')
        task = self.task(status='archived', done_at='2026-09-08', repo_url='',
                         worktree='/removed/DemoApp_p-z5y9', branch='DemoApp_p-z5y9')
        child = self.task(repo_url='', parent=task)
        remote = self.task(repo_url='git@example.test:team/remote.git',
                           worktree='/removed/local')
        named_host = self.task(repo_url='', worktree='/removed/Host_p-abcd')
        unassigned = self.task(repo_url='')
        expected = {host: 'DemoApp', task: 'DemoApp', child: 'DemoApp',
                    remote: 'remote', named_host: 'Host_p-abcd', unassigned: '未分配'}
        before = {p: p.read_bytes() for p in Path(pins.TASKS_DIR).glob('*.md')}
        with mock.patch.object(pins.subprocess, 'run',
                               side_effect=AssertionError('项目分组不应启动子进程')):
            data = self.collect()
            actual = {r['id']: r['repo'] for g in data['weekly']['repos'] for r in g['items']}
            self.assertEqual(actual, expected)
            board = {t['id']: t['repo'] or '未分配' for t in pins.board_data()['tasks']}
            self.assertEqual(actual, board)
            filtered = self.collect(repo='DemoApp')
            self.assertEqual(filtered['totals']['tasks'], 3)
            self.assertEqual(filtered['weekly']['done'], 1)
            self.assertEqual({r['id'] for g in filtered['weekly']['repos'] for r in g['items']},
                             {host, task, child})
            self.assertIn('DemoApp', filtered['report_text'])
            self.assertNotIn('未分配', filtered['report_text'])
            self.assertEqual(self.collect(repo='未分配')['totals']['tasks'], 1)
        self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_timezone_future_reply_and_half_open_boundaries(self):
        local=dt.datetime(2026,9,10,9).astimezone();tid=self.task(status='doing')
        pins.append_chat(tid,[{'kind':'say','ts':local.isoformat(),'text':'开始'}, {'kind':'reply','ts':(local+dt.timedelta(minutes=3)).astimezone(dt.timezone.utc).isoformat(),'text':'答复'}, {'kind':'reply','ts':'2026-09-11T10:00:00','text':'未来'}])
        self.assertEqual(self.collect()['turns']['dur_all']['p50'],180)
        self.assertIsNone(insights.timestamp('bad'))
        self.assertFalse(insights.within(self.now,self.now-dt.timedelta(days=1),self.now))

    def test_cache_reuses_version_but_invalidates_sidecar_and_midnight(self):
        tid=self.task(status='done',done_at='2026-09-08');cache=insights.Cache()
        with mock.patch.object(insights,'collect',wraps=insights.collect) as collect:
            first=cache.collect(pins,1,now=self.now)
            self.assertEqual(first,cache.collect(pins,1,now=self.now))
            self.assertEqual(collect.call_count,1)
            pins.append_chat(tid,[{'kind':'say','ts':'2026-09-08T10:00:00','text':'更新'}])
            self.assertEqual(cache.collect(pins,1,now=self.now)['turns']['all']['n'],1)
            self.assertEqual(collect.call_count,2)
            cache.collect(pins,2,now=self.now)
            self.assertEqual(collect.call_count,3)
            cache.collect(pins,2,now=self.now+dt.timedelta(days=1))
            self.assertEqual(collect.call_count,4)

    def test_cli_shares_table_text_and_explicit_days(self):
        with mock.patch.object(insights,'collect',return_value={'report_text':'shared weekly\n'}),mock.patch('sys.stdout',new_callable=io.StringIO) as out:
            pins.cmd_report(argparse.Namespace(days=None))
        self.assertEqual(out.getvalue(),'shared weekly\n')
        self.task(created='2026-09-04',status='done',done_at='2026-09-08')
        self.assertIn('共 0 条',self.collect(report_days=2)['report_text'])
        for kwargs in ({'range_value':'8'},{'report_days':0}):
            with self.assertRaises(ValueError): self.collect(**kwargs)
        with self.assertRaises(SystemExit):pins.cmd_report(argparse.Namespace(days=0))

    def test_collect_is_read_only_and_does_not_expose_chat_contents(self):
        tid=self.task(status='doing');pins.append_chat(tid,[{'kind':'say','ts':'2026-09-10T10:00:00','text':'<script>secret</script>'}])
        def snapshot():return {os.path.join(root,name):Path(root,name).read_bytes() for root,dirs,files in os.walk(self.tmp) for name in files}
        before=snapshot();data=self.collect()
        self.assertEqual(snapshot(),before)
        self.assertNotIn('secret',json.dumps(data))
