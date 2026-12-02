import copy
import io
import unittest
import zipfile

from open_service_agents import exports, product_design, quality
from open_service_agents.creator_layout import prose


def sample(niche='photography'):
    brief={'topic':niche+' creator guide','audience':niche+' fans','problem':'Complete one useful project.',
           'format':'workbook','chapter_count':3,'design':{'palette':'ocean','layout':'creator'},
           'sources':[{'id':'S1','title':'Original fixture notes','url':'https://example.com/notes','text':'Original fixture method.','rights':'owned'}]}
    artifacts={f'chapter_{i}':{'title':f'{niche} section {i}',
        'body':f'A practical {niche} section.\n\n### Hypothetical worked example\nA completed fictional project.\n\n### Worksheet\n- **Project:** [Your project]\n- Owner: ____\n\n### Review\nCheck the finished project against the brief. [S1]',
        'citations':['S1'],'learning':{'outcome':'One completed project.','exercise':'Complete the actual project worksheet.',
            'steps':['Name the project and its owner.'],'checks':['The worksheet names a project and owner.'],'concepts':['Project planning']}}
        for i in range(1,4)}
    return {'id':'original-fixture','state':'ready','provider':'ollama','brief':brief,'artifacts':artifacts}


class CreatorLayoutTests(unittest.TestCase):
    def test_multiple_niches_keep_their_actual_topic_audience_and_tools(self):
        for niche in ('gaming','food','fitness','music','photography','fashion','travel','comedy','business'):
            with self.subTest(niche=niche):
                job=sample(niche)
                document=product_design.render_html(job)
                self.assertIn(niche+' fans',document)
                self.assertIn(niche+' section 3',document)
                self.assertIn('reader-fields',document)
                self.assertIn('Your project',document)
                self.assertNotIn('educational creator',document)
                self.assertEqual(job,sample(niche))

    def test_new_default_layout_and_legacy_saved_identity_remain_distinct(self):
        self.assertEqual(product_design.NEW_DEFAULT['layout'],'creator')
        self.assertEqual(product_design.resolve({'palette':'auto'})['layout'],'editorial')
        job=sample();job['brief']['design']['layout']='editorial'
        self.assertIn('layout-editorial',product_design.render_html(job))
        self.assertNotIn('<div class="reader-fields">',product_design.render_html(job))

    def test_fields_and_code_are_escaped_without_losing_citations(self):
        document=prose('### Worksheet\n- **<img src=x onerror=bad>:** [Your <script>title</script>]\n\n```html\n<script>bad()</script>\n```\nClaim [S1].')
        self.assertNotIn('<script>',document)
        self.assertNotIn('<img ',document)
        self.assertIn('&lt;script&gt;',document)
        self.assertIn('Claim [S1]',document)
        self.assertIn('<pre><code>',document)

    def test_bundle_has_readable_workbook_and_pdf_without_mutating_the_job(self):
        job=sample();original=copy.deepcopy(job)
        with zipfile.ZipFile(io.BytesIO(exports.bundle(job))) as archive:
            self.assertIn(b'Your project',archive.read('workbook.html'))
            self.assertIn(b'reader-fields',archive.read('product.html'))
            if exports.pdf_available():
                self.assertTrue(archive.read('product.pdf').startswith(b'%PDF'))
                self.assertTrue(archive.read('workbook.pdf').startswith(b'%PDF'))
        self.assertEqual(job,original)

    def test_reader_blanks_are_not_editorial_placeholders_but_missing_copy_is(self):
        job=sample();job['artifacts']['chapter_1']['body']+='\n- Location: [Your location]'
        self.assertFalse(any('unfinished placeholder' in f['message'] for f in quality.report(job)['findings']))
        job['artifacts']['chapter_1']['body']+='\n[insert creator story]'
        self.assertTrue(any('unfinished placeholder' in f['message'] for f in quality.report(job)['findings']))

    def test_repeated_prose_and_unknown_body_sources_are_reviewed(self):
        job=sample();paragraph=' '.join('Original explanatory sentence about planning a useful project with a concrete audience.' for _ in range(4))
        for section in job['artifacts'].values():section['body']=paragraph+'\n\n'+section['body']
        job['artifacts']['chapter_3']['body']+='\nAn unsupported reference [S99].'
        messages=[f['message'] for f in quality.report(job)['findings']]
        self.assertTrue(any('paragraph repeats' in m for m in messages))
        self.assertTrue(any('absent from the supplied evidence' in m for m in messages))

    def test_source_like_product_names_and_literal_code_are_not_citation_findings(self):
        job=sample();job['artifacts']['chapter_1']['body']+='\nCamera S99 setup.\n\n```\nExample array [S99]\n```'
        self.assertFalse(any('absent from the supplied evidence' in f['message'] for f in quality.report(job)['findings']))

    @unittest.skipUnless(exports.pdf_available(),'Optional PDF dependency absent')
    def test_long_tracker_prefix_does_not_create_an_unsplittable_pdf_row(self):
        job=sample();job['artifacts']['chapter_1']['body']+='\n- Row '+('9'*3000)+' - Task: [Your task] | Owner: [Name the owner]'
        self.assertTrue(exports.pdf_bytes(job).startswith(b'%PDF'))
