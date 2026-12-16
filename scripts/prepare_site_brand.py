#!/usr/bin/env python3
"""Keep the text wordmark and editorial navigation consistent across localized pages."""
import argparse
import hashlib
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

HEADER = re.compile(r'<header class="site-header">.*?</header>', re.S)
BRAND = re.compile(r'<a class="brand(?: brand-wordmark)?"([^>]*)>.*?</a>', re.S)
FOOTER = re.compile(r'(<footer class="site-footer">\s*<div class="shell footer-row">\s*)'
                    r'(?:<small(?: class="brand brand-wordmark footer-brand")?>© Antonio V\. Franco</small>|'
                    r'<div class="brand footer-brand">.*?</div>)', re.S)
HEADER_LINK = re.compile(r'\s*<a class="header-link"[^>]*>.*?</a>', re.S)
SOLUTIONS_LINK = re.compile(r'<a\b[^>]*href="https://solutions\.huyawo\.com(?:/[^"]*)?"[^>]*>.*?</a>', re.S|re.I)
CSS = re.compile(r'(href="(?:\.\./)*assets/editorial\.css)(?:\?[^"]*)?(")')

LANG_LINK = re.compile(r'(<a href=")([^"]+)(" data-lang-choice="[a-z]{2}"[^>]*>)')
SCRIPT = re.compile(r'(src="(?:\.\./)*assets/editorial\.js)(?:\?[^"]*)?(")')
DOMAIN = 'https://antoniovfranco.com'

def prepare_page(path, root, script_version, article_style_version):
    original = path.read_text()
    header = HEADER.search(original)
    if not header:
        return False
    refined,n = BRAND.subn(lambda m: '<a class="brand brand-wordmark"'+m[1]+'>Antonio V. Franco</a>', header[0], count=1)
    if n != 1: raise ValueError(f'{path}: missing editorial wordmark')
    refined = HEADER_LINK.sub('',refined)
    directory = path.relative_to(root).parent.as_posix()
    source = DOMAIN + ('/' if directory == '.' else '/' + directory + '/')
    def absolute_switch(match):
        target = urlsplit(urljoin(source, match[2]))
        if target.scheme != 'https' or target.netloc != 'antoniovfranco.com' or target.query or target.fragment:
            raise ValueError(f'{path}: invalid language switch target {match[2]}')
        return match[1] + target.path + match[3]
    refined, count = LANG_LINK.subn(absolute_switch, refined)
    if count != 16:
        raise ValueError(f'{path}: expected 16 language links, found {count}')
    updated = original[:header.start()] + refined + original[header.end():]
    updated,n = FOOTER.subn(r'\g<1><small class="brand brand-wordmark footer-brand">© Antonio V. Franco</small>',updated,count=1)
    if n != 1: raise ValueError(f'{path}: missing editorial footer')
    updated = SOLUTIONS_LINK.sub('',updated)
    version = 'editorial-home-e93fb7520c10' if '<!-- home-feed:start -->' in original else 'editorial-home-1'
    if path.relative_to(root).parts[0] == 'articles' and 'class="meta article-published"' in original:
        version = article_style_version
    updated,n = CSS.subn(lambda m:m[1]+'?v='+version+m[2],updated,count=1)
    if n != 1: raise ValueError(f'{path}: missing editorial styles')
    updated,n = SCRIPT.subn(lambda m:m[1]+'?v='+script_version+m[2],updated,count=1)
    if n != 1: raise ValueError(f'{path}: missing editorial script')
    if updated != original: path.write_text(updated)
    return True

def prepare_site_brand(root):
    for file in ('google-sans-latin-600.woff2','Google-Sans-OFL.txt'):
        if not (root / 'assets' / 'fonts' / file).is_file():
            raise FileNotFoundError(file)
    script_digest = hashlib.sha256((root / 'assets' / 'editorial.js').read_bytes()).hexdigest()[:12]
    article_style_version = 'editorial-article-' + hashlib.sha256((root / 'assets' / 'editorial.css').read_bytes()).hexdigest()[:12]
    count=sum(prepare_page(path,root,'language-'+script_digest,article_style_version) for path in sorted(root.rglob('index.html')))
    if not count: raise ValueError('No editorial pages found')
    print(f'Google Sans wordmark and shared navigation checked on {count} editorial pages.')
    return count

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('static'))
    prepare_site_brand(p.parse_args().root)
