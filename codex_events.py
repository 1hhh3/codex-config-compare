"""Shared JSONL decoding and Maven command recognition."""
import json
from pathlib import Path
import shlex


def test_kind(command):
    try:
        args = shlex.split(command)
        if len(args) == 3 and Path(args[0]).name in ('sh', 'bash', 'zsh') and args[1] in ('-lc', '-c'):
            args = shlex.split(args[2])
        segments = [[]]
        for token in args:
            if token in ('&&', '||', ';', '|'):
                segments.append([])
            else:
                segments[-1].append(token)
        for part in segments:
            if len(part) >= 2 and Path(part[0]).name == 'mvn' and 'test' in part[1:]:
                return 'compound' if len(segments) > 1 else 'direct'
    except (TypeError, ValueError):
        return None


def events(lines):
    for line, raw in enumerate(lines, 1):
        try:
            event = json.loads(raw)
        except (ValueError, RecursionError):
            yield line, None
            continue
        if not isinstance(event, dict) or not isinstance(event.get('item', {}), dict):
            yield line, None
            continue
        yield line, event
