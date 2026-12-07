#!/usr/bin/env python3
"""Offline pre-launch checks for static HTML websites."""
import argparse
import json
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    code: str
    message: str


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.ids = set()
        self.titles = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs, self.getpos()[0]))
        if attrs.get('id'):
            self.ids.add(attrs['id'])
        if tag == 'title':
            self.in_title = True
            self.titles.append('')

    def handle_data(self, data):
        if self.in_title:
            self.titles[-1] += data

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)


def audit(root):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError('Provide a website directory.')
    pages = {}
    findings = []
    def add(path, line, code, message):
        findings.append(Finding(path.relative_to(root).as_posix(), line, code, message))

    for path in sorted(root.rglob('*')):
        if path.suffix.lower() not in {'.html', '.htm'} or not path.is_file():
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            continue
        if any(part.startswith('.') or part == 'node_modules' for part in path.relative_to(root).parts):
            continue
        try:
            parser = Page()
            parser.feed(path.read_text(encoding='utf-8-sig'))
            parser.close()
        except (OSError, UnicodeError, ValueError) as exc:
            add(path, 1, 'READ_ERROR', str(exc))
            continue
        pages[path] = parser
    if not pages and not findings:
        raise ValueError('No HTML files found.')

    for path, page in pages.items():
        if not any(t.strip() for t in page.titles):
            add(path, 1, 'MISSING_TITLE', 'Add a descriptive page title.')
        if not any(t == 'html' and (a.get('lang') or '').strip() for t, a, _ in page.tags):
            add(path, 1, 'MISSING_LANG', 'Specify the document language on <html>.')
        if not any(t == 'meta' and (a.get('name') or '').lower() == 'viewport' and (a.get('content') or '').strip() for t, a, _ in page.tags):
            add(path, 1, 'MISSING_VIEWPORT', 'Add a viewport meta tag for mobile layouts.')
        ids = set()
        has_base = any(t == 'base' and a.get('href') for t, a, _ in page.tags)
        if has_base:
            add(path, 1, 'BASE_URL', 'Link checks skipped on this page because it uses a base URL.')
        for tag, attrs, line in page.tags:
            ident = attrs.get('id')
            if ident:
                if ident in ids:
                    add(path, line, 'DUPLICATE_ID', f'Duplicate ID: {ident!r}.')
                ids.add(ident)
            if tag == 'img' and attrs.get('alt') is None:
                add(path, line, 'MISSING_ALT', 'Image needs alt text (alt="" for decorative images).')
            if has_base:
                continue
            keys = {'a': ('href',), 'area': ('href',), 'link': ('href',), 'script': ('src',), 'img': ('src',), 'source': ('src',), 'video': ('src', 'poster'), 'audio': ('src',)}.get(tag, ())
            for key in keys:
                raw = (attrs.get(key) or '').strip()
                if not raw or raw == '#':
                    continue
                try:
                    url = urlsplit(raw)
                except ValueError:
                    add(path, line, 'INVALID_URL', f'Malformed URL: {raw!r}.')
                    continue
                if url.scheme or url.netloc or raw.startswith('//'):
                    continue
                rel = unquote(url.path)
                fragment = unquote(url.fragment)
                if '\x00' in rel:
                    add(path, line, 'INVALID_URL', f'Malformed local URL: {raw!r}.')
                    continue
                try:
                    target = (root / rel.lstrip('/') if rel.startswith('/') else path.parent / rel if rel else path).resolve()
                    if not target.is_relative_to(root):
                        add(path, line, 'OUTSIDE_ROOT', f'Local reference points outside the site: {raw!r}.')
                        continue
                    if target.is_dir():
                        target = (target / 'index.html').resolve()
                    if not target.is_relative_to(root):
                        add(path, line, 'OUTSIDE_ROOT', f'Local reference points outside the site: {raw!r}.')
                        continue
                    if not target.is_file():
                        add(path, line, 'BROKEN_LOCAL_LINK', f'Local target not found: {raw!r}.')
                    elif fragment and target in pages and fragment != 'top' and fragment not in pages[target].ids:
                        add(path, line, 'MISSING_ANCHOR', f'No matching ID for {raw!r}.')
                except (OSError, RuntimeError, ValueError):
                    add(path, line, 'INVALID_URL', f'Cannot resolve local reference: {raw!r}.')
    return len(pages), sorted(findings, key=lambda f: (f.file, f.line, f.code, f.message))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', help='Static website directory (the site root)')
    p.add_argument('--json', action='store_true', help='Output machine-readable JSON')
    p.add_argument('--strict', action='store_true', help='Exit with status 1 if findings exist')
    args = p.parse_args(argv)
    try:
        count, findings = audit(args.directory)
    except (OSError, ValueError) as exc:
        print(f'LaunchCheck: {exc}', file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({'pages': count, 'findings': [asdict(f) for f in findings]}, indent=2))
    else:
        for f in findings:
            print(f'{f.file}:{f.line} [{f.code}] {f.message}')
        print(f'Checked {count} page(s). {len(findings)} finding(s).')
    return 1 if findings and args.strict else 0


if __name__ == '__main__':
    raise SystemExit(main())
