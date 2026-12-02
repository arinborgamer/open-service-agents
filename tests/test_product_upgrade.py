import base64
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import xml.etree.ElementTree as ET

from open_service_agents import artwork, exports, models, product_design, product_pack
from open_service_agents.image_setup import save_credentials
from tests import test_collaboration


class ProductUpgradeTests(unittest.TestCase):
    setUp=test_collaboration.CollaborationTests.setUp
    ready=test_collaboration.CollaborationTests.ready
    def structured(self):
        _,jid=self.ready();job=self.store.job(jid)
        for n,chapter in enumerate([v for k,v in job['artifacts'].items() if k.startswith('chapter_')],1):
            chapter['learning']={'outcome':f'Block scene {n} with a consistent camera axis.',
                'exercise':f'Draw three camera placements for scene {n}.',
                'steps':[f'Draw the scene {n} axis.','Place both cameras on one side.'],
                'checks':[f'Scene {n} eyelines match.'],'concepts':['Camera axis','Eyelines','Camera position']}
        return job

    def test_companions_use_distinct_actual_teaching_blocks(self):
        job=self.structured();pack=product_pack.companions(job)
        self.assertIn('Draw three camera placements for scene 2.',pack['workbook.md'])
        self.assertIn('Scene 3 eyelines match.',pack['checklist.md'])
        self.assertNotIn('What did I learn?',pack['workbook.md'])
        self.assertIn('Camera axis',pack['mindmap.svg'])
        self.assertIn('Draw three camera placements',' '.join(ET.fromstring(pack['mindmap.svg']).itertext()))
        self.assertEqual(len(json.loads(pack['learning-blocks.json'])),3)
        html=product_design.render_html(job,'workbook')
        self.assertIn('Draw three camera placements for scene 2.',html)

    def test_custom_identity_is_safe_and_reaches_html_pdf_and_maps(self):
        job=self.structured();job['brief']['design']={'palette':'forest','layout':'studio','accent':'#204b67','creator_label':'Frame & Field'}
        self.assertIn('--pd-accent:#204b67;',product_design.render_html(job))
        self.assertIn('Frame &amp; Field',product_design.render_html(job))
        self.assertIn('#204b67',product_pack.companions(job)['mindmap.svg'])
        self.assertTrue(product_design.render_pdf(job).startswith(b'%PDF'))
        with self.assertRaises(ValueError):product_design.validate({'accent':'#ffffff'})
        with self.assertRaises(ValueError):product_design.validate({'accent':'red; background:url(https://bad)'})

    def test_malformed_learning_blocks_are_rejected(self):
        with self.assertRaises(ValueError):
            models.artifact({'title':'Chapter','body':'Body','citations':['S1'],'learning':{'exercise':'Generic'}},{'S1'})

    def test_image_setup_preserves_payment_configuration_without_network(self):
        path=Path(self.temp.name)/'runtime.env';path.write_text('OSA_PAYMENT_MODE=test\nRAZORPAY_KEY_ID=keep-this\n')
        save_credentials(path,'a'*32,'token-test-value-not-a-secret-000000')
        text=path.read_text();self.assertIn('RAZORPAY_KEY_ID=keep-this',text);self.assertIn('OSA_PAYMENT_MODE=test',text)
        self.assertEqual(len(list((path.parent/'backups').glob('*.env'))),1)

    def test_no_artwork_request_when_credentials_missing(self):
        with patch.dict(os.environ,{},clear=True),patch.object(artwork,'_generate') as generate:
            with self.assertRaisesRegex(ValueError,'Set Up Artwork'):
                artwork.enqueue(self.store,{'job_id':'no','prompt':'A cover','reviewed':True})
            generate.assert_not_called()

    def test_artwork_lease_attaches_to_exact_unapproved_edition_only(self):
        _,jid=self.ready()
        env={'OSA_CLOUDFLARE_ACCOUNT_ID':'a'*32,'OSA_CLOUDFLARE_API_TOKEN':'test-key-not-a-secret'}
        image=base64.b64encode(b'test-image-bytes').decode()
        with patch.dict(os.environ,env),patch.object(artwork,'_generate',return_value=image) as generate:
            task=artwork.enqueue(self.store,{'job_id':jid,'prompt':'Camera axis illustration','reviewed':True})
            self.assertEqual(artwork.run_one(self.store),task['id'])
            self.assertEqual(artwork.status(self.store)['tasks'][0]['state'],'ready')
            job=self.store.job(jid);self.assertEqual(job['artifacts']['cover_art']['image'],image)
            second=artwork.enqueue(self.store,{'job_id':jid,'prompt':'A different view','reviewed':True})
            chapter=job['artifacts']['chapter_1'];self.store.edit_artifact(jid,'chapter_1',{**chapter,'body':'Changed while the image was queued.'})
            artwork.run_one(self.store)
            self.assertEqual(artwork.status(self.store)['tasks'][0]['state'],'failed')
            self.assertEqual(self.store.job(jid)['artifacts']['cover_art']['image'],image)
            self.assertEqual(generate.call_count,1)

    def test_approved_delivery_files_stay_identical_after_renderer_changes(self):
        from open_service_agents import collaboration
        snap,jid=self.ready()
        collaboration.approve(self.store,self.p['id'],{'version':snap['version'],'job_id':jid,
            'digest':snap['draft']['digest'],'note':'Reviewed the fixture files.'})
        original=self.store.product_bundle(jid)
        with patch('open_service_agents.exports.bundle',side_effect=AssertionError('Renderer must not run')):
            self.assertEqual(self.store.product_bundle(jid),original)
            with zipfile.ZipFile(io.BytesIO(original)) as archive:
                if 'product.pdf' in archive.namelist():self.assertEqual(self.store.product_pdf(jid),archive.read('product.pdf'))
            dest=Path(self.temp.name)/'approved-cli';exports.export_job(self.store,jid,dest)
            self.assertEqual((dest/'product.zip').read_bytes(),original)
            with zipfile.ZipFile(io.BytesIO(original)) as archive:
                self.assertEqual((dest/'product.html').read_bytes(),archive.read('product.html'))
                if 'product.pdf' in archive.namelist():
                    with patch('open_service_agents.exports.pdf_bytes',side_effect=AssertionError('PDF renderer must not run')):
                        exports.pdf_export(self.store,jid,dest/'direct.pdf')
                    self.assertEqual((dest/'direct.pdf').read_bytes(),archive.read('product.pdf'))

    def test_hosted_writer_requires_private_connection_and_uses_documented_json_mode(self):
        from open_service_agents.providers import Cloudflare
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaisesRegex(ValueError,'Set Up Artwork'):Cloudflare()
        job=self.structured();expected=job['artifacts']['chapter_1']
        with patch.dict(os.environ,{'OSA_CLOUDFLARE_ACCOUNT_ID':'a'*32,'OSA_CLOUDFLARE_API_TOKEN':'mock-token'}),patch(
                'open_service_agents.providers.request_json',return_value={'success':True,'result':{'response':expected}}) as request:
            actual=Cloudflare().generate('chapter_1','Write the chapter',{'brief':job['brief']})
        self.assertEqual(actual,expected)
        self.assertEqual(request.call_args.args[1]['response_format']['type'],'json_schema')
        self.assertIn('learning',request.call_args.args[1]['response_format']['json_schema']['required'])

    def test_actual_sales_preview_uses_identity_without_saving_or_publishing(self):
        from open_service_agents import collaboration,payments,storefront
        snap,jid=self.ready();collaboration.approve(self.store,self.p['id'],{'version':snap['version'],
            'job_id':jid,'digest':snap['draft']['digest'],'note':'Reviewed fixture'})
        payments.approve_product(self.store,jid,'preview-product',1000)
        result=storefront.editor_preview(self.store,{'product_id':'preview-product','headline':'A distinct creator product',
            'blocks':[{'heading':'Specific lesson','body':'Camera axis and eyelines.'}]})
        self.assertIn('theme-',result['html']);self.assertIn('Private editor preview',result['html'])
        self.assertIn('Try a sample',result['sample_html'])
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM storefronts').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM visits').fetchone()[0],0)


if __name__=='__main__':unittest.main()
