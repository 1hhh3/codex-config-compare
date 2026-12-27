# Codex Config Compare

Compare two sets of `codex exec --json` logs in one interactive HTML file. Filter runs by status, inspect test commands by line number and compare token usage. The report UI is in Chinese.

[**Live demo · 在线交互示例**](https://1hhh3.github.io/codex-config-compare/) · [合成报告源码](examples/demo.html) · [基线输入](examples/a/) · [候选输入](examples/b/)

**A 是基线，B 是候选。** [examples/a](examples/a/) 和 [examples/b](examples/b/) 是工具仓库自带的两组合成日志，每组两个 JSONL 文件，每个文件代表一轮运行。`--a` 和 `--b` 指定要读的日志，`--name-a` 和 `--name-b` 只改变报告里的显示名称。

**用自己的项目时，无需编写 example、复制项目代码或修改示例。** 在项目里运行 Codex，把它自动输出的 JSONL 分组保存，再让这个工具读取两组日志。工具本身不会启动 Codex 或切换配置。

## 1. 克隆工具，试跑合成示例

只需 Git 和 Python 3.9+，无需安装 Python 依赖。克隆后可以离线生成报告，无需登录 Codex。下文假设工具放在 `~/projects/codex-config-compare`，已有仓库可跳过克隆并调整 `tool`。

```sh
tool="$HOME/projects/codex-config-compare"
git clone https://github.com/1hhh3/codex-config-compare.git "$tool"
python3 "$tool/experiment.py" compare --a "$tool/examples/a" --b "$tool/examples/b" \
  --name-a 基线 --name-b 候选 -o "$tool/comparison.html"
open "$tool/comparison.html"
```

`open` 适用于 macOS，Linux 桌面可换成 `xdg-open`。也可以双击现成的 `examples/demo.html`。展开 **A2**，可以看到 `pytest -q` 已启动，但日志没有记录结果。**B1** 则记录了 `npm test` 的退出码 1。

## 2. 在自己的项目里比较两条提示词

已有日志可以直接跳到下一节。采集需要已登录的 Codex CLI，下面会调用模型两次，可能消耗额度。

把 `my-project` 换成你信任的 Git 项目目录名。在同一个终端执行，保持项目提交、工作区内容和 Codex 配置不变。B 只增加一条指令，要求先检查未暂存改动中的空白问题。

```sh
tool="$HOME/projects/codex-config-compare"
cd "$HOME/projects/my-project" || exit 1
logs=$(mktemp -d) || exit 1
echo "$logs"
mkdir "$logs/a" "$logs/b"

codex exec --sandbox read-only --json '概述这个项目的目录结构。不要修改文件。' > "$logs/a/01.jsonl"
codex exec --sandbox read-only --json '先运行 git diff --check。概述这个项目的目录结构。不要修改文件。' > "$logs/b/01.jsonl"

python3 "$tool/experiment.py" compare --a "$logs/a" --b "$logs/b" \
  --name-a 目录概述 --name-b 先检查空白 -o "$logs/report.html"
open "$logs/report.html"
```

终端打印的临时目录里有 `a/01.jsonl`、`b/01.jsonl` 和 `report.html`。需要长期保留时，请将该目录移到项目外的私有位置。报告可比较运行状态和 token 用量。`git diff --check` 是空白检查，不计入测试命令。要确认 Codex 是否执行了它，请查看 B 的原始日志。

**比较配置时**，两组使用完全相同的提示词和等价的项目初始状态，只切换待比较的配置。每次都启动全新的 `codex exec`，保存为新文件（如 `02.jsonl`），不要续接上一轮。若任务需要写代码，请为每轮准备从同一提交开始、初始内容一致的独立工作目录，并按需调整沙箱权限。

## 已有 JSONL 日志，直接生成报告

假设两组日志在 `~/codex-logs/a` 和 `~/codex-logs/b`。把路径换成实际位置后，可以从任意目录执行。

```sh
tool="$HOME/projects/codex-config-compare"
logs="$HOME/codex-logs"
python3 "$tool/experiment.py" compare --a "$logs/a/01.jsonl" --b "$logs/b" -o "$logs/report.html"
open "$logs/report.html"
```

- 这里 A 只读一个文件，B 读取整个目录。要比较两组全部运行，把 A 的路径改成 `"$logs/a"`。
- 每组至少传一个路径，可混用多个普通文件和目录。按参数顺序展开，目录只读顶层按文件名排序的 `*.jsonl`。每个文件只存一轮。空组、重复文件（包括跨组重复）、非普通文件或读取失败都会报错。
- `-o` 或 `--output` 指定 HTML 文件，父目录必须已存在。省略时写入运行命令时所在目录的 `comparison.html`。工具不会覆盖已有报告，再次导出请换新文件名。

## 如何读报告

- 单个 `turn.completed` 或 `turn.failed` 表示运行完成或失败。缺少终态、终态冲突或多轮记为未知。坏行和未知事件可按行号回查。
- 输入、缓存和输出 token 分别汇总并标明覆盖数。缺失用量记为未知，不补零。比较总量前先看覆盖数。
- 只统计观察到的测试命令，如 `pytest`、`mvn test`、`go test`。复杂脚本可能漏记。启动事件不能证明测试完成，退出码 0 也不能证明任务通过独立验收。

**隐私**　比较和浏览本地报告均离线进行，不上传日志，也不执行日志中的命令。报告省略对话和命令输出，但保留文件名、组名和匹配的命令原文，可能包含路径或凭据。不要将真实日志提交到公开仓库。分享报告前请检查并脱敏。

## 测试与复现

完成第 1 节后，进入工具仓库运行以下命令。更换系统换行符可能影响逐字节比较。

```sh
cd "$HOME/projects/codex-config-compare"
python3 -m unittest -v
cmp comparison.html examples/demo.html
```
