"""Small deterministic idea parser. Names are local source lookups, never retrieval URLs."""
from __future__ import annotations

import json
import re

from . import SITE, INBOX, AUDIO_EXT

SONGS = {"盲选": ["盲选","盲選","mangxuan"],
         "大展鸿图": ["大展鸿图","大展宏图","大展鴻圖","大展宏圖","dazhanhongtu"],
         "因果": ["因果","yinguo"]}


def norm(t):
    return re.sub(r"[\W_]+","",t.lower())


def source_hint(text):
    s=norm(text)
    title=next((k for k,words in SONGS.items() if any(w in s for w in words)),None)
    m=re.search("《(.+?)》",text)
    if m:
        named=m.group(1).strip()
        title=next((k for k,aliases in SONGS.items() if norm(named) in aliases),named)
    return title


def requested_tempo(text):
    m=re.search(r"(?i)(?<!\d)(\d{2,3}(?:\.\d+)?)\s*bpm|bpm\s*(\d{2,3}(?:\.\d+)?)(?!\d)",text)
    return float(m.group(1) or m.group(2)) if m else None


def parse(text,version=None):
    s=norm(text)
    title=source_hint(text)
    raw=any(w in s for w in ["raw","粗糙","毛刺","狂暴","粗粝","脏","髒","凶","狠","硬核","工业","工業"])
    big=any(w in s for w in ["bigroom","主舞台","音乐节","大房间","大屋","大室","大房","festival"])
    hard=any(w in s for w in ["techno","schranz","硬派","仓库","工业","硬核","铁克诺","硬核铁","硬铁"])
    requested=requested_tempo(text)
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


def acoustic_style(text):
    """Match the acoustic arrangements only when a dance style has not been selected."""
    s=norm(re.sub("《[^》]*》","",text))
    if any(v in s for v in ("techno","bigroom","house","trance","dnb","drumandbass","drumbass","鼓打贝斯","garage","ukg",
                             "dubstep","hardstyle","主舞台","硬核","浩室","贝斯音乐","车库")):
        return None
    pure=any(a in s for a in ("纯钢琴","钢琴纯音乐","钢琴独奏","solopiano","pianosolo","pianoinstrumental"))
    if any(a in s for a in ("ragtime","拉格泰姆","拉格泰姆音乐","雷格泰姆")):
        return "Ragtime Piano" if pure else "Ragtime"
    if any(a in s for a in ("jazz","爵士")):
        return "Jazz Piano"
    if any(a in s for a in ("室内乐","chamber","古典弦乐")) and not pure:
        return "Chamber Classical"
    if any(a in s for a in ("nocturne","夜曲","古典","classical")):
        return "Classical Nocturne"
    return "Solo Piano" if pure else None


def acoustic_brief(text, style):
    defaults={
        "Classical Nocturne":(71,"Romantic concert grand nocturne with gentle rubato, a tender flowing upper register and a warm natural room. Piano alone."),
        "Solo Piano":(80,"Intimate acoustic grand piano solo, legato and delicate, light natural pedaling. Piano alone."),
        "Jazz Piano":(81,"Warm, lyrical solo jazz piano with softly swinging, spacious phrasing and expressive dynamics. Piano alone."),
        "Ragtime":(120,"Bouncy syncopated acoustic ragtime piano. Start with sparse left-hand stride accompaniment, then a clear bright treble response. Piano alone."),
        "Ragtime Piano":(132,"Crisp solo ragtime grand piano with a lively syncopated stride, restrained opening and a playful virtuosic answer. Piano alone."),
        "Chamber Classical":(70,"Acoustic chamber music with solo cello, restrained piano and lyrical strings, a quiet central passage, a broad crescendo and a soft resolution."),
    }
    bpm,description=defaults[style]
    requested=requested_tempo(text)
    if requested is not None:
        bpm=requested
        if not 45<=bpm<=200:
            raise ValueError("原声器乐简报支持 45 到 200 BPM。")
    desc=f"Original instrumental, approximately {bpm:g} BPM. {description} No percussion or vocals. Natural ending with quiet decay."
    return {"seconds":48.0,"caption":{"description":desc}}


def sound_brief(text):
    """Prepare a compact original-instrumental brief from an allowlist of terms."""
    acoustic=acoustic_style(text)
    if acoustic:
        return acoustic_brief(text,acoustic)
    plan=parse(text)
    data=json.loads((SITE/"recipes.json").read_text(encoding="utf8"))
    clean=norm(re.sub("《[^》]*》","",text))
    options=data["styles"]
    # Prefer a specific genre over a more general substring.
    def specificity(style):
        return max((len(s) for s in style["aliases"] if s in clean),default=0)
    style=max(options,key=specificity)
    if not specificity(style):
        ident="trance" if "trance" in clean else "hard" if plan["backing"] in ("foundry","kiln") else "big"
        style=next(v for v in options if v["id"]==ident)
    internal=style["id"] in ("big","hard")
    fixed=bool(re.search(r"(?i)\d\s*bpm|bpm\s*\d",text))
    alt=internal and plan["version"]=="B"
    bpm=plan["bpm"] if fixed or internal else style["bpm"]
    colors=[m["value"] for m in data["moods"] if any(a in clean for a in m["aliases"])
            and (m["label"]!="Raw" or plan["raw"])]
    if any(k in clean for k in ("清澈","干净","通透","清亮","clean")):
        colors=[s for s in colors if s!=next(m["value"] for m in data["moods"] if m["label"]=="Raw")]
    tone=(", ".join(colors[:5])+". ") if colors else ""
    # Keep a whole phrase count when a custom slower speed approaches the duration limit.
    bars=min(style["bars"]+(8 if alt else 0),int(179.95*bpm/240//8)*8)
    seconds=int(2400*bars/bpm+.5)/10
    description=f'Original instrumental, {bpm:g} BPM locked 4/4. {style["sound"]}. {tone}{data["close"]}'
    return {"seconds":seconds,"caption":{"description":description}}
