#!/usr/bin/env python3
"""Check every locale-to-locale route and exercise the mobile language picker."""
import asyncio
from collections import defaultdict
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

from lxml import html
from playwright.async_api import async_playwright

ROOT = Path('static').resolve()
SITE = 'https://antoniovfranco.com'
HOST = 'https://language-preview.test'
LOCALES = 'ar de el en es fa fr hi it ja ko pt ru tr uk zh'.split()


def file_for(path):
    f = (ROOT / unquote(path).lstrip('/')).resolve()
    if not f.is_relative_to(ROOT):
        return None
    return f / 'index.html' if f.is_dir() else f


def validate_routes():
    count = 0
    groups = defaultdict(dict)
    for p in ROOT.rglob('index.html'):
        doc = html.fromstring(p.read_bytes())
        links = doc.xpath('//header[@class="site-header"]//a[@data-lang-choice]')
        if not links:
            continue
        alts = {n.get('hreflang'): n.get('href') for n in doc.xpath('//link[@hreflang]')}
        assert len(links) == 16 and sorted(n.get('data-lang-choice') for n in links) == LOCALES, p
        for n in links:
            lang, path = n.get('data-lang-choice'), n.get('href')
            assert path.startswith('/') and not path.startswith('//') and not urlsplit(path).query, (p,path)
            assert unquote(SITE + path) == unquote(alts[lang]), (p,lang,path,alts[lang])
            f = file_for(path)
            assert f and f.is_file(), (p,path)
            target = html.fromstring(f.read_bytes())
            assert target.get('lang').split('-')[0] == lang and len(target.xpath('//main//h1')) == 1, (p,path)
            assert target.xpath('string(//main//h1)').strip(), (p,path)
            count += 1
        route = p.relative_to(ROOT).parts
        if route[0] == 'articles':
            en = urlsplit(alts['en']).path
            groups[en][doc.get('lang').split('-')[0]] = '/' + '/'.join(route[:-1]) + '/'
    expected_groups = {
        '/articles/ai-quantum-computing-fourth-dimension/en/',
        '/articles/designing-my-mathematics-study-environment/en/',
        '/articles/introducing-shansu/en/',
        '/articles/one-extra-zero/en/',
        '/articles/universeamplun-beta-01/en/',
        '/articles/what-looking-around-can-reveal-about-a-signal/en/',
        '/articles/when-do-two-squares-overlap/en/',
    }
    assert set(groups) == expected_groups, (expected_groups - set(groups), set(groups) - expected_groups)
    assert all(sorted(a) == LOCALES for a in groups.values())
    return count, groups


def euler_cycle():
    edges = {a: [b for b in LOCALES if b != a] for a in LOCALES}
    stack, trail = [LOCALES[0]], []
    while stack:
        if edges[stack[-1]]:
            stack.append(edges[stack[-1]].pop())
        else:
            trail.append(stack.pop())
    trail.reverse()
    assert len(trail) == 241 and len(set(zip(trail, trail[1:]))) == 240
    return trail


async def resource(route):
    u = urlsplit(route.request.url)
    if u.netloc != 'language-preview.test' or route.request.resource_type in {'image','font','media'}:
        return await route.abort()
    f = file_for(u.path)
    if not f or not f.is_file():
        return await route.fulfill(status=404, body='Missing')
    await route.fulfill(path=f)


async def context(browser, theme, *, js=True, deny=False):
    c = await browser.new_context(viewport={'width':393,'height':851}, is_mobile=True,
                                  has_touch=True, java_script_enabled=js, reduced_motion='reduce')
    await c.route('**/*', resource)
    await c.add_init_script(f"localStorage.setItem('hw-editorial-theme','{theme}');localStorage.setItem('hw-ga4-consent-v1','no')")
    if deny:
        await c.add_init_script("""Object.defineProperty(Document.prototype, 'cookie', {
            configurable:true, get(){throw new DOMException('Blocked','SecurityError')},
            set(){throw new DOMException('Blocked','SecurityError')}
        })""")
    return c


async def pick(page, lang, *, keyboard=False):
    summary = page.locator('details.language > summary')
    if keyboard:
        await summary.press('Enter')
    else:
        await summary.tap(timeout=4000)
    link = page.locator(f'details.language a[data-lang-choice="{lang}"]')
    if keyboard:
        await link.press('Enter')
    else:
        await link.tap(timeout=4500)
    await page.wait_for_url(lambda u: urlsplit(u).path.rstrip('/').split('/')[-1] == lang,
                            wait_until='domcontentloaded', timeout=8000)
    heading = page.locator('main h1')
    await heading.wait_for(state='visible', timeout=5000)
    assert (await page.locator('html').get_attribute('lang')).split('-')[0] == lang and (await heading.inner_text()).strip(), page.url


async def chain(browser, theme, sequence):
    c = await context(browser, theme)
    try:
        p = await c.new_page()
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        await p.goto(f'{HOST}/{sequence[0]}/', wait_until='domcontentloaded')
        # Starting with the wrong preference catches redirect regressions on explicit URLs.
        await p.evaluate("localStorage.setItem('hw-language','fa');document.cookie='hw-language=fa; Path=/'")
        for lang in sequence[1:]:
            await pick(p, lang)
            assert not errors, (theme,p.url,errors)
            assert urlsplit(p.url).path == f'/{lang}/', (theme,p.url)
            assert await p.locator('html').get_attribute('dir') == ('rtl' if lang in {'ar','fa'} else 'ltr')
            assert await p.locator('html').get_attribute('data-theme') == theme
    finally:
        await c.close()


async def corner_cases(browser, groups):
    for js,deny in ((False,False),(True,True)):
        c = await context(browser, 'dark', js=js, deny=deny)
        p = await c.new_page()
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        await p.goto(HOST+'/ar/?topic=astronomy&search=example',wait_until='domcontentloaded')
        await pick(p, 'tr', keyboard=True)
        if js:
            assert urlsplit(p.url).query == 'topic=astronomy', p.url
        await pick(p, 'uk')
        await pick(p, 'ar')
        assert not errors, errors
        await c.close()
    c = await context(browser,'light')
    p = await c.new_page()
    for paths in groups.values():
        await p.goto(HOST+paths['ar'],wait_until='domcontentloaded')
        for lang in ('tr','uk','fa','ko','ar'):
            await pick(p,lang)
            assert unquote(urlsplit(p.url).path) == unquote(paths[lang]), p.url
    await p.goto(HOST+'/ar/',wait_until='domcontentloaded')
    await p.evaluate("localStorage.setItem('hw-language','ar')")
    await p.locator('details.language > summary').tap()
    await p.locator('a[data-lang-choice=tr]').evaluate("""a => a.dispatchEvent(new MouseEvent('click', {
        bubbles:true, cancelable:true, ctrlKey:true
    }))""")
    assert await p.evaluate("localStorage.getItem('hw-language')") == 'ar'
    await c.close()


async def main():
    count, groups = validate_routes()
    trail = euler_cycle()
    async with async_playwright() as api:
        browser = await api.chromium.launch(executable_path=os.environ.get('EDITORIAL_CHROMIUM'),args=['--no-sandbox'])
        cases = [(theme, trail[i:i+61]) for theme in ('light','dark') for i in range(0,240,60)]
        # Bound concurrent sessions so ARM-friendly CI has predictable memory use.
        for i in range(0,len(cases),4):
            await asyncio.gather(*(chain(browser,*case) for case in cases[i:i+4]))
        await corner_cases(browser,groups)
    print(f'PASS: {count} links validated against canonical translations; 480 browser transitions, plus keyboard, no-JS, blocked cookies and article navigation.')


if __name__ == '__main__':
    asyncio.run(main())
