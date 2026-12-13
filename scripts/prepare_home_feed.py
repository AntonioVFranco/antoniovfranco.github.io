"""Generate localized home listings from the published RSS inventory and article metadata."""
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

from lxml import html

BASE = 'https://antoniovfranco.com'
FEED_BLOCK = re.compile(r'<!-- home-feed:start -->.*?<!-- home-feed:end -->', re.S)
GRAPH = re.compile(r'(<script type="application/ld\+json" id="hw-seo-graph">)(.*?)(</script>)', re.S)
ORDER = ('mathematics', 'astronomy')

def esc(value):
    return escape(str(value), quote=True)

def build_story(root, item, order):
    url = urlsplit(item.findtext('link'))
    if url.scheme != 'https' or url.netloc != urlsplit(BASE).netloc or not url.path.startswith('/articles/'):
        raise ValueError('RSS article target must be local')
    page = html.fromstring((root / unquote(url.path).lstrip('/') / 'index.html').read_bytes())
    meta = lambda key: page.xpath('string(//meta[@property=$key]/@content)', key=key)
    image = urlsplit(meta('og:image'))
    width, height = int(meta('og:image:width')), int(meta('og:image:height'))
    if image.netloc != urlsplit(BASE).netloc or not (root / unquote(image.path).lstrip('/')).is_file():
        raise ValueError(f'Invalid image for {url.path}')
    art = next(n for n in json.loads(page.xpath('string(//script[@id="hw-seo-graph"])'))['@graph'] if n.get('@type') == 'BlogPosting')
    topic = art.get('articleSection') or meta('article:section')
    if isinstance(topic, list):
        topic = topic[0]
    first = url.path.split('/')[2]
    known = {'universeamplun-beta-01': 'astronomy','designing-my-mathematics-study-environment': 'mathematics'}
    category = known.get(first)
    if not category:
        # The existing Squares article has localized slugs. Its shared subject and source asset
        # bind the same filter across locales; new subjects use their published label.
        category = 'mathematics' if image.path.endswith('/ai-mathematics-001.webp') else (topic or 'other').casefold()
    published = art.get('datePublished') or meta('article:published_time')
    day = date.fromisoformat(published[:10]) if published else date.min
    return dict(path=url.path, title=item.findtext('title'), summary=item.findtext('description') or '',
                width=width, height=height, image=image.path, category=category, topic=topic, day=day, order=order)

def markup(entries, copy):
    tags = dict((e['category'],e['topic']) for e in entries if e['topic'])
    titles = {**tags, **{k:v for k,v in copy['categories'].items() if k in tags}}
    ordered = [k for k in ORDER if k in titles] + [k for k in tags if k not in ORDER]
    filter_buttons = [f'<button type="button" class="category" data-category-filter="all" aria-pressed="true">{esc(copy["all"])}</button>']
    filter_buttons += [f'<button type="button" class="category" data-category-filter="{esc(k)}" aria-pressed="false">{esc(titles[k])}</button>' for k in ordered]
    cards = []
    for i, e in enumerate(entries):
        target = esc(e['path'])
        speed = 'fetchpriority="high"' if i == 0 else 'loading="lazy" decoding="async"'
        topic = f'<div class="meta"><span class="meta-topic">{esc(e["topic"])}</span></div>' if e['topic'] else ''
        cards.append(f'<article class="story" data-category="{esc(e["category"])}">'
          f'<a class="story-media" href="{target}" aria-hidden="true" tabindex="-1"><img src="{esc(e["image"])}" width="{e["width"]}" height="{e["height"]}" alt="" {speed}></a>'
          f'<div class="story-copy">{topic}<h2><a href="{target}">{esc(e["title"])}</a></h2>'
          f'<p>{esc(e["summary"])}</p></div></article>')
    return ('<!-- home-feed:start -->\n<section class="shell home-feed" aria-labelledby="home-title">\n'
      '<div class="archive-controls"><div class="categories" role="group" aria-label="'+esc(copy['all'])+'">'+''.join(filter_buttons)+'</div>'
      '<label class="search"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="10.7" cy="10.7" r="6.2"></circle><path d="m15.2 15.2 4.7 4.7"></path></svg>'
      f'<input type="search" id="article-search" aria-label="{esc(copy["search"])}" placeholder="{esc(copy["search"])}"></label></div>\n'
      '<div class="stories-grid home-stories">\n'+'\n'.join(cards)+'</div>\n'
      f'<p class="empty-state" role="status" hidden>{esc(copy["empty"])}</p>\n</section>\n<!-- home-feed:end -->')

def replace_graph(match, entries):
    graph = json.loads(match[2])
    nodes = graph['@graph']
    page = next(n for n in nodes if n.get('@type') in {'WebPage', 'CollectionPage'})
    listing_id = page['url'] + '#articles'
    page.update({'@type':'CollectionPage','mainEntity':{'@id':listing_id}})
    graph['@graph'] = [n for n in nodes if n.get('@id') != listing_id]
    graph['@graph'].append({'@type':'ItemList','@id':listing_id,
      'itemListElement':[{'@type':'ListItem','position':i+1,'url':BASE+e['path'],'name':e['title']} for i,e in enumerate(entries)]})
    return match[1] + json.dumps(graph,ensure_ascii=False,separators=(',', ':')).replace('<',r'\u003c') + match[3]

def prepare_home_feed(root):
    copies = json.loads((Path(__file__).with_name('home-copy.json')).read_text())
    for lang, copy in copies.items():
        items = ET.parse(root / 'blog' / lang / 'index.xml').findall('channel/item')
        entries = [build_story(root, item, i) for i,item in enumerate(items)]
        entries.sort(key=lambda e: (e['day'], -e['order']),reverse=True)
        if not entries or len({e['path'] for e in entries}) != len(entries):
            raise ValueError(f'{lang}: missing or duplicate articles')
        for path in [root / lang / 'index.html'] + ([root / 'index.html'] if lang == 'en' else []):
            attr = path.read_text()
            updated,n = FEED_BLOCK.subn(lambda _ : markup(entries,copy),attr)
            if n != 1: raise ValueError(f'{path}: invalid home feed marker')
            updated,n = GRAPH.subn(lambda m: replace_graph(m,entries),updated,count=1)
            if n != 1: raise ValueError(f'{path}: missing home structured data')
            if updated != attr: path.write_text(updated)
    print(f'Home article feeds generated for {len(copies)} languages.')
