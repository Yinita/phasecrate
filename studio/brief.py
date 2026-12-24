"""Small deterministic idea parser. Names are local source lookups, never retrieval URLs."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import SITE, INBOX, AUDIO_EXT

SONGS = {"盲选": ["盲选","盲選","mangxuan"],
         "大展鸿图": ["大展鸿图","大展宏图","大展鴻圖","大展宏圖","dazhanhongtu"],
         "因果": ["因果","yinguo"]}


def norm(t):
    return re.sub(r"[\W_]+","",t.lower())


def parse(text,version=None):
    s=norm(text)
    title=next((k for k,words in SONGS.items() if any(w in s for w in words)),None)
    m=re.search("《(.+?)》",text)
    if m:
        named=m.group(1).strip()
        title=next((k for k,aliases in SONGS.items() if norm(named) in aliases),named)
    raw=any(w in s for w in ["raw","粗糙","毛刺","狂暴","粗粝","脏","髒","凶","狠","硬核","工业","工業"])
    big=any(w in s for w in ["bigroom","主舞台","音乐节","大房间","大屋","大室","大房","festival"])
    hard=any(w in s for w in ["techno","schranz","硬派","仓库","工业","硬核","铁克诺","硬核铁","硬铁"])
    m=re.search(r"(?i)(?<!\d)(\d{2,3}(?:\.\d+)?)\s*bpm|bpm\s*(\d{2,3}(?:\.\d+)?)(?!\d)",text)
    requested=float(m.group(1) or m.group(2)) if m else None
    if requested is not None and not 85<=requested<=200: raise ValueError("目标速度请设为 85–200 BPM。")
    big=big or "prism" in s or "halo" in s
    hard=hard or "foundry" in s or "kiln" in s
    defaults=not (big or hard or raw or title in SONGS or requested)
    if big: family="big"
    elif hard or raw or title in ("大展鸿图","因果"): family="raw"
    elif requested and requested>144 and title!="盲选": family="raw"
    else: family="big"
    if version is None:
        if any(w in s for w in ("b版","版本b","halo","kiln")): version="B"
        elif any(w in s for w in ("a版","版本a","prism","foundry")): version="A"
        elif family=="big":
            version="B" if (requested or 0)>=130 or any(w in s for w in ("钢琴","弦乐","旋律向")) else "A"
        else:
            version="B" if (requested or 0)>=159 or any(w in s for w in ("锣","木击","铜鑼")) else "A"
    if version not in ("A","B"): raise ValueError("请选择 A 版或 B 版。")
    tracks=json.loads((SITE/"tracks.json").read_text(encoding="utf8"))
    track=next(t for t in tracks if t["family"]==family and t["version"]==version)
    markers={m["label"]:m["sec"] for m in track["markers"]}
    raw=raw or (title=="大展鸿图" and family=="raw")
    bars=8 if title=="大展鸿图" and family=="raw" else 16
    bars_match=re.search(r"(?i)(?<!\d)(2|4|8|16|32)\s*(小节|bars?)",text)
    if bars_match: bars=int(bars_match[1])
    position="Break" if title=="盲选" and family=="big" else "Drop 1"
    if "第二" in s or "drop2" in s: position="Drop 2"
    if "间奏" in s or "break" in s: position="Break"
    cue=markers[position]
    if position.startswith("Drop"):
        cue-=min(bars,8)*240/track["bpm"]
    tempo=requested or track["bpm"]
    echo=.10 if family=="raw" else .16
    if any(w in s for w in ("空灵","梦幻","长回声","echo","空间")): echo=.28
    if any(w in s for w in ("干声","不要回声","干一点")): echo=0
    if any(w in s for w in ("清澈","干净","通透","清亮","clean")): raw=False
    return dict(idea=text,sourceHint=title,backing=track["id"],version=version,
                genre=track["genre"],bpm=tempo,raw=raw,defaultStyle=defaults,
                cue=max(0,round(cue*track["bpm"]/tempo,5)),bars=bars,echo=echo,position=position)


def candidates(folder=INBOX):
    if not folder.is_dir(): return []
    return sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXT
                  and p.resolve().is_relative_to(folder.resolve()))


def find_source(plan, folder=INBOX):
    matches=[]
    hint=plan["sourceHint"]
    for path in candidates(folder):
        subject=norm(path.stem)
        if hint:
            if any(alias in subject for alias in SONGS.get(hint,[norm(hint)])):
                matches.append(path)
        elif subject and subject in norm(plan["idea"]):
            matches.append(path)
    if not matches and not hint:
        items=candidates(folder)
        if len(items)==1: matches=items
    if len(matches)>1:
        raise ValueError("匹配到多个文件，请用 --source 选择其中一个。")
    return matches[0] if matches else None


def sound_brief(text):
    """One compact Sound input for a new, independent instrumental. No source data or artist names."""
    plan=parse(text)
    raw, style = plan["raw"], plan["backing"]
    tempos = plan["bpm"]
    bpm = f"{tempos:g}"
    mood = []
    for key,phrase in [("伤感","wistful"),("空灵","ethereal"),("黑暗","sinister"),
                       ("温暖","warm"),("明亮","radiant"),("史诗","cinematic"),
                       ("酸","acid"),("金属","metallic"),("中国风","acoustic plucked strings"),
                       ("竹","short bamboo taps"),("海","distant waves"),("钟","glassy bells"),
                       ("暗黑","ominous"),("锣","resonant gong"),("钢琴","soft piano")]:
        if key in text: mood.append(phrase)
    if style in ("prism","halo"):
        palette="mainstage big room house, euphoric pluck motif, airy piano break, festival synth hook, punchy tuned kick"
    else:
        palette="warehouse hard techno, relentless punchy kick, deep rolling rumble, screeching hoover, sharp syncopated metal hats"
    if style=="halo": palette+=", piano and strings with room for a singer"
    if style=="kiln": palette+=", brutal distorted kick, dry struck wood, resonant brass gong"
    if raw: palette+=", savage saturated mids, raw clipped drum texture"
    tone=(", ".join(mood[:5])+". ") if mood else ""
    bars={"prism":72,"halo":80,"foundry":80,"kiln":88}[style]
    seconds=round(min(170, 240*bars/tempos),1)
    return {"seconds":seconds,"caption":{"description":f"Original instrumental, {bpm} BPM locked 4/4. {palette}. {tone}"
                "Clean club master with mono sub. DJ intro, tense lift, memorable drop, spacious break, "
                "second harder drop with a changed answer, tidy drum outro. No voices or crowd."}}
