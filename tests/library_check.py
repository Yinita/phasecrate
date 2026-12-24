"""Test the opt-in browser interface on a copy of the kit's spoken fixture."""
from __future__ import annotations
import json
from pathlib import Path
import shutil
import tempfile
import threading
from urllib.parse import urlsplit

import soundfile as sf
from screen import chrome,make_server,sync_playwright
from studio import SITE,CACHE,recordings as lib


def check(root):
    library=root/"fixtures"
    library.mkdir()
    record=next(s for s in json.loads((SITE/"samples.json").read_text(encoding="utf8"))
        if s["name"]=="Close Your Eyes" and s["edit"]=="Source")
    shutil.copyfile(SITE/record["file"],library/"Test - Local Sample.wav")
    lib.refresh(library)
    normal=make_server(0)
    assert normal.library is None
    normal.server_close()
    server=make_server(0,library=True)
    db=server.library
    db.output=root/"exports"
    assert b"file:///" not in db.html and str(root).encode("utf8") not in db.html
    background=threading.Thread(target=server.serve_forever,daemon=True)
    background.start()
    base="http://"+server.host_port
    url=base+db.base
    errors=[]
    try:
        with sync_playwright() as pw:
            browser=chrome(pw)
            p=browser.new_page(viewport=dict(width=1340,height=900),accept_downloads=True)
            p.set_default_timeout(15000)
            p.on("pageerror",lambda e:errors.append(str(e)))
            p.on("console",lambda e:errors.append(e.text[:200]) if e.type=="error" else None)
            p.on("request",lambda r:errors.append("outgoing") if urlsplit(r.url).netloc!=server.host_port else None)
            p.goto(url)
            assert p.locator('#list button').count()==1
            assert p.locator("#renderBox").is_visible()
            assert p.locator("#generate").is_enabled()
            code=next(iter(db.index["items"]))
            assert p.request.get(base+"/crate/wrong/listen/"+code).status==404
            assert p.request.get(base+"/private/library.json").status==404
            hdr={"Origin":base,"X-Phasecrate":db.token,"Content-Type":"application/json"}
            assert p.request.post(url+"render",data="{}").status==403
            assert p.request.post(url+"render",data="{}",headers=hdr).status==400
            assert p.request.post(url+"render",data="{}",headers=hdr|{"Origin":"null"}).status==403
            bad=dict(code=code,style="halo",mode="mix",at=0,bpm=None,bars=8,full=False)
            for pair in (dict(code="unknown"),dict(style="none"),dict(at=-3),dict(bars=132),dict(bpm=1),
                         dict(full="1"),dict(file="recording.wav")):
                res=p.request.post(url+"render",data=bad|pair,headers=hdr)
                assert res.status==400
            assert not db.output.is_dir()
            clip=p.request.get(url+"listen/"+code,headers={"Range":"bytes=32-51"})
            assert clip.status==206 and clip.body()==(SITE/record["file"]).read_bytes()[32:52]
            p.locator("#jump button").first.click()
            p.wait_for_function("()=>!player.paused && player.readyState>=2")
            p.evaluate("player.pause()")
            p.locator("#template").select_option(label="提取原钢琴 · 30 秒")
            assert p.locator("#mode").is_hidden()
            assert "提取钢琴" in p.locator("#generate").inner_text()
            p.locator("#template").select_option(label="Big Room 130 BPM")
            p.locator("#mode").select_option("vocal")
            p.locator("#startSec").fill("0.18")
            p.locator("#startSec").blur()
            p.locator("#originalBpm").fill("128")
            p.locator("#originalBpm").blur()
            assert p.locator('#jump [aria-pressed=true]').count()==0
            assert "--start 0.18 --bpm 128" in p.locator("#command").text_content()
            p.locator("#auto").check()
            assert p.locator("#startSec").is_disabled() and "--start" not in p.locator("#command").text_content()
            p.locator("#full").check()
            assert "导出整版" in p.locator("#generate").inner_text()
            p.locator("#full").uncheck()
            p.locator("#generate").click()
            p.wait_for_function("()=>!document.querySelector('#output').hidden || document.querySelector('#jobState').getAttribute('role')==='alert'",timeout=50000)
            assert p.locator("#output").is_visible(),p.locator("#jobState").inner_text()
            p.wait_for_function("()=>result.readyState>=1")
            assert p.evaluate("result.duration>10")
            p.evaluate("result.play()")
            p.wait_for_function("()=>!result.paused&&result.currentTime>.05")
            p.evaluate("player.play()")
            p.wait_for_function("()=>result.paused")
            audio=next(db.output.glob("*/preview.wav"))
            assert sf.info(audio).subtype=="PCM_24"
            for selector,name in [("getWav","preview.wav"),("getMp3","preview.mp3"),("getCredits","CREDITS.txt")]:
                with p.expect_download() as event:
                    p.locator("#"+selector).click()
                assert event.value.path().read_bytes()==(audio.parent/name).read_bytes()
            for width in [1440,1000,816,800,525,390,320]:
                p.set_viewport_size(dict(width=width,height=864))
                assert p.evaluate("document.body.scrollWidth===innerWidth"),width
                assert p.evaluate("Array.from(document.querySelectorAll('.tools,.copy,#job,.filters,#resultLinks')).every(o=>o.scrollWidth<=o.clientWidth+1)"),width
            out=CACHE/"screens"
            out.mkdir(exist_ok=True,parents=True)
            p.screenshot(path=out/"local-mobile.png")
            p.set_viewport_size(dict(width=1260,height=1050))
            p.screenshot(path=out/"local-desktop.png")
            print("Library preview, playback, private sources, range, UI, three downloads OK")
            assert not errors,errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        background.join(timeout=3)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="phasecrate-lib-test-") as tmp:
        root=Path(tmp)
        lib.INDEX=root/"private"/"library.json"
        check(root)
