import io
import json
import tempfile
import unittest
from unittest.mock import patch
import builtins
import zipfile
from copy import deepcopy

from open_service_agents import exports, models, projects, product_design
from open_service_agents.pipeline import run_one
from open_service_agents.storage import Store


class CreatorDesignTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(self.temp.name)
        self.project = projects.save(self.store, {'name':'Original studio','profile_url':'https://example.com/original',
            'product_title':'A useful field guide','audience':'Independent makers','problem':'Plan one useful project',
            'agreement_notes':'QA agreement reference','status':'agreed',
            'design':{'palette':'ocean','layout':'editorial'}})
        self.project = projects.source(self.store, {'project_id':self.project['id'],'version':self.project['version'],
            'title':'Original notes','url':'https://example.com/notes','text':'Choose a small goal, keep a log and review the result.',
            'rights':'owned','kind':'notes'})

    def ready(self):
        jid = projects.generate(self.store, {'id':self.project['id'],'version':self.project['version'],'provider':'demo'})['id']
        run_one(self.store)
        return self.store.job(jid)

    def test_design_is_frozen_into_edition_and_changes_invalidate_approval(self):
        job = self.ready()
        self.assertEqual(job['brief']['design']['palette'], 'ocean')
        current = projects.get(self.store, self.project['id'])
        current = projects.save(self.store, {**current, 'approval_notes':'Reviewed old files'})
        changed = projects.save(self.store, {**current,'design':{'palette':'clay','layout':'field-notes'}})
        self.assertIsNone(changed['job_id'])
        self.assertEqual(changed['approval_notes'], '')
        self.assertEqual(self.store.job(job['id'])['brief']['design']['palette'], 'ocean')

    def test_css_payload_and_unsupported_design_are_rejected(self):
        for bad in [{'palette':'red;}</style><script>bad</script>','layout':'editorial'}, {'palette':'ocean','layout':'unknown'}]:
            with self.assertRaises(ValueError):
                models.brief({**self.ready()['brief'], 'design':bad})

    def test_different_palettes_reach_portable_html_map_and_pdf(self):
        job = self.ready()
        archive = zipfile.ZipFile(io.BytesIO(exports.bundle(job)))
        self.assertIn('workbook.html', archive.namelist())
        self.assertIn('design.json', archive.namelist())
        self.assertIn(b'theme-ocean', archive.read('product.html'))
        self.assertIn(b'#135f92', archive.read('mindmap.svg'))
        self.assertIn('fonts/Manrope-Regular.ttf', archive.namelist())
        self.assertIn('fonts/Manrope-OFL.txt', archive.namelist())
        other = deepcopy(job)
        other['brief']['design']['palette'] = 'clay'
        second = zipfile.ZipFile(io.BytesIO(exports.bundle(other)))
        self.assertIn(b'theme-clay', second.read('product.html'))
        self.assertNotEqual(archive.read('product.html'), second.read('product.html'))
        if exports.pdf_available():
            self.assertTrue(archive.read('product.pdf').startswith(b'%PDF-'))
            self.assertNotEqual(archive.read('product.pdf'), second.read('product.pdf'))
        else:
            self.assertNotIn('product.pdf',archive.namelist())

    def test_automatic_palette_is_stable_and_all_palettes_have_readable_text(self):
        self.assertEqual(product_design.resolve({'palette':'auto'},'creator-a'), product_design.resolve({'palette':'auto'},'creator-a'))
        for palette in product_design.PALETTES.values():
            self.assertGreaterEqual(product_design.contrast(palette['ink'], palette['paper']), 4.5)
            self.assertGreaterEqual(product_design.contrast('#ffffff', palette['accent']), 4.5)

    def test_legacy_brief_keeps_legacy_export_and_no_theme_is_invented(self):
        job = self.ready()
        job['brief'].pop('design')
        archive = zipfile.ZipFile(io.BytesIO(exports.bundle(job)))
        self.assertNotIn('design.json', archive.namelist())
        self.assertNotIn(b'theme-ocean', archive.read('product.html'))

    def test_optional_pdf_dependency_has_actionable_error_for_themed_editions(self):
        job=self.ready()
        original_import=builtins.__import__
        def without_pdf(name,*args,**kwargs):
            if name.startswith('reportlab'):raise ImportError('PDF support absent')
            return original_import(name,*args,**kwargs)
        with patch('builtins.__import__',side_effect=without_pdf):
            with self.assertRaisesRegex(ValueError,'Install PDF support'):
                exports.pdf_bytes(job)
