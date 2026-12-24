"""Verify playback and linked files using the native, offline comparison page."""
from pathlib import Path
import sys
from urllib.parse import unquote

from playwright.sync_api import sync_playwright
from screen import chrome
from studio import CACHE,RENDERS


def check(file):
    with sync_playwright() as p:
        browser=chrome(p)
        page=browser.new_page(viewport={"width":1190,"height":860})
        errors=[]
        requests=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("request",lambda req: requests.append(req.url))
        page.goto(file.as_uri(),wait_until="domcontentloaded")
        cards=page.locator("article")
        assert cards.count()>0
        for i in range(cards.count()):
            card=cards.nth(i)
            for name in card.locator("a").all():
                leaf=(file.parent/unquote(name.get_attribute("href"))).resolve()
                assert leaf.is_relative_to(file.parent) and leaf.is_file()
            for button in card.locator("button[data-time]").all():
                button.click()
                page.wait_for_function("""idx=>{const a=document.querySelectorAll("audio")[idx]
                    return !a.paused && a.readyState>=2 && a.currentTime>0.02}""",arg=i)
                assert page.evaluate("Array.from(document.querySelectorAll('audio')).filter(el=>!el.paused).length")==1
        folder=CACHE/"screens"
        folder.mkdir(exist_ok=True,parents=True)
        page.screenshot(path=folder/"offline.png",full_page=True)
        for width in [320,390,752,1190]:
            page.set_viewport_size({"width":width,"height":710})
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
        assert not errors,errors
        assert all(u.startswith("file:") for u in requests),requests
        print("verified",cards.count(),"audio cards,",len(requests),"local file requests")
        browser.close()


if __name__=="__main__":
    page=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else max(RENDERS.glob("Listen-*.html"),key=lambda p:p.stat().st_mtime)
    check(page)
