# Phasecrate 制作速查

在项目根目录运行。Windows 的 Python 在 `.venv\Scripts\python.exe`。日常制作无需读取整个采样索引，命令会输出 JSON 摘要。

- 先用 `python dj.py plan "《曲名》 风格"` 查本地素材。已有授权文件用 `mix "想法" --source "路径" --preview`。整曲用 `--kind mix`，干声用 `--kind vocal`。没有原曲时明确标出缺少的素材。
- `python dj.py find "底鼓 失真" --limit 3` 搜采样。可在 mix 中指定 `--sample "Into The Dark"` 或采样 ID。`--version both` 输出 A / B 和本地试听页。
- 先听入点和 Drop，按需修正 `--start`、`--bpm`、`--cue` 或 `--shift`。完整导出去掉 `--preview`，需要分轨时加 `--stems`。检查回执和 edit.json 的响度、真峰值与提示。
- 新原创器乐用 `python dj.py brief "风格、速度、氛围"` 取得简短的 Sound 参数，按 Sound 的使用说明处理。原录音和配套数据放在私有目录。成曲用 `python dj.py finish "文件.wav" "风格"` 做母带，或用混音命令的 `--bed` 指定伴奏。
- inbox、renders、.cache 都是私有目录。docs 会公开发布。不要把用户素材或个人混音写入 docs。页面改动可用 `python tests/browser_check.py` 验证，音频检查用 `python dj.py audit`。
