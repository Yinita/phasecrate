"""Small deterministic idea parser. Names are local source lookups, never retrieval URLs."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import SITE, INBOX
from .dsp import AUDIO_EXT

SONGS = {"盲选": ["盲选","盲選","mangxuan"],
         "大展鸿图": ["大展鸿图","大展宏图","大展鴻圖","大展宏圖","dazhanhongtu"],
         "因果": ["因果","yinguo"]}


def norm(t):
    return re.sub(r"[\W_]+","",t.lower())


def parse(text):
    s=norm(text)
    title=next((k for k,words in SONGS.items() if any(w in s for w in words)),None)
    if not title:
        m=re.search("《(.+?)》",text)
        if m: title=m.group(1)
    raw=any(w in s for w in ["raw","粗糙","毛刺","狂暴","粗粝","脏","髒","凶","狠","硬核","工业","工業"])
    big=any(w in s for w in ["bigroom","主舞台","音乐节","大房间","大屋","大室","大房","festival"])
    hard=any(w in s for w in ["techno","schranz","硬派","仓库","工业","硬核","铁克诺","硬核铁","硬铁"])
    ident="prism" if big else "foundry" if hard or raw or title in ("大展鸿图","因果") else "prism"
    defaults=not (big or hard or raw or title in SONGS)
    track=next(t for t in json.loads((SITE/"tracks.json").read_text(encoding="utf8")) if t["id"]==ident)
    m=re.search(r"(?i)(\d{2,3}(?:\.\d+)?)\s*bpm|bpm\s*(\d{2,3}(?:\.\d+)?)",text)
    target=float(m.group(1) or m.group(2)) if m else track["bpm"]
    if not 85<=target<=200: raise ValueError("目标速度请设为 85–200 BPM。")
    return dict(idea=text,sourceHint=title,backing=ident,genre=track["genre"],bpm=target,
                raw=raw or (title=="大展鸿图" and ident=="foundry"),defaultStyle=defaults)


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
    if style=="prism":
        palette="mainstage big room house, euphoric pluck motif, airy piano break, festival synth hook, punchy tuned kick"
    else:
        palette="warehouse hard techno, relentless punchy kick, deep rolling rumble, screeching hoover, sharp syncopated metal hats"
    if raw: palette+=", savage saturated mids, raw clipped drum texture"
    tone=", ".join(mood[:5])
    seconds=round(min(170, 240*(72 if style=="prism" else 80)/tempos),1)
    return {"seconds":seconds,"caption":{"description":f"Original instrumental, {bpm} BPM locked 4/4. {palette}. {tone} "
                "Clean club master with mono sub. DJ intro, tense lift, memorable drop, spacious break, "
                "second harder drop with a changed answer, tidy drum outro. No voices or crowd."}}
