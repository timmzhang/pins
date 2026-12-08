#!/usr/bin/env python3
"""Opt-in macOS acceptance with a real Codex binary and isolated user data.

Run from any directory: python3 scripts/test-codex-recovery.py
Only processes started by this script are signalled. No model turn is run.
"""
import os, sys, json, subprocess, signal, time, tempfile
from pathlib import Path
repo = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, repo)
import pins
script = r'''
import os, sys, subprocess, time, json
sys.path.insert(0, sys.argv[1])
import pins
root = sys.argv[2]
pins.ensure_dirs()
sock = pins._codex_controller_socket_path('p-test', os.getpid())
server = subprocess.Popen([pins._find_codex(), 'app-server', '-c', 'features.plugins=false', '--listen', 'unix://' + sock], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
try:
    for _ in range(200):
        if os.path.exists(sock): break
        if server.poll() is not None: raise RuntimeError('startup failed')
        time.sleep(.05)
    assert os.path.exists(sock)
    assert pins._record_codex_instance(sock, server, root)
    lease = pins._start_codex_reaper(os.path.dirname(sock))
    with open(os.path.join(root, 'ready'), 'w') as f: json.dump(dict(server=server.pid, sock=sock), f)
    time.sleep(120)
finally:
    if server.poll() is None:
        server.terminate()
        server.wait()
'''
with tempfile.TemporaryDirectory(prefix='pquwd-',dir='/tmp') as root:
    os.mkdir(root + '/home')
    env=dict(os.environ, PINS_DIR=root+'/store', PINS_RUNTIME_ROOT=root+'/runtime', CODEX_HOME=root+'/home')
    controller=subprocess.Popen([sys.executable,'-c',script,repo,root], env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    client=None; info=None
    try:
        deadline=time.monotonic()+15
        while not Path(root,'ready').exists() and time.monotonic()<deadline:
            if controller.poll() is not None: raise RuntimeError(controller.communicate()[1].decode())
            time.sleep(.05)
        info=json.loads(Path(root,'ready').read_text())
        client=pins._ws_connect_unix(os.path.realpath(info['sock']),timeout=2)
        pins._ws_send(client, json.dumps(dict(id=1,method='initialize',params=dict(clientInfo=dict(name='pins-test',version='1')))))
        pins._ws_send(client, json.dumps(dict(method='initialized',params={})))
        response = json.loads(pins._ws_recv_text(client))
        assert response.get('id') == 1 and 'result' in response
        os.kill(controller.pid,signal.SIGKILL)
        controller.wait(timeout=3)
        time.sleep(1)
        assert not pins._codex_process_absent(info['server']), 'active client was killed'
        print('connected client retained',flush=True)
        client.close();client=None
        deadline=time.monotonic()+15
        while time.monotonic()<deadline and Path(info['sock']).parent.exists(): time.sleep(.1)
        assert not Path(info['sock']).parent.exists(), 'reaper did not finish'
        assert pins._codex_process_absent(info['server']), 'server survived recovery'
        print('SIGKILL controller: server recovered after client disconnected',flush=True)
    finally:
        if client:client.close()
        if controller.poll() is None:controller.kill();controller.wait()
        if info and not pins._codex_process_absent(info['server']):os.kill(info['server'],signal.SIGTERM)
