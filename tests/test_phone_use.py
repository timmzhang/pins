"""Task-owned phone cleanup; all device calls are mocked, never drive a phone."""
import argparse
import json
import subprocess
from unittest import mock
from test_core import PinsTestCase, pins

LIVE = dict(ok=True, instance='default', owner='our-phone-owner', runner=True,
            drivable=True, released=False)
OFFLINE = dict(ok=True, instance='default', owner=None, runner=False,
               drivable=False, released=True)


class TestPhoneUse(PinsTestCase):
    def binding(self, owner='our-phone-owner', **extra):
        return json.dumps({'default': dict(owner=owner, released=False, **extra)})

    def task(self):
        tid = self.make_task(status='doing', phone_use=self.binding())
        return tid, pins.read_task(tid)[0]

    def test_unrelated_done_never_probes_phone(self):
        with mock.patch.object(pins, '_phone_use_run') as run:
            tid = self.make_task(status='doing')
            pins.cmd_done(argparse.Namespace(id=tid, force=False, summary=None))
        run.assert_not_called()
        self.assertEqual(pins.read_task(tid)[0]['status'], 'done')

    def test_registration_records_specific_instance_and_owner(self):
        tid = self.make_task(status='doing')
        with mock.patch.object(pins, '_phone_use_status', return_value=LIVE):
            pins.cmd_phone_use(argparse.Namespace(id=tid, instance='default', owner='our-phone-owner'))
        binding = pins._phone_use_bindings(pins.read_task(tid)[0])['default']
        self.assertEqual(binding, dict(owner='our-phone-owner', released=False))

    def test_registration_refuses_foreign_owner(self):
        tid = self.make_task(status='doing')
        with mock.patch.object(pins, '_phone_use_status', return_value=dict(LIVE, owner='other')):
            with self.assertRaises(SystemExit):
                pins.cmd_phone_use(argparse.Namespace(id=tid, instance='default', owner='our-phone-owner'))
        self.assertNotIn('phone_use', pins.read_task(tid)[0])

    def test_registration_and_cleanup_refuse_other_task(self):
        self.task()
        tid = self.make_task(status='doing')
        with mock.patch.object(pins, '_phone_use_status') as status:
            with self.assertRaises(SystemExit):
                pins.cmd_phone_use(argparse.Namespace(id=tid, instance='default', owner='our-phone-owner'))
            ok, message = pins._release_task_phone_use(tid, dict(phone_use=self.binding()))
        status.assert_not_called()
        self.assertFalse(ok)
        self.assertIn('关联任务', message)

    def test_done_pauses_and_verifies_before_done_write(self):
        tid, _ = self.task()
        def run(instance, args, owner=None):
            self.assertEqual(pins.read_task(tid)[0]['status'], 'doing')
            self.assertEqual((instance, args, owner), ('default', ['pause'], 'our-phone-owner'))
            return subprocess.CompletedProcess([], 0, '', '')
        with mock.patch.object(pins, '_phone_use_status', side_effect=[LIVE, OFFLINE]), \
                mock.patch.object(pins, '_phone_use_run', side_effect=run) as pause:
            pins.cmd_done(argparse.Namespace(id=tid, force=False, summary=None))
        pause.assert_called_once()
        meta, body = pins.read_task(tid)
        self.assertEqual(meta['status'], 'done')
        self.assertTrue(pins._phone_use_bindings(meta)['default']['released'])
        self.assertIn('phone-use 已断开并核验离线', body)
        with mock.patch.object(pins, '_phone_use_run') as run:
            self.assertEqual(pins._release_task_phone_use(tid, meta), (True, ''))
        run.assert_not_called()

    def test_already_offline_does_not_pause(self):
        tid, meta = self.task()
        with mock.patch.object(pins, '_phone_use_status', return_value=OFFLINE), \
                mock.patch.object(pins, '_phone_use_run') as run:
            self.assertTrue(pins._release_task_phone_use(tid, meta)[0])
        run.assert_not_called()

    def test_busy_foreign_owner_never_pauses(self):
        tid, meta = self.task()
        with mock.patch.object(pins, '_phone_use_status', return_value=dict(LIVE, owner='other')), \
                mock.patch.object(pins, '_phone_use_run') as run:
            ok, _ = pins._release_task_phone_use(tid, meta)
        self.assertFalse(ok)
        run.assert_not_called()

    def test_pause_failure_or_failed_verification_blocks_cli_and_board(self):
        for board in (False, True):
            for failure in ('exit', 'verify', 'timeout', 'busy'):
                with self.subTest(board=board, failure=failure):
                    tid, _ = self.task()
                    state = dict(LIVE, reconnecting=True) if failure == 'busy' else LIVE
                    with mock.patch.object(pins, '_phone_use_status', return_value=state), \
                            mock.patch.object(pins, '_phone_use_run',
                                side_effect=subprocess.TimeoutExpired('pause', 30) if failure == 'timeout' else None,
                                return_value=subprocess.CompletedProcess([], 7 if failure == 'exit' else 0, '', '')):
                        if board:
                            self.assertFalse(pins.board_set_status(tid, 'done')[0])
                        else:
                            with self.assertRaises(SystemExit):
                                pins.cmd_done(argparse.Namespace(id=tid, force=False, summary=None))
                    meta, _ = pins.read_task(tid)
                    self.assertEqual(meta['status'], 'doing')
                    self.assertNotIn('done_at', meta)
                    # Release this fixture's reservation, not any phone.
                    meta['phone_use'] = '{}'
                    pins.update_task(meta, pins.read_task(tid)[1])

    def test_board_uses_same_cleanup_gate(self):
        tid, _ = self.task()
        with mock.patch.object(pins, '_phone_use_status', return_value=OFFLINE):
            self.assertTrue(pins.board_set_status(tid, 'done')[0])
        self.assertTrue(pins._phone_use_bindings(pins.read_task(tid)[0])['default']['released'])

    def test_bad_record_or_bad_status_fails_closed(self):
        for record in ('not json', '[]', '{"default": {}}'):
            self.assertFalse(pins._release_task_phone_use('p-test', dict(phone_use=record))[0])
        with mock.patch.object(pins, '_phone_use_run', return_value=subprocess.CompletedProcess([], 0, '{}', '')):
            with self.assertRaises(ValueError):
                pins._phone_use_status('default')

    def test_multiple_instances_only_release_registered_names(self):
        tid = self.make_task(status='doing', phone_use=json.dumps({
            name: dict(owner='our-phone-owner', released=False) for name in ('default', 'i13')}))
        with mock.patch.object(pins, '_phone_use_status', return_value=OFFLINE) as status:
            self.assertTrue(pins._release_task_phone_use(tid, pins.read_task(tid)[0])[0])
        self.assertEqual(status.call_args_list, [mock.call('default'), mock.call('i13')])
