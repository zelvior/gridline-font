import hashlib
import json
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = 'https://zelvior.github.io/gridline-font/'


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.ids = []
        self.schemas = []
        self.schema = False
        self.text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'script' and attrs.get('type') == 'application/ld+json':
            self.schema = True

    def handle_endtag(self, tag):
        if tag == 'script':
            self.schema = False

    def handle_data(self, data):
        if self.schema:
            self.schemas.append(data)
        else:
            self.text.append(data)


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = PageParser()
        cls.page.feed((ROOT / 'index.html').read_text(encoding='utf-8'))

    def test_official_license_and_site_terms(self):
        # Verbatim official text at the upstream commit cited in docs/licensing.md.
        official_sha256 = '9036fe5951d94a7dd94a2d4b97976377f8a87e740e5ec6285b68835c15f2d8b5'
        license_bytes = (ROOT / 'LICENSE').read_bytes()
        self.assertEqual(hashlib.sha256(license_bytes).hexdigest(), official_sha256)
        license_text = license_bytes.decode('utf-8')
        self.assertIn('twenty-five percent (25%)', license_text)
        self.assertIn('total gross revenue', license_text)
        self.assertIn('prior, explicit, written authorization', license_text)
        self.assertIn('GPL-3.0', (ROOT / 'docs/licensing.md').read_text(encoding='utf-8'))
        page = (ROOT / 'index.html').read_text(encoding='utf-8')
        self.assertIn('25% gross revenue royalty', page)
        self.assertNotIn('30% of redistribution', page)

    def test_seo_and_truthful_attribution(self):
        tags = self.page.tags
        self.assertIn(('link', {'rel': 'canonical', 'href': CANONICAL}), tags)
        meta = {a.get('name', a.get('property')): a.get('content') for t, a in tags if t == 'meta'}
        self.assertIn('Zelvior', meta['description'])
        self.assertIn('Pakistan', meta['description'])
        self.assertEqual(meta['og:url'], CANONICAL)
        self.assertTrue(meta['og:image'].startswith(CANONICAL))
        self.assertTrue((ROOT / meta['og:image'].removeprefix(CANONICAL)).is_file())
        self.assertEqual(meta['robots'], 'index, follow, max-image-preview:large')
        graph = json.loads(''.join(self.page.schemas))['@graph']
        work = next(item for item in graph if item['@type'] == 'CreativeWork')
        self.assertEqual(work['creator']['name'], 'Zelvior')
        self.assertEqual(work['creator']['homeLocation']['name'], 'Pakistan')
        self.assertIn('ZLL-1.0', (ROOT / 'llms.txt').read_text(encoding='utf-8'))
        self.assertIn('authorization', work['conditionsOfAccess'])
        self.assertIn('docs/licensing.md', work['usageInfo'])
        text = ' '.join(self.page.text).lower()
        for term in ('solely by', 'zelvior', 'pakistan', 'not yet', 'zll-1.0', 'authorization'):
            self.assertIn(term, text)
        self.assertNotIn('open source', text)
        self.assertNotIn('open-source', text)

    def test_local_links_and_ids(self):
        self.assertEqual(len(self.page.ids), len(set(self.page.ids)))
        self.assertEqual(sum(t == 'h1' for t, _ in self.page.tags), 1)
        for tag, attrs in self.page.tags:
            for attribute in ('href', 'src'):
                value = attrs.get(attribute, '')
                if not value or value.startswith(('https:', 'http:', 'mailto:', 'data:')):
                    continue
                if value.startswith('#'):
                    self.assertIn(value[1:], self.page.ids, value)
                else:
                    self.assertTrue((ROOT / value.split('#')[0]).is_file(), value)
        self.assertTrue((ROOT / '.nojekyll').is_file())
        self.assertTrue((ROOT / 'cdn/gridline.css').is_file())
        self.assertTrue((ROOT / 'downloads/GridLine-Family.zip').is_file())

    def test_family_proof_samples_have_no_font_fallback(self):
        proof = (ROOT / 'docs/family-proof.html').read_text(encoding='utf-8')
        match = re.search(r'<textarea id="text">(.*?)</textarea>', proof, re.S)
        self.assertIsNotNone(match)
        sample = unescape(match.group(1))
        glyphs = json.loads((ROOT / 'sources/glyphs.json').read_text(encoding='utf-8'))['glyphs']
        missing = {c for c in sample if not c.isspace() and c not in glyphs}
        self.assertEqual(missing, set(), f'Default proof uses fallback glyphs: {missing}')

    def test_sitemap_and_cdn_examples(self):
        sitemap = ET.parse(ROOT / 'sitemap.xml')
        urls = [node.text for node in sitemap.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        self.assertEqual(urls, [CANONICAL])
        js = (ROOT / 'site-assets/site.js').read_text(encoding='utf-8')
        for provider in ('cdn.jsdelivr.net', 'rawcdn.githack.com', 'zelvior.github.io'):
            self.assertIn(provider, js)
        self.assertRegex(js, r"revision = '[0-9a-f]{40}'")
        self.assertNotIn('COMMIT_OR_TAG', js)


if __name__ == '__main__':
    unittest.main()
