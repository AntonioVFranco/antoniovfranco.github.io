from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import unquote,urlsplit
import os
import json
from lxml import html
import xml.etree.ElementTree as ET
from hashlib import sha256

ROOT=Path('static').resolve()
SLUG='what-looking-around-can-reveal-about-a-signal'
LANGS='ar de el en es fa fr hi it ja ko pt ru tr uk zh'.split()
HOST='https://q4d-followup.test'
OPENING='ai-quantum-computing-fourth-dimension'
TAGS={'ar': 'الذكاء الاصطناعي والوعي',
 'de': 'KI und Bewusstsein',
 'el': 'Τεχνητή νοημοσύνη και συνείδηση',
 'en': 'AI & Consciousness',
 'es': 'IA y conciencia',
 'fa': 'هوش مصنوعی و آگاهی',
 'fr': 'IA et conscience',
 'hi': 'कृत्रिम बुद्धिमत्ता और चेतना',
 'it': 'IA e coscienza',
 'ja': 'AIと意識',
 'ko': '인공지능과 의식',
 'pt': 'IA e Consciência',
 'ru': 'ИИ и сознание',
 'tr': 'Yapay Zekâ ve Bilinç',
 'uk': 'ШІ та свідомість',
 'zh': '人工智能与意识'}
BYLINE={'de': 'von',
 'el': 'από τον',
 'en': 'by',
 'es': 'por',
 'fr': 'par',
 'it': 'di',
 'pt': 'por',
 'ru': 'автор:',
 'tr': 'yazan:',
 'uk': 'автор:'}
IMAGE='/assets/quantum-4d-neighboring-frequencies.png'
assert sha256((ROOT/IMAGE.lstrip('/')).read_bytes()).hexdigest()=='3eab5e342bfcfbfd338077f078b0b2b5047ec0c16716abdea27750e6efc575fb'
def check_article_metadata():
 for f in (ROOT/'articles').glob('*/*/index.html'):
  lang=f.parent.name
  doc=html.document_fromstring(f.read_bytes())
  if lang in BYLINE:
   assert doc.xpath('string(//p[@class="article-byline"])') == BYLINE[lang]+' Antonio V. Franco', f
  if f.parent.parent.name in {SLUG,OPENING}:
   assert doc.xpath('string(//main//span[@class="meta-topic"])') == TAGS[lang], f
   assert doc.xpath('string(//meta[@property="article:section"]/@content)') == TAGS[lang], f
   graph=json.loads(doc.xpath('string(//script[@id="hw-seo-graph"])'))['@graph']
   assert next(x for x in graph if x['@type']=='BlogPosting')['articleSection']==TAGS[lang], f

check_article_metadata()

def route(r):
 u=urlsplit(r.request.url)
 if u.netloc!='q4d-followup.test': return r.abort()
 p=(ROOT/unquote(u.path).lstrip('/')).resolve()
 if not p.is_relative_to(ROOT): return r.abort()
 if p.is_dir():p=p/'index.html'
 if not p.is_file():return r.fulfill(status=404,body='missing')
 return r.fulfill(path=p)

def inp(q,key,v):
 return q.locator(f'input[data-q4d-key="{key}"][value="{v}"]')

with sync_playwright() as api:
 browser=api.chromium.launch(executable_path=os.environ.get('EDITORIAL_CHROMIUM'),args=['--no-sandbox'])
 n=0
 for theme in ['light','dark']:
  for w in [320,1280]:
   ctx=browser.new_context(viewport={'width':w,'height':850},color_scheme=theme)
   ctx.add_init_script(f"localStorage.setItem('hw-editorial-theme','{theme}');localStorage.setItem('hw-ga4-consent-v1','no')")
   ctx.route('**/*',route)
   p=ctx.new_page()
   errors=[]
   p.on('pageerror',lambda e:errors.append(str(e)))
   for lg in LANGS:
    path=f'/articles/{SLUG}/{lg}/'
    assert f'https://antoniovfranco.com{path}' in [x.findtext('link') for x in ET.parse(ROOT/'blog'/lg/'index.xml').findall('channel/item')]
    p.goto(HOST+path,wait_until='load')
    assert p.locator('html').get_attribute('data-theme')==theme
    assert p.locator('.meta-topic').inner_text()==TAGS[lg]
    assert p.locator('.article-byline').evaluate('e=>getComputedStyle(e).textTransform')=='none'
    assert p.locator('.article-art img').evaluate('e=>e.complete && e.naturalWidth===1672 && e.naturalHeight===941')
    assert p.locator('meta[property="og:image"]').get_attribute('content').endswith(IMAGE)
    assert p.locator('link[hreflang]').count()==17
    assert p.locator('.article-contact a').count()==0
    assert p.locator('article.prose img').count()==0
    assert p.locator('article.prose figcaption').count()==2
    assert 'Inserção do componente' not in p.locator('main').inner_text()
    a,b=[p.locator(f'[data-q4d-chart="{v}"]') for v in [1,2]]
    assert a.locator('[data-q4d-controls]').is_visible() and b.locator('[data-q4d-controls]').is_visible()
    for q,count in [(a,4),(b,2)]:
      assert q.locator('[data-q4d-panel]').count()==count
      assert q.locator('[data-q4d-panel]:visible').count()==1
    aa=a.locator('[data-q4d-panel]:visible')
    bb=b.locator('[data-q4d-panel]:visible')
    def distinct(q,active):
      seen=set()
      for radio in q.locator('input[type=radio]').all():
        if radio.is_checked():continue
        before=active.get_attribute('data-q4d-panel')
        radio.focus()
        radio.press('Space')
        assert radio.is_checked()
        now=active.get_attribute('data-q4d-panel')
        assert before!=now
        seen.add(now)
        assert q.locator('[data-q4d-live]').inner_text()==active.get_attribute('data-q4d-summary')
      assert seen
    bstate=bb.get_attribute('data-q4d-panel')
    distinct(a,aa)
    assert bstate==bb.get_attribute('data-q4d-panel')
    astate=aa.get_attribute('data-q4d-panel')
    distinct(b,bb)
    assert astate==aa.get_attribute('data-q4d-panel')
    assert p.evaluate('document.documentElement.scrollWidth')<=w,(lg,theme,w,p.evaluate('document.documentElement.scrollWidth'))
    for chart in [a,b]:
      chart.locator('details summary').click()
      assert chart.locator('table tbody tr').count()==(4 if chart.get_attribute("data-q4d-chart")=="1" else 2)
      assert chart.locator('table').is_visible()
      assert p.evaluate('document.documentElement.scrollWidth')<=w,(lg,theme,w,'table')
    assert not errors,(lg,errors)
    n+=1
    if w==320:
      p.goto(HOST+f'/{lg}/',wait_until='load')
      category=p.locator('button[data-category-filter="ai-consciousness"]')
      assert category.count()==1 and category.inner_text()==TAGS[lg],(lg,theme)
      category.click()
      cards=p.locator('.home-stories .story:visible')
      assert cards.count()==2 and sorted(cards.locator('a').evaluate_all('els=>els.map(e=>e.getAttribute("href"))'))==sorted([f'/articles/{x}/{lg}/' for x in [SLUG,OPENING]])
      assert cards.locator('.meta-topic').all_inner_texts()==[TAGS[lg],TAGS[lg]]
      assert not p.locator('button[data-category-filter="huyawo research"]').count()
   ctx.close()
 ctx=browser.new_context(java_script_enabled=False,viewport={'width':320,'height':850})
 ctx.route('**/*',route)
 p=ctx.new_page()
 for lg in LANGS:
   p.goto(HOST+f'/articles/{SLUG}/{lg}/')
   assert p.locator('[data-q4d-controls]:visible').count()==0
   for idx in [1,2]:
     chart=p.locator(f'[data-q4d-chart="{idx}"]')
     chart.locator('details summary').click()
     assert chart.locator('table').is_visible()
     assert chart.locator('table tbody tr').count()==(4 if idx==1 else 2)
     assert p.locator('html').evaluate('el=>el.scrollWidth')<=320
 print(f'PASS: {n} localized chart, cover, layout and keyboard cases + 16 no-JavaScript cases')
