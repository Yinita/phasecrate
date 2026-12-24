# Phasecrate 制作速查

在项目根目录运行。Windows 的 Python 在 `.venv\Scripts\python.exe`。日常制作无需读取整个采样索引，命令会输出 JSON 摘要。

- 用 `python dj.py recall "曲名 风格"` 找回本机已有版本。指定 `--gain 人声=-1` 或 `--gain 钢琴=0.8` 可以重做平衡。纯钢琴样片可直接查 `recall "钢琴"`。
- `python dj.py library "曲名" --limit 3` 查私有素材。指定检索到的 `--recording` ID 并按需加 `--start`。要处理原录音中的钢琴，可用 `python dj.py piano --recording ID --start 30 --seconds 18`。新混音用 `--guide auto` 优先保护人声与伴奏的交接。
- 先用 `python dj.py plan "《曲名》 风格"` 查本地素材。已有授权文件用 `mix "想法" --source "路径" --preview`。整曲用 `--kind mix`，干声用 `--kind vocal`。没有原曲时明确标出缺少的素材。
- `python dj.py find "底鼓 失真" --limit 3` 搜采样。可在 mix 中指定 `--sample "Into The Dark"` 或采样 ID。`--version both` 输出 A / B 和本地试听页。
- 先听入点和 Drop，按需修正 `--start`、`--bpm`、`--cue` 或 `--shift`。完整导出去掉 `--preview`，需要分轨时加 `--stems`。检查回执和 edit.json 的响度、真峰值与提示。
- 新原创器乐用 `python dj.py brief "风格、速度、氛围"` 取得简短的 Sound 参数，按 Sound 的使用说明处理。原录音和配套数据放在私有目录。成曲用 `python dj.py finish "文件.wav" "风格"` 做母带，或用混音命令的 `--bed` 指定伴奏。
- private、inbox、renders、.cache 都是私有目录。docs 会公开发布。只发布用户指定公开的成品和署名信息。原录音、分轨、索引、本机路径及续作数据留在本机。页面改动可用 `python tests/browser_check.py` 验证，音频检查用 `python dj.py audit`。
