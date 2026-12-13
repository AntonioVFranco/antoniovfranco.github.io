#!/usr/bin/env python3
"""Apply shared, theme-aware branding to editorial Pages documents."""
import argparse
from pathlib import Path
import re

HEADER = re.compile(r'(<header class="site-header">.*?</header>)', re.DOTALL)
LOGO = re.compile(
    r'<img class="brand-(dark|light)" src="((?:\.\./)*assets)/'
    r'antonio-logo-(?:lockup-)?\1\.png" alt="" width="\d+" height="\d+">'
)
FOOTER = re.compile(r'(<footer class="site-footer">\s*<div class="shell footer-row">\s*)'
                    r'(?:<small>© Antonio V\. Franco</small>|'
                    r'<div class="brand footer-brand">.*?</div>)', re.DOTALL)


def logo(theme, base, lazy=False):
    return (f'<img class="brand-{theme}" src="{base}/antonio-logo-lockup-{theme}.png"'
            ' alt="" width="2048" height="683"' + (' loading="lazy"' if lazy else '') + '>')


def prepare_page(path, root):
    original = path.read_bytes().decode("utf-8")
    header = HEADER.search(original)
    if not header:
        return False
    images = LOGO.findall(header[1])
    footer = FOOTER.search(original)
    if len(images) != 2 or {x[0] for x in images} != {"dark", "light"} or not footer:
        raise ValueError(f"{path}: editorial page lacks the expected header or footer branding")
    bases = {base for _, base in images}
    if len(bases) != 1 or any(
        (path.parent / base).resolve() != (root / 'assets').resolve() for base in bases
    ):
        raise ValueError(f"{path}: theme logo paths do not resolve to shared assets")
    base = bases.pop()
    refreshed_header = LOGO.sub(lambda m: logo(m[1], m[2]), header[1])
    refreshed_footer = (footer[1] + '<div class="brand footer-brand">'
                        '<small class="sr-only">© Antonio V. Franco</small>'
                        + logo('dark', base, lazy=True) + logo('light', base, lazy=True) + '</div>')
    refreshed = (original[:header.start()] + refreshed_header + original[header.end():footer.start()]
                 + refreshed_footer + original[footer.end():])
    refreshed = re.sub(
        r'(href="(?:\.\./)*assets/editorial\.css)(?:\?v=lockup-\d+)?(")',
        r'\g<1>?v=lockup-2\2', refreshed, count=1,
    )
    if refreshed != original:
        path.write_bytes(refreshed.encode("utf-8"))
    return True


def prepare_site_brand(root):
    for theme in ('dark', 'light'):
        if not (root / 'assets' / f'antonio-logo-lockup-{theme}.png').is_file():
            raise FileNotFoundError(f'Missing {theme} theme logo')
    count = sum(prepare_page(p, root) for p in sorted(root.rglob('*.html')))
    if not count:
        raise ValueError('No editorial pages found')
    print(f'Header and footer theme logos prepared on {count} editorial pages.')

    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('static'))
    prepare_site_brand(parser.parse_args().root)
