from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Compare(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.put('a', '{"type":"turn.completed"}')
        self.put('b', '{"type":"turn.failed"}')

    def put(self, name, content):
        (self.root / name).write_text(content, encoding='utf8')

    def cli(self, *args):
        return subprocess.run([sys.executable, Path(__file__).resolve().with_name('experiment.py'),
                               'compare', *args], cwd=self.root, text=True, capture_output=True)

    def report(self, *args, output='comparison.html'):
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return (self.root / output).read_text(encoding='utf8')

    def test_order_and_status(self):
        (self.root / 'logs').mkdir()
        self.put('logs/z.jsonl', '')
        self.put('logs/c.jsonl', '{"type":"turn.failed"}')
        html = self.report('--a', 'a', '--b', 'logs', '--name-b', '候选', '-o', 'out.html',
                           output='out.html')
        self.assertLess(html.index('c.jsonl'), html.index('z.jsonl'))
        self.assertIn('候选', html)
        self.assertIn('完成 1', html)
        self.assertIn('失败 1', html)
        self.assertIn('未知 1', html)

    def test_bad_inputs(self):
        (self.root / 'empty').mkdir()
        for path, reason in [('empty', '空组'), ('missing', 'missing'), ('a', '重复')]:
            result = self.cli('--a', 'a', '--b', path)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(reason, result.stderr)
            self.assertNotIn('Traceback', result.stderr)

    def test_partial_coverage(self):
        self.put('a', '{"type":"turn.completed","usage":{"input_tokens":42,"cached_input_tokens":true,"output_tokens":-2}}')
        self.put('extra', 'broken\n{"type":"future"}\nnull\n{"type":"turn.started"}')
        html = self.report('--a', 'a', 'extra', '--b', 'b')
        for fact in ('输入 42', '1/2', '缓存 未知', '输出 未知', 'L1 无效', 'L2 未知', '缺少终态'):
            self.assertIn(fact, html)

    def test_evidence_and_privacy(self):
        self.put('a', """{"type":"item.completed","item":{"type":"agent_message","text":"private mvn test"}}
{"type":"item.started","item":{"type":"command_execution","command":"pytest '<script>alert(1)</script>'"}}
{"type":"item.completed","item":{"type":"command_execution","command":"npm test","exit_code":1,"aggregated_output":"secret"}}
{"type":"turn.completed"}""")
        html = self.report('--a', 'a', '--b', 'b', '--name-a', '<img>')
        for fact in ('L2 启动', 'L3 完成', '退出码 1', '&lt;script&gt;', '&lt;img&gt;', '<details', '<select'):
            self.assertIn(fact, html)
        for private in ('private', 'secret', '<script>alert', '<img>', 'mvn test'):
            self.assertNotIn(private, html)

    def test_ambiguous_turns_and_broken_text(self):
        self.put('a', '{"type":"turn.completed","usage":{"input_tokens":4}}\n{"type":"turn.failed"}')
        self.put('b', r'{"type":"item.started","item":{"type":"command_execution","command":"pytest \ud800"}}')
        html = self.report('--a', 'a', '--b', 'b')
        self.assertIn('多轮或冲突终态', html)
        self.assertNotIn('输入 4', html)
        self.assertIn('pytest', html)

    def test_keep_existing_output_and_reject_aliases(self):
        (self.root / 'alias').symlink_to('a')
        self.assertIn('重复', self.cli('--a', 'a', 'alias', '--b', 'b').stderr)
        self.put('comparison.html', 'original')
        result = self.cli('--a', 'a', '--b', 'b')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.root / 'comparison.html').read_text(), 'original')
