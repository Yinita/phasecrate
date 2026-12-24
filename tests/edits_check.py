"""End-to-end regression against the workstation server and the private file player.
Black-hole all non-local requests. Fixtures never read a live remote recording.
"""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
import sys,threading
sys.path.insert(0,str(ROOT/'tests'))
from screen import chrome,make_server,sync_playwright
from urllib.parse import urlparse
server=make_server(0)
threading.Thread(target=server.serve_forever,daemon=True).start()
base="http://"+server.host_port+"/"
url=base+'edits/'
errors=[]
def go(p,link):
    p.goto(link,wait_until='domcontentloaded')
    p.wait_for_function('()=>players.length===12&&document.querySelectorAll("article").length===12')
    p.evaluate("()=>document.fonts.ready")
def test(p,link):
    p.set_default_timeout(7200)
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda m:errors.append(m.text[:240]) if m.type=='error' else None)
    p.on('response',lambda r:errors.append((r.status,r.url)) if r.status>=400 else None)
    p.on('request',lambda r:errors.append(('external',r.url)) if urlparse(r.url).scheme in ('http','https') and urlparse(r.url).hostname!='127.0.0.1' else None)
    go(p,link)
    assert p.evaluate('tracks.length===14 && visible().length===12 && players.every(p=>p.audio.paused)')
    assert not p.evaluate("players.some(p=>p.audio.readyState>0)")
    for w in [1512,1200,1150,1102,1060,965,928,880,830,826,825,781,721,665,638,513,486,485,430,393,378,349,320]:
        p.set_viewport_size({'width':w,'height':876})
        layout=p.evaluate("""()=>({wide:document.body.scrollWidth>innerWidth,clip:[...document.querySelectorAll('nav,.top,.filters,.switch,.line,.cues,.actions,.head,.info,.genre,.progress,.note')].filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+2).map(e=>[e.className,e.scrollWidth-e.clientWidth])})""")
        assert not layout['wide'] and not layout['clip'],(w,layout)
    p.set_viewport_size(dict(width=1260,height=952))
    def run(index):
        p.wait_for_function('i=>!players[i].audio.paused && players[i].audio.readyState>=2 && !players[i].audio.seeking && players[i].audio.currentTime>0',arg=index)
        assert p.evaluate('players.filter(p=>!p.audio.paused).length===1')
    for i,el in enumerate(p.locator('article').all()):
        for j in range(1 if i<10 else 2):
            if i>=10:el.locator('.switch button').nth(j).click()
            item=p.evaluate('i=>players[i].version',i)
            assert el.locator('h2').text_content()==item['title']
            assert el.locator('img').evaluate('el=>el.naturalWidth>0')
            assert el.locator('canvas').evaluate('el=>el.width>60')
            el.locator('.play').click()
            run(i)
            for k in [1,2]:
                el.locator(f'[data-drop="{k}"]').click()
                run(i)
                t=p.evaluate('i=>players[i].audio.currentTime',i)
                assert abs(t-item['drops'][k-1])<.8,(item['bed'],k,t)
            el.locator('button.share').click()
            expected='https://yinita.github.io/phasecrate/edits/?mix='+item['bed'].lower()
            assert p.evaluate('window.saved')==expected
            el.locator('summary').click()
            assert el.locator('.record').is_visible()
            detail=el.locator('.record').text_content()
            assert '原作' in detail and 'Phasecrate' in detail
            assert el.locator('.record a').count()>=2
            el.locator('summary').click()
            print('played',item['bed'],item['drops'],flush=True)
            if i>=10 and j==0:
                el.locator('.switch button').nth(1).click()
                run(i)
                nxt=p.evaluate('i=>players[i].version',i)
                t=p.evaluate('i=>players[i].audio.currentTime',i)
                assert nxt['bed']!=item['bed'] and abs(t-nxt['drops'][1])<2.55,(nxt['bed'],t)
                el.locator('.play').click()
                assert p.evaluate('players.every(p=>p.audio.paused)')
    p.locator('#balance').uncheck()
    assert p.evaluate('players.every(p=>Math.abs(p.audio.volume-.88)<.01)')
    p.locator('#balance').check()
    assert p.evaluate('players[10].audio.volume<.6 && players[0].audio.volume>.84')
    p.locator('#mute').click()
    assert p.evaluate('players.every(p=>p.audio.muted)')
    p.locator('#mute').click()
    for key,n in [('dance',4),('hall',2),('piano',4),('club',2),('all',12)]:
        p.locator('button[data-set='+key+']').click()
        assert p.locator('article:visible').count()==n
        assert p.evaluate('players.every(p=>p.audio.paused)')
    for name in ['halo','prism','kiln','foundry','vesper','maple','velvet','linen','iris','parlor','rain','swell','alloy','flare']:
        go(p,link+'?mix='+name+'&drop=2')
        p.wait_for_function('()=>active.audio.readyState>0 && !active.audio.seeking')
        assert p.evaluate('active.version.bed.toLowerCase()')==name
        assert p.evaluate('Math.abs(active.audio.currentTime-active.version.drops[1])<.06 && active.audio.paused && !active.el.hidden')
    go(p,link+'?set=piano')
    assert p.locator('article:visible').count()==4
    p.locator('#queue').click();run(0)
    p.evaluate('active.audio.currentTime=active.audio.duration-.14')
    run(1)
    p.locator('#queue').click()
    assert p.evaluate('!continuous&&players.every(p=>p.audio.paused)')
    p.locator('[data-set=club]').first.click()
    p.locator('#queue').click()
    run(10)
    p.evaluate('active.audio.currentTime=active.audio.duration-.16')
    p.wait_for_function("()=>active.version.bed==='Prism'&&!active.audio.paused&&active.audio.readyState>=2")
    p.locator('#queue').click()
    assert p.evaluate('!continuous&&players.every(p=>p.audio.paused)')
    go(p,link+'?mix=prism')
    p.keyboard.press('Space');run(10)
    p.keyboard.press('ArrowRight')
    p.wait_for_function('()=>active.audio.currentTime>=5')
    p.keyboard.press('Space')
    assert p.evaluate('active.audio.paused')
    p.locator('#lead').check()
    p.locator('article[data-mix=prism] [data-drop="1"]').click()
    run(10)
    assert p.evaluate('Math.abs(active.audio.currentTime-26.25)<.85')
    print('controls, queue, mobile and desktop, credits, links',errors)
    assert not errors,errors
try:
    with sync_playwright() as pw:
        browser=chrome(pw)
        ctx=browser.new_context(viewport={'width':1312,'height':948})
        ctx.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async function(s){window.saved=s;}}});")
        def guard(route):
            hostname=urlparse(route.request.url).hostname
            if hostname and hostname!='127.0.0.1':route.abort()
            else:route.continue_()
        ctx.route('**/*',guard)
        p=ctx.new_page()
        test(p,url)
        p.close()
        browser.close()
finally:server.shutdown()
