#!/usr/bin/env python3
"""Download the French library and build its catalog and search index.

  python3 tools/fr/build_library_fr.py --out /path/to/LastbookData [--cache /path/to/downloads] [--offline]

library_sources.json lists every document: official French pages and PDFs, each with its publisher and reuse licence.
A saved page keeps its headings, text, lists, tables and links, and loses scripts, menus, forms and pictures, so nothing in it reaches the
web. Downloads are kept in --cache; --offline builds from what is there. The run stops if a document is missing, is a
security or error page, or does not hold the words its entry says it must ("expect").

Needs beautifulsoup4 and pdftotext. Nothing here is packaged with the app.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime
import hashlib
import html
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from engine.search_fr import fold  # noqa: E402

KEEP = {'h1', 'h2', 'h3', 'h4', 'h5', 'p', 'ul', 'ol', 'li', 'table', 'thead', 'tbody', 'tr', 'td', 'th', 'caption', 'strong', 'b', 'em', 'i', 'a',
        'blockquote', 'dl', 'dt', 'dd', 'br', 'sup', 'sub'}
DROP = 'script,style,noscript,nav,header,footer,form,iframe,svg,button,input,select,template,dialog,[hidden],[role=navigation],[role=dialog]'
# Share and subscribe boxes, pop-up definitions, news and feedback blocks of the two sites the pages come from.
NOISE = '.sp-no-print,.sp-toolbar,.sp-panel-opened,.fr-breadcrumb,.fr-share,.fr-notice,.fr-tooltip,.visually-hidden,.fr-downloads-group--bordered,' \
        '#block-avisutilisateur,#definitions,a.fr-fi-arrow-up-fill,a.fr-tag'
STYLE = 'body{font:18px/1.6 system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#1d2529;background:#fff}h1,h2,h3{line-height:1.25}' \
        '.src{font-size:.85rem;color:#4b5a60;border-bottom:1px solid #ccd4d6;padding-bottom:.8rem}td,th{border:1px solid #bbc4c8;padding:.4rem}table{border-collapse:collapse}'


def download(url, path):
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; offline-library-builder)', 'Accept-Language': 'fr'})
    for wait in (2, 5, 0):
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                data = reply.read()
            break
        except OSError as error:
            if not wait:
                raise SystemExit(f'{url}: {error}')
            time.sleep(wait)
    part = path.with_name(path.name + '.part')
    part.write_bytes(data)
    part.replace(path)


def squash(text):
    return ' '.join(fold(text).split())


def saved_page(data, source, day):
    """One plain page: the article, a line saying where it came from, and nothing that loads."""
    soup = BeautifulSoup(data, 'html.parser')
    main = soup.select_one(source.get('select') or 'main') or soup.select_one('article') or soup.body
    if main is None:
        raise SystemExit(f"{source['id']}: no page content")
    # Headings that are buttons on the site: tabs ("Avant", "Pendant", "Après"...), and the folding titles that say whose number follows.
    for panel in main.select('.fr-tabs__panel[id],.tab-pane[id],[role=tabpanel][id]'):
        button = main.find(attrs={'aria-controls': panel['id']})
        if button and button.get_text(strip=True):
            heading = soup.new_tag('h2')
            heading.string = button.get_text(' ', strip=True)
            panel.insert(0, heading)
    for button in main.select('h2 button,h3 button,h4 button,h5 button,button[aria-controls^=sp-panel]'):
        button.unwrap()
    for tag in main.select(DROP + ',' + NOISE + (',' + source['drop'] if source.get('drop') else '')):
        tag.decompose()
    for tag in main.find_all(True):
        if tag.name not in KEEP:
            tag.unwrap()
            continue
        link = tag.get('href') if tag.name == 'a' else None
        tag.attrs = {k: v for k, v in tag.attrs.items() if k in ('colspan', 'rowspan')}
        if link:
            tag['href'] = urllib.parse.urljoin(source['url'], link)
    for tag in main.find_all(['p', 'li', 'h2', 'h3', 'h4', 'a', 'strong']):
        if not tag.get_text(strip=True) and tag.parent is not None:
            tag.decompose()
    title, line = html.escape(source['title']), f"{source['publisher']}. {source['licence']}. Copie enregistrée le {day}."
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{title}</title><style>{STYLE}</style></head><body>'
            f'<p class="src">{html.escape(line)}<br>{html.escape(source["url"])}</p>{main.decode_contents()}</body></html>')


def credits_page(lib, records):
    """The Sources page the app opens from About: every document, its publisher, its licence and its address."""
    rel = 'documents/lastbook/sources-and-permissions.html'    # server.SOURCES_PAGE
    rows = ''.join(f'<li><b>{html.escape(r["title"])}</b><br>{html.escape(r["publisher"])}. {html.escape(r["license"])}. Copie du {r["retrieved"]}.<br>'
                   f'{html.escape(r["source_url"])}</li>' for r in sorted(records, key=lambda r: (r['publisher'], r['title'])))
    page = (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Sources et licences</title><style>{STYLE}</style></head><body><h1>Sources et licences</h1>'
            '<p>Copies de documents publics français, gardées pour être lues sans Internet. Les pages enregistrées ont perdu leurs images et leurs menus. '
            f'Lastbook n’est pas un service de l’État.</p><ul>{rows}</ul></body></html>')
    (lib / rel).parent.mkdir(parents=True, exist_ok=True)
    (lib / rel).write_text(page, encoding='utf-8')
    return {'id': 'fr-sources', 'path': rel, 'kind': 'html', 'title': 'Sources et licences', 'publisher': 'Lastbook', 'category': 'reference',
            'collection': 'Lastbook', 'source_url': '', 'language': 'fr', 'sha256': hashlib.sha256(page.encode()).hexdigest()}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--out', type=Path, required=True, help='the data folder; library-data/ is made inside it')
    ap.add_argument('--cache', type=Path, help='where downloads are kept (default: OUT/../library-downloads)')
    ap.add_argument('--sources', type=Path, default=HERE / 'library_sources.json')
    ap.add_argument('--offline', action='store_true', help='use only what is already in the cache')
    a = ap.parse_args()
    lib = a.out.resolve() / 'library-data'
    if (lib / 'catalog.json').exists() and not (lib / 'manifests' / 'france.json').exists():
        raise SystemExit(f'{lib} already holds another library. Choose a new folder.')
    cache = (a.cache or a.out.resolve().parent / 'library-downloads').resolve()
    for folder in (cache, lib / 'documents', lib / 'pages', lib / 'manifests'):
        folder.mkdir(parents=True, exist_ok=True)
    records, problems = [], []
    sources = json.loads(a.sources.read_text(encoding='utf-8'))['documents']
    kept = {s['id']: cache / f"{s['id']}.{s['kind']}" for s in sources}
    wanted = [s for s in sources if not kept[s['id']].exists()]
    if wanted and not a.offline:
        print(f'Downloading {len(wanted)} documents', flush=True)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda s: download(s['url'], kept[s['id']]), wanted))
    for source in sources:
        pdf, raw = source['kind'] == 'pdf', kept[source['id']]
        if not raw.exists():
            problems.append(f"{source['id']}: not in the cache")
            continue
        data = raw.read_bytes()
        if pdf and not data.startswith(b'%PDF'):
            problems.append(f"{source['id']}: not a PDF ({source['url']})")
            continue
        day = datetime.date.fromtimestamp(raw.stat().st_mtime).isoformat()
        rel = f"documents/{source['id']}.pdf" if pdf else f"pages/{source['id']}.html"
        if pdf:
            (lib / rel).write_bytes(data)
        else:
            page = saved_page(data, source, day)
            seen = squash(BeautifulSoup(page, 'html.parser').get_text(' '))
            absent = [w for w in source.get('expect', []) if squash(w) not in seen]
            if absent or len(seen) < 400:
                problems.append(f"{source['id']}: this is not the page expected (missing {absent}, {len(seen)} characters)")
                continue
            (lib / rel).write_text(page, encoding='utf-8')
        records.append({'id': source['id'], 'path': rel, 'kind': source['kind'], 'title': source['title'], 'publisher': source['publisher'],
                        'category': source['category'], 'collection': source['collection'], 'source_url': source['url'], 'retrieved': day,
                        'license': source['licence'], 'publication_date': source.get('date'), 'notes': source.get('notes', ''), 'language': 'fr',
                        'sha256': hashlib.sha256((lib / rel).read_bytes()).hexdigest()})
    if not problems:
        records.append(credits_page(lib, records))
    if problems:
        raise SystemExit('Not built:\n' + '\n'.join(problems))
    (lib / 'manifests' / 'france.json').write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding='utf-8')
    subprocess.run([sys.executable, '-B', str(ROOT / 'engine' / 'library.py'), 'build'], check=True, env={**os.environ, 'LASTBOOK_LIBRARY': str(lib), 'SURVIVAL_PDF_ENGINE': 'reading'})
    summary = json.loads((lib / 'summary.json').read_text(encoding='utf-8'))
    if summary['extraction_errors'] or summary['missing_files'] or summary['image_only_pdfs']:
        raise SystemExit(f"Unreadable documents: {summary['extraction_errors']} {summary['missing_files']} {summary['image_only_pdfs']}")
    print(f'{len(records)} documents in {lib}')


if __name__ == '__main__':
    main()
