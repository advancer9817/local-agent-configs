#!/usr/bin/env python3
"""个人约束源头与项目文档模板的内容约束。"""
from pathlib import Path
import re
import unittest

REPO = Path(__file__).resolve().parents[1]
CORE = REPO / 'core'
PERSONAL_PATH = re.compile(r'/home/[^/\s]+|/mnt/[a-z]/Users/|(?i:[a-z]:[\\/]+Users[\\/]+)')
SECTIONS = ['## 1. 基本原则', '## 2. 沟通与开工', '## 3. 安全红线',
            '## 4. 交付物', '## 5. 项目文档', '## 6. 长期记忆']
TEMPLATES = {'AGENTS.md', 'docs/OVERVIEW.md', 'docs/ARCHITECTURE.md', 'docs/STATUS.md',
             'docs/TODO.md', 'docs/ITERATION.md', 'docs/decisions/0000-template.md'}


class CoreContentTest(unittest.TestCase):
    def test_core_has_sections(self):
        text = (CORE / 'AGENTS.md').read_text(encoding='utf-8')
        positions = [text.index(section) for section in SECTIONS]
        self.assertEqual(positions, sorted(positions))

    def test_core_is_machine_neutral(self):
        text = (CORE / 'AGENTS.md').read_text(encoding='utf-8')
        self.assertIsNone(PERSONAL_PATH.search(text))

    def test_core_has_no_markers(self):
        files = [CORE / 'AGENTS.md', *sorted((CORE / 'env').glob('*.md'))]
        self.assertGreater(len(files), 1)
        for path in files:
            text = path.read_text(encoding='utf-8')
            self.assertNotIn('personal-principles-begin', text, path.name)
            self.assertNotIn('hindsight-memory-rules', text, path.name)

    def test_templates_complete(self):
        root = CORE / 'templates'
        found = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        self.assertEqual(found, TEMPLATES)

    def test_status_template_has_date(self):
        text = (CORE / 'templates/docs/STATUS.md').read_text(encoding='utf-8')
        self.assertIn('最后更新：YYYY-MM-DD', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
