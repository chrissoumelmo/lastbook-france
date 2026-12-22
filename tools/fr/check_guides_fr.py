#!/usr/bin/env python3
"""Check the French guides against the documents they cite.

  python3 tools/fr/check_guides_fr.py --data /path/to/LastbookData

tools/validate_topics.py checks that each document and page exists. This one checks what is said: every warning and every
card carries "proof", a few words copied from its source, and those words must be on the cited page. A number to call or a
quantity in a warning must be on that page too. So a page that changes at the next download stops the build.
"""
import argparse
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
from engine.search_fr import fold  # noqa: E402
from validate_topics import items  # noqa: E402

LIMIT_WORDS = 15    # content/SCHEMA.md: a quote stays under 15 words
NUMBER = re.compile(r'\d+(?:[.,]\d+)?')
SPELLED = {'2': 'deux', '3': 'trois', '4': 'quatre', '5': 'cinq', '6': 'six', '10': 'dix', '1': 'un'}


def squash(text):
    """Letters and digits only, so a line break, a dash or a typographic quote never decides."""
    return ' '.join(re.findall(r'[a-z0-9]+', fold(text)))


def on_page(number, words):
    """Is this number on the page, as figures ("72h", "31 14" for 3114) or spelled out?"""
    whole = re.compile(rf'(?<!\d){squash(number)}(?!\d)')
    return bool(whole.search(words) or whole.search(re.sub(r'(?<=\b\d\d) (?=\d\d\b)', '', words)) or SPELLED.get(number, '-') in words.split())


def problems(topic, page_text):
    """What is wrong with one guide. page_text(doc, page) gives a page's words, or the whole document without a page; None if absent."""
    out = []
    for where, item in items(topic):
        at = f"{topic['id']} {where}: {(item.get('label') or item.get('text') or '')[:60]!r}"
        if item.get('zim'):
            continue
        text = page_text(item['doc'], item.get('page'))
        if text is None:
            out.append(f"{at}: no page {item.get('page')} in {item['doc']}")
            continue
        proof, words = item.get('proof'), squash(text)
        if not proof:
            out.append(f'{at}: no proof')
        elif len(proof.split()) >= LIMIT_WORDS:
            out.append(f'{at}: the proof is {len(proof.split())} words long')
        elif f' {squash(proof)} ' not in f' {words} ':
            out.append(f"{at}: these words are not on the page: {proof!r}")
        said = item.get('text') or f"{item.get('label', '')} {item.get('note', '')}"
        for number in NUMBER.findall(said):
            if not on_page(number, words):
                out.append(f'{at}: {number} is not on the page')
    return out


def reader(lib):
    records = {r['id']: r for r in json.loads((lib / 'catalog.json').read_text(encoding='utf-8'))}

    def page_text(doc, page=None):
        record = records.get(doc)
        if not record:
            return None
        pages = (lib / record['text_path']).read_text(encoding='utf-8').split('\n\f\n')
        if page is None:
            return '\n'.join(pages)
        return pages[page - 1] if 0 < page <= len(pages) else None
    return page_text


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--data', type=Path, required=True)
    a = ap.parse_args()
    page_text, found, cards = reader(a.data / 'library-data'), [], 0
    for path in sorted((ROOT / 'content' / 'fr' / 'topics').glob('*.json')):
        topic = json.loads(path.read_text(encoding='utf-8'))
        cards += sum(1 for _ in items(topic))
        found += problems(topic, page_text)
    print('\n'.join(found + [f'{cards} cards and warnings checked, {len(found)} problems']))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
