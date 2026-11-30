import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / 'algoverse'
PAGES = {'index.html', 'projects/index.html', 'algoverse/index.html'}
REQUIRED = {'index.html', 'favicon.svg', 'preview.png', 'licenses/inter.txt',
            'licenses/noto-sans-sc.txt', 'licenses/ibm-plex-mono.txt',
            'licenses/runtime.txt', 'licenses/vite.txt'}
ASSET = re.compile(r'assets/[A-Za-z0-9][A-Za-z0-9_.-]*-[A-Za-z0-9_-]{8}\.(?:js|css|woff2?)')
MANIFEST_LINE = re.compile(r'([0-9a-f]{64})  (\S+)')
CSS_URL = re.compile(r'''url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)''')
CHUNK = re.compile(r'''["'`](?:\./|assets/)([A-Za-z0-9][A-Za-z0-9_.-]*-[A-Za-z0-9_-]{8}\.(?:js|css))["'`]''')
PRIVATE_CONTENT = re.compile(
    r'sourceMappingURL\s*=|/home/[^/<\s]+/|/Users/[^/<\s]+/|[A-Z]:\\+Users\\+'
    r'|github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references = []

    def handle_starttag(self, tag, attrs):
        self.references.extend(value for name, value in attrs if name in {'href', 'src'} and value)


def local_reference(base, bounds, reference):
    url = urlsplit(reference)
    if url.scheme or url.netloc or not url.path:
        return
    path = unquote(url.path)
    assert not path.startswith('/'), (base, reference)
    target = (base / path).resolve()
    assert target.is_relative_to(bounds), (base, reference)
    if target.is_dir():
        target /= 'index.html'
    assert target.is_file(), (base, reference)


def check_algoverse():
    assert SITE.is_dir() and not SITE.is_symlink()
    expected = {}
    for line in (ROOT / '.github/algoverse.sha256').read_text(encoding='utf-8').splitlines():
        match = MANIFEST_LINE.fullmatch(line)
        assert match, 'Invalid AlgoVerse manifest line'
        digest, name = match.groups()
        assert name in REQUIRED or ASSET.fullmatch(name), name
        assert name not in expected, name
        expected[name] = digest
    assert REQUIRED <= expected.keys(), REQUIRED - expected.keys()
    for suffix in ('.js', '.css', '.woff2'):
        assert any(name.endswith(suffix) for name in expected), suffix

    files = {}
    for path in SITE.rglob('*'):
        name = path.relative_to(SITE).as_posix()
        assert not path.is_symlink(), name
        if path.is_dir():
            assert name in {'assets', 'licenses'}, name
            continue
        assert path.is_file() and name in expected, name
        with path.open('rb') as stream:
            files[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
        if path.suffix in {'.js', '.css', '.html', '.txt', '.svg'}:
            body = path.read_text(encoding='utf-8')
            assert not PRIVATE_CONTENT.search(body), name
            if path.suffix == '.js':
                for asset in CHUNK.findall(body):
                    assert 'assets/' + asset in expected, (name, asset)
            if path.suffix == '.css':
                for double, single, plain in CSS_URL.findall(body):
                    local_reference(path.parent, SITE, (double or single or plain).strip())
    assert files == expected, 'AlgoVerse files differ from the approved manifest'
    print(f'AlgoVerse: {len(files)} files match the manifest and asset checks')


def main():
    assert {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*.html')} == PAGES
    assert (ROOT / '.nojekyll').is_file()
    assert (ROOT / 'visual/hero-main.png').stat().st_size > 0
    for name in sorted(PAGES):
        page = ROOT / name
        parser = Links()
        parser.feed(page.read_text(encoding='utf-8'))
        bounds = SITE if page.is_relative_to(SITE) else ROOT
        for reference in parser.references:
            local_reference(page.parent, bounds, reference)
        print(f'{name}: all HTML resource paths resolve')
    check_algoverse()


if __name__ == '__main__':
    main()
