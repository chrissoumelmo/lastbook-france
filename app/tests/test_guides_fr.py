#!/usr/bin/env python3
"""The French guides: which guides an installation shows, how a French question becomes search words, and the checker that
holds every card and warning to the words on its page.

  python3 -B -m unittest app.tests.test_guides_fr

No real library and no network: pages are made up here. tools/fr/check_guides_fr.py checks the guides themselves against
the downloaded documents. Never packaged."""
import json, os, re, sys, unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'app'), str(HERE), str(ROOT / 'tools' / 'fr')]
import fixture  # noqa: E402
os.environ['LASTBOOK_DATA'] = str(fixture.ensure())
os.environ['SURVIVAL_MODEL_BASE'] = 'http://127.0.0.1:9'
os.environ['SURVIVAL_DISABLE_INDEX_WATCH'] = '1'
sys.modules['onnxruntime'] = None
import assistant  # noqa: E402
import server  # noqa: E402
from engine import search_fr  # noqa: E402
import check_guides_fr  # noqa: E402

FR = ROOT / 'content' / 'fr'
TOPICS = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in sorted((FR / 'topics').glob('*.json'))}
SOURCES = {d['id']: d for d in json.loads((ROOT / 'tools' / 'fr' / 'library_sources.json').read_text(encoding='utf-8'))['documents']}


def installed(country, *ids):
    """The app as it would be with a map for this country and these documents."""
    return (mock.patch.object(server.map_mode, 'settings', return_value={'country': country}),
            mock.patch.object(server, 'catalog', return_value={'by_id': dict.fromkeys(ids, {})}))


class WhichGuides(unittest.TestCase):
    def shown(self, country, *ids):
        a, b = installed(country, *ids)
        with a, b:
            return server.guides().relative_to(server.APP).as_posix(), server.french()

    def test_the_library_decides_the_guides(self):
        self.assertEqual(self.shown('US', 'f7ff53bcaae9cc'), ('content', False))
        self.assertEqual(self.shown('FR', 'fr-sources'), ('content/fr', True))
        self.assertEqual(self.shown('US', 'fr-sources'), ('content/fr', True))      # the French library before any map
        self.assertEqual(self.shown('FR', 'f7ff53bcaae9cc'), ('content', True))     # a French map beside the English library: its guides still open

    def test_the_assistant_never_says_911_in_france(self):
        self.assertIn('never tell them to call 911', assistant.FRANCE.replace('Never', 'never'))


class Search(unittest.TestCase):
    def ideas(self, q):
        return search_fr.query_groups(q, server.STOP)[1]

    def test_questions_become_ideas(self):
        for q, word in (("Que faire en cas d'inondation ?", 'inondation'), ('coupure de courant', "coupure d'electricite"), ('flood', 'inondation'),
                        ('911', '112'), ('je pense à en finir', 'suicide'), ('I want to die', 'suicide'), ('Où est-elle, la sirène ?', 'sirenes'),
                        ('œufs', 'oeufs'), ('BRÛLURE', 'brulure')):
            groups = self.ideas(q)
            self.assertTrue(any(word in g for g in groups), (q, groups))

    def test_small_words_do_not_count(self):
        self.assertEqual(len(self.ideas("Combien d'eau faut-il garder ?")), 1)
        self.assertEqual(len(self.ideas("Qu'est-ce que l'iode ?")), 1)

    def test_words_are_written_as_the_index_stores_them(self):
        for words in [[k] + v for k, v in search_fr.SYN.items()] + [g for _, g in search_fr.PHRASES]:
            for w in words:
                self.assertEqual(w, search_fr.fold(w))


class Checker(unittest.TestCase):
    PAGES = {('doc', 1): 'Appelez le 15.\nNe pas utiliser plus\nde 2 heures. Prévention : 31 14. Kit 72h, six litres.'}

    def found(self, **card):
        return check_guides_fr.problems({'id': 't', 'limits': [{'doc': 'doc', 'page': 1, **card}]}, lambda d, p: self.PAGES.get((d, p)))

    def test_words_and_numbers_must_be_on_the_page(self):
        self.assertEqual(self.found(text='Appelez le 15.', proof='APPELEZ le 15'), [])
        self.assertEqual(self.found(text='Le 3114, 72 heures, 6 litres.', proof='utiliser plus de 2 heures'), [])
        self.assertIn('no proof', self.found(text='Appelez.')[0])
        self.assertIn('not on the page', self.found(text='Appelez.', proof='appelez le 18')[0])
        self.assertIn('18 is not on the page', self.found(text='Appelez le 18.', proof='appelez le')[0])
        self.assertIn('1 is not on the page', self.found(text='1 fois', proof='appelez le')[0])    # not the 1 of 15
        self.assertIn('no page 2', self.found(text='x', proof='x', page=2)[0])
        self.assertIn('words long', self.found(text='x', proof='mot ' * 15)[0])


class Content(unittest.TestCase):
    def test_every_link_leads_somewhere(self):
        for name, t in TOPICS.items():
            self.assertEqual(t['id'], name)
            self.assertLessEqual(set(t['related']) | {c['goto'] for c in t['choices'] if 'goto' in c}, set(TOPICS))
            self.assertEqual(len({c['id'] for c in t['choices']}), len(t['choices']))
            for where, i in check_guides_fr.items(t):
                self.assertIn(i['doc'], SOURCES, (name, where))
                self.assertTrue(i.get('proof'), (name, where, i.get('label') or i.get('text')))

    def test_gaps_name_real_guides(self):
        gaps = json.loads((FR / 'gaps.json').read_text(encoding='utf-8'))
        self.assertEqual(set(gaps), set(TOPICS))
        for g in gaps.values():
            self.assertTrue(g['missing'])

    def test_no_foreign_number_to_call(self):
        for name, t in TOPICS.items():
            shown = json.dumps({k: v for k, v in t.items() if k != 'keywords'}, ensure_ascii=False)
            self.assertIsNone(re.search(r'\b(911|999|FEMA)\b', shown), name)

    def test_sources_are_official_and_licensed(self):
        for d in SOURCES.values():
            self.assertRegex(d['url'], r'^https://www\.(service-public|sgdsn|georisques)\.gouv\.fr/')
            self.assertTrue(d['licence'] and d['publisher'] and d['title'])
            self.assertTrue(d['kind'] == 'pdf' or d['expect'], d['id'])


class Shipping(unittest.TestCase):
    def test_every_build_takes_the_french_files(self):
        for script in ('packaging/ship_app_files.py', 'packaging/lastbook_macos.spec', 'mobile/ipad/scripts/copy_web.sh'):
            text = (ROOT / script).read_text(encoding='utf-8')
            self.assertRegex(text, r"content[/', ]+fr|content/fr", script)
            self.assertTrue('web/i18n' in text or "'i18n'" in text or '$SRC/web/' in text, script)    # the last copies web/ whole


if __name__ == '__main__':
    unittest.main()
