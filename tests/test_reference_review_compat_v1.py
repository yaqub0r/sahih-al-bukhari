import copy
import unittest
from scripts import review_job_v1 as j
from scripts import review_capture_compat_v1 as compat
from scripts import reference_comparison_indexed_v1 as indexed


class TransportCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.raw = j.encoded({'synthetic': 'Unicode 🧪 data'})
        self.marked = j.marker(self.raw)

    def test_exact_windows_conversion_preserves_original_hash(self):
        self.assertEqual(self.marked, compat.normalize_marked(self.marked.replace('\n','\r\n')))
        self.assertEqual(self.marked, compat.normalize_marked(self.marked))

    def test_mixed_newlines_rejected(self):
        with self.assertRaises(ValueError): compat.normalize_marked(self.marked.replace('\n','\r\n',1))

    def test_changed_payload_rejected(self):
        with self.assertRaises(ValueError): compat.normalize_marked(self.marked.replace('\n','\r\n').replace('Unicode','modified'))

    def test_changed_closing_marker_rejected(self):
        body = self.marked.replace('\n','\r\n')
        body = body.replace('END-BOUNDED-VIEW','END-BOUNDED-METADATA')
        with self.assertRaises(ValueError): compat.normalize_marked(body)


class IndexedComparisonTests(unittest.TestCase):
    def setUp(self):
        self.reference = 'Synthetic title\nI: Heading\n1. Reference text\n'
        self.source = {'units':[{'id':'synthetic-1','arabic':'AAA BBB'}]}
        self.candidate = {'status':'agent_complete','humanReview':'unreviewed',
                          'units':[{'id':'synthetic-1','arabic':'AAA BBB','english':'Synthetic translation'}]}
        self.review = dict(version=1,kind='private-indexed-reference-comparison-v1',inputSha256='a'*64,witnessId='synthetic',
            sourceUnitIds=['synthetic-1'],units=[['synthetic-1',[[0,7,'report-1','agreement',[],'Independent synthetic judgment']]]],
            findings=[],verdict='comparison-complete',limits=['Synthetic evidence only'])

    def validate(self):
        return indexed.validate(self.review,self.source,self.candidate,self.reference,input_sha256='a'*64,witness_id='synthetic')

    def test_unicode_offsets_are_codepoints(self):
        self.assertEqual([[0,1,'a'],[2,3,'🧪'],[4,5,'b']],indexed.word_spans('a 🧪 b'))

    def test_reference_index_reconstructs_exact_text(self):
        blocks=indexed.reference_blocks(self.reference)
        self.assertEqual(self.reference,''.join(self.reference[r['start']:r['end']]for r in blocks))

    def test_expansion_keeps_explicit_judgment(self):
        original=copy.deepcopy(self.review)
        expanded,result=self.validate()
        self.assertEqual(original,self.review)
        self.assertEqual('agreement',expanded['units'][0]['clauses'][0]['status'])
        self.assertEqual(1,result['comparedUnits'])

    def test_unknown_block_fails(self):
        self.review['units'][0][1][0][2]='report-999'
        with self.assertRaises(ValueError):self.validate()

    def test_difference_without_finding_fails(self):
        self.review['units'][0][1][0][3]='difference'
        with self.assertRaises(ValueError):self.validate()

    def test_gap_is_not_filled_by_expansion(self):
        self.review['units'][0][1][0][0]=1
        with self.assertRaises(ValueError):self.validate()

    def test_omission_and_material_hold_are_preserved(self):
        self.review['units'][0][1]=[[0,4,None,'reference-omission',[],'Synthetic omitted chain'],
                                 [4,7,'report-1','difference',['f1'],'Synthetic material difference']]
        self.review['findings']=[dict(id='f1',unitId='synthetic-1',start=4,end=7,severity='material',
            detail='Synthetic defect',arabicBasis='Synthetic source',recommendedAction='Independent adjudication')]
        expanded,result=self.validate()
        self.assertIsNone(expanded['units'][0]['clauses'][0]['referenceStart'])
        self.assertEqual(['f1'],result['materialFindingIds'])
        self.assertFalse(result['publicationAuthorized'])


class ArabicAdjudicationTests(unittest.TestCase):
    def setUp(self):
        from scripts import reference_adjudication_v1 as a
        self.a=a
        self.source={'units':[{'id':'synthetic-1','arabic':'AAA BBB'}]}
        self.candidate={'units':[{'id':'synthetic-1','english':'Synthetic text'}]}
        self.findings=[{'id':'f1','unitId':'synthetic-1'}]
        self.review=dict(version=1,kind='private-reference-adjudication-v1',inputSha256='a'*64,
            decisions=[dict(findingId='f1',disposition='retain-candidate',reason='Independent synthetic reason',
                sourceAnchors=[dict(unitId='synthetic-1',start=0,end=3,arabic='AAA')],patches=[],publicSummary=None)],
            verdict='adjudicated',limits=['Synthetic evidence only'])

    def validate(self):return self.a.validate(self.review,self.findings,self.source,self.candidate,input_sha256='a'*64)

    def test_retention_does_not_apply_or_publish(self):
        result=self.validate();self.assertFalse(result['candidateChanged']);self.assertFalse(result['publicationAuthorized'])

    def test_hold_cannot_be_labeled_adjudicated(self):
        self.review['decisions'][0]['disposition']='hold'
        with self.assertRaises(ValueError):self.validate()

    def test_literal_source_anchor_required(self):
        self.review['decisions'][0]['sourceAnchors'][0]['arabic']='wrong'
        with self.assertRaises(ValueError):self.validate()

    def test_correction_requires_exact_old_english(self):
        d=self.review['decisions'][0];d['disposition']='correct-candidate'
        d['patches']=[dict(unitId='synthetic-1',oldEnglishSha256='0'*64,newEnglish='Changed synthetic text',reason='Synthetic correction')]
        with self.assertRaises(ValueError):self.validate()
        import hashlib
        d['patches'][0]['oldEnglishSha256']=hashlib.sha256(b'Synthetic text').hexdigest()
        result=self.validate();self.assertEqual(1,len(result['proposedPatches']));self.assertFalse(result['candidateChanged'])


if __name__=='__main__':unittest.main()
