"""Exercise the built UI on a private local port with rollback-only MySQL sessions."""
import asyncio
import base64
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time

import uvicorn
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import sessionmaker
import scripts.chrome_driver as chrome
from scripts.chrome_driver import ev, size, waitfor

def check(expr):
    if not ev(expr):
        print(ev("document.body.innerText.slice(-700)"))
        raise AssertionError(expr)

def ready(selector, seconds=40):
    if not waitfor("!!document.querySelector("+json.dumps(selector)+")",seconds):
        check("!!document.querySelector("+json.dumps(selector)+")")
    time.sleep(.25)

def click(selector):
    ready(selector)
    chrome.rpc("Runtime.evaluate",expression="document.querySelector("+json.dumps(selector)+").click()",userGesture=True)
    time.sleep(.25)

def downloaded(tmp,pattern):
    for _ in range(50):
        if any(f.stat().st_size for f in tmp.glob(pattern)):
            return
        time.sleep(.1)
    raise AssertionError((pattern,[f.name for f in tmp.iterdir()]))

def shot(name):
    ev("scrollTo(0,0)")
    time.sleep(.45)
    if out:
        (out/(name+".png")).write_bytes(base64.b64decode(chrome.rpc("Page.captureScreenshot",format="png")["data"]))
    check("document.documentElement.scrollWidth<=innerWidth")
    print(name,ev("document.querySelector('h1')?.innerText"),flush=True)

def visit(path,selector):
    size(1366,768)
    click("nav a[href='/"+path+"']")
    ready(selector)
    check("document.documentElement.lang==='fr' && document.documentElement.dataset.theme==='dark'")

def views(name):
    check("document.querySelectorAll('nav a.active').length===1")
    shot(name)
    click(".theme-toggle")
    click(".language")
    size(1920,1080)
    check("document.documentElement.lang==='en' && document.documentElement.dataset.theme==='light'")
    shot(name+"-en")
    size(390,844)
    shot(name+"-mobile")
    size(1366,768)
    click(".language")
    click(".theme-toggle")

def exercise(blocks,tmp):
    chrome.rpc("Runtime.enable")
    chrome.rpc("Network.enable")
    chrome.rpc("Browser.setDownloadBehavior",behavior="allow",downloadPath=str(tmp))
    size(1366,768)
    chrome.rpc("Page.navigate",url=base)
    ready("#inventory")
    if "A" in blocks:
        visit("data",".ledger tbody tr")
        views("catalogue")
        click(".ledger tbody tr button")
        ready(".drawer")
        click(".drawer button.icon")
        for i in (3,4,5,6,7):
            click(f".business .tab:nth-child({i})")
            ready(".ledger tbody tr")
        click(".business .tab:first-child")
        click("a[download]")
        downloaded(tmp,"*.csv")
        ev("""const dt=new DataTransfer();dt.items.add(new File(['sku,name,unit_price,purchase_cost\\nINVALID\\n'], 'check.csv'));
           const input=document.querySelector('[type=file]');input.files=dt.files;input.dispatchEvent(new Event('change',{bubbles:true}))""")
        click(".business button.primary")
        ready(".ledger td")
        shot("import")
        visit("forecasts",".business .chart svg")
        views("forecasts")
        click(".ledger .export")
        downloaded(tmp,"F2-*.csv")
        click(".business .segments button")
        ready(".business .chart svg")
    if "B" in blocks:
        for path in ("stockouts","overstock","replenishment"):
            visit(path,".ledger tbody tr")
            views(path)
            click(".ledger tbody button")
            ready(".drawer .chart svg")
            shot(path+"-detail")
            click(".drawer .icon")
            click(".ledger .export")
            downloaded(tmp,path+"*.csv")
            click(".business .segments button:nth-child(2)")
            ready(".ledger tbody tr")
            click(".business .segments button:last-child")
            ready(".ledger tbody tr")
    if "C" in blocks:
        for path, result in [("optimization",".allocation"),("explainability",".evidence .chart svg"),("comparison",".compare")]:
            visit(path,".business form")
            if path=="optimization":
                click("form input[type=checkbox]")
            if path=="explainability":
                ready(".product option")
                ev("let a=document.querySelector('form label:last-of-type select:not(.product)');if(a){a.selectedIndex=1;a.dispatchEvent(new Event('change',{bubbles:true}))}")
            click("form button[type=submit]")
            ready(result,110)
            views(path)
            click(".business .export")
            downloaded(tmp,{"optimization":"F6*.json","comparison":"F9*.json","explainability":"F8*.json"}[path])
            if path=="optimization":
                click(".archive button")
                ready(".archive option:nth-child(2)")
                ev("let pick=document.querySelector('.archive select');pick.selectedIndex=1;pick.dispatchEvent(new Event('change',{bubbles:true}))")
                ready(".archive .allocation")
                click(".ledger tbody button")
                ready(".drawer a")
                click(".drawer .icon")
        visit("simulation","form")
        ev("document.querySelector('form input[maxlength]').focus()")
        chrome.rpc("Input.insertText",text="E6")
        click("button[type=submit]")
        ready(".results .chart svg")
        click(".results .export")
        downloaded(tmp,"F7*.json")
        click(".archive button")
        ready(".archive option:nth-child(2)")
        ev("let hist=document.querySelector('.archive select');hist.selectedIndex=1;hist.dispatchEvent(new Event('change',{bubbles:true}))")
        ready(".archive .comparison")
        check("document.querySelector('.archive .comparison').innerText===document.querySelector('.results .comparison').innerText")
    if "D" in blocks:
        check("document.querySelectorAll('nav a').length===12")
        visit("alerts",".generate")
        ev("window.confirm=()=>true")
        click(".generate")
        ready(".ledger tbody button")
        views("alerts")
        click(".bell")
        ready(".drawer a")
        click(".drawer a")
        click(".ledger tbody button")
        ready(".resolve")
        shot("alert-detail")
        click(".resolve")
        ready(".business .green[role=status]")
        click(".business .tab:nth-child(2)")
        ready(".ledger tbody button")
        click(".ledger tbody button")
        check("!document.querySelector('.resolve')")
        click(".drawer .icon")
        visit("settings",".preferences form")
        views("settings")
        click(".preferences input[type=checkbox]")
        click(".preferences .segments button:nth-child(2)")
        click(".preferences button[type=submit]")
        ready(".preferences [role=status]")
        visit("", "#inventory")
        check("document.querySelector('.shell.dense .segments button:nth-child(2)').getAttribute('aria-pressed')==='true'")
        chrome.rpc("Page.reload")
        time.sleep(1)
        ready("#inventory")
        check("document.querySelector('.shell.dense .segments button:nth-child(2)').getAttribute('aria-pressed')==='true'")
    # BLOCKS
    errors=[e["method"] for e in chrome.events if e["method"]=="Runtime.exceptionThrown" or
            (e["method"]=="Runtime.consoleAPICalled" and e["params"]["type"]=="error")]
    failed=[e["params"]["response"]["status"] for e in chrome.events
            if e["method"]=="Network.responseReceived" and "/api/v1/" in e["params"]["response"]["url"]
            and e["params"]["response"]["status"]>=400]
    assert not errors and not failed,(errors,failed)

if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    os.environ["DB_NAME"]="stockguard_ai_test"
    from src.api.main import app, context, factory
    from src.database import Store, DEMO_STORE_CODE
    from sqlalchemy import select
    engine=factory().kw["bind"]
    assert engine.url.database=="stockguard_ai_test"
    out=Path(sys.argv[1]) if len(sys.argv)>1 else None
    if out:
        out.mkdir(exist_ok=True,parents=True)
    with engine.connect() as conn, TemporaryDirectory(dir=".") as folder:
        transaction=conn.begin()
        sf=sessionmaker(bind=conn,expire_on_commit=False,join_transaction_mode="create_savepoint")
        lock=asyncio.Lock()
        async def scoped():
            async with lock:
                with sf() as session:
                    yield session,session.scalar(select(Store).where(Store.code==DEMO_STORE_CODE)),sf
        app.dependency_overrides[context]=scoped
        app.mount("/",StaticFiles(directory="frontend/dist",html=True))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            base="http://127.0.0.1:"+str(sock.getsockname()[1])
            server=uvicorn.Server(uvicorn.Config(app,log_level="error"))
            thread=Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.1)
                assert server.started
                with chrome.browser():
                    exercise(sys.argv[2] if len(sys.argv)>2 else "ABCD",Path(folder).resolve())
            finally:
                server.should_exit=True
                thread.join(30)
                transaction.rollback()
