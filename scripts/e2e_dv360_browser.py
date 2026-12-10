"""Real browser against local FastAPI/Uvicorn (no network mocks)."""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1440,'height':920},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:8765/dv360.html',wait_until='domcontentloaded',timeout=14000)
    page.get_by_role('heading',name='All campaigns, one intelligence layer').wait_for(timeout=15000)
    assert page.locator('.datatable tbody tr').count()==30
    page.screenshot(path=str(ROOT/'evidence/v2-portfolio.png'),full_page=True)
    page.get_by_role('button',name='Open DS14 recovery demo').click()
    page.get_by_role('heading',name='Pulse Mobile').wait_for(timeout=15000)
    page.screenshot(path=str(ROOT/'evidence/v2-flight-cockpit.png'),full_page=True)
    page.locator('button[data-line="469468196"]').first.click()
    page.get_by_role('heading',name='Explain every movement').wait_for(timeout=15000)
    assert page.locator('.timeline').count()==1
    page.screenshot(path=str(ROOT/'evidence/v2-line-explorer.png'),full_page=True)
    page.get_by_role('button',name='Prepare reviewer decision').click()
    page.get_by_role('heading',name='Recommendations with accountability').wait_for(timeout=15000)
    page.get_by_role('button',name='Draft optimization').click()
    page.get_by_text('pending review',exact=False).first.wait_for(timeout=12000)
    page.screenshot(path=str(ROOT/'evidence/v2-review-draft.png'),full_page=True)
    page.locator('#roleSelect').select_option('media_director')
    page.get_by_role('button',name='Approve simulation').wait_for(timeout=15000)
    page.locator('textarea[id^="reason-"]').first.fill('Approval granted for synthetic simulation after evidence review, no platform changes.')
    page.get_by_role('button',name='Approve simulation').click()
    page.get_by_text('approved simulation',exact=False).first.wait_for(timeout=15000)
    page.screenshot(path=str(ROOT/'evidence/v2-approval.png'),full_page=True)
    assert not errors,errors
    print('REAL BROWSER E2E: Portfolio (30), DS14, replay chart, recommendation, Media Director approval, audit UI, zero JS exceptions')
    browser.close()
