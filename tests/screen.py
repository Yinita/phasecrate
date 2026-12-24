"""Real Chrome layout snapshots, local by default."""
import os
from pathlib import Path
import sys
import threading
from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from serve import make_server
from studio import CACHE


def chrome(p):
    import shutil
    browser=os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
    if not browser:
        for path in [r"C:\Program Files\Google\Chrome\Application\chrome.exe",r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]:
            if Path(path).is_file():
                browser=path
                break
    return p.chromium.launch(executable_path=browser,headless=True,args=["--mute-audio"])


if __name__=="__main__":
    server=make_server(0)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=sys.argv[1] if len(sys.argv)>1 else "http://"+server.host_port+"/"
    dir=CACHE/"screens"
    dir.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=chrome(p)
        page=browser.new_page()
        page.on("pageerror",lambda error:print("ERROR",str(error)))
        page.on("console",lambda msg: print("console",msg.text) if msg.type=="error" else None)
        page.goto(url,wait_until="networkidle",timeout=120000)
        for w,h in [(1440,1000),(1280,900),(1024,768),(850,950),(768,1000),(720,950),(430,900),(390,844),(360,740),(320,650)]:
            page.set_viewport_size({"width":w,"height":h})
            for tab in ["studio","library","guide"]:
                page.locator(f"nav [data-tab={tab}]").click()
                page.wait_for_timeout(115)
                d=page.evaluate("""()=>({
                   x:document.body.scrollWidth-window.innerWidth,
                   clip:[...document.querySelectorAll('.deck-footer,.track-title,.controls,.primary,.tr,.desk,.header-side,.readout,nav button,.deck-top,.deck-info,.meta,.action-line,.row-line')].filter(x=>x.clientWidth && x.scrollWidth-x.clientWidth>2).map(x=>[x.className,x.scrollWidth-x.clientWidth]).slice(0,3)
                })""")
                if d["x"] or d["clip"]:print(w,tab,d)
                if (tab=="studio" and w in [320,390,768,1024,1280,1440]) or tab=="library" and w in [390,1440] or tab=="guide" and w==1280:
                    page.screenshot(path=dir/f"{tab}-{w}.png",full_page=tab=="studio")
        browser.close()
    server.shutdown()
