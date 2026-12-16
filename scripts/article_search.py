"""Prepare and verify search discovery for the existing static article pipeline."""
from datetime import date, datetime
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree as ET

from lxml import html

SITE = 'https://antoniovfranco.com'
START = '<!-- article-search:start -->'
END = '<!-- article-search:end -->'
BLOCK = re.compile(re.escape(START) + r'.*?' + re.escape(END) + r'\n?', re.S)
NS = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9',
      'x': 'http://www.w3.org/1999/xhtml'}


def one(values, name):
    if len(values) != 1 or values[0] is None or isinstance(values[0], str) and not values[0].strip():
        raise ValueError(f'Expected one {name}')
    return values[0]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def facts(page, source, root):
    doc = html.document_fromstring(source.encode('utf-8'))
    h = doc.find('head')
    find = lambda expr: h.xpath(expr)
    meta = lambda key, attr='property': h.xpath(f'./meta[@{attr}=$key]/@content', key=key)
    heading = ' '.join(one(doc.xpath('//h1'), 'visible H1').text_content().split())
    prose = one(doc.xpath('//article[@class="prose"]'), 'article body')
    canonical = one(find('./link[@rel="canonical"]/@href'), 'canonical')
    lang = doc.get('lang')
    parts = urlsplit(canonical)
    check(parts.netloc == urlsplit(SITE).netloc and parts.scheme == 'https'
          and not parts.query and not parts.fragment and parts.path.endswith('/')
          and unquote(parts.path) == '/' + page.parent.relative_to(root).as_posix() + '/',
          'canonical must identify this language page')
    alt_nodes = find('./link[@rel="alternate"][@hreflang]')
    alt = {n.get('hreflang'): n.get('href') for n in alt_nodes}
    check(len(alt_nodes) == len(alt) and alt.get(lang.split('-')[0]) == canonical
          and alt.get('x-default') in {v for k, v in alt.items() if k != 'x-default'},
          'invalid language alternates')
    obj = json.loads(one(find('./script[@id="hw-seo-graph"][@type="application/ld+json"]/text()'), 'JSON-LD'))
    graph = obj['@graph']
    item = one([n for n in graph if n.get('@type') == 'BlogPosting'], 'BlogPosting')
    author = one([n for n in graph if n.get('@id') == item.get('author', {}).get('@id')
                  and n.get('@type') == 'Person'], 'matching Person node')
    author_url = author['url']
    check(urlsplit(author_url).scheme == 'https' and bool(author.get('name')), 'invalid author')
    web = one([n for n in graph if n.get('@id') == item.get('mainEntityOfPage', {}).get('@id')
               and n.get('@type') == 'WebPage'], 'matching WebPage')
    robots = one(meta('robots', 'name'), 'robots metadata')
    directives = {part.strip().lower() for part in robots.split(',')}
    check(not {'noindex', 'nofollow', 'nosnippet', 'none'} & directives
          and 'max-image-preview:large' in directives,
          'article must allow indexing, snippets and large image previews')
    published = doc.xpath('//header[contains(concat(" ", normalize-space(@class), " "), " article-header ")]'
                          '//p[contains(concat(" ", normalize-space(@class), " "), " article-published ")]/time')
    if item.get('datePublished'):
        visible = one(published, 'visible publication date')
        check(visible.get('datetime') == item['datePublished'] and
              bool(visible.text_content().strip()), 'visible publication date must match BlogPosting')
    check(not published or bool(item.get('datePublished')),
          'visible publication date is absent from the article graph')
    description = one(meta('description', 'name'), 'description')
    check(find('./title/text()') and item['headline'] == heading and item['inLanguage'] == lang
          and item['url'] == canonical and web['url'] == canonical
          and item['description'] == description and meta('og:description') == [description]
          and meta('twitter:description', 'name') == [description]
          and meta('og:title') == meta('twitter:title', 'name') == [heading]
          and meta('og:type') == ['article'],
          'article graph, visible headline and search/share metadata must agree')
    # Keep existing semantic references; ensure each is a real article link.
    hrefs = {urljoin(canonical, href) for href in prose.xpath('.//a/@href')}
    check(all(isinstance(c, (str, dict)) and (c if isinstance(c, str) else c.get('url')) in hrefs
              for c in item.get('citation', [])), 'structured citation absent from the article')
    img = item['image']
    cover = img['url']
    cover_path = urlsplit(cover)
    check(cover_path.netloc == urlsplit(SITE).netloc and cover_path.scheme == 'https'
          and (root / unquote(cover_path.path).lstrip('/')).is_file()
          and meta('og:image') == meta('twitter:image', 'name') == [cover], 'cover mismatch')
    for field in ('width', 'height'):
        if field in img:
            check(meta('og:image:' + field) == [str(img[field])], 'cover dimension mismatch')

    fields = {'article:author': author_url}
    dates = {}
    for field, key in (('datePublished', 'article:published_time'), ('dateModified', 'article:modified_time')):
        if value := item.get(field):
            # Do not invent a time, time zone or date of modification.
            dates[field] = date.fromisoformat(value) if len(value) == 10 else datetime.fromisoformat(value).date()
            fields[key] = value
    check(not ('datePublished' in dates and 'dateModified' in dates
               and dates['dateModified'] < dates['datePublished']), 'modification predates publication')
    return dict(title=heading, description=description, canonical=canonical, lang=lang,
                alternates=alt, fields=fields, dates=dates)


def prepare_search(root, apply=True):
    check((root / 'articles').is_dir(), 'article directory missing')
    robots = (root / 'robots.txt').read_text(encoding='utf-8')
    parser = RobotFileParser()
    parser.parse(robots.splitlines())
    check(f'Sitemap: {SITE}/sitemap.xml' in robots, 'robots must advertise the sitemap')
    rows = ET.parse(root / 'sitemap.xml').findall('s:url', NS)
    sitemap = {r.findtext('s:loc', namespaces=NS): r for r in rows}
    check(len(sitemap) == len(rows), 'duplicate sitemap URL')

    outputs, articles = {}, {}
    for page in sorted((root / 'articles').glob('*/*/index.html')):
        try:
            source = page.read_bytes().decode('utf-8')
            check(source.count(START) == source.count(END) <= 1, 'duplicate or incomplete search block')
            bare = BLOCK.sub('', source)
            check(bare.count('</head>') == 1, 'missing unique document head')
            info = facts(page, bare, root)
            url = info['canonical']
            check(url not in articles and url in sitemap, 'duplicate canonical or not in sitemap')
            row = sitemap[url]
            nodes = row.findall('x:link', NS)
            alt = {n.get('hreflang'): n.get('href') for n in nodes}
            check(len(alt) == len(nodes) and alt == info['alternates'], 'sitemap language mismatch')
            check(all(parser.can_fetch(bot, url) for bot in ('Googlebot', 'bingbot', 'OAI-SearchBot')),
                  'article cannot be crawled by a search user agent')
            date_hint = row.findtext('s:lastmod', namespaces=NS)
            known = info['dates'].get('dateModified') or info['dates'].get('datePublished')
            if known and date_hint:
                check(date.fromisoformat(date_hint) >= known, 'sitemap date predates editorial date')
            # Existing hand-authored fields are permitted if they are consistent.
            h = html.document_fromstring(bare.encode('utf-8')).find('head')
            lines = [START]
            for name, value in info['fields'].items():
                authored = h.xpath('./meta[@property=$key]/@content', key=name)
                check(not authored or authored == [value], f'duplicate or conflicting {name}')
                if not authored:
                    lines.append(f'<meta property="{name}" content="{escape(value, quote=True)}">')
            for name in {'article:published_time', 'article:modified_time'} - info['fields'].keys():
                check(not h.xpath('./meta[@property=$key]', key=name), f'{name} lacks a matching editorial date')
            lines.append(END)
            outputs[page] = bare.replace('</head>', '\n'.join(lines) + '\n</head>', 1)
            articles[url] = info
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f'{page}: {error}') from error

    check(articles and {u for u in sitemap if urlsplit(u).path.startswith('/articles/')} == articles.keys(),
          'sitemap and published article inventory differ')
    for info in articles.values():
        check(all(u in articles and articles[u]['alternates'] == info['alternates']
                  for u in info['alternates'].values()), 'nonreciprocal article alternatives')

    # Optional human- and machine-readable discovery index, not a ranking directive.
    def md(s):
        return re.sub(r'([\\\[\]<>*_\x60])', r'\\\1', ' '.join(s.split()))

    lines = ['# Antonio V. Franco', '', '> Published articles on the author’s personal site. See the language-specific pages for the original text and references.', '',
             f'- [Sitemap]({SITE}/sitemap.xml)', f'- [RSS feed]({SITE}/index.xml)', '']
    for lang in sorted({a['lang'] for a in articles.values()}):
        lines.extend((f'## Articles ({lang})', ''))
        localized = [(url, a) for url, a in articles.items() if a['lang'] == lang]
        for url, item in sorted(localized):
            lines.append(f"- [{md(item['title'])}]({url}): {md(item['description'])}")
        lines.append('')
    outputs[root / 'llms.txt'] = '\n'.join(lines)

    stale = [p for p, value in outputs.items() if not p.exists() or p.read_bytes() != value.encode('utf-8')]
    if apply:
        for path in stale:
            path.write_bytes(outputs[path].encode('utf-8'))
    else:
        check(not stale, 'Run scripts/prepare-article-data.py: ' + ', '.join(str(p) for p in stale))
    print(f'{len(articles)} article search pages validated ({len(stale)} generated changes).')
