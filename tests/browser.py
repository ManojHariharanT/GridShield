"""Headless Chrome and isolated SQLite. Uses bundled samples only."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from tests.support import installation

DEST=Path("docs/screenshots")
SIZES=[(1920,1080),(1536,864),(1366,768),(1024,768),(768,1024),(390,844),(360,800)]
PAGES={'overview':'#distribution','analysis':'#browse','records':'#filters','queue':'#caseSearch','trends':'#trend','simulation':'#scenario','explanations':'#work .bar','performance':'#panel .matrix','reports':'#download','users':'#new','settings':'#mode','about':'main .inset','help':'main summary'}
def exercise(url,user):
    DEST.mkdir(exist_ok=True,parents=True)
    errors=[]
    with sync_playwright() as play:
        browser=play.chromium.launch(channel=os.getenv('GRID_BROWSER','chrome'),headless=True)
        p=browser.new_page(viewport={'width':1536,'height':864},reduced_motion='reduce')
        p.set_default_timeout(18000)
        p.on('pageerror',lambda error:errors.append(str(error)))
        p.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
        def check():
            p.evaluate("document.fonts.ready")
            p.wait_for_timeout(100)
            bad=p.evaluate("""() => {
             let issues=[];
             if (document.documentElement.scrollWidth>innerWidth+1) issues.push('overflow '+document.documentElement.scrollWidth+' vs '+innerWidth);
             for (let e of document.querySelectorAll('svg.icon')) if (e.getClientRects().length && !e.getBBox().width) issues.push('missing '+e.innerHTML);
             for (let e of document.querySelectorAll('main button, main input, main select, #auth input')) {
               if (!e.getClientRects().length || e.closest('.scroll')) continue;
               let r=e.getBoundingClientRect();if(r.right>innerWidth+1||r.left<0)issues.push(e.outerHTML.slice(0,80));
             }
             return issues
            }""")
            assert not bad,(p.url,p.viewport_size,bad[:4])
            assert not errors,errors[:5]
            ratios=p.evaluate("""() => {
             const style=getComputedStyle(document.documentElement);
             const lum=k=>{let rgb=style.getPropertyValue('--'+k).trim().slice(1);if(rgb.length===3)rgb=rgb.split('').map(c=>c+c).join('');
             return rgb.match(/../g).reduce((v,h,i)=>{let x=parseInt(h,16)/255;return v+[0.2126,0.7152,0.0722][i]*(x<=.04045?x/12.92:((x+.055)/1.055)**2.4)},0)}
             return ['ink card','ink bg','sub card','sub bg','white control','accent mint','danger pink','warn yellow','navtext nav','deep lime','accent card','sub pill','input card'].map(pair=>{let [a,b]=pair.split(' ').map(lum);return [pair,(Math.max(a,b)+.05)/(Math.min(a,b)+.05)]})
            }""")
            assert all(v>=(3 if k.startswith('input') else 4.5) for k,v in ratios),ratios
            assert not p.locator('#error:visible').count(),p.locator('#error').inner_text()
        def snap(name):
            check()
            p.screenshot(path=DEST/(name+'.png'),full_page=True)
        def toggle():
            p.locator('#theme').click()
        def both(name):
            p.locator('#notice').wait_for(state='hidden')
            snap(name+'-light')
            toggle()
            snap(name+'-dark')
            toggle()
        def nav(key):
            if p.viewport_size['width']<=1000:
                p.locator('header [data-menu]').click()
            p.locator(f'nav a[href="#{key}"]').click()
            p.wait_for_selector(PAGES[key])
        def sample(key):
            p.locator('[data-sample="'+key+'"]').click()
            p.locator('#run').click()
            p.wait_for_selector('.gauge')
        try:
            p.goto(url)
            p.wait_for_selector('#auth')
            both('setup')
            for key,value in user.items():
                p.locator('[name='+key+']').fill(value)
            p.locator('#auth>button').click()
            p.wait_for_selector('#distribution')
            snap('empty')
            p.locator('header [data-menu]').click()
            assert p.locator('aside').bounding_box()['width']<100
            p.locator('header [data-menu]').click()
            p.locator('aside [data-logout]').click()
            p.wait_for_selector('#auth')
            both('login')
            for width,height in SIZES:
                p.set_viewport_size(dict(width=width,height=height))
                check()
            p.locator('input[name=username]').fill(user['email'])
            p.keyboard.press('Tab')
            p.locator('[name=password]').fill(user['password'])
            p.keyboard.press('Enter')
            p.wait_for_selector('#distribution')
            p.set_viewport_size(dict(width=1536,height=864))
            assert p.locator('nav .group').count()==4
            nav('analysis')
            p.locator('#file').set_input_files(dict(name='wrong.txt',mimeType='text/plain',buffer=b'invalid'))
            p.wait_for_selector('#error:visible')
            p.locator('#file').set_input_files('samples/synthetic_steady.csv')
            p.locator('#retain').check()
            p.locator('#run').click()
            p.wait_for_selector('.gauge')
            p.locator('#again').click()
            sample('normal')
            p.locator('#again').click()
            sample('missed')
            assert 'Missed theft case' in p.locator('main').inner_text()
            p.locator('#again').click()
            sample('alert')
            both('result')
            with p.expect_download() as download:
                p.locator('#pdf').click()
            assert download.value.path().read_bytes().startswith(b'%PDF')
            p.locator('#openCase').click()
            p.locator('[data-case]').first.click()
            p.locator('dialog [name=assigned_to]').select_option(index=1)
            p.locator('dialog [name=status]').select_option('Under investigation')
            p.locator('dialog textarea').fill('Demonstration review')
            p.get_by_text('Save review',exact=True).click()
            p.wait_for_selector('#cases')
            p.wait_for_selector('dialog',state='hidden')
            for page in PAGES:
                nav(page)
                both(page)
                if page=='overview':
                    p.locator('#usage').hover()
                    p.wait_for_function("Chart.getChart('usage').tooltip.opacity>0")
                if page=='simulation':
                    p.locator('[name=mode]').select_option('zero')
                    p.locator('#scenario button').first.click()
                    p.wait_for_selector('#changed')
                if page=='performance':
                    for i in [1,2,3,0]:
                        p.locator(f'[data-tab="{i}"]').click()
                        check()
                print('page',page,flush=True)
            nav('analysis')
            rows=Path('samples/synthetic_variable.csv').read_text().splitlines()
            text=rows[0]+'\n'+'\n'.join('Test-'+str(i)+','+rows[1].split(',',1)[1] for i in range(11))
            p.locator('#file').set_input_files(dict(name='batch.csv',mimeType='text/csv',buffer=text.encode()))
            p.locator('#run').click()
            p.wait_for_selector('#batchRows',timeout=60000)
            nav('records')
            p.locator('#next').click()
            expect(p.locator('#pages')).to_contain_text('Page 2')
            p.locator('#search').fill('Test-4')
            expect(p.locator('#matches')).to_contain_text('1 results')
            p.locator('#search').fill('')
            p.locator('#decision').select_option('0')
            p.locator('#decision').select_option('')
            p.locator('[data-source]').select_option('demo')
            p.wait_for_selector('[data-record]')
            for width,height in SIZES:
                p.set_viewport_size(dict(width=width,height=height))
                for key in PAGES:
                    nav(key)
                    check()
                    if key=='records' and width<1000:
                        assert p.locator('main .scroll').first.evaluate('el=>el.scrollWidth>el.clientWidth')
                    if key=='overview':
                        snap(f'overview-{width}')
                print('viewport',width,height,flush=True)
            print('All pages passed, browser errors:',len(errors))
        except BaseException:
            p.screenshot(path=DEST/'failure.png',full_page=True)
            print('Browser errors',errors[:4],p.url,p.locator('body').inner_text()[-450:],flush=True)
            raise
        finally:
            browser.close()
if __name__=='__main__':
    with installation(network=True) as (url,user):
        exercise(url,user)
