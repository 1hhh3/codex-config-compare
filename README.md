# Codex Config Compare

Compare two sets of `codex exec --json` logs in one interactive HTML file. Filter runs by status, inspect test commands by line number and compare token usage. The report UI is in Chinese.

[**Live demo · 在线交互示例**](https://1hhh3.github.io/codex-config-compare/) · [合成报告源码](examples/demo.html) · [基线输入](examples/a/) · [候选输入](examples/b/)

改了提示词或配置，Codex 会更常运行测试吗？展开示例中的 **A2**，可以看到 `pytest -q` 已启动，但日志没有记录结果。**B1** 则记录了 `npm test` 的退出码 1。

## 立即试用

只需 Python 3.9+ 标准库。生成报告无需安装 Codex、登录或联网。

```sh
git clone https://github.com/1hhh3/codex-config-compare.git
cd codex-config-compare
python3 experiment.py compare --a examples/a --b examples/b --name-a 基线 --name-b 候选
```

用浏览器打开生成的 `comparison.html`，也可以直接双击仓库里的 `examples/demo.html`。macOS 可运行 `open comparison.html`，Linux 桌面可运行 `xdg-open comparison.html`。再次导出请用 `-o` 指定新文件，工具不会覆盖已有报告。

## 采集自己的 A/B 日志

采集需要已登录的 Codex CLI，会调用模型并可能消耗额度。在同一份受信任的项目中运行下面的命令，仅改变提示词。若想比较配置，保持提示词一致，在两次运行之间切换配置。

```sh
logs=$(mktemp -d)
mkdir "$logs/a" "$logs/b"
codex exec --json 'Review this project for regressions. Do not edit files.' > "$logs/a/01.jsonl"
codex exec --json 'Review this project for regressions. Run the tests first. Do not edit files.' > "$logs/b/01.jsonl"
python3 experiment.py compare --a "$logs/a/01.jsonl" --b "$logs/b" -o "$logs/report.html"
```

每次单轮运行保存为一个新文件。两组都可传多个文件或目录，按参数顺序展开，目录只读取顶层按文件名排序的 `*.jsonl`。空组、重复文件或读取失败会报错。多次采样时可将上面的 `--a` 输入换成 `"$logs/a"`。

## 如何读报告

- 单个 `turn.completed` 或 `turn.failed` 表示运行完成或失败。缺少终态、终态冲突或多轮记为未知。坏行和未知事件可按行号回查。
- 输入、缓存和输出 token 分别汇总并标明覆盖数。缺失用量记为未知，不补零。比较总量前先看覆盖数。
- 只统计观察到的测试命令，如 `pytest`、`mvn test`、`go test`。复杂脚本可能漏记。启动事件不能证明测试完成，退出码 0 也不能证明任务通过独立验收。

**隐私**　比较和浏览本地报告均离线进行，不上传日志，也不执行日志中的命令。报告省略对话和命令输出，但保留文件名、组名和匹配的命令原文，可能包含路径或凭据。分享前请检查并脱敏。

## 测试与复现

在仓库根目录执行快速示例后，运行以下命令。更换系统换行符可能影响逐字节比较。

```sh
python3 -m unittest -v
cmp comparison.html examples/demo.html
```
