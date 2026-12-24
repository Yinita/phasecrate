"""Generate an offline comparison page next to this run's private renders."""
from datetime import datetime
from html import escape
import json
from pathlib import Path
from urllib.parse import quote
import uuid

from . import RENDERS


HEADER="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src 'self' file:">
<title>本次混音 · Phasecrate</title>
<style>
*{box-sizing:border-box}body{background:#101113;color:#f6f7fa;font:15px/1.55 system-ui,sans-serif;margin:0;color-scheme:dark}
main{width:min(1100px,92vw);margin:36px auto 80px}small{color:#bdfa54;font:600 13px monospace;letter-spacing:.08em}h1{font-size:clamp(26px,4vw,42px);letter-spacing:-.04em;margin:8px 0}
p{color:#aeb7be;margin:0}section{margin:24px 0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
article{padding:22px;border-radius:14px;background:#1a1c1e;border:1px solid #383b42;min-width:0}
article.playing{border-color:#bdfa54}h2{font-size:19px;overflow-wrap:anywhere;margin:10px 0}
footer,nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
nav{margin:18px 0 13px}button,a{padding:7px 12px;border:1px solid #43484f;border-radius:6px;background:#24282b;color:#f3f3f4;text-decoration:none;font-size:13px;cursor:pointer}
a{padding:3px 0;background:none;border:0;color:#bec8d1}button:hover,a:hover{color:#bdfa54}nav button:first-child{background:#bdfa54;color:#141614;border-color:#bdfa54}
audio{width:100%;display:block;max-height:48px;margin:6px 0 15px}b{color:#bdfa54}
aside{color:#f5c774;font-size:13px;margin-top:12px}footer{font:13px monospace;color:#aeb7bf}footer a:first-child{margin-left:auto}
@media(max-width:740px){section{grid-template-columns:1fr}article{padding:16px}footer a:first-child{margin-left:0}}
</style></head><body><main><small>PHASECRATE / LOCAL</small><h1>本次混音</h1>
<p>点击「入点」从人声前两秒开始试听。播放另一版时，上一版自动暂停。音频和报告都保存在本机。</p><section>
"""
FOOTER="""</section><p>如需重新校准，请查看对应文件夹下的 edit.json。网页和各版本文件夹需要一起保留。</p></main>
<script>
const players=Array.from(document.querySelectorAll('audio'));
for(const el of players) {
  el.onplay=()=>{for(const other of players)if(other!==el)other.pause();el.closest('article').classList.add('playing')};
  el.onpause=()=>el.closest('article').classList.remove('playing');
}
for(const btn of document.querySelectorAll('button'))btn.onclick=()=>{
  const audio=btn.closest('article').querySelector('audio');audio.currentTime=Number(btn.dataset.time);audio.play()
};
</script></body></html>
"""


def clock(sec):
    return f"{int(sec//60):02d}:{int(sec%60):02d}"


def comparison(rows,root=RENDERS):
    cards=[]
    errors=[]
    root=root.resolve()
    for row in rows:
        if row["status"]!="ok":
            errors.append(escape(row.get("action") or row.get("reason") or "未找到文件。"))
            continue
        wav=Path(row["audio"]).resolve(strict=True)
        rel=wav.relative_to(root)
        mp3=quote(rel.with_suffix(".mp3").as_posix())
        meta=json.loads((wav.parent/"edit.json").read_text(encoding="utf8"))
        plan=meta["plan"]
        stats=meta["quality"]
        name=escape(row.get("sample") or meta["sourceFile"])
        links="".join(f'<button data-time="{max(0,p["cue"]-2):.4f}">入点 {i+1}　{clock(p["cue"])}</button>'
                      for i,p in enumerate(meta["placements"]))
        extra="".join("<aside>"+escape(s)+"</aside>" for s in meta["notes"])
        track=escape(row["track"])
        url=quote(rel.as_posix())
        kind="试听版" if meta["preview"] else "完整版"
        cards.append(f"""<article><small>{plan["version"]} / {track.upper()}　·　{plan["bpm"]:g} BPM</small>
<h2>{name}</h2><p>{escape(plan["genre"])}　·　{kind} {clock(stats["seconds"])}</p>
<nav>{links}<button data-time="0">从头听</button></nav>
<audio src="{mp3}" preload="metadata" controls></audio>
<footer>{stats["lufs"]} LUFS　{stats["truePeakDB"]} dBTP
<a href="{url}" download>↓ WAV</a><a href="{mp3}" download>↓ MP3</a></footer>{extra}</article>""")
    if not cards:return None
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:5]
    out=root/("Listen-"+stamp+".html")
    missing="".join("<aside>"+e+"</aside>" for e in errors)
    out.write_text(HEADER+"".join(cards)+missing+FOOTER,encoding="utf8")
    return out
