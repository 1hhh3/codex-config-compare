"""Offline comparison of single-turn Codex logs."""
from html import escape
from pathlib import Path
import shlex
from string import Template

from codex_events import events, test_kind


def configure(parser):
    for key in 'ab':
        parser.add_argument('--' + key, nargs='+', required=True, type=Path, metavar='PATH')
        parser.add_argument('--name-' + key, default='组')
    parser.add_argument('-o', '--output', type=Path, default=Path('comparison.html'))
    parser.set_defaults(export=export)


def expand(paths):
    for path in paths:
        if path.is_dir():
            yield from sorted(p for p in path.iterdir() if p.suffix == '.jsonl')
        else:
            yield path


def inputs(paths, seen):
    for path in expand(paths):
        info = path.stat()
        identity = info.st_dev, info.st_ino
        if identity in seen:
            raise ValueError(f'重复输入 {path} 与 {seen[identity]}')
        if not path.is_file():
            raise ValueError(f'需要普通文件 {path}')
        seen[identity] = path
        yield path


METRICS = {'input_tokens': '输入', 'cached_input_tokens': '缓存', 'output_tokens': '输出'}
TERMINALS = {'turn.completed': '完成', 'turn.failed': '失败'}


def direct_test(command):
    try:
        args = shlex.split(command)
        if len(args) == 3 and Path(args[0]).name in ('sh', 'bash', 'zsh') and args[1] in ('-lc', '-c'):
            command = args[2]
            args = shlex.split(command)
    except ValueError:
        return False
    if not args or any(c in command for c in ';&|\n`$'):
        return False
    tool = Path(args[0]).name
    return (test_kind(command) == 'direct' or tool in ('pytest', 'py.test')
            or (tool in ('python', 'python3') and args[1:3] in (['-m', 'pytest'], ['-m', 'unittest']))
            or (tool in ('npm', 'cargo', 'go') and args[1:2] == ['test']))


def command_event(line, kind, item, commands, issues):
    command = item.get('command')
    if not isinstance(command, str) or not command.strip():
        issues.append(f'L{line} 缺少命令')
    elif direct_test(command):
        phase = '启动 · 此事件未提供结果'
        if kind == 'item.completed':
            code = item.get('exit_code')
            phase = f'完成 · 退出码 {code if type(code) is int else "未知"}'
        commands.append(f'L{line} {phase}  {command}')


def read_run(path):
    issues, terminals = [], []
    commands = []
    starts = []
    with path.open('rb') as stream:
        for line, event in events(stream):
            if event is None or not isinstance(event.get('type'), str):
                issues.append(f'L{line} 无效事件')
                continue
            kind = event['type']
            if kind in TERMINALS:
                terminals.append((line, event))
            elif kind == 'turn.started':
                starts.append(line)
                if terminals:
                    issues.append(f'L{line} 终态后再次启动')
            elif kind == 'error' or event.get('item', {}).get('type') == 'error':
                issues.append(f'L{line} 错误事件')
            elif kind in ('item.started', 'item.completed', 'item.updated'):
                item = event.get('item', {})
                if item.get('type') == 'command_execution':
                    if kind != 'item.updated':
                        command_event(line, kind, item, commands, issues)
                elif item.get('type') not in ('agent_message', 'reasoning', 'file_change', 'todo_list',
                                             'web_search', 'mcp_tool_call', 'collab_tool_call'):
                    issues.append(f'L{line} 未知条目')
            elif kind != 'thread.started':
                issues.append(f'L{line} 未知事件')
    status, usage = outcome(starts, terminals, issues)
    return dict(name=path.name, status=status, usage=usage, issues=issues, commands=commands)


def outcome(starts, terminals, issues):
    usage = {}
    status = '未知'
    if not terminals:
        issues.append('缺少终态')
    elif len(terminals) != 1 or len(starts) > 1 or (starts and starts[0] > terminals[0][0]):
        issues.append('多轮或冲突终态')
    else:
        line, terminal = terminals[0]
        status = TERMINALS[terminal['type']]
        if status == '失败':
            issues.append(f'L{line} turn.failed')
        raw = terminal.get('usage')
        if isinstance(raw, dict):
            usage = {k: v for k, v in raw.items() if k in METRICS and type(v) is int and v >= 0}
            if usage.get('cached_input_tokens', 0) > usage.get('input_tokens', float('inf')):
                del usage['cached_input_tokens']
    return status, usage


def metrics(rows):
    result = ''
    for key, label in METRICS.items():
        values = [r['usage'][key] for r in rows if key in r['usage']]
        value = sum(values) if values else '未知'
        result += f'<span>{label} {value} <small>{len(values)}/{len(rows)}</small></span>'
    return result


def overview(key, label, rows):
    counts = ''.join(f'<span>{state} {sum(r["status"] == state for r in rows)}</span>'
                     for state in ('完成', '失败', '未知'))
    observed = sum(bool(r['commands']) for r in rows)
    return f"""<section><h2><b>{key}</b> {escape(label)}</h2>
    <strong>{len(rows)}</strong> 次运行 <div>{counts}</div>
    <p>有测试命令记录 {observed}/{len(rows)}</p>
    <div class="tokens">{metrics(rows)}</div></section>"""


def detail(key, index, row):
    commands = '<br>'.join(escape(c) for c in row['commands']) or '未观察到匹配命令'
    issues = '<br>'.join(escape(i) for i in row['issues']) or '未记录问题'
    state = row['status']
    return f"""<details data-group="{key}" data-state="{state}">
    <summary><b>{key}{index}</b> {escape(row['name'])} <em>{state}</em>
    <small>命令事件 {len(row['commands'])} · 问题 {len(row['issues'])}</small></summary>
    <article><div>{metrics([row])}</div><h3>测试命令</h3><code>{commands}</code>
    <h3>问题</h3>{issues}</article></details>"""


def export(args):
    seen, cards, details = {}, [], []
    for key, label, paths in [('A', args.name_a, args.a), ('B', args.name_b, args.b)]:
        rows = [read_run(p) for p in inputs(paths, seen)]
        if not rows:
            raise ValueError(f"空组 {key}")
        cards.append(overview(key, label, rows))
        details.extend(detail(key, i, row) for i, row in enumerate(rows, 1))
    template = Template(Path(__file__).with_name('compare.html').read_text(encoding='utf8'))
    html = template.substitute(cards=''.join(cards), details=''.join(details))
    with args.output.open('x', encoding='utf8', errors='replace') as stream:
        stream.write(html)
    print(args.output)
