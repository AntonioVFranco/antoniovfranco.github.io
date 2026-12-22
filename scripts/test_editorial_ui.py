#!/usr/bin/env python3
"""Chromium regression suite for the localized editorial home and article interactions.

Install scripts/requirements-editorial-ui.txt and run
`python -m playwright install chromium` (or set EDITORIAL_CHROMIUM).
No production requests, account, credentials or published analytics are used.
"""
import argparse
import mimetypes
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

from playwright.sync_api import expect, sync_playwright

LANGUAGES = 'ar de el en es fa fr hi it ja ko pt ru tr uk zh'.split()
WIDTHS = (320, 390, 600, 768, 1024, 1440)
HOST = 'http://editorial-preview.test'
PALETTE = {'light': ('rgb(255, 255, 255)', 'rgb(0, 0, 0)', 'rgb(255, 255, 255)'),
           'dark': ('rgb(0, 0, 0)', 'rgb(255, 255, 255)', 'rgb(0, 0, 0)')}

def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--root', type=Path, default=Path('static'))
    arg.add_argument('--data-ui-only', action='store_true', help='Run the data component regression only')
    options = arg.parse_args()
    root = options.root.resolve()

    def route_local(route):
        u = urlsplit(route.request.url)
        if u.netloc != 'editorial-preview.test':
            return route.abort()
        path = (root / unquote(u.path).lstrip('/')).resolve()
        if not path.is_relative_to(root):
            return route.abort()
        if path.is_dir():
            path /= 'index.html'
        if not path.is_file():
            return route.fulfill(status=404, body='Not found')
        return route.fulfill(path=path, content_type=mimetypes.guess_type(path)[0] or 'application/octet-stream')

    def browser_context(browser, width, theme, js=True, reduced='no-preference'):
        context = browser.new_context(viewport={'width':width, 'height':860}, java_script_enabled=js,
                                      is_mobile=width < 600, has_touch=width < 600, reduced_motion=reduced)
        context.route('**/*', route_local)
        context.add_init_script(f"localStorage.setItem('hw-editorial-theme', '{theme}');localStorage.setItem('hw-ga4-consent-v1','no')")
        return context

    snapshots = 0
    with sync_playwright() as p:
        executable = os.environ.get('EDITORIAL_CHROMIUM')
        browser = p.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        # The shared component must never create export controls, even after
        # expanding a card. Exercise every published locale and article, not
        # just the latest article, at mobile and desktop viewport widths.
        article_checks = table_checks = sort_checks = 0
        for width, theme in ((390, 'dark'), (1024, 'light')):
            with browser_context(browser, width, theme) as context:
                page = context.new_page()
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                for lang in LANGUAGES:
                    feed = ET.parse(root / 'blog' / lang / 'index.xml')
                    for item in feed.findall('channel/item'):
                        path = urlsplit(item.findtext('link')).path
                        label = (lang, path, width, theme)
                        errors.clear()
                        response = page.goto(HOST + path, wait_until='domcontentloaded')
                        assert response and response.ok, label
                        page.locator('article.prose details').evaluate_all(
                            "nodes=>nodes.forEach(n=>n.open=true)")
                        result = page.evaluate("""() => {
                            const article = document.querySelector('article.prose');
                            const tables = [...article.querySelectorAll('table')];
                            const panels = [...article.querySelectorAll('.article-data')];
                            const exports = article.querySelectorAll(
                                '.data-toolbar > .data-button, .article-data [download]').length;
                            let sorts = 0, invalid = 0;
                            for (const panel of panels) {
                                const table = panel.querySelector('table');
                                const toolbar = panel.querySelector(':scope > .data-toolbar');
                                const plot = panel.querySelector(':scope > .data-plot');
                                if (!!toolbar !== !!plot ||
                                    (toolbar && toolbar.querySelectorAll('.data-views > button').length !== 2) ||
                                    !table || !table.getBoundingClientRect().height) invalid++;
                                const sort = table?.querySelector('.data-sort');
                                if (sort) {
                                    const rows = () => JSON.stringify([...table.tBodies[0].rows]
                                        .map(row => row.textContent).sort());
                                    const before = rows();
                                    sort.click();
                                    if (sort.parentElement.getAttribute('aria-sort') !== 'ascending') invalid++;
                                    sort.click();
                                    if (sort.parentElement.getAttribute('aria-sort') !== 'descending' ||
                                        rows() !== before) invalid++;
                                    sorts++;
                                }
                            }
                            return {exports, invalid, sorts, tables: tables.length, panels: panels.length};
                        }""")
                        assert result['exports'] == result['invalid'] == 0, (label, result)
                        assert result['tables'] == result['panels'], (label, result)
                        table_checks += result['tables']
                        sort_checks += result['sorts']
                        assert not errors, (label, errors)
                        article_checks += 1

        # Real published cards mostly use dedicated chart widgets. Keep the
        # shared chart/table switch and point interactions tested on real DOM
        # with fixtures even if no current page opts into data-chart.
        with browser_context(browser, 390, 'dark') as context:
            page = context.new_page()
            page.set_content("""<html lang="en"><article class="prose">
              <table data-chart="bar"><thead><tr><th>Name</th><th>Value</th></tr></thead>
                <tbody><tr><td>A</td><td data-value="2">2</td></tr><tr><td>B</td><td data-value="-1">-1</td></tr></tbody></table>
              <table data-chart="line"><thead><tr><th>Name</th><th>Value</th></tr></thead>
                <tbody><tr><td>A</td><td data-value="2">2</td></tr><tr><td>B</td><td data-value="5">5</td></tr></tbody></table>
              <table><thead><tr><th>Name</th><th>Value</th></tr></thead>
                <tbody><tr><td>A</td><td>2</td></tr><tr><td>B</td><td>5</td></tr></tbody></table>
              </article></html>""")
            page.add_script_tag(path=root / 'assets' / 'article-data.js')
            panels = page.locator('.article-data')
            expect(panels).to_have_count(3)
            expect(page.locator('.data-toolbar')).to_have_count(2)
            expect(page.locator('.data-toolbar > .data-button')).to_have_count(0)
            for panel in panels.all()[:2]:
                controls = panel.locator('.data-views button')
                expect(controls).to_have_count(2)
                controls.nth(1).click()
                expect(panel.locator('.data-plot')).to_be_visible()
                expect(panel.locator('.data-scroll')).to_be_hidden()
                expect(controls.nth(1)).to_have_attribute('aria-pressed', 'true')
                controls.nth(0).click()
                expect(panel.locator('.data-scroll')).to_be_visible()
                expect(panel.locator('.data-plot')).to_be_hidden()
            panels.nth(1).locator('.data-views button').nth(1).click()
            panels.nth(1).locator('.plot-line-labels button').nth(1).click()
            expect(panels.nth(1).locator('.plot-detail')).to_have_text('B · 5')
        assert article_checks and table_checks and sort_checks
        print(f'PASS: {article_checks} localized article views, {table_checks} enhanced tables, '
              f'{sort_checks} reversible sorts, and both chart control fixtures; no data exports.')
        if options.data_ui_only:
            return

        for width in WIDTHS:
            for theme in PALETTE:
                bg, active_bg, active_text = PALETTE[theme]
                with browser_context(browser, width, theme) as context:
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    for lang in LANGUAGES:
                        errors.clear()
                        feed = ET.parse(root / 'blog' / lang / 'index.xml')
                        targets = {urlsplit(x.findtext('link')).path for x in feed.findall('channel/item')}
                        page.goto(f'{HOST}/{lang}/', wait_until='load')
                        page.evaluate('document.fonts.ready')
                        data = page.evaluate("""() => {
                            const c = s => getComputedStyle(document.querySelector(s));
                            const active = c('.home-feed [aria-pressed="true"]');
                            const brand = document.querySelector('.site-header .brand-wordmark');
                            return {
                                theme:document.documentElement.dataset.theme, dir:document.documentElement.dir,
                                pageBg:c('body').backgroundColor, heroBg:c('.home-spotlight').backgroundColor,
                                heroTexture:c('.home-spotlight').backgroundImage, cardBg:c('.home-story-link').backgroundColor,
                                navBg: active.backgroundColor, navText: active.color, navBorder: active.borderTopColor,
                                bounds:document.documentElement.scrollWidth, client:document.documentElement.clientWidth,
                                brand:brand.textContent, brandChildren:brand.children.length,
                                font:getComputedStyle(brand).fontFamily, fontLoaded:document.fonts.check('600 20px "Google Sans"'),
                                menuLinks:document.querySelectorAll('.site-header .header-link').length,
                                heroTitle:document.querySelector('#home-feature-title a').getAttribute('href'),
                                searchHeight:document.querySelector('.home-feed .search').getBoundingClientRect().height,
                                filters:[...document.querySelectorAll('.home-feed .category')].map(x=>x.getBoundingClientRect().height),
                                cards:[...document.querySelectorAll('.home-stories .story')].map(x=>{
                                  const img=x.querySelector('.home-story-visual'), r=img.getBoundingClientRect(), m=getComputedStyle(img);
                                  const card=x.getBoundingClientRect();
                                  return {href:x.querySelector('.home-story-link').getAttribute('href'),
                                    radius:[m.borderTopLeftRadius,m.borderTopRightRadius,m.borderBottomLeftRadius,m.borderBottomRightRadius],
                                    width:r.width,height:r.height,top:card.top,cardWidth:card.width,cardHeight:card.height};
                                })
                            };
                        }""")
                        label = f'{lang} {width}px {theme}'
                        assert data['theme'] == theme and data['dir'] == ('rtl' if lang in ('ar','fa') else 'ltr'), label
                        assert data['pageBg'] == data['heroBg'] == data['cardBg'] == bg and data['heroTexture'] == 'none', (label,data)
                        assert (data['navBg'],data['navBorder'],data['navText']) == (active_bg,active_bg,active_text), (label,data)
                        assert data['bounds'] <= data['client'] == width, (label,data['bounds'],data['client'])
                        assert data['brand'].strip() == 'Antonio V. Franco' and data['brandChildren'] == data['menuLinks'] == 0, label
                        assert 'Google Sans' in data['font'] and data['fontLoaded'], label
                        cards=data['cards']; assert len(cards) == len(targets) and {e['href'] for e in cards} == targets, label
                        assert data['heroTitle'] in targets, label
                        topic=page.locator('.home-spotlight-topic')
                        assert topic.is_visible() and topic.inner_text().strip(), label
                        assert topic.evaluate("(e)=>getComputedStyle(e, '::before').content") == 'none', label
                        assert data['searchHeight'] >= 44 and all(h >= 44 for h in data['filters']), (label,data['filters'])
                        assert all(abs(e['width'] - e['height']) <= 1 and e['radius'] == ['25%']*4 for e in cards), (label,cards)
                        if width >= 1024:
                            assert all(e['cardHeight'] > e['cardWidth'] for e in cards), (label,cards)
                            assert len({round(e['top']) for e in cards[:3]}) == 1, (label,cards)
                        if width <= 390:
                            assert len({round(e['top']) for e in cards}) == len(cards), (label,cards)
                        assert not errors, (label,errors)
                        if width == 390:
                            selectors = page.locator('.home-feed .category')
                            assert selectors.count() > 1, label
                            for chip in selectors.all():
                                chip.click()
                                active = page.locator('.home-feed .category[aria-pressed="true"]')
                                expect(active).to_have_count(1)
                                assert chip.get_attribute('aria-pressed') == 'true', label
                                expect(active).to_have_css('background-color', active_bg)
                                expect(active).to_have_css('border-top-color', active_bg)
                                expect(active).to_have_css('color', active_text)
                        snapshots += 1

        # Touch devices retain hover after taps; a pointer over the desktop
        # switch also must not paint a frame. Keyboard focus uses an underline.
        toggles = 0
        for width in (390, 1024):
            for initial in PALETTE:
                with browser_context(browser, width, initial) as context:
                    page = context.new_page()
                    for lang in LANGUAGES:
                        for route in (f'/{lang}/', f'/articles/designing-my-mathematics-study-environment/{lang}/'):
                            page.goto(HOST + route, wait_until='domcontentloaded')
                            switch = page.locator('.theme-switch')
                            root_html = page.locator('html')
                            expect(root_html).to_have_attribute('data-theme', initial)

                            def assert_unframed():
                                expect(switch).to_have_css('border-top-color', 'rgba(0, 0, 0, 0)')
                                expect(switch).to_have_css('background-color', 'rgba(0, 0, 0, 0)')
                                expect(switch).to_have_css('outline-style', 'none')
                                expect(switch).to_have_css('box-shadow', 'none')

                            assert_unframed()
                            if width >= 600:
                                switch.hover()
                                assert_unframed()
                            for target in ('light' if initial == 'dark' else 'dark', initial):
                                if width < 600:
                                    switch.tap()
                                else:
                                    switch.click()
                                expect(root_html).to_have_attribute('data-theme', target)
                                expect(switch).to_have_attribute('aria-pressed', str(target == 'light').lower())
                                expect(switch.locator('.sun' if target == 'dark' else '.moon')).to_be_visible()
                                expect(switch.locator('.moon' if target == 'dark' else '.sun')).to_be_hidden()
                                assert_unframed()
                            toggles += 1
                    if width >= 600:
                        switch.press('Tab')
                        page.keyboard.press('Shift+Tab')
                        assert switch.evaluate("(el)=>el===document.activeElement && el.matches(':focus-visible')")
                        assert switch.evaluate("(el)=>getComputedStyle(el,'::after').borderBottomWidth") == '2px'
                        assert_unframed()
                        switch.press('Space')
                        expect(root_html).to_have_attribute('data-theme', 'light' if initial == 'dark' else 'dark')
                        assert_unframed()
        print(f'PASS: {toggles} theme switch round trips without a frame; keyboard underline preserved.')

        # Check the text position, not just the full-width date row, in RTL too.
        dates = 0
        for theme in PALETTE:
            with browser_context(browser, 390, theme) as context:
                page = context.new_page()
                for lang in LANGUAGES:
                    feed = ET.parse(root / 'blog' / lang / 'index.xml')
                    for item in feed.findall('channel/item'):
                        path = urlsplit(item.findtext('link')).path
                        page.goto(HOST + path, wait_until='domcontentloaded')
                        difference = page.locator('.article-header .article-published time').evaluate('''el => {
                            const h = el.closest('.article-header').getBoundingClientRect();
                            const t = el.getBoundingClientRect();
                            return Math.abs(t.left + t.width / 2 - h.left - h.width / 2);
                        }''')
                        assert difference <= 1, (theme, lang, path, difference)
                        dates += 1
        assert dates > 0
        print(f'PASS: {dates} centered article dates across locales and themes.')

        for theme, accent in [('light','rgb(0, 0, 0)'), ('dark','rgb(255, 255, 255)')]:
            with browser_context(browser,390,theme) as context:
                page=context.new_page()
                for lang in LANGUAGES:
                    page.goto(f'{HOST}/articles/designing-my-mathematics-study-environment/{lang}/')
                    panels=page.locator('.study-ui details.iui-panel')
                    assert panels.count() >= 8, lang
                    decorations=panels.evaluate_all("""items=>items.map(p=>{
                        const s=p.querySelector('summary');
                        return [getComputedStyle(p).borderInlineStartColor,getComputedStyle(s).color,
                                getComputedStyle(s,'::marker').color];
                    })""")
                    assert all(x == [accent]*3 for x in decorations), (lang, theme, decorations)
                    summary=panels.first.locator('summary')
                    summary.press('Enter')
                    assert panels.first.get_attribute('open') is not None
                    assert panels.first.locator('p').first.is_visible()
                    summary.press('Enter')
                    assert panels.first.get_attribute('open') is None
                    bars=page.locator('.study-ui .study-bars i')
                    assert bars.count() > 0, lang
                    assert all(x == 'rgb(71, 133, 218)' for x in bars.evaluate_all(
                        "(items)=>items.map(i=>getComputedStyle(i,'::before').backgroundColor)")), (lang,theme)
        print('PASS: white/black disclosures and preserved blue graphs in all 16 languages and both themes.')

        with browser_context(browser,390,'dark',reduced='reduce') as context:
            page=context.new_page()
            page.goto(f'{HOST}/pt/?topic=mathematics&search=quadrados')
            assert page.locator('.home-stories .story:visible').count() == 1
            link=page.locator('.home-stories .story:visible .home-story-link')
            link.focus(); assert link.evaluate("(a)=>a.matches(':focus-visible') && getComputedStyle(a).outlineStyle==='solid'")
            assert link.evaluate("(a)=>getComputedStyle(a).transitionDuration")== '0s'
            page.locator('.language summary').click()
            page.keyboard.press('Escape'); assert page.locator('details.language[open]').count() == 0
            page.locator('.language summary').click(); page.locator('a[data-lang-choice="en"]').click()
            assert 'topic=mathematics' in page.url and 'search=' not in page.url
            expect(page.locator('.home-stories .story:visible')).to_have_count(2)
            search=page.locator('#article-search')
            search.fill('term-that-does-not-exist'); assert page.locator('.empty-state').is_visible()
            search.fill('squares'); assert page.locator('.home-stories .story:visible').count() == 1
            page.goto(f'{HOST}/blog/pt/?topic=astronomy');page.wait_for_url('**/pt/?topic=astronomy')
            assert page.locator('.home-stories .story:visible').count() == 1
            page.goto(f'{HOST}/articles/designing-my-mathematics-study-environment/pt/')
            button=page.locator('[data-study-quiz] button')
            assert button.is_disabled()
            page.locator('[data-study-quiz] input[value="final"]').check(); button.press('Enter')
            feedback=page.locator('[data-study-result]')
            assert feedback.is_visible() and feedback.get_attribute('data-tone') == 'negative'
            page.locator('[data-study-quiz] input[value="initial"]').check(); assert not feedback.is_visible()
            button.click(); assert feedback.get_attribute('data-tone') == 'blue'
            assert button.evaluate('(b)=>getComputedStyle(b).backgroundColor') == 'rgb(255, 255, 255)'
            page.locator('.theme-switch').click()
            assert button.evaluate('(b)=>getComputedStyle(b).backgroundColor') == 'rgb(0, 0, 0)'

        with browser_context(browser,390,'dark',js=False) as context:
            page=context.new_page();page.goto(f'{HOST}/pt/')
            assert page.locator('.home-stories .story:visible').count() >= 3
            assert page.locator('.home-feed .archive-controls').is_hidden()
            page.goto(f'{HOST}/articles/designing-my-mathematics-study-environment/pt/')
            assert page.locator('[data-study-quiz]').is_hidden()
            assert page.locator('[data-study-fallback]').is_visible()
        # Optional on older snapshots; a partial rollout cannot bypass these checks.
        oez_path = root / 'articles' / 'one-extra-zero'
        if oez_path.exists():
            with browser_context(browser, 390, 'dark') as context:
                page = context.new_page()
                for lang in LANGUAGES:
                    resp = page.goto(f'{HOST}/articles/one-extra-zero/{lang}/')
                    assert resp and resp.ok, lang
                    expect(page.locator('h1')).to_have_text('One Extra Zero')
                    expect(page.locator('.oez-card')).to_have_count(2)
                    expect(page.locator('html')).to_have_attribute('dir', 'rtl' if lang in {'ar', 'fa'} else 'ltr')
                    expect(page.locator('.oez-grid figure').nth(0).locator('tbody tr')).to_have_count(12)
                    expect(page.locator('.oez-grid figure').nth(1).locator('tbody tr')).to_have_count(10)
                    # Expanding measured-value tables reveals data, not downloads.
                    for fig in page.locator('.oez-grid figure').all():
                        details = fig.locator('details')
                        summary = details.locator('summary')
                        if details.get_attribute('open') is None:
                            summary.click()
                        expect(fig.locator('table')).to_be_visible()
                        expect(fig.locator('.data-toolbar')).to_have_count(0)
                        expect(fig.locator('.data-sort').first).to_be_visible()
                        assert fig.locator('tbody td').first.evaluate("(e)=>getComputedStyle(e).whiteSpace") == 'nowrap', lang
            for lang in ('pt', 'ar', 'fa'):
                for width in (320, 390, 1024):
                    for js in (True, False):
                        with browser_context(browser, width, 'dark', js=js) as context:
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(f'{HOST}/articles/one-extra-zero/{lang}/')
                            label = (lang, width, js)
                            assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), label
                            for card in page.locator('.oez-card').all():
                                rect = card.bounding_box()
                                assert rect and rect['width'] <= width + 1, label
                            slider = page.locator('#oez-p')
                            cell = lambda i: page.locator(f'[data-oez-value="{i}"]')
                            figures = page.locator('.oez-grid figure')
                            for index,count in enumerate((12,10)):
                                table = figures.nth(index).locator('table')
                                expect(table).to_be_visible()
                                expect(table.locator('tbody tr')).to_have_count(count)
                            if not js:
                                expect(slider).to_be_hidden()
                                assert float(cell(1).inner_text()) == 3, label
                            else:
                                expect(slider).to_be_visible()
                                assert slider.bounding_box()['height'] >= 44, label
                                expect(slider).to_have_attribute('min', '0')
                                expect(slider).to_have_attribute('max', '100')
                                expect(slider).to_have_attribute('step', '1')
                                expect(slider).to_have_value('60')
                                cf = page.locator('[data-oez-threshold]')
                                a,b,tie = (cf.get_attribute('data-'+x) for x in ('a','b','tie'))
                                slider.press('Home')
                                expect(slider).to_have_value('0')
                                for i in (4,5): expect(cell(i)).to_have_text(b)
                                slider.press('End')
                                expect(slider).to_have_value('100')
                                for i in (4,5): expect(cell(i)).to_have_text(a)
                                # Vertical arrows change native slider value independently of RTL.
                                for _ in range(20): slider.press('ArrowDown')
                                expect(slider).to_have_value('80')
                                expect(cell(4)).to_have_text(a)
                                expect(cell(5)).to_have_text(tie)
                                for _ in range(40): slider.press('ArrowDown')
                                expect(slider).to_have_value('40')
                                expect(cell(4)).to_have_text(tie)
                                expect(cell(5)).to_have_text(b)
                            assert not errors, (label, errors)
            print('PASS: One Extra Zero 16 locales and 18 mobile/RTL/keyboard/no-JS combinations.')
    print(f'PASS: {snapshots} locale–width–theme combinations; keyboard, filters, redirects, quiz and no-JS fallback.')

if __name__ == '__main__':
    main()
