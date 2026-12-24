# Phasecrate

[成品试听](https://yinita.github.io/phasecrate/edits/) · [在线混音台](https://yinita.github.io/phasecrate/) · [采样库](https://yinita.github.io/phasecrate/#library) · [1,140 个 WAV 整包](https://github.com/Yinita/phasecrate/releases/download/kit-01/Phasecrate-Kit-01.zip) · [母带下载](https://github.com/Yinita/phasecrate/releases/tag/kit-01)

用一句风格描述匹配伴奏，导入本地素材，试听对拍结果，导出 WAV。公开网页直接运行在浏览器里。本机版支持整曲人声分离、移调、缓存、分轨与批量导出。

## 成品试听

[纯钢琴](https://yinita.github.io/phasecrate/edits/?set=piano) · [人声小品](https://yinita.github.io/phasecrate/edits/?set=hall) · [电音样片](https://yinita.github.io/phasecrate/edits/?set=dance) · [长版混音](https://yinita.github.io/phasecrate/edits/?set=club)

- 纯钢琴收录《盲选》夜曲、《四季与你》Ragtime、《她说》爵士钢琴和《回音如果》钢琴剪辑。
- 人声小品收录《左手指月》室内乐和《月光河畔》Ragtime。舞曲样片涵盖《星辰大海》《四季与你》《时间折叠》《小云》。
- [《盲选》Big Room](https://yinita.github.io/phasecrate/edits/?mix=halo&drop=2) 和 [《大展鸿图》Hard Techno](https://yinita.github.io/phasecrate/edits/?mix=kiln&drop=1) 各有两个长版，可在段落间对应切换。

试听页面支持顺序播放、音量平衡、定位段落和复制单曲链接。非官方剪辑中的原词曲、录音和表演权益归各自权利人。[逐曲署名和版本说明](CREDITS.md) 也在播放器中列出。成品剪辑不计入下面的采样包。

## 工作台伴奏

| 伴奏 | 风格 | 速度 | 时长 | 第一次 / 第二次 Drop | 响度 / 真峰值 |
| --- | --- | --- | --- | --- | --- |
| [Prism · 折光](docs/audio/prism.mp3) | Big Room | 128 BPM | 2:15 | 0:30 / 1:30 | −10.66 LUFS / −1.38 dBTP |
| [Halo · 光晕](docs/audio/halo.mp3) | Big Room | 130 BPM | 2:27.7 | 0:44.31 / 1:43.38 | −10.50 LUFS / −1.38 dBTP |
| [Foundry · 熔炉](docs/audio/foundry.mp3) | Raw Hard Techno | 156 BPM | 2:03 | 0:24.62 / 1:13.85 | −10.15 LUFS / −1.38 dBTP |
| [Kiln · 炽窑](docs/audio/kiln.mp3) | Raw Hard Techno | 160 BPM | 2:12 | 0:24 / 1:24 | −10.20 LUFS / −1.38 dBTP |

[《盲选》](https://yinita.github.io/phasecrate/?track=halo&preset=1) 和 [《大展鸿图》](https://yinita.github.io/phasecrate/?track=kiln&preset=1) 在工作台中是供自己导入素材的工程。四条伴奏由 Sound 原创，均不包含指定歌曲的旋律、录音或歌手人声。需要听得出原曲时，请使用自己有权处理的整曲或干声。网站和命令行不会按曲名联网抓歌。

## 30 秒试混

1. 打开[工作台](https://yinita.github.io/phasecrate/)，点击封面试听，或点 Drop 直接试听爆发段。A / B 切换编配时会尽量保留播放段落、人声和混音参数。
2. 点击「试用内置口白」。也可以去采样库按加号，或从本机选择人声。长素材会推荐最多三个活跃段落，点时间或波形即可换起点。
3. 自备伴奏时，点「自选伴奏」，再点伴奏波形或输入秒数确定人声入点，BPM 可以手动改。选择另一张唱片会切回内置曲库，本地伴奏可随时再选用。
4. 点击「试听混音」，修改音量、入点、长度、失真度或延迟。点击「导出 WAV」输出整首 48 kHz 立体声文件。

网页只加载内置资源。导入的片段留在浏览器内存，刷新页面即释放。收藏 ID 保存在本机浏览器。浏览器版使用波形相似叠加变速，在很短、强瞬态或速度差大的片段上可能听到处理痕迹。选整曲时会连同原伴奏一起播放，若要提取人声请用本地版。网页默认优先加载无损 FLAC 伴奏。网络慢时，可在更多参数里勾选「用 MP3 伴奏快速导出」，复用试听文件，成本是伴奏已经过有损编码。

## Windows 本地版

下载或克隆整个仓库，保留 `docs`。准备 Python 3.12 或 uv，以及能在终端执行的 FFmpeg 完整版。独立移调用到其 rubberband 滤镜。

1. 初次双击 [setup.cmd](setup.cmd)，安装依赖并单独下载约 64 MiB 的 Kim Vocal 2 人声分离模型。校验成功后可离线制作。
2. 双击 [studio.cmd](studio.cmd) 打开仅监听本机的工作台。展开「更多参数」，可选「先分离人声」。关闭终端会停止本地服务。
3. 或把文件放在 `inbox`，双击 [make.cmd](make.cmd)。按文件名识别「盲选」「大展鸿图」，有干声请在文件名带上「人声」「干声」或 `vocal`。同名多份时用 `--source` 指定。默认制作 A / B 两版，每个结果都保存在 `renders` 的新子目录。双击完成后打开本次对比试听页。`renders/Listen-*.html` 可以离线重听，保留它旁边的音频文件夹。

```powershell
git clone https://github.com/Yinita/phasecrate.git
cd phasecrate
.\setup.cmd
.\.venv\Scripts\Activate.ps1
python dj.py doctor
python dj.py demo all
python dj.py batch --preview
```

本机网页对 50 秒以上且文件名未标明干声的音频，默认勾选「先分离人声」。在更多参数里可以关闭。开启时，把选中的片段通过 127.0.0.1 传给本地人声分离模型。命令行会在 `.cache/stems` 保存分离结果供下次调参复用。本地网页的分离过程只使用内存。工具不会把上述文件夹、人声原件、模型、导出或 Sound 的续作数据自动发布到 Pages。

## 一句话到成品

```powershell
python dj.py plan "《盲选》 Big Room"
python dj.py mix "Raw 160 BPM" --sample "Into The Dark" --preview
python dj.py mix "《盲选》 Big Room" --preview
python dj.py mix "《大展鸿图》 hard techno raw" --version both --stems
python dj.py mix "《因果》 工业 hard techno 156 BPM" --source "inbox/我的干声.wav" --kind vocal --bpm 78 --bars 8
python dj.py mix "空灵 Big Room" --bed "inbox/我的伴奏.wav" --source "inbox/我的片段.wav" --kind sample --cue 30 --start 0
```

- `mix` 自动检测速度、强拍和活跃片段，选用完整伴奏，将现有音频做保调变速、声音塑形、伴奏自动闪避和短回声，最后校验响度、峰值、静音与 MP3 时长。无需调用语言模型。
- `--version A` 选 Prism 或 Foundry，`--version B` 选 Halo 或 Kiln，`--version both` 对比两版。也可直接在想法中写「B 版」「钢琴」「160 BPM」「第二个 Drop」「间奏」「8 小节」等。
- `--sections auto` 在常规完整导出里分析素材前 150 秒。人声足够时按原顺序选两段，前一段最多 8 小节，后一段最多 16 小节，分别引入两次 Drop。`--sections one` 锁定单段，`--sections two` 在试听时也尝试双段。短素材只使用一次，手动指定时间或外部伴奏时走单段。
- `--kind mix` 从整曲中提取人声，`--kind vocal` 直接用干声，`--kind sample` 保留片段的原有内容。默认按文件名判断。
- 速度或齐拍不准时，用 `--bpm` 指定原始速度、`--start` 指定素材起点、`--cue` 指定伴奏入点。时间单位都是秒。想让副歌落在第二次 Drop 前，可把 Prism 的入点设为 75，Foundry 设为 61.538，混入 8 小节。
- 用 `--guide auto` 启用保守的调性匹配，或 `--shift -2` 手动移调。自动检测是估计值。说唱、清唱、鼓组、转调歌曲和现场录音请优先听感校准。
- `--preview` 仅渲染混入段及前后过渡，`--high` 增加人声分离重叠与两次推理，`--stems` 另存 32 位浮点分轨。主输出为 24 位 WAV、VBR MP3 与 `edit.json`。
- `--sample` 接受原始切片名称或采样 ID。`--source`、`--recording` 和 `--sample` 三选一。内置循环的速度与长度会自动带入。
- 另有 `python dj.py inspect "inbox/片段.wav"` 和 `python dj.py find "底鼓 失真" --limit 4`。默认只返回摘要，无需把完整素材索引交给对话模型。

## 本地曲库与分轨复用

在 Windows 上，把有权使用的音乐文件夹拖到 [library.cmd](library.cmd) 上建立索引。之后双击它，会增量刷新并打开本机选曲页。需要 FFmpeg 和 FFprobe。也可以在项目目录使用下面的命令。

1. 搜歌名，选一条录音。点估算时间可以试听原声，也可以拖动播放器后点「用当前入点」，或输入精确秒数。需要时可以手动校正原速 BPM。
2. 选风格和 4、8 或 16 小节，点「生成试听」。整曲默认先分离人声，长现场录音默认保留所选片段原声。勾选「自动选段」会在开头的分析窗口内选择活跃片段。勾选「导出整条伴奏」会保留完整伴奏和一个混入段。
3. 在结果区切换试听原声和处理版，用 WAV、MP3、版权与署名按钮另存。每次结果都自动保存在 `renders/Library/Previews`。关掉终端会结束本机服务，已导出文件保留。

```powershell
python dj.py library --index "D:\我的音乐" --page
python dj.py library --refresh --page
python dj.py library "黄霄云 盲选" --limit 3
python dj.py library --bpm 160 --key "C#m" --limit 3
python dj.py mix "《盲选》 Big Room" --guide auto --preview
python serve.py --library
```

- 双击 `library.cmd` 后的生成按钮使用本机服务，服务只监听 127.0.0.1，按录音编号读取素材。不启动服务时可以直接打开 `renders/Library/index.html` 筛选、试听或复制混音命令。索引 `private/library.json` 和选曲页含本机文件路径，留在本机使用。
- 索引按片段估计速度和调性。长现场录音最多分三处测量，速度与调性筛选必须在同一处满足。用 `--refresh` 增量更新。选择了同名录音时，给 `mix` 或 `piano` 传 `--recording` 和检索结果中的八位 ID。
- `--guide auto` 在人声与伴奏重叠处压低部分持续的冲突频率。调性足够明确且相差不大时才自动移调，最多三半音。手动 `--start` 会从所选位置开始估计原速。
- 新混音会写入 `CREDITS.txt` 以及 WAV、MP3 的版权和注释标签。先核对本机已有的署名记录和文件哈希。若无匹配，原文件标签会标明未经核实。词曲作者、发行方、视频发布者和具体版本录音权利人可能不同。

### 钢琴片段

```powershell
python dj.py setup --piano
python dj.py piano --recording "盲选" --start 320.947 --seconds 17.293
python dj.py brief "古典夜曲 纯钢琴 71 BPM"
python dj.py brief "Ragtime 纯钢琴 132 BPM"
```

钢琴功能可选。第一次安装会下载并校验约 676 MiB 的 BS-RoFormer SW6 模型。选择录音中钢琴清晰的前奏、过门或尾奏。`piano` 只分离录音里实际存在的钢琴，保留原速度、音高和停顿。片段可选 1 至 180 秒，时间以所选文件为准。分轨可能残留人声或其他乐器。重复处理同一段会复用缓存。需要新的器乐段落时，命令行 `brief` 还支持古典夜曲、室内乐、Ragtime、爵士和独奏钢琴。

### 找回工程

```powershell
python dj.py recall
python dj.py recall "盲选 夜曲" --gain 钢琴=0.8 --start 4 --end 27
python dj.py recall "Halo" --gain 人声=0.5 --gain 伴奏=-0.8
python dj.py mix "《星辰大海》 Liquid DnB" --preview
python dj.py mix "UK Garage" --template Rain --recording "四季与你" --preview
```

这些命令用到本机 `renders/Style-Studies` 或 `renders/Club-Edits` 中的分轨及 `mix.json`，公开仓库不含私人分轨。用 `recall` 查看本机现有版本，指定曲目后可导出片段或调节轨道电平。原工程保留，改动另存到 `renders/Revisions`。每次导出前检查分轨长度、采样率和可用的校验值。

有配套工程时，Liquid DnB、UK Garage 和带人声的 Ragtime 可复用 Swell、Rain 和 Parlor 的独立伴奏。模板默认使用 `--guide auto`。指定 `--bed` 可选自己的伴奏。纯钢琴、古典或爵士已有匹配版本时，`plan` 显示可直接调出的工程。没有适配的伴奏时会提示补充素材。

## 新伴奏与复用成本

网页内置四首伴奏，可加载自己的伴奏。纯本地搜索、对拍、分离、混音和母带无需语言模型。制作全新的原创器乐时，需要另行在连接 Sound 的会话中调用生成工具。网页和命令行不带生成 API 或密钥。

1. 在网页点「新伴奏简报」，从 12 个方向中选风格，微调 BPM，选最多 5 种音色与情绪，点「复制提示词」。可先选 16 小节试听或 32 小节短版。命令行运行 `python dj.py brief "空灵 钢琴 Big Room 130 BPM"` 生成一条精简的 Sound 参数。参数只包含音色、速度、氛围和段落描述，不向模型发送歌手名、曲名或音频。
2. 在已连接 Sound 的会话中使用这组参数，保留 WAV 和配套续作数据。制作新曲的助手可直接参考[制作速查](AGENTS.md)。
3. 用 `python dj.py finish "inbox/新伴奏.wav" "Big Room"` 输出 24 位 WAV、MP3 和 master.json。它只处理已有录音，不改变原速或长度。加 `--clean` 可关闭风格化均衡和失真。
4. 再做人声混音时，使用未做最终响度处理的伴奏，避免重复限制峰值。点网页「自选伴奏」，或用 `--bed` 和 `--bed-bpm` 直接接入原始 WAV。

简报支持 Big Room、Hard Techno、Melodic Techno、Tech House、Bass House、Progressive House、Trance、Psytrance、Hardstyle、UK Garage、Drum & Bass 和 Dubstep。风格匹配和混音台的四首内置录音覆盖前两种。其余方向可用简报制作新伴奏后导入。

采样、条目检索和片段混音都是确定性的本地处理。自动入点、节拍和调性是估算结果。演唱中的抢拍、弱起、自由速度或分离残留可能需要手动校正。

## 采样包

1,140 个 48 kHz、16 位、立体声 WAV，含 496 个原始切片和 644 个处理版。13 个分类中包含 22 个整小节鼓循环、27 个乐段循环和 18 条英文口白。每个切片都有原始录音编号、偏移、长度、波形、类别和处理记录。详见 [素材说明](CREDITS.md) 和 [索引](docs/samples.json)。

在线快捷键为 `/` 搜索，空格播放或暂停，上下箭头切换采样，Esc 停止。整包 SHA-256 为 `2ecf9a57fb556078a4aa8e0835814bbe9a0a8299bf231e5592331cd0effbe3d2`。

## 验证与开发

```powershell
python dj.py audit
python -m pip install -r requirements-dev.txt
python -m pytest -q
python tests/screen.py
python tests/browser_check.py
python tests/edits_check.py
python tests/library_check.py
python dj.py demo all
python tests/listening_check.py
python tests/batch_check.py
```

浏览器回归测试使用本机 Chrome 或 Edge，可设置 `CHROME` 指向浏览器。通过 uv 创建的环境也可用 `uv pip install -r requirements-dev.txt`。静态网页只依赖 `docs` 目录，无需构建。素材制作脚本 `studio/backings.py` 与 `studio/crate.py` 用于维护者处理未公开的原始录音。日常混音、审计和网站运行均可直接使用仓库内的导出素材。
