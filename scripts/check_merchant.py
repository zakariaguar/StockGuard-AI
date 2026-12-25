"""End-to-end checks against built assets, real auth and rollback-only MySQL."""
import asyncio
import base64
from dataclasses import replace
from datetime import date, timedelta
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time

import uvicorn
from sqlalchemy.orm import sessionmaker
import scripts.chrome_driver as chrome
from scripts.chrome_driver import ev, size, waitfor
from scripts.check_business import click, ready, downloaded


def shot(name):
    ev("scrollTo(0,0)")
    time.sleep(.35)
    if out:
        (out/(name+".png")).write_bytes(base64.b64decode(chrome.rpc("Page.captureScreenshot",format="png")["data"]))
    body = ev("document.body.innerText")
    assert body, name
    forbidden = re.search(r"\b(MAE|RMSE|WAPE|MAPE|UCI|SKU|UM|F[1-9]H?|HiGHS|MILP|API|PuLP|backtesting|validation|Random Forest|moving average|seasonal naive|solver)\b", body, re.I)
    assert not forbidden, (name, forbidden.group())
    assert ev("document.documentElement.scrollWidth<=innerWidth"), name
    print(name,flush=True)


def type_in(selector, value):
    ready(selector)
    ev(f"document.querySelector({json.dumps(selector)}).focus()")
    chrome.rpc("Input.insertText", text=value)


def views(name):
    size(1366,768)
    shot(name)
    click(".theme-toggle")
    assert ev("document.documentElement.dataset.theme==='light'")
    size(820,1024)
    shot(name+"-tablet")
    click(".language")
    assert ev("document.documentElement.lang==='en'")
    size(390,844)
    shot(name+"-mobile")
    size(1366,768)
    click(".theme-toggle")
    shot(name+"-en")
    click(".language")


def visit(path,selector):
    click("nav a[href='/"+path+"']")
    ready(selector)


def upload(data):
    ready(".drop input")
    ev("""(()=>{let dt=new DataTransfer();dt.items.add(new File(["""+json.dumps(data)+"""],'store.csv'));
      let file=document.querySelector('.drop input');file.files=dt.files;file.dispatchEvent(new Event('change',{bubbles:true}))})()""")


def run(base,tmp):
    chrome.rpc("Runtime.enable")
    chrome.rpc("Network.enable")
    chrome.rpc("Browser.setDownloadBehavior",behavior="allow",downloadPath=str(tmp))
    size(1366,768)
    chrome.rpc("Page.navigate",url=base+"/optimization")
    ready(".account")
    assert ev("location.pathname==='/login'")
    views("login")
    click(".account .link")
    ready("[name=store_name]")
    views("registration")
    password=secrets.token_urlsafe(18)
    email=secrets.token_hex(9)+"@example.org"
    for name,v in [("full_name","Nora"),("store_name","Marché Atlas"),("email",email),
                   ("password",password),("confirmation",password)]:
        type_in("[name="+name+"]",v)
    click(".access button[type=submit]")
    ready(".access p[role=status]")
    type_in("[name=password]",password)
    click(".access button[type=submit]")
    ready(".wizard")
    assert ev("location.pathname==='/data' && document.body.innerText.includes('Bienvenue')")
    views("import")
    visit("optimization","article a.btn[href='/data']")
    shot("empty")
    click("article a.btn[href='/data']")
    ready(".wizard")
    click(".workbench a[download]")
    downloaded(tmp,"*.csv")
    upload("name\nInvalid")
    ready(".notice")
    assert ev("!document.querySelector('.confirm-import')")
    shot("invalid")
    sales="".join(f"{ref},{date(2025,1,1)+timedelta(days=i)},{qty+i%5}\n"
                  for ref,qty in (("LAIT",10),("RIZ",3),("HUILE",4)) for i in range(140))
    fixtures=[
        "code,nom,delai_jours\nAT,Atlas Distribution,2\n",
        ("reference_produit,nom,prix_vente,cout_achat,code_fournisseur,delai_jours,stock_securite\n"
         "LAIT,Lait frais,10,6,AT,2,20\nRIZ,Riz long,18,11,AT,2,10\nHUILE,Huile,29,20,AT,2,10\n"),
        "reference_produit,date_vente,quantite_vendue\n"+sales,
        "reference_produit,quantite_en_stock,date_comptage\nLAIT,28,2025-05-20\nRIZ,900,2025-05-20\nHUILE,45,2025-05-20\n",
        "reference_commande,reference_produit,quantite_commandee,cout_unitaire,date_commande,livraison_prevue,code_fournisseur\nP001,LAIT,5,6,2025-05-20,2025-05-22,AT\n"
    ]
    for i,data in enumerate(fixtures):
        upload(data)
        ready(".confirm-import")
        if i==1:
            shot("preview")
        click(".confirm-import")
        ready(".commit-import")
        if i==1:
            shot("confirm")
        click(".commit-import")
        ready(".import-receipt")
        shot("saved-"+str(i+1))
        if i<4:
            click(".next")
    click(".analyze")
    ready(".workbench a.primary",150)
    click(".workbench a.primary")
    ready("#inventory")
    ready(".chart svg")
    assert ev("document.body.innerText.includes('DH')")
    views("dashboard")
    visit("data",".wizard")
    click(".business .tab:nth-child(2)")
    ready(".ledger tbody tr")
    views("catalogue")
    visit("forecasts",".chart svg")
    views("forecasts")
    click(".ledger tbody button")
    ready(".panel .tag")
    shot("product")
    for path in ("stockouts","overstock","replenishment"):
        visit(path,".ledger tbody tr")
        views(path)
        click(".ledger tbody button")
        ready(".drawer .chart svg")
        shot(path+"-detail")
        click(".drawer .icon")
    for path,selector in [("optimization",".allocation"),("simulation",".results .chart svg"),
                          ("explainability",".evidence"),("comparison",".compare")]:
        visit(path,"form [name=budget]")
        if path=="explainability":
            ready(".product option")
        type_in("form [name=budget]","2000")
        if path=="optimization":
            click("form input[type=checkbox]")
        if path=="simulation":
            type_in("form input[maxlength]","Ventes en hausse")
        click("form button[type=submit]")
        ready(selector,90)
        views(path)
        if path=="optimization":
            click(".allocation .export")
            downloaded(tmp,"Liste*.csv")
        if path in ("optimization","simulation"):
            click(".archive button")
            ready(".archive option:nth-child(2)")
            ev("(()=>{let s=document.querySelector('.archive select');s.selectedIndex=1;s.dispatchEvent(new Event('change',{bubbles:true}))})()")
            ready(".archive "+selector)
    visit("alerts",".generate")
    ev("window.confirm=()=>true")
    click(".generate")
    ready(".ledger tbody tr")
    views("alerts")
    click(".ledger tbody button")
    click(".resolve")
    ready(".business .green[role=status]")
    visit("settings",".business input[type=checkbox]")
    views("settings")
    click(".logout")
    ready(".account")
    type_in("[name=email]",email)
    type_in("[name=password]",password)
    click(".access button[type=submit]")
    ready(".wizard")
    assert ev("location.pathname==='/data' && document.body.innerText.includes('Dernière importation')")
    shot("return")
    click(".business .tab:nth-child(2)")
    ready(".ledger tbody tr")
    assert ev("document.querySelectorAll('.ledger tbody tr').length===3")
    errors=[e["method"] for e in chrome.events if e["method"]=="Runtime.exceptionThrown" or
            (e["method"]=="Runtime.consoleAPICalled" and e["params"]["type"]=="error")]
    failed=[(e["params"]["response"]["status"],e["params"]["response"]["url"].split('?')[0])
            for e in chrome.events if e["method"]=="Network.responseReceived" and
            "/api/v1/" in e["params"]["response"]["url"] and e["params"]["response"]["status"]>=400]
    assert not errors and not failed,(errors,failed)
    print("Merchant journey OK",flush=True)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    os.environ["DB_NAME"]="stockguard_ai_test"
    from src.api.web import app
    from src.api.main import factory
    from src.utils import config
    engine=factory().kw["bind"]
    assert engine.url.database=="stockguard_ai_test"
    out=Path(sys.argv[1]) if len(sys.argv)>1 else None
    if out:
        out.mkdir(exist_ok=True,parents=True)
    with engine.connect() as conn, TemporaryDirectory(dir=".") as folder:
        assert conn.exec_driver_sql("select database()").scalar()=="stockguard_ai_test"
        conn.rollback()
        tx=conn.begin()
        original=config.get_app_paths()
        config.get_app_paths=lambda:replace(original,models=Path(folder).resolve()/"models")
        sf=sessionmaker(bind=conn,expire_on_commit=False,join_transaction_mode="create_savepoint")
        app.dependency_overrides[factory]=lambda:sf
        lock=asyncio.Lock()

        # Keep the shared rollback connection serial until FastAPI has closed every dependency.
        async def serial(scope, receive, send):
            if scope["type"] != "http":
                return await app(scope, receive, send)
            async with lock:
                await app(scope, receive, send)

        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            server=uvicorn.Server(uvicorn.Config(serial,log_level="error"))
            thread=Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.1)
                assert server.started
                with chrome.browser():
                    run("http://127.0.0.1:"+str(sock.getsockname()[1]),Path(folder).resolve())
            finally:
                server.should_exit=True
                thread.join(30)
                tx.rollback()
