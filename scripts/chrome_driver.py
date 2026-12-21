"""Shared ephemeral Chrome profile and DevTools helpers for Windows integration tests."""
import os
import shutil
import sys
from pathlib import Path
import base64, json, time, tempfile, subprocess, urllib.request, socket
from websockets.sync.client import connect
from contextlib import contextmanager

events=[]

@contextmanager
def browser():
    events.clear()
    with tempfile.TemporaryDirectory(dir='.', ignore_cleanup_errors=True) as d:
        path = Path(d).resolve()
        p = subprocess.Popen(['C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', '--headless=new', '--no-first-run', '--disable-background-networking', '--disable-extensions', '--disable-sync', '--disable-gpu', '--disable-software-rasterizer', '--renderer-process-limit=1', '--no-default-browser-check', '--remote-debugging-port=0', '--user-data-dir=' + str(path), 'about:blank'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for _ in range(80):
                if (path / 'DevToolsActivePort').exists():
                    break
                time.sleep(0.25)
            port = (path / 'DevToolsActivePort').read_text().splitlines()[0]
            targets = json.load(urllib.request.urlopen('http://127.0.0.1:' + port + '/json/list'))
            with connect(next((x['webSocketDebuggerUrl'] for x in targets if x['type'] == 'page')), max_size=16000000, proxy=None) as ws:
                global rpc

                def rpc(method, **params):
                    ws.send(json.dumps(dict(id=1, method=method, params=params)))
                    while True:
                        r = json.loads(ws.recv(timeout=40))
                        if 'method' in r:
                            events.append(r)
                        if 'id' in r:
                            if 'error' in r:
                                raise RuntimeError(method)
                            return r['result']
                try:
                    yield
                finally:
                    try:
                        rpc('Browser.close')
                    except Exception:
                        pass
        finally:
            try:
                p.wait(timeout=6)
            except subprocess.TimeoutExpired:
                p.terminate()

def ev(code):
    return rpc('Runtime.evaluate', expression=code, returnByValue=True)['result'].get('value')

def size(w, h):
    rpc('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=1, mobile=False)

def waitfor(code, seconds=45):
    for _ in range(seconds * 2):
        if ev(code):
            return True
        time.sleep(0.5)
    return False
