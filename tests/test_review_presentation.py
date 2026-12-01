"""Presentation changes must preserve the objective release data."""
import copy
import html
import json
from pathlib import Path
import unittest

from scripts import release_distribution as distribution

ROOT = Path(__file__).resolve().parents[1]


class ReviewPresentationTests(unittest.TestCase):
    def setUp(self):
        self.proposal = distribution.read(ROOT / 'tests/fixtures/distribution/proposal.json')
        self.config = distribution.read(ROOT / 'tests/fixtures/distribution/config.json')
        self.schema, self.adapter = distribution.load_contract(ROOT, self.config)

    def test_legacy_annotations_are_display_only(self):
        for title in [
            'Synthetic book (human-unreviewed working release)',
            'Synthetic book — human-unreviewed working release',
            'Synthetic book (human-reviewed)',
        ]:
            with self.subTest(title=title):
                self.proposal['title'] = title
                original = copy.deepcopy(self.proposal)
                files = distribution.compile_files(self.proposal, self.config, self.schema, self.adapter, 'a' * 40)
                reader = files['reader.html'].decode('utf-8')
                self.assertIn('<title>Synthetic book</title>', reader)
                self.assertIn('<h1>Synthetic book</h1>', reader)
                self.assertNotIn('<p>unreviewed</p>', reader)
                self.assertNotIn('<p>human-reviewed</p>', reader)
                self.assertIn('<details><summary>Record details</summary>', reader)
                self.assertIn('"humanReview": "unreviewed"', html.unescape(reader))
                self.assertEqual([json.loads(line) for line in files['records.jsonl'].splitlines()], original['records'])
                manifest = json.loads(files['manifest.json'])
                self.assertEqual(manifest['proposal']['title'], title)
                self.assertEqual(manifest['reviewCounts'], {'unreviewed': 1, 'human-reviewed': 0})
                self.assertEqual(self.proposal, original)

    def test_title_content_is_preserved_and_escaped(self):
        title = 'A human-reviewed study of synthetic examples'
        self.assertEqual(distribution.display_title(title), title)
        self.proposal['title'] = '<script>synthetic</script> (human-unreviewed working release)'
        reader = distribution.reader(self.proposal).decode('utf-8')
        self.assertIn('<title>&lt;script&gt;synthetic&lt;/script&gt;</title>', reader)
        self.assertNotIn('<script>', reader)

    def test_release_summary_uses_scope_and_count_without_review_boilerplate(self):
        self.proposal["rights"]["originalContentLicense"] = "CC-BY-4.0"
        original = copy.deepcopy(self.proposal)
        notes = distribution.release_notes(self.proposal, 'synthetic/example', '123')
        self.assertIn('Working release: 1 record.', notes)
        self.assertIn(self.proposal['scope']['description'], notes)
        self.assertIn('https://github.com/synthetic/example/actions/runs/123', notes)
        self.assertNotIn('unreviewed', notes)
        self.assertNotIn('human-reviewed', notes)
        self.assertNotIn('human scholarly approval', notes)
        self.assertEqual(self.proposal, original)


if __name__ == '__main__':
    unittest.main()