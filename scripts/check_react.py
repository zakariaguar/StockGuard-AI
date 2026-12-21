"""Local Windows integration checks against a prepared stockguard_ai_test UCI store."""
import os
import shutil
import sys
from pathlib import Path
import base64, json, time, tempfile, subprocess, urllib.request, socket
from websockets.sync.client import connect
from contextlib import contextmanager

@contextmanager
def browser():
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
if __name__ != "__main__":
    raise ImportError("Use python -m scripts.check_react on the prepared test store")
if not __debug__:
    raise RuntimeError("Assertions must be enabled")

os.environ['DB_NAME'] = 'stockguard_ai_test'
os.environ['STOCKGUARD_LOCAL_STORE'] = 'DEMO-STORE-01'
from src.api.main import factory
assert factory().kw['bind'].url.database == 'stockguard_ai_test'
for port in [5173, 8000]:
    with socket.socket() as s:
        s.bind(('127.0.0.1', port))
procs = []
try:
    for cmd in [[sys.executable, '-B', '-m', 'uvicorn', 'src.api.main:app', '--host', '127.0.0.1', '--port', '8000'], [shutil.which('node'), 'node_modules/vite/bin/vite.js']]:
        procs.append(subprocess.Popen(cmd, cwd='frontend' if cmd[0] != sys.executable else '.', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW))
    for i in range(40):
        try:
            urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2).close()
            break
        except Exception:
            time.sleep(0.5)
    else:
        raise RuntimeError("Test API unavailable")
    if any(p.poll() is not None for p in procs):
        raise RuntimeError("A local test server failed to start")
    events = []
    with browser():
        out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
        rpc('Runtime.enable')
        rpc('Log.enable')
        rpc('Network.enable')

        def click(sel):
            assert ev('!!document.querySelector(' + json.dumps(sel) + ')'), sel
            ev('document.querySelector(' + json.dumps(sel) + ').click()')
            time.sleep(0.4)

        def shot(name, top=True):
            if top:
                ev("window.scrollTo(0,0);document.querySelector('aside').scrollTop=0")
            time.sleep(0.45)
            print(name, ev("[innerWidth,document.documentElement.scrollWidth-innerWidth,document.body.offsetHeight,...Array.from(document.querySelectorAll('.scroll')).map(x=>x.scrollWidth-x.clientWidth)]"), flush=True)
            if out:
                (out / (name + '.png')).write_bytes(base64.b64decode(rpc('Page.captureScreenshot', format='png')['data']))

        def errors():
            print([i['params']['exceptionDetails']['text'] for i in events if i.get('method') == 'Runtime.exceptionThrown'])
            print([i['params']['entry']['text'][:95] for i in events if i.get('method') == 'Log.entryAdded' and i['params']['entry']['level'] == 'error'])
            print([str(i['params']['args'][0].get('value'))[:100] for i in events if i.get('method') == 'Runtime.consoleAPICalled' and i['params']['type'] == 'error'][:6])

        def ready(selector):
            if not waitfor('!!document.querySelector(' + json.dumps(selector) + ')', 20):
                print(ev('document.body.innerText.slice(-450)'))
                errors()
                raise AssertionError(selector)
            time.sleep(0.45)
        size(1440, 900)
        rpc('Page.navigate', url='http://127.0.0.1:5173')
        ready('.chart svg')

        def check(js):
            assert ev(js), js

        def escape():
            rpc('Input.dispatchKeyEvent', type='keyDown', key='Escape', code='Escape', windowsVirtualKeyCode=27)
            time.sleep(0.25)
            check("!document.querySelector('dialog[open]')")

        def screens(name):
            for w, h, suffix in [(1920, 1080, '-large'), (1440, 900, ''), (1366, 768, '-portable'), (1024, 768, '-tablet'), (390, 844, '-mobile')]:
                size(w, h)
                time.sleep(0.4)
                shot(name + suffix)
                check('document.documentElement.scrollWidth<=innerWidth')
                check("Array.from(document.querySelectorAll('aside,.chart')).every(x=>x.scrollWidth<=x.clientWidth+1)")
                check("[...document.querySelectorAll('.chart svg')].every(x=>x.clientWidth>100)")
                print('rail', ev("[...document.querySelectorAll('aside .item span')].filter(x=>x.scrollWidth>x.clientWidth).map(x=>x.textContent)"))
        def theme_check(expected):
            check(f"document.documentElement.dataset.theme === '{expected}'")
            check(f"getComputedStyle(document.documentElement).colorScheme === '{expected}'")
            check(f"localStorage.getItem('sg-theme') === '{expected}'")
            label = ev("document.querySelector('.theme-toggle').ariaLabel")
            lang = ev("document.documentElement.lang")
            target = ("Passer au mode sombre", "Switch to dark mode") if expected == 'light' else (
                "Passer au mode clair", "Switch to light mode")
            assert label == target[lang == 'en'], label
            check("document.documentElement.scrollWidth<=innerWidth")
            check("""[...document.querySelectorAll('.chart svg')].every(svg =>
                svg.innerHTML.toLowerCase().includes(getComputedStyle(document.documentElement)
                    .getPropertyValue('--blue').trim().toLowerCase()))""")

        def switch_theme(expected, *, keyboard=False):
            # Keep the same document, form state, result table and ECharts SVGs across the switch.
            ev("""window.beforeTheme = {
                charts:[...document.querySelectorAll('.chart svg')],
                table:document.querySelector('.comparison, #inventory table'),
                fields:[...document.querySelectorAll('input,select')].map(el=>el.value)
            };window.beforeTheme.values=window.beforeTheme.table?.innerText""")
            start = len(events)
            if keyboard:
                ev("document.querySelector('.theme-toggle').focus()")
                for action in ('keyDown', 'keyUp'):
                    rpc('Input.dispatchKeyEvent', type=action, key='Enter', code='Enter', windowsVirtualKeyCode=13,
                        text='\r' if action == 'keyDown' else '')
                time.sleep(0.4)
                check("document.activeElement.matches('.theme-toggle')")
            else:
                click('.theme-toggle')
            theme_check(expected)
            check("""window.beforeTheme.charts.every(svg=>svg.isConnected) &&
                window.beforeTheme.table===document.querySelector('.comparison, #inventory table') &&
                window.beforeTheme.table?.innerText===window.beforeTheme.values &&
                [...document.querySelectorAll('input,select')].every((el,i)=>el.value===window.beforeTheme.fields[i])""")
            urls = [e['params']['request']['url'] for e in events[start:]
                    if e.get('method') == 'Network.requestWillBeSent']
            # The independent periodic health probe may coincide with an interaction.
            assert not any('/api/v1/' in url and not url.endswith('/health') for url in urls)
            print('theme', expected, ev('document.documentElement.lang'), 'API calls', sum('/api/v1/' in u for u in urls))

        check("document.documentElement.dataset.theme==='dark' && !localStorage.getItem('sg-theme')")
        size(1440, 1360)
        shot('dashboard-dark')
        switch_theme('light', keyboard=True)
        shot('dashboard-light')
        ev('window.preReload=true')
        rpc('Page.reload', ignoreCache=True)
        assert waitfor('!window.preReload && !!document.querySelector(".chart svg")', 25)
        ready('.chart svg')
        theme_check('light')
        rpc('Emulation.setEmulatedMedia', features=[{'name':'prefers-reduced-motion','value':'reduce'}])
        switch_theme('dark')
        check("getComputedStyle(document.querySelector('.theme-toggle')).transitionDuration==='0s'")
        rpc('Emulation.setEmulatedMedia', features=[])
        check("document.querySelector('.status').innerText.includes('Connecté')")
        check("document.querySelectorAll('#inventory tbody tr').length===10")
        screens('stock')
        switch_theme('light')
        shot('dashboard-light-mobile')
        click('.menu')
        check("document.querySelector('.mobile aside').clientWidth>200")
        escape()
        size(1440, 900)
        click('.menu')
        check("document.querySelector('aside').clientWidth<70")
        click('.menu')
        click('.language')
        check("document.documentElement.lang==='en' && document.querySelector('h1').innerText==='Dashboard'")
        theme_check('light')
        shot('dashboard-light-en')
        switch_theme('dark')
        shot('stock-en')
        click('.decision')
        ready('.drawer')
        check("!document.querySelector('.drawer').innerText.includes('Besoin de')")
        escape()
        click('.bell')
        ready('.drawer')
        escape()
        click('.language')
        click('.demand .icon')
        ready('.demand table')
        click('.demand .icon')
        click('.rings button')
        check("document.querySelector('#inventory h2').innerText.includes('17')")
        click('.rings button')
        click('#inventory footer button:last-child')
        check("document.querySelector('#inventory footer button').disabled===false")
        click('#inventory th:nth-child(3) button')
        check("document.querySelector('#inventory th:nth-child(3)').ariaSort==='ascending'")
        rpc('Input.dispatchKeyEvent', type='keyDown', key='k', code='KeyK', windowsVirtualKeyCode=75, modifiers=2)
        check("document.activeElement.id==='product-search'")
        rpc('Input.insertText', text='22178')
        check("document.querySelectorAll('#inventory tbody tr').length===1")
        switch_theme('light')
        click('#inventory tbody button')
        ready('.drawer')
        check("document.querySelector('.drawer').innerText.includes('22178')")
        escape()
        click('.decision')
        ready('.drawer')
        escape()
        click('.insights')
        ready('.matrix')
        shot('matrix')
        click('.drawer .segments button:nth-child(2)')
        ready('meter')
        click('.drawer .segments button:nth-child(3)')
        ready('.track')
        click('.rank')
        ready('.drawer .tag')
        escape()
        click('a.primary')
        ready('form')
        check("location.pathname==='/simulation'")
        click('form .segments button')
        check("!document.querySelector('.results') && document.querySelector('form button[type=submit]').disabled===false")
        click('form .segments button:last-child')
        check("!document.querySelector('.results')")
        assert not any(e.get('params', {}).get('request', {}).get('url', '').endswith('/api/v1/simulation')
                       for e in events)
        shot('studio-ready')
        ev("window.loadingSeen=false;new MutationObserver(()=>{if(document.querySelector('.studio .skeleton'))window.loadingSeen=true}).observe(document.body,{childList:true,subtree:true})")
        click('button[type=submit]')
        ready('.results .chart svg')
        check('window.loadingSeen')
        check("document.querySelector('.results').innerText.includes('irréalisable')")
        print(ev("document.querySelector('.comparison').innerText.slice(0,770)"))
        size(1440, 1160)
        shot('simulation-light')
        switch_theme('dark')
        shot('simulation-dark')
        screens('studio')
        switch_theme('light')
        ev("document.querySelector('.results').scrollIntoView()")
        shot('studio-mobile-results', top=False)
        check("document.querySelector('.mobilePresets select').selectedOptions[0].text==='Crise combinée'")
        size(1440, 900)
        click('.language')
        check("document.querySelector('.results').innerText.includes('Plan B infeasible')")
        theme_check('light')
        shot('simulation-light-en')
        switch_theme('dark')
        shot('studio-en')
        switch_theme('light')
        click('.strategies')
        ready('.drawer .chart svg')
        check("document.querySelector('.drawer').innerText.includes('P3')")
        shot('strategies')
        escape()
        click('.presets button:first-child')
        check("!document.querySelector('.results')")
        click('details:last-of-type summary')
        click('input[type=checkbox]')
        click('button[type=submit]')
        ready('.results .chart svg')
        check("document.querySelector('.results').innerText.includes('Sensitivity')")
        check("!document.querySelector('.results [role=status]')")
        check("[...document.querySelectorAll('.comparison tbody tr')].every(x=>x.cells[1].innerText===x.cells[3].innerText)")
        click('.language')
        click('.title a')
        ready('#inventory')
        errors()
        assert not any((e['method'] == 'Runtime.exceptionThrown' or (e['method'] == 'Runtime.consoleAPICalled' and e['params']['type'] == 'error') or (e['method'] == 'Log.entryAdded' and e['params']['entry']['level'] == 'error') for e in events if 'method' in e))
        print('Chrome OK, intentional failures next', flush=True)
        rpc('Network.setBlockedURLs', urls=['*/api/v1/dashboard*'])
        click('.segments button:first-child')
        ready('[role=alert] button')
        shot('error')
        rpc('Network.setBlockedURLs', urls=[])
        click('[role=alert] button')
        ready('#inventory')
        rpc('Network.setBlockedURLs', urls=['*/api/v1/health'])
        click('.status')
        assert waitfor("document.querySelector('.status').innerText.includes('Hors ligne')", 4)
        rpc('Network.setBlockedURLs', urls=[])
        assert waitfor("document.querySelector('.status').innerText.includes('Connecté')", 12)
        assert waitfor("document.querySelector('.toast')?.textContent==='Connexion rétablie'",2)
        theme_check('light')
        print('Dashboard retry and health recovery OK')
finally:
    for p in reversed(procs):
        if p.poll() is None:
            p.terminate()
        p.wait(timeout=8)
