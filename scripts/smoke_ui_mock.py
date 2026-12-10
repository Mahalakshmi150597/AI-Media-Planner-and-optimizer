"""Browser UI smoke test with authenticated API responses stubbed in browser.
Not a real end-to-end network or AWS test; used because sandbox browser networking may be restricted.
"""
from pathlib import Path
import json
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from backend.api import app
ROOT=Path(__file__).resolve().parents[1]
with TestClient(app) as api:
    token=api.post('/api/auth/demo?role=planner').json()['token']
    h={'Authorization':'Bearer '+token}
    campaigns=api.get('/api/campaigns',headers=h).json()
    if not campaigns:raise RuntimeError('Seed local data before smoke UI test')
    cid=campaigns[0]['id']
    data={'/config.json':{'mode':'local-demo','apiBase':''},'/api/channels':api.get('/api/channels',headers=h).json(),
          '/api/status':api.get('/api/status',headers=h).json(),'/api/campaigns':campaigns,
          '/api/campaigns/'+cid:api.get('/api/campaigns/'+cid,headers=h).json(),
          '/api/campaigns/'+cid+'/review':api.get('/api/campaigns/'+cid+'/review',headers=h).json(),
          '/api/auth/demo?role=planner':{'token':'mock-demo-token','role':'planner','user':'demo-planner'}}
html=(ROOT/'frontend/index.html').read_text()
css=(ROOT/'frontend/assets/styles.css').read_text()
script=(ROOT/'frontend/assets/app.js').read_text()
html=html.replace('<link rel="stylesheet" href="/assets/styles.css"/>','<style>'+css+'</style>')
html=html.replace('<script src="/assets/app.js" defer></script>','')
with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
  page=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1)
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.set_content(html,wait_until='domcontentloaded',timeout=5000)
  page.evaluate("""() => {const mem={};Object.defineProperty(window,'sessionStorage',{value:{getItem:k=>mem[k]||null,setItem:(k,v)=>mem[k]=v,removeItem:k=>delete mem[k]},configurable:true})}""")
  page.evaluate("""dataset=>{window.fetch=async path=>{const datum=dataset[String(path)];return new Response(JSON.stringify(datum||{detail:'Unknown API route '+String(path)}),{status:datum?200:404,headers:{'content-type':'application/json'}})}}""",data)
  page.evaluate(script)
  page.wait_for_timeout(120)
  page.get_by_text('Enter as Planner').click(timeout=3000)
  page.wait_for_timeout(300)
  assert page.locator('h1').first.inner_text()=='Your media command center',page.locator('#mainContent').inner_text()[:500]
  assert page.locator('.stat-card').count()==4
  page.evaluate("document.querySelector('#toast').classList.remove('show')")
  page.screenshot(path=str(ROOT/'evidence/ui-overview.png'),full_page=True)
  for view,title in [('planning','Build the right mix'),('performance','Understand what changed'),('optimization','Optimize with accountability'),('audit','Every decision has a trail')]:
    page.locator(f'[data-view="{view}"]').click()
    page.wait_for_timeout(120)
    assert page.locator('h1').first.inner_text()==title,view
    page.screenshot(path=str(ROOT/f'evidence/ui-{view}.png'),full_page=True)
  browser.close()
  if errors:raise RuntimeError('Browser JavaScript errors: '+str(errors))
print('MOCK browser UI smoke: 5 views rendered, no page errors (mocked API, not live navigation)')
