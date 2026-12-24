"""End-to-end browser acceptance tests with actual audio and actual downloads."""
from pathlib import Path
import json
import sys
import threading
import time

import numpy as np
import soundfile as sf
from playwright.sync_api import sync_playwright, expect
from screen import chrome
from serve import make_server
from studio import CACHE, SITE, RATE
from studio.dsp import quality, read
from studio.brief import sound_brief


def check(site,local=True):
    folder=CACHE/"browser"
    folder.mkdir(parents=True,exist_ok=True)
    rows=json.loads((SITE/"samples.json").read_text(encoding="utf-8"))
    tests=[]
    with sync_playwright() as tool:
        browser=chrome(tool)
        page=browser.new_page(viewport={"width":1366,"height":920}, accept_downloads=True)
        page.set_default_timeout(30000 if local else 150000)
        expect.set_options(timeout=10000 if local else 120000)
        js_errors=[]
        page.on("pageerror",lambda err:js_errors.append(str(err)))
        if not local:
            page.on("response",lambda r:print("http",r.status,r.url[-45:],flush=True) if not r.url.startswith("blob:") else None)
        page.on("console",lambda msg:print("browser",msg.text[:200]) if msg.type=="error" else None)
        page.on("requestfailed", lambda req:print("network",req.url,req.failure) if 'ERR_ABORTED' not in str(req.failure) else None)
        page.goto(site,wait_until="networkidle",timeout=150000)
        el=page.locator
        click=lambda s:el(s).first.click()
        wait=lambda js:page.wait_for_function(js)
        def screenshot(name):
            page.screenshot(path=folder/(name+'.png'),full_page=True)
        expect(el("#studio")).to_be_visible()
        expect(el("#deck-prism")).to_have_class("deck active")
        click("#deck-prism .play")
        wait("document.querySelector('#deckAudio').currentTime>.1")
        click("#deck-prism .play")
        assert page.eval_on_selector("#deckAudio","a=>a.paused")
        el("#deck-foundry .drop").last.click()
        wait("document.querySelector('#deckAudio').currentTime>71 && !document.querySelector('#deckAudio').paused")
        click("#deck-foundry .wave")
        wait("document.querySelector('#deckAudio').currentTime<67 && document.querySelector('#deckAudio').currentTime>60")
        page.keyboard.press("Escape")
        tests.append("decks")
        # Switch arrangements while auditioning the same musical section.
        el("#deck-prism .drop").last.click()
        wait("document.querySelector('#deckAudio').currentTime>88 && !document.querySelector('#deckAudio').paused")
        click("#deck-prism [data-version=halo]")
        expect(el("#deck-halo")).to_have_class("deck active")
        expect(el("#deck-prism")).to_be_hidden()
        wait("document.querySelector('#deckAudio').currentTime>101 && !document.querySelector('#deckAudio').paused")
        assert el(".deck:visible").count()==2
        assert el(".deck:visible").first.get_attribute("id")=="deck-halo"
        page.keyboard.press("Escape")
        click("#deck-halo [data-version=prism]")
        tests.append("A/B alignment")
        click("[data-preset=foundry]")
        expect(el("#drive")).to_have_value("70")
        expect(el("#bars")).to_have_value("8")
        click("[data-preset=prism]")
        expect(el("#cue")).to_have_value("break")
        expect(el("#deck-prism")).to_have_class("deck active")
        el("#ideaText").fill("揽佬的因果做 raw hard techno，第二个 Drop")
        click("#idea button")
        expect(el("#cue")).to_have_value("lead2")
        expect(el("#deck-foundry")).to_have_class("deck active")
        tests.append("presets")
        # Brief generation is local and outputs only allowlisted musical terms.
        click("#newBrief")
        expect(el("#briefDialog")).to_be_visible()
        expect(el("#briefStyle")).to_have_value("hard")
        params=json.loads(el("#briefOutput").input_value())
        assert "揽佬" not in str(params) and "因果" not in str(params)
        assert params==sound_brief("揽佬的因果做 raw hard techno，第二个 Drop")
        assert el("#briefStyle option").count()==12
        el("#briefStyle").select_option("dnb")
        expect(el("#briefTempo")).to_have_value("174")
        el("#briefLength").select_option("16")
        assert json.loads(el("#briefOutput").input_value())["seconds"]==22.1
        el("#briefTempo").fill("500")
        expect(el("#copyBrief")).to_be_disabled()
        el("#briefTempo").fill("174")
        expect(el("#copyBrief")).to_be_enabled()
        page.keyboard.press("Escape")
        expect(el("#briefDialog")).to_be_hidden()
        tests.append("Sound brief")
        click("#demo")
        expect(el("#fileName")).to_contain_text("Into The Dark")
        click("#deck-foundry [data-version=kiln]")
        expect(el("#fileName")).to_contain_text("Into The Dark")
        expect(el("#drive")).to_have_value("70")
        expect(el("#into")).to_contain_text("Kiln / 160")
        expect(el("#cue")).to_have_value("lead2")
        click("#deck-kiln [data-version=foundry]")
        tests.append("retained controls")
        expect(el("#cue")).to_have_value("lead2")
        click("#render")
        wait("!document.querySelector('#result').hidden && document.querySelector('#preview').currentTime>.1")
        click("#fine")
        screenshot("preview")
        # Reuse the MP3 that the preview loaded, before testing a FLAC-backed export.
        urls=[]
        page.on("request",lambda req:urls.append(req.url) if ".flac" in req.url else None)
        el("#quickExport").check()
        with page.expect_download(timeout=45000) as quick:
            click("#export")
        short=folder/("quick-local.wav" if local else "quick-live.wav")
        quick.value.save_as(short)
        assert abs(sf.info(short).duration-123.1)<.03
        assert not urls
        expect(el("#progress")).to_contain_text("MP3 伴奏")
        el("#quickExport").uncheck()
        tests.append("preview and quick export")
        click("#sourcePlay")
        wait("!document.querySelector('#srcAudio').paused && document.querySelector('#preview').paused")
        page.keyboard.press("Escape")
        t=time.perf_counter()
        with page.expect_download(timeout=240000) as event:
            click("#export")
        path=folder/("local.wav" if local else "live.wav")
        event.value.save_as(path)
        expect(el("#progress")).to_contain_text("无损伴奏")
        assert urls
        data,sr=sf.read(path,dtype="float32",always_2d=True)
        assert sr==RATE and abs(len(data)/RATE-123.1)<.03
        assert np.max(np.abs(data))<.88
        ref=read(SITE/"audio/foundry.flac")
        target=round(73.84*RATE)
        assert np.linalg.norm(data[target-2*RATE:target]-ref[target-2*RATE:target])>4
        print("web export",round(time.perf_counter()-t,3),quality(data),flush=True)
        tests.append("download")
        click("#clearSource")
        click("nav [data-tab=library]")
        expect(el("#matches")).to_contain_text("1,140")
        click("#cats [data-name=Kick]")
        expect(el("#matches")).to_contain_text(str(sum(i["category"]=="Kick" for i in rows)))
        click("#next")
        expect(el("#pages span")).to_contain_text("2 /")
        click("#prev")
        click("#rows .fav")
        click("#starred")
        assert el("#rows .tr").count()==1
        click("#repeat")
        click("#rows .mini")
        wait("!document.querySelector('#sampleAudio').paused && document.querySelector('#sampleAudio').loop")
        assert page.eval_on_selector("#deckAudio","el=>el.paused")
        click("#rows .fav")
        expect(el("#resetFilter")).to_be_visible()
        click("#resetFilter")
        el("#query").fill("底鼓 失真")
        expect(el("#matches")).to_contain_text(str(sum(r["category"]=="Kick" and r["edit"]=="Drive" for r in rows)))
        el("#query").fill("128")
        el("#styleFilter").select_option("Big Room")
        el("#editFilter").select_option("Source")
        el("#sort").select_option("long")
        assert el("#rows .tr").count()>=10
        with page.expect_download() as event:
            click("#rows a.icon")
        f=folder/"sample.wav"
        event.value.save_as(f)
        assert sf.info(f).samplerate==RATE
        tests.append("sample browser")
        click("#rows .add")
        expect(el("#studio")).to_be_visible()
        expect(el("#fileName")).to_contain_text("Loop")
        expect(el("#srcBpm")).to_have_value("128")
        click("#render")
        wait("!document.querySelector('#result').hidden && document.querySelector('#preview').currentTime>.1")
        expect(el("#progress")).to_contain_text("1.219")
        click("#clearSource")
        entry=next(x for x in rows if x["name"]=="Pressure" and x["category"]=="Vox")
        el("#file").set_input_files(str(SITE/entry["file"]))
        expect(el("#fileName")).to_contain_text("vox-")
        tests.append("local import")
        if local and not el("#localOnly").is_hidden():
            el("#isolate").check()
            click("#render")
            wait("!document.querySelector('#result').hidden && document.querySelector('#preview').currentTime>.1")
            tests.append("vocal separation")
        elif not local:
            expect(el("#localOnly")).to_be_hidden()
        click("#clearSource")
        page.set_viewport_size({"width":390,"height":844})
        click("[data-preset=prism]")
        click("#demo")
        expect(el("#fileName")).to_contain_text("Close Your Eyes")
        click("#render")
        wait("!document.querySelector('#result').hidden && document.querySelector('#preview').currentTime>.1")
        screenshot("mobile")
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        click("nav [data-tab=guide]")
        expect(el(".manual")).to_be_visible()
        assert page.evaluate("document.querySelector('#preview').paused")
        tests.append("mobile")
        page.goto(site.split("?")[0].split("#")[0]+"?track=kiln&preset=1",wait_until="networkidle",timeout=150000)
        expect(el("#deck-kiln")).to_have_class("deck active")
        expect(el("#cue")).to_have_value("lead1")
        expect(el("#bars")).to_have_value("8")
        expect(el("#ideaNote")).to_contain_text("大展鸿图")
        expect(el("#ideaText")).to_have_value("《大展鸿图》 Hard Techno，Raw 一点 · B 版")
        el("#ideaText").fill("钢琴 Big Room 130 BPM 间奏")
        click("#idea button")
        expect(el("#deck-halo")).to_have_class("deck active")
        expect(el("#cue")).to_have_value("break")
        el("#file").set_input_files(str(SITE/"audio/prism.mp3"))
        expect(el("#suggestions")).to_be_visible()
        expect(el("#srcBpm")).to_have_value("128")
        buttons=el("#suggestions button")
        assert buttons.count()>=2
        buttons.last.click()
        assert abs(float(el("#startAt").input_value())-float(buttons.last.get_attribute("data-start")))<.01
        screenshot("suggestions")
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        click("#fine")
        if local and not el("#localOnly").is_hidden():expect(el("#isolate")).to_be_checked()
        click("#clearSource")
        tests.append("deep link and suggested offsets")
        # Both files are known public fixtures, selected locally. The browser must
        # never send either of the user-selected inputs to a remote endpoint.
        outgoing=[]
        page.on("request",lambda req:outgoing.append(req.url) if req.method not in ("GET","HEAD") else None)
        el("#bedFile").set_input_files(str(SITE/"audio/prism.mp3"))
        expect(el("#customBed")).to_have_class("active")
        expect(el("#bedBpm")).to_have_value("128")
        expect(el("#ownCue")).to_be_visible()
        expect(el("#into")).to_contain_text("本地 / 128 BPM")
        click("#bedWave")
        assert 67<abs(float(el("#bedAt").input_value()))<68
        click("#playBed")
        wait("!document.getElementById('bedAudio').paused && document.getElementById('bedAudio').currentTime>64")
        page.keyboard.press("Escape")
        click("#demo")
        expect(el("#fileName")).to_contain_text("Close Your Eyes")
        el("#bedAt").fill("27.5")
        click("#render")
        wait("!document.querySelector('#result').hidden && document.querySelector('#preview').currentTime>.1")
        expect(el("#progress")).to_contain_text("27.50")
        screenshot("own-mobile")
        for w in (320,375,430,768,910,1000,1440):
            page.set_viewport_size({"width":w,"height":850})
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            assert page.evaluate("['customBed','bedChoice'].every(s=>document.getElementById(s).scrollWidth<=document.getElementById(s).clientWidth+1)")
        screenshot("own-desktop")
        with page.expect_download(timeout=60000) as event:
            click("#export")
        edited=folder/("custom-"+("local" if local else "live")+".wav")
        event.value.save_as(edited)
        assert sf.info(edited).samplerate==48000 and abs(sf.info(edited).duration-135)<.1
        assert not outgoing
        click("#deck-halo .choose")
        expect(el("#cueLabel")).to_be_visible()
        expect(el("#useBed")).to_have_attribute("aria-pressed","false")
        click("#useBed")
        expect(el("#bedAt")).to_have_value("27.5")
        click("#removeBed")
        expect(el("#customBed")).to_be_hidden()
        expect(el("#deck-halo")).to_have_class("deck active")
        tests.append("custom backing handled on device")
        el("#ideaText").fill("《测试曲》国风 钢琴 弦乐 Big Room 130 BPM")
        click("#newBrief")
        expect(el("#briefStyle")).to_have_value("big")
        assert json.loads(el("#briefOutput").input_value())==sound_brief(el("#ideaText").input_value())
        screenshot("brief")
        for w in (320,390,750,1024,1440):
            page.set_viewport_size({"width":w,"height":820})
            assert el("#briefDialog").evaluate("el=>el.scrollWidth<=el.clientWidth+2")
            if w==390:screenshot("brief-mobile")
        click("#closeBrief")
        print(tests,js_errors,flush=True)
        assert not js_errors
        browser.close()


if __name__=="__main__":
    if len(sys.argv)>1: check(sys.argv[1],False)
    else:
        server=make_server(0)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try: check("http://"+server.host_port+"/")
        finally:server.shutdown();server.server_close()
