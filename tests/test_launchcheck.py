import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from launchcheck import audit, main

HEAD = '<html lang="en"><head><title>Demo</title><meta name="viewport" content="width=device-width"></head>'

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def put(self, name, content=''):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')

    def codes(self):
        return [f.code for f in audit(self.root)[1]]

    def test_clean_site(self):
        self.put('index.html', HEAD+'<img src="pic.png" alt=""><a href="docs/#intro">Docs</a>')
        self.put('pic.png')
        self.put('docs/index.html', HEAD+'<h1 id="intro">Intro</h1>')
        self.assertEqual(audit(self.root), (2, []))

    def test_metadata_alt_and_duplicates(self):
        self.put('index.html', '<img src="data:image/png,abc"><p id="x"></p><p id="x"></p>')
        self.assertCountEqual(self.codes(), ['MISSING_TITLE','MISSING_LANG','MISSING_VIEWPORT','MISSING_ALT','DUPLICATE_ID'])

    def test_broken_links_and_anchors(self):
        self.put('index.html', HEAD+'<a href="missing.html">bad</a><a href="#missing">bad</a><a href="#top">top</a>')
        self.assertCountEqual(self.codes(), ['BROKEN_LOCAL_LINK','MISSING_ANCHOR'])

    def test_encoded_root_and_query(self):
        self.put('sub/index.html', HEAD+'<a href="/a%20b.html?q=1#ok">link</a>')
        self.put('a b.html', HEAD+'<h1 id="ok">ok</h1>')
        self.assertEqual(self.codes(), [])

    def test_external_and_escape(self):
        self.put('index.html', HEAD+'<a href="https://example.com">external</a><a href="mailto:a@example.com">email</a><a href="../outside.html">escape</a>')
        self.assertEqual(self.codes(), ['OUTSIDE_ROOT'])

    def test_base_url(self):
        self.put('index.html', HEAD+'<base href="/sub/"><a href="missing">link</a>')
        self.assertEqual(self.codes(), ['BASE_URL'])

    def test_json_and_strict(self):
        self.put('index.html', '<html></html>')
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main([str(self.root),'--json','--strict']),1)
        self.assertEqual(json.loads(out.getvalue())['pages'],1)

    def test_empty_directory(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.root)]),2)

    def test_skips_dependency_directory(self):
        self.put('index.html', HEAD)
        self.put('node_modules/pkg/index.html','')
        self.assertEqual(audit(self.root), (1, []))

    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / 'index.html'
            target.write_text(HEAD)
            (self.root/'external').symlink_to(Path(outside), target_is_directory=True)
            self.put('index.html', HEAD+'<a href="external/">link</a>')
            self.assertEqual(self.codes(), ['OUTSIDE_ROOT'])

if __name__ == '__main__':
    unittest.main()
