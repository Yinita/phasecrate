"""Phasecrate CLI. Use python dj.py --help."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from studio import INBOX, RENDERS, SITE
from studio.brief import acoustic_style, find_source, parse, requested_tempo, sound_brief, source_hint


def output(data):
    print(json.dumps(data, ensure_ascii=False, separators=(",",":")))


def command_parser():
    p=argparse.ArgumentParser(description="Phasecrate · 电子音乐采样库与本地混音工作台")
    tasks=p.add_subparsers(dest="task",required=True)
    setup=tasks.add_parser("setup",help="校验并安装本地分离模型")
    setup.add_argument("--piano",action="store_true",help="只安装钢琴分离模型，约 676 MiB")
    piano=tasks.add_parser("piano",help="分离本地录音中已有的钢琴，保留原速和留白")
    source=piano.add_mutually_exclusive_group(required=True)
    source.add_argument("--source",type=Path)
    source.add_argument("--recording",help="已索引的录音 ID 或曲名")
    piano.add_argument("--start",type=float,default=0,help="素材起点，秒")
    piano.add_argument("--seconds",type=float,default=30,help="取样长度，默认 30 秒")
    piano.add_argument("--target",type=float,default=-17,help="目标响度 LUFS，默认 −17")
    tasks.add_parser("doctor",help="检查环境、素材和人声模型")
    tasks.add_parser("audit",help="完整校验公开素材")
    for cmd,desc in [("plan","解析想法并在本地查找素材"),("brief","输出一条全新器乐的 Sound 请求参数")]:
        arg=tasks.add_parser(cmd,help=desc)
        arg.add_argument("idea")
    post=tasks.add_parser("finish",help="对完整录音做母带、编码与音质检查")
    post.add_argument("file",type=Path)
    post.add_argument("idea",nargs="?",default="",help="可选风格，如 Big Room 或 Raw Hard Techno")
    post.add_argument("--target",type=float,default=-10.5,help="目标响度 LUFS，默认 −10.5")
    post.add_argument("--clean",action="store_true",help="不做风格染色")
    scan=tasks.add_parser("inspect",help="分析本地音频的速度、调性和响度")
    scan.add_argument("file",type=Path)
    scan.add_argument("--target",type=float,default=140)
    samp=tasks.add_parser("find",help="按类别、音色和 BPM 搜索采样")
    samp.add_argument("query",nargs="?",default="")
    samp.add_argument("--limit",type=int,default=8)
    samp.add_argument("--source-only",action="store_true")
    library=tasks.add_parser("library",help="建立或检索私有音乐目录，查看片段速度和调性")
    library.add_argument("query",nargs="?",default="",help="歌名、歌手或素材 ID")
    operation=library.add_mutually_exclusive_group()
    operation.add_argument("--index",dest="folder",type=Path,help="首次建立索引的音频目录")
    operation.add_argument("--refresh",dest="update",action="store_true",help="只扫描新增和修改过的文件")
    library.add_argument("--page",action="store_true",help="创建本机离线选曲页")
    library.add_argument("--bpm",type=float)
    library.add_argument("--tolerance",type=float,default=3,help="速度容差，默认 3 BPM")
    library.add_argument("--key",help="如 D、F#m、Eb")
    library.add_argument("--limit",type=int,default=5)
    recall=tasks.add_parser("recall",help="找回本机混音工程，使用已有分轨快速调音")
    recall.add_argument("idea",nargs="?",default="",help="版本名，或曲名加风格")
    recall.add_argument("--gain",dest="adjustment",action="append",help="例如 人声=-1.5。可重复")
    recall.add_argument("--start",type=float,help="导出区间起点，秒")
    recall.add_argument("--end",type=float,help="导出区间终点，秒")
    recall.add_argument("--target",type=float,help="目标响度 LUFS")
    mk=tasks.add_parser("mix",help="从一条想法和本地音频制作混音")
    mk.add_argument("idea")
    inputs=mk.add_mutually_exclusive_group()
    inputs.add_argument("--source",type=Path)
    inputs.add_argument("--recording",help="已索引的本地歌曲 ID 或歌名")
    inputs.add_argument("--sample",help="使用采样库里的原始切片名称，或用采样 ID 指定处理版")
    mk.add_argument("--kind",choices=["auto","vocal","mix","sample"],default="auto",
                    help="mix 从整曲分离人声，vocal 为干声，sample 保留用户片段原声")
    mk.add_argument("--bpm",type=float,help="原曲 BPM，覆盖自动检测")
    mk.add_argument("--start",type=float,help="原曲开始秒数，默认选取活跃片段")
    mk.add_argument("--cue",type=float,help="在伴奏中从多少秒开始混入")
    mk.add_argument("--bars",type=int,help="每段的最大小节数，默认 16，《大展鸿图》默认 8")
    mk.add_argument("--version",choices=["A","B","both"],help="选择伴奏 A / B，或对比两版")
    mk.add_argument("--sections",choices=["auto","one","two"],default="auto",help="长人声自动分两段或手动指定")
    mk.add_argument("--shift",type=float,default=0,help="人声移调半音数")
    mk.add_argument("--guide",choices=["auto","off"],help="按置信度移调并减少人声与伴奏摩擦。工程模板默认 auto")
    mk.add_argument("--level",type=float,default=0,help="人声相对增益，单位 dB")
    bed=mk.add_mutually_exclusive_group()
    bed.add_argument("--bed",dest="backing",type=Path,help="自选本地伴奏路径")
    bed.add_argument("--template",help="复用本机已有工程的独立伴奏，例如 Swell")
    mk.add_argument("--bed-bpm",dest="backing_bpm",type=float,help="自选伴奏原始 BPM")
    mk.add_argument("--preview",action="store_true",help="只输出混入段和前后过渡")
    mk.add_argument("--high",action="store_true",help="提高分离质量，增加推理耗时")
    mk.add_argument("--stems",action="store_true",help="另存伴奏、人声和对齐的人声轨")
    batch=tasks.add_parser("batch",help="处理 inbox 中的指定曲目")
    batch.add_argument("--listen",action="store_true",help="完成后在本机打开对比试听页")
    batch.add_argument("--version",choices=["A","B","both"],default="both")
    batch.add_argument("--sections",choices=["auto","one","two"],default="auto")
    batch.add_argument("--preview",action="store_true")
    batch.add_argument("--high",action="store_true")
    demo=tasks.add_parser("demo",help="用内置口白测试整个混音流程")
    demo.add_argument("style",choices=["big","raw","all"],nargs="?",default="big")
    demo.add_argument("--full",action="store_true")
    return p


def search(query,limit=8,source_only=False):
    entries=json.loads((SITE/"samples.json").read_text(encoding="utf8"))
    labels={"底鼓":"kick","踩镲":"hat","军鼓":"snare","低音":"bass","贝斯":"bass",
            "拍手":"clap","金属":"metal","打击":"perc","人声":"vox","口白":"vox","故障":"glitch",
            "合成器":"synth","音效":"fx","循环":"loop","反转":"reverse","失真":"drive","缩短":"tight","降调":"down"}
    words=[labels.get(w,w) for w in query.lower().split()]
    effects={"down","tight","reverse","drive","source"}
    matches=[]
    for row in entries:
        if source_only and row["edit"]!="Source": continue
        text=" ".join(str(row[k]).lower() for k in ["name","id","category","type","style","pack","tone","edit","bpm"])
        if all((row["edit"].lower()==w if w in effects else w in text) for w in words):
            matches.append({"id":row["id"],"name":row["name"],"edit":row["edit"],"file":"docs/"+row["file"],"s":row["length"]})
    return dict(count=len(matches),hits=matches[:max(1,min(80,limit))])


def select_sample(name):
    from studio.brief import norm
    samples=json.loads((SITE/"samples.json").read_text(encoding="utf8"))
    key=norm(name)
    matches=[s for s in samples if s["id"]==name.lower() or
             (s["edit"]=="Source" and norm(s["name"])==key)]
    if not matches:raise ValueError("未匹配到采样。用 dj.py find 查询名称和 ID。")
    if len(matches)>1:raise ValueError("有同名采样，请用 dj.py find 查询后指定 ID。")
    return matches[0]


def variants(args):
    from studio.remix import render
    rows=[]
    versions=("A","B") if args.get("version")=="both" else (args.get("version"),)
    for version in versions:
        try:
            if args.get("progress"):
                print(f'处理中　{args["idea"]}　{version} 版',file=sys.stderr,flush=True)
            row=render(**(args|{"version":version}))
            rows.append(row)
            if row["status"]=="needs_source":break
        except (ValueError,RuntimeError,OSError) as e:
            rows.append({"status":"error","idea":args["idea"],"version":version,"reason":str(e)})
    return rows


def proposal(idea):
    from studio.recall import apply_template, available_templates, matches, suggested_template
    from studio.recordings import pick
    key=suggested_template(idea)
    acoustic=acoustic_style(idea)
    sessions=[d for _,d in matches(idea)]
    if acoustic:
        tempo=requested_tempo(idea)
        if tempo is not None and not 45<=tempo<=200:
            raise ValueError("原声器乐简报支持 45 到 200 BPM。")
        p=dict(idea=idea,sourceHint=source_hint(idea),genre=acoustic,backing=None,bpm=tempo)
    else:
        p=parse(idea)
    if key and not (acoustic and len(sessions)==1):
        meta=available_templates().get(key)
        if meta:
            p=apply_template(parse(idea),meta)
        else:
            p=dict(idea=idea,sourceHint=source_hint(idea),genre={"swell":"Liquid DnB","rain":"UK Garage",
                    "parlor":"Ragtime"}[key],bpm=requested_tempo(idea),backing=None)
    if sessions:
        p["sessions"]=[d["bed"] for d in sessions]
        if acoustic and len(sessions)==1:
            p.update(genre=sessions[0]["genre"],backing=sessions[0]["bed"],bpm=sessions[0]["bpm"],
                     recall=sessions[0]["bed"])
    src=find_source(p)
    if src is None and p["sourceHint"]:
        src=pick(p["sourceHint"],optional=True)
    if not p.get("backing"):
        p["action"]="可用 dj.py brief 准备新器乐。用 dj.py piano 提取录音已有钢琴，或在 mix 里指定 --bed。"
    return p|{"matched":src.name if src else None}


def run(args):
    task=args.pop("task")
    if task=="recall":
        from studio.recall import command
        return command(**args)
    if task=="library":
        from studio.recordings import command
        return command(**args)
    if task=="plan":
        return proposal(args["idea"])
    if task=="piano":
        from studio.piano import command
        return command(**args)
    if task=="brief": return sound_brief(args["idea"])
    if task=="find": return search(**args)
    if task=="doctor":
        import shutil
        from studio import piano, vocals
        from studio.dsp import call
        ff=shutil.which("ffmpeg")
        return dict(python=sys.version.split()[0],ffmpeg=bool(ff),
                    rubberband=bool(ff and b"rubberband" in call([ff,"-hide_banner","-filters"])),
                    model=vocals.verified(vocals.WEIGHTS),piano=piano.verified(), samples=len(json.loads((SITE/"samples.json").read_text(encoding="utf8"))),
                    tracks=len(json.loads((SITE/"tracks.json").read_text(encoding="utf8"))))
    if task=="setup":
        if args.get("piano"):
            from studio.piano import install
        else:
            from studio.vocals import install
        INBOX.mkdir(exist_ok=True)
        RENDERS.mkdir(exist_ok=True)
        return {"ready":install().name}
    if task=="audit":
        from studio.audit import audit
        audit()
        return {"status":"ok"}
    if task=="finish":
        from studio.finish import finish
        return finish(**args)
    if task=="inspect":
        from studio.dsp import read,quality
        from studio.analyze import tempo,key_estimate
        x=read(args["file"],seconds=600)
        return tempo(x,args["target"])|{"key":key_estimate(x)}|quality(x)
    from studio.remix import render
    if task=="mix":
        from studio.recall import auto_template, backing, suggested_template
        template=args.pop("template",None)
        if not template and not args.get("backing"):
            idea=args["idea"]
            acoustic=acoustic_style(idea)
            if acoustic and not any(v for k,v in args.items() if k not in {"idea","kind","sections","preview"}) and args["kind"]=="auto":
                from studio.recall import command, matches
                found=matches(idea)
                if len(found)==1 and found[0][1]["title"] in idea:
                    return command(idea)|{"recalled":True}
            template=auto_template(idea)
            if not template and (acoustic or suggested_template(idea)):
                raise ValueError("未匹配到对应风格的独立伴奏。用 recall 找回已有版本，piano 提取原录音钢琴，或用 --bed 选择伴奏。")
        if template:
            if args.get("guide") is None:
                args["guide"]="auto"
            audio,meta=backing(template)
            if args.get("backing_bpm") and args["backing_bpm"]!=meta["bpm"]:
                raise ValueError("工程伴奏的原速已记录。请在想法里写希望的目标 BPM。")
            args.update(backing=audio,backing_bpm=meta["bpm"],preset=meta)
        recording=args.pop("recording",None)
        sample=args.pop("sample",None)
        if recording:
            from studio.recordings import pick
            args["source"]=pick(recording)
        elif not sample and not args.get("source"):
            plan=parse(args["idea"])
            if plan["sourceHint"] and not find_source(plan):
                from studio.recordings import pick
                args["source"]=pick(plan["sourceHint"],optional=True)
        if sample:
            item=select_sample(sample)
            args["source"]=SITE/item["file"]
            if args["kind"]=="auto":args["kind"]="vocal" if item["category"]=="Vox" else "sample"
            if item["bpm"] and args["bpm"] is None:args["bpm"]=item["bpm"]
            if item["bars"] and args["bars"] is None:args["bars"]=item["bars"]
        if args.get("version")!="both": return render(**args)
        if args.get("backing"): raise ValueError("自选伴奏请直接混音，无需 --version both。")
        return variants(args)
    if task=="demo":
        samples=json.loads((SITE/"samples.json").read_text(encoding="utf8"))
        styles=["big","raw"] if args["style"]=="all" else [args["style"]]
        versions=["A","B"] if len(styles)>1 else ["A"]
        rows=[]
        for style in styles:
            raw=style=="raw"
            slug="Into The Dark" if raw else "Close Your Eyes"
            row=next(x for x in samples if x["name"]==slug and x["category"]=="Vox")
            for version in versions:
                item=render("Hard Techno Raw" if raw else "Big Room",source=SITE/row["file"],
                            kind="vocal",version=version,preview=not args["full"],
                            stems=len(styles)==1,output_root=RENDERS/"demo")
                item["sample"]=slug
                rows.append(item)
        return rows if len(rows)>1 else rows[0]
    if task=="batch":
        rows=[]
        for idea in ["《盲选》 Big Room","《大展鸿图》 Raw Hard Techno"]:
            rows.extend(variants(args|{"idea":idea,"stems":True,"guide":"auto"}))
        return rows


if __name__=="__main__":
    if hasattr(sys.stdout,"reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    try:
        opts=vars(command_parser().parse_args())
        listen=opts.pop("listen",False)
        if listen:
            def progress(i,n):
                print(f"\r正在分离人声　{100*i/n:.0f}%",end="\n" if i==n else "",file=sys.stderr,flush=True)
            opts["progress"]=progress
        result=run(opts)
        if isinstance(result,list):
            from studio.listening import comparison
            page=comparison(result)
            if page:
                next(r for r in result if r["status"]=="ok")["review"]=str(page)
                if listen:
                    import webbrowser
                    webbrowser.open(page.as_uri())
        if listen:
            for row in result:
                if row["status"]=="ok":
                    print(f'完成　{row["track"]}　{row["targetBPM"]} BPM　{row["LUFS"]} LUFS')
                else:
                    print(row.get("action") or row.get("reason"))
            if page:print(f"本机试听页　{page}")
        else:
            output(result)
        statuses=[r.get("status") for r in (result if isinstance(result,list) else [result])]
        if "error" in statuses: raise SystemExit(1)
        if "needs_source" in statuses: raise SystemExit(2)
    except (ValueError,OSError,RuntimeError) as exc:
        output({"status":"error","reason":str(exc)})
        raise SystemExit(1)
