#!/usr/bin/env python3
"""Keep the text wordmark and editorial navigation consistent across localized pages."""
import argparse
from pathlib import Path
import re

HEADER = re.compile(r'<header class="site-header">.*?</header>', re.S)
BRAND = re.compile(r'<a class="brand(?: brand-wordmark)?"([^>]*)>.*?</a>', re.S)
FOOTER = re.compile(r'(<footer class="site-footer">\s*<div class="shell footer-row">\s*)'
                    r'(?:<small(?: class="brand brand-wordmark footer-brand")?>© Antonio V\. Franco</small>|'
                    r'<div class="brand footer-brand">.*?</div>)', re.S)
HEADER_LINK = re.compile(r'\s*<a class="header-link"[^>]*>.*?</a>', re.S)
SOLUTIONS_LINK = re.compile(r'<a\b[^>]*href="https://solutions\.huyawo\.com(?:/[^"]*)?"[^>]*>.*?</a>', re.S|re.I)
CSS = re.compile(r'(href="(?:\.\./)*assets/editorial\.css)(?:\?[^"]*)?(")')

def prepare_page(path):
    original = path.read_text()
    header = HEADER.search(original)
    if not header:
        return False
    refined,n = BRAND.subn(lambda m: '<a class="brand brand-wordmark"'+m[1]+'>Antonio V. Franco</a>', header[0], count=1)
    if n != 1: raise ValueError(f'{path}: missing editorial wordmark')
    refined = HEADER_LINK.sub('',refined)
    updated = original[:header.start()] + refined + original[header.end():]
    updated,n = FOOTER.subn(r'\g<1><small class="brand brand-wordmark footer-brand">© Antonio V. Franco</small>',updated,count=1)
    if n != 1: raise ValueError(f'{path}: missing editorial footer')
    updated = SOLUTIONS_LINK.sub('',updated)
    version = 'editorial-home-ddd18d57fb0d' if '<!-- home-feed:start -->' in original else 'editorial-home-1'
    updated,n = CSS.subn(lambda m:m[1]+'?v='+version+m[2],updated,count=1)
    if n != 1: raise ValueError(f'{path}: missing editorial styles')
    if updated != original: path.write_text(updated)
    return True

def prepare_site_brand(root):
    for file in ('google-sans-latin-600.woff2','Google-Sans-OFL.txt'):
        if not (root / 'assets' / 'fonts' / file).is_file():
            raise FileNotFoundError(file)
    count=sum(prepare_page(path) for path in sorted(root.rglob('index.html')))
    if not count: raise ValueError('No editorial pages found')
    print(f'Google Sans wordmark and shared navigation checked on {count} editorial pages.')
    return count

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('static'))
    prepare_site_brand(p.parse_args().root)
