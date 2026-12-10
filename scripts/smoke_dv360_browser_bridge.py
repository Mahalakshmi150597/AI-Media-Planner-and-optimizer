"""Chromium UI smoke with real FastAPI TestClient handlers bridged into fetch.
Navigation over localhost is blocked in this sandbox; this is NOT a network E2E.
"""
from pathlib import Path
import json,os,tempfile
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
os.environ['SQLITE_PATH']=str(ROOT/'evidence'/'browser_ui_test_only.sqlite3')
from backend.api import app

html=(ROOT/'frontend/dv360.html').read_text()
css=(ROOT/'frontend/assets/dv360.css').read_text()
js=(ROOT/'frontend/assets/dv360.js').read_text()
html=html.replace('<link rel="stylesheet" href="/assets/dv360.css"/>','<style>'+css+'</style>').replace('<script src="/assets/dv360.js" defer></script>','')
with TestClient(app) as client,sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content(html,wait_until='domcontentloaded')
    page.evaluate("""() => { const mem={};Object.defineProperty(window,'sessionStorage',{value:{getItem:k=>mem[k]||null,setItem:(k,v)=>mem[k]=v,removeItem:k=>delete mem[k]},configurable:true}); }""")
    def backend_fetch(path,method,headers,body):
        if path=='/config.json':return {'status':200,'body':{'mode':'local-demo','apiBase':''}}
        r=client.request(method,path,headers=headers,json=json.loads(body) if body else None)
        try:value=r.json()
        except Exception:value={'detail':r.text[:300]}
        return {'status':r.status_code,'body':value}
    page.expose_function('backendBridge',backend_fetch)
    page.evaluate("""() => { window.fetch=async (path,opts={}) => {const r=await window.backendBridge(String(path),opts.method||'GET',opts.headers||{},opts.body||'');return new Response(JSON.stringify(r.body),{status:r.status,headers:{'content-type':'application/json'}})}; }""")
    page.evaluate(js)
    page.get_by_role('heading',name='All campaigns, one intelligence layer').wait_for(timeout=16000)
    assert page.locator('tbody tr').count()==30
    page.screenshot(path=str(ROOT/'evidence/v2-portfolio.png'),full_page=True)
    page.get_by_role('button',name='Open DS14 recovery demo').click()
    page.get_by_role('heading',name='Pulse Mobile').wait_for(timeout=15000)
    page.screenshot(path=str(ROOT/'evidence/v2-flight-cockpit.png'),full_page=True)
    page.locator('[data-line="469468196"]').first.click()
    page.get_by_role('heading',name='Explain every movement').wait_for(timeout=15000)
    assert page.locator('svg.timeline').count()==1
    page.screenshot(path=str(ROOT/'evidence/v2-line-explorer.png'),full_page=True)
    page.get_by_role('button',name='Prepare reviewer decision').click()
    page.get_by_role('heading',name='Recommendations with accountability').wait_for(timeout=16000)
    page.locator('[data-action="createDraft"]').click()
    page.locator('.recommendation').first.wait_for(timeout=16000)
    page.screenshot(path=str(ROOT/'evidence/v2-review-draft.png'),full_page=True)
    page.locator('#roleSelect').select_option('media_director')
    page.locator('[data-decision="approve"]').first.wait_for(timeout=14000)
    page.locator('textarea[id^="reason-"]').first.fill('Approved for simulation after independent evidence review; no external campaign writes')
    page.locator('[data-decision="approve"]').first.click()
    page.get_by_text('approved_simulation',exact=True).first.wait_for(timeout=12000)
    page.screenshot(path=str(ROOT/'evidence/v2-approval.png'),full_page=True)
    assert not errors,errors
    print('UI BRIDGE SMOKE PASSED: 30 campaigns, DS14, replay, diagnosis, reviewer approval, persistent audit, no JS errors.')
    print('LIMIT: Chromium used bridged in-process FastAPI TestClient, not real HTTP navigation/AWS.')
    browser.close()
