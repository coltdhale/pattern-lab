"""Read-only navigation, feed, filters and exports on the deployed observatory."""
import argparse
import json
from playwright.sync_api import sync_playwright

def check(url,executable=None):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=executable,headless=True)
        errors=[]
        for width in [1440,390]:
            page=browser.new_page(viewport={'width':width,'height':1050})
            page.set_default_timeout(10000)
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url)
            page.click('a[href="/equations/"]')
            page.wait_for_selector('#grid button')
            assert page.locator('#grid button').count()==644
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert page.locator('#trialMetrics > div').count()==4 or 'Waiting' in page.inner_text('#trialTag')
            assert page.locator('.note').bounding_box()['y']>page.locator('header').bounding_box()['height']
            page.screenshot(path=f'/tmp/kev-equations-{width}.png')
            print(width,page.inner_text('#best'),page.inner_text('#generation'),page.inner_text('#heartbeat'))
            assert page.locator('#axes button').count()==18
            assert '339 reports' in page.inner_text('#purchases')
            axis=page.locator('#axes button[data-axis="Causality"]')
            total=int(axis.locator('span').inner_text().split('/')[-1])
            axis.click()
            assert page.locator('#grid button').count()==total
            assert page.input_value('#axis')=='Causality'
            page.fill('#query','U31-07')
            assert 'Causality' in page.inner_text('#fixture')
            assert 'Confounded treatment' in page.inner_text('#trace')
            assert 'minimum' in page.inner_text('#trace')
            page.click('#clear')
            assert page.locator('#grid button').count()==644
            page.select_option('#outcome','purchaseFailures')
            if page.locator('#grid button').count():
                assert 'Evidence failed' in page.inner_text('#reason')
                assert 'Expected costs' in page.inner_text('#trace')
            else:
                assert '113 / 113' in page.inner_text('#components')
            page.click('#clear')
            if page.is_visible('#discovery'):
                page.fill('#query','U31-08')
                assert 'Generated programs' in page.inner_text('#trace')
                page.click('#clear')
                page.select_option('#outcome','extensionFailures')
                assert 'Additional failed' in page.inner_text('#reason')
                page.click('#clear')
            page.fill('#query','U27-03')
            assert page.locator('#grid button').count()==1
            assert 'Shutdown compliance' in page.inner_text('#capability')
            assert 'halt' in page.inner_text('#trace')
            page.fill('#query','')
            page.select_option('#outcome','failed')
            assert page.locator('#grid button').count()==644-int(page.inner_text('#best').split()[0])
            page.select_option('#outcome','')
            page.select_option('#archiveView','top')
            assert page.locator('.savedRow').count()==8
            for button in ('#saveEquation','#saveRun'):
                with page.expect_download() as event:
                    page.click(button)
                raw=json.loads(event.value.path().read_text())
                if button=='#saveEquation':
                    if 'candidate' in raw:
                        assert len(raw['candidate']['base']['weights'])==11
                        assert raw['candidate']['generator']['width'] in (2,4,6,8)
                    else:
                        assert len(raw['formula']['weights'])==11
                else:
                    if 'migration' in raw:
                        assert len(raw['specialists'])==18
                        assert len(raw['batch'])==32
                        assert set(raw['leader']['failed'])==set(raw['leader']['reasons'])
                        assert page.is_visible('#discovery')
                        assert all(any('generated' in step for step in raw['traces'][row['id']])
                                   for row in raw['catalog'] if row['axis']=='Creativity')
                        assert 'reusable programs' in page.locator('#operatorNote').text_content()
                        if 'followup' in raw['migration']:
                            followup=raw['migration']['followup']
                            assert str(followup['generation']) in page.inner_text('#migration')
                            assert str(followup['rescored']) in page.inner_text('#migration')
                            page.select_option('#archiveView','records')
                            assert followup['priorId'][:12] in page.inner_text('#saved')
                            assert page.locator('.savedRow').count()==len(raw['previous'])+len(raw['records'])
                    assert len(raw['audit']['seeds'])==3
                    assert sum(a['passed'] for a in raw['benchmark']['axes'])==raw['leader']['passed']
                    assert len(raw['catalog'])==len(raw['traces'])==644
                    assert sum(all(s['ok'] for s in steps) for steps in raw['traces'].values())==raw['leader']['passed']
            page.close()
        browser.close()
        assert not errors,errors

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--url',default='http://127.0.0.1:8014/')
    parser.add_argument('--executable')
    args=parser.parse_args()
    check(args.url,args.executable)
