"""Real F1 commits on a fresh QA store. Keep the store for independent verification."""
from pathlib import Path
from threading import Thread
from uuid import uuid4
import base64
import json
import os
import socket
import sys
import time

import uvicorn
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, func
from sqlalchemy.pool import NullPool
from sqlalchemy import create_engine

from scripts import chrome_driver as chrome
from scripts.chrome_driver import ev, waitfor, size
from scripts.check_business import click, ready, check


CASES = [
    ("fournisseurs", 3, "suppliers", "FOU-01", 5,
     "code,name,lead_time_days\nFOU-01,Atelier du café,4\nFOU-02,Les vergers,3\nFOU-03,Les épices,5\nFOU-04,Grand marché,7\nFOU-05,Le moulin,2\n"),
    ("produits", 0, "products", "CAFE-95", 1,
     "sku,name,unit_price,purchase_cost,supplier_code\nCAFE-95,Café arabica,15,7,FOU-01\n"),
    ("ventes", 1, "sales", "CAFE-95", 1,
     "sku,sale_date,quantity_sold,revenue\nCAFE-95,2026-12-15,3,45\n"),
    ("stocks", 2, "inventory", "CAFE-95", 1,
     "sku,quantity_on_hand,quantity_reserved,last_counted_at\nCAFE-95,24,2,2026-12-15\n"),
    ("commandes", 4, "purchase_orders", "PO-95", 1,
     "order_reference,sku,quantity_ordered,unit_cost,order_date,expected_delivery_date,supplier_code\nPO-95,CAFE-95,8,7,2026-12-15,2026-12-22,FOU-01\n"),
]


def shot(name):
    time.sleep(.35)
    check("document.documentElement.scrollWidth<=innerWidth")
    data = chrome.rpc("Page.captureScreenshot", format="png")["data"]
    (output/(name+".png")).write_bytes(base64.b64decode(data))


def snapshot():
    # NullPool ensures every check runs from a separate physical MySQL connection.
    with verifier.connect() as conn:
        dbname = conn.exec_driver_sql("SELECT DATABASE()").scalar()
        assert dbname == "stockguard_ai_test"
        return {model.__tablename__: list(conn.scalars(
            select(model.id).where(model.store_id == sid).order_by(model.id)))
            for model in models}


def choose(case):
    name, index, _, _, _, raw = case
    click(".business .tab:first-child")
    ready(".dropzone input")
    ev(f"""(()=>{{const el=document.querySelector('.workbench select');el.selectedIndex={index};
        el.dispatchEvent(new Event('change',{{bubbles:true}}))}})()""")
    time.sleep(.2)
    ev("""(()=>{const dt=new DataTransfer();dt.items.add(new File(["""+json.dumps(raw)+"""],"""+json.dumps(name+".csv")+""",{type:'text/csv'}));
        const el=document.querySelector('.dropzone input');el.files=dt.files;el.dispatchEvent(new Event('change',{bubbles:true}))})()""")
    ready(".panel button.primary:enabled")


def verify_catalogue(marker, count):
    assert waitfor(f"""document.querySelectorAll('.ledger tbody tr').length==={count} &&
        document.querySelector('.ledger tbody')?.innerText.includes('{marker}')""", 12), ev("document.body.innerText.slice(-360)")
    check("!document.querySelector('.ledger tbody').innerText.includes('JUMBO BAG')")


def run(base):
    chrome.rpc("Runtime.enable")
    chrome.rpc("Network.enable")
    size(1440, 1060)
    chrome.rpc("Page.navigate", url=base+"/data")
    ready(".ledger tbody tr")
    check("document.querySelector('.ledger h2').innerText.includes('35')")
    before = snapshot()
    choose(CASES[-1])
    click(".panel button.primary")
    ready(".workbench [role=alert]")
    check("!document.querySelector('.confirm-import') && document.body.innerText.includes('FOU-01') && document.body.innerText.includes('CAFE-95')")
    shot("dependances")
    assert before == snapshot()
    report = []
    for i, case in enumerate(CASES):
        name, index, table, marker, count, raw = case
        for repeat in (False, True):
            before = snapshot()
            choose(case)
            if not repeat:
                shot(name+"-1-fichier")
            click(".panel button.primary")
            ready(".confirm-import")
            assert before == snapshot()
            if not repeat:
                shot(name+"-2-apercu")
            if i == 0 and not repeat:
                size(1366,768)
                shot("portable")
                size(390,844)
                ev("document.querySelector('.confirm-import').scrollIntoView({block:'center'})")
                shot("mobile")
                size(1440,1060)
                ev("window.scrollTo(0,0)")
            click(".confirm-import")
            ready(".commit-import")
            if not repeat:
                shot(name+"-3-confirmation")
                click(".cancel-import")
                assert snapshot() == before
                click(".confirm-import")
            click(".commit-import")
            ready(".import-receipt", 18)
            totals = ev("[...document.querySelectorAll('.import-receipt strong')].map(x=>Number(x.innerText))")
            assert totals == ([0,count,0] if repeat else [count,0,0]), totals
            after = snapshot()
            assert len(after[table]) == count
            assert len(after["imports"]) == len(before["imports"])+1
            assert all(after[k]==before[k] for k in before if k not in (table,"imports"))
            if repeat:
                assert before[table] == after[table]
            shot(name+("-6-reimport" if repeat else "-4-succes"))
            click(".view-import")
            verify_catalogue(marker,count)
            ev("window.beforeReload=true")
            chrome.rpc("Page.reload", ignoreCache=True)
            assert waitfor("!window.beforeReload && !!document.querySelector('.ledger tbody tr')", 20)
            verify_catalogue(marker,count)
            assert snapshot() == after
            if not repeat:
                shot(name+"-5-catalogue")
            record=dict(file=name, repeat=repeat, ids=after[table], import_id=after["imports"][-1],
                        inserted=totals[0], updated=totals[1], ignored=totals[2])
            print(record, flush=True)
            report.append(record)
            if i == 0 and not repeat:
                click(".theme-toggle")
                click(".language")
            elif i == 0:
                click(".language")
                click(".theme-toggle")
    click(".business .tab:last-child")
    verify_catalogue("fournisseurs.csv",10)
    shot("historique")
    click(".switch-workspace")
    ready(".ledger tbody tr")
    assert waitfor("document.querySelector('.ledger h2')?.innerText.includes('35')",10)
    click(".switch-workspace")
    verify_catalogue("CAFE-95",1)
    errors = [e["method"] for e in chrome.events if e["method"]=="Runtime.exceptionThrown" or
              (e["method"]=="Runtime.consoleAPICalled" and e["params"]["type"]=="error")]
    failures = [e["params"]["response"]["status"] for e in chrome.events if e["method"]=="Network.responseReceived"
                and "/api/v1/" in e["params"]["response"]["url"] and e["params"]["response"]["status"]>=400]
    assert not errors and not failures, (errors, failures)
    (output/"mysql.json").write_text(json.dumps(dict(database="stockguard_ai_test",store=workspaces.LOCAL_CODE,
        store_id=sid, receipts=report), indent=2),encoding="utf8")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    os.environ["DB_NAME"]="stockguard_ai_test"
    os.environ["STOCKGUARD_LOCAL_STORE"]="DEMO-STORE-01"
    from src.api.main import app, factory, workspaces
    from src import database as db
    sf=factory()
    engine=sf.kw["bind"]
    assert engine.url.database=="stockguard_ai_test"
    verifier=create_engine(engine.url,poolclass=NullPool)
    models=(db.Supplier,db.Product,db.Sale,db.Inventory,db.PurchaseOrder,db.ImportRecord)
    output=Path(sys.argv[1])
    output.mkdir(exist_ok=True,parents=True)
    with sf.begin() as session:
        assert session.connection().exec_driver_sql("SELECT DATABASE()").scalar()=="stockguard_ai_test"
        workspaces.LOCAL_CODE="QA-F1-"+uuid4().hex[:10].upper()
        shop=db.Store(code=workspaces.LOCAL_CODE,name="Mon magasin",is_demo=False)
        session.add(shop)
        session.flush()
        sid=shop.id
        print("QA",sid,shop.code,flush=True)

    @app.get("/data")
    def catalogue():
        return FileResponse("frontend/dist/index.html")

    app.mount("/", StaticFiles(directory="frontend/dist",html=True))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        base="http://127.0.0.1:"+str(sock.getsockname()[1])
        server=uvicorn.Server(uvicorn.Config(app,log_level="error"))
        thread=Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(120):
                if server.started:
                    break
                time.sleep(.1)
            assert server.started
            with chrome.browser():
                try:
                    run(base)
                except Exception:
                    shot("diagnostic")
                    raise
        finally:
            server.should_exit=True
            thread.join(20)
            verifier.dispose()
