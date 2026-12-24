"""Small, private index of recordings in a user-selected folder.

The index is opt-in and stores descriptive data, not audio. No network, transcription
or external metadata lookups. A hit describes one measured passage, not an entire set.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata

from . import AUDIO_EXT, ROOT, RENDERS
from .brief import norm

INDEX = ROOT / "private" / "library.json"
SCHEMA = 1


def load(path=None, *, optional=False):
    file = path or INDEX
    if not file.exists():
        if optional:
            return {}
        raise ValueError("尚未建立曲库。用 dj.py library --index 目录 选择本地素材。")
    obj = json.loads(file.read_text(encoding="utf8"))
    if obj.get("schema") != SCHEMA or not isinstance(obj.get("items"), dict):
        raise ValueError("本地索引版本不匹配，请用 --index 重新建立。")
    return obj


def atomic_save(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf8",
                                         suffix=".tmp", delete=False) as f:
            tmp = Path(f.name)
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        os.replace(tmp, path)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


def stamp(path):
    st = path.stat()
    return st.st_size, st.st_mtime_ns


def identify(rel):
    return hashlib.blake2s(rel.encode("utf8"), digest_size=4).hexdigest()


def normal(s):
    return norm(unicodedata.normalize("NFKC", s)).replace("黃", "黄").replace("雲", "云").replace("選", "选")


def analyze(path):
    from .dsp import read
    from .analyze import tempo, key_estimate

    proc = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
                           "-select_streams", "a:0", "-show_entries",
                           "stream=duration:format=duration", "-of", "json", str(path)],
                          check=True, capture_output=True, timeout=45)
    info = json.loads(proc.stdout)
    seconds = float(info["streams"][0].get("duration") or info["format"]["duration"])
    if not math.isfinite(seconds) or seconds < .5:
        raise ValueError("素材太短")
    width = min(39, max(6, seconds / 4), seconds)
    positions = (.178, .42, .762) if seconds > 720 else (.245, .663)
    times = sorted({round(min(seconds - width, seconds * t), 3) for t in positions})
    windows = []
    for at in times:
        x = read(path, start=at, seconds=width)
        try:
            beat = tempo(x, preferred=154 if seconds > 720 else 140)
        except ValueError:
            continue
        key = key_estimate(x)
        windows.append(dict(t=at, bpm=beat["bpm"], tc=beat["confidence"],
                            key=key["name"], kc=key["confidence"]))
    return round(seconds, 4), windows


def refresh(root, dest=None, *, workers=3):
    """Index incrementally. A moved, replaced or incomplete file is never reused by ID alone."""
    if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
        raise ValueError("缺少 FFprobe 或 FFmpeg。")
    dest = dest or INDEX
    directory = Path(root).expanduser().resolve(strict=True)
    if not directory.is_dir():
        raise ValueError("请选择存放录音的文件夹。")
    old = load(dest, optional=True)
    previous = old["items"] if old.get("root") == str(directory) else {}
    ids, items, jobs, skipped = set(), {}, [], []
    for source in sorted(directory.rglob("*")):
        if source.suffix.lower() not in AUDIO_EXT or not source.is_file():
            continue
        if source.is_symlink() or not source.resolve().is_relative_to(directory):
            continue
        if re.search(r"(?:\.part|\.tmp|\.temp|\.f\d+)$", source.stem, re.I):
            continue
        rel = source.relative_to(directory).as_posix()
        code = identify(rel)
        if code in ids:
            raise ValueError("曲库出现重复 ID，请调整重名文件后重新扫描。")
        ids.add(code)
        try:
            mark = stamp(source)
        except OSError:
            skipped.append(rel)
            continue
        old_item = previous.get(code, {})
        if old_item.get("path") == rel and (old_item["bytes"], old_item["mtime"]) == mark:
            items[code] = old_item
        else:
            jobs.append((code, source, rel, mark))

    def inspect(job):
        code, source, rel, mark = job
        try:
            seconds, samples = analyze(source)
            if stamp(source) == mark:
                return dict(path=rel, bytes=mark[0], mtime=mark[1], seconds=seconds, windows=samples)
        except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError):
            pass
        return None

    kept = len(items)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for job, row in zip(jobs, pool.map(inspect, jobs)):
            if row is None:
                skipped.append(job[2])
            else:
                items[job[0]] = row
    if not items and skipped:
        raise ValueError("所选录音都未能读取，保留原索引。请检查文件和 FFmpeg。")
    obj = dict(schema=SCHEMA, root=str(directory), items=items, skipped=skipped)
    atomic_save(dest, obj)
    return dict(indexed=len(items), analyzed=len(items)-kept, cached=kept, skipped=len(skipped),
                hours=round(sum(f["seconds"] for f in items.values()) / 3600, 2))


def title(row):
    return Path(row["path"]).stem.split(" - ", 1)[-1]


def checked_source(index, code):
    obj = index["items"].get(code)
    if not obj:
        raise ValueError("录音 ID 不存在。用 dj.py library 搜索本地录音。")
    root = Path(index["root"]).resolve()
    p = (root / obj["path"]).resolve()
    if not p.is_relative_to(root) or not p.is_file() or p.suffix.lower() not in AUDIO_EXT:
        raise ValueError("录音已移动或不在索引目录。请用 dj.py library --refresh 更新。")
    if stamp(p) != (obj["bytes"], obj["mtime"]):
        raise ValueError("原文件已有变化。请用 dj.py library --refresh 更新。")
    return p


def key_alias(value):
    v = value.strip().lower().replace("♭", "b").replace("♯", "#")
    return {"c#":"db", "d#":"eb", "f#":"gb", "g#":"ab", "a#":"bb",
            "c#m":"dbm", "d#m":"ebm", "f#m":"gbm", "g#m":"abm", "a#m":"bbm"}.get(v, v)


def search(index, query="", *, bpm=None, key=None, tolerance=3, limit=5):
    if bpm is not None and not 45 <= bpm <= 230:
        raise ValueError("检索速度范围为 45 到 230 BPM。")
    if not 0 <= tolerance <= 100:
        raise ValueError("速度容差应在 0 到 100 之间。")
    words = [normal(t) for t in query.split() if normal(t)]
    wanted = normal(query)
    hits = []
    for code, row in index["items"].items():
        subject = normal(row["path"])
        if code != wanted and not all(w in subject for w in words):
            continue
        score = (12 if code == wanted else 8 if normal(title(row)) == wanted else 0)
        windows = []
        for w in row["windows"]:
            delta = abs(w["bpm"] - bpm) if bpm is not None else 0.
            if delta > tolerance or (key and key_alias(w["key"]) != key_alias(key)):
                continue
            weight = w["tc"] * (2 if bpm else 1) + w["kc"] * (2 if key else .75)
            windows.append((weight - delta/(1+tolerance), w))
        if (bpm is not None or key) and not windows:
            continue
        item = dict(id=code, name=Path(row["path"]).stem[:96], seconds=round(row["seconds"], 1))
        if windows:
            match, w = max(windows, key=lambda x:x[0])
            score += match
            item.update(at=w["t"], bpm=w["bpm"], key=w["key"], confidence=[w["tc"], w["kc"]])
        hits.append((-score, code, item))
    hits.sort()
    return dict(count=len(hits), hits=[o[2] for o in hits[:max(1,min(limit,60))]])


def pick(name, *, optional=False):
    index = load(optional=optional)
    if not index:
        return None
    if name.lower() in index["items"]:
        return checked_source(index, name.lower())
    exact = [code for code,x in index["items"].items() if normal(title(x)) == normal(name)]
    if not exact and not optional:
        exact = [row["id"] for row in search(index, name, limit=5)["hits"]]
    if len(exact) == 1:
        return checked_source(index, exact[0])
    if len(exact) > 1:
        raise ValueError("存在多个录音版本。用 --recording 指定 ID，可选 " + "、".join(exact[:5]))
    if not optional:
        raise ValueError("未找到本地录音。用 dj.py library 查询，或用 --refresh 刷新。")
    return None


def page_html(index, *, base=None, local_album=True):
    """Embed only IDs in loopback mode. Local paths stay in the offline variant."""
    rows = []
    for code, item in index["items"].items():
        try:
            source = checked_source(index, code)
        except ValueError:
            continue
        rows.append(dict(id=code, title=title(item), artist=Path(item["path"]).parent.name,
                         file=base+"listen/"+code if base else source.as_uri(),
                         s=item["seconds"], windows=item["windows"]))
    template = Path(__file__).with_name("local_library.html").read_text(encoding="utf8")
    text = json.dumps(rows, ensure_ascii=False, separators=(",",":")).replace("<", "\\u003c")
    from .recall import available_templates
    if base:
        template = template.replace("connect-src 'none'", "connect-src 'self'")
        template = template.replace(" file:", "").replace("../../docs/fonts/", "/fonts/")
        template = template.replace("../Style-Studies/index.html", "/edits/")
    elif not local_album:
        template = template.replace("../Style-Studies/index.html", "../../docs/edits/index.html")
    template = template.replace("/*live*/false", "true" if base else "false")
    template = template.replace("/*available*/[]", json.dumps(sorted(available_templates())))
    return template.replace("/*library*/[]", text)


def local_page(index, output=None):
    """Generate a static, local-only catalogue beside the private renders."""
    file = output or RENDERS / "Library" / "index.html"
    html = page_html(index, local_album=(file.parent.parent / "Style-Studies" / "index.html").is_file())
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(html, encoding="utf8", newline="\n")
    return str(file)


def command(query="", folder=None, update=False, page=False, **filters):
    info = {}
    if folder or update:
        info = refresh(folder or load()["root"])
    index = load()
    if page:
        info["page"] = local_page(index)
    if not info or query or filters.get("key") or filters.get("bpm"):
        info.update(search(index, query, **filters))
    return info
