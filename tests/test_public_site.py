import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from urllib.parse import unquote,urlsplit
import re

from open_service_agents.public_site_preview import ROUTES, make_server


class PublicSiteBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)/'site';cls.root.mkdir()
        (cls.root/'index.html').write_text('<h1>Public example</h1>',encoding='utf-8')
        (cls.root/'.env').write_text('PRIVATE_FIXTURE_DO_NOT_SERVE',encoding='utf-8')
        (cls.root/'business-draft.json').write_text('{"private_draft":true}',encoding='utf-8')
        cls.server=make_server(cls.root,0);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.origin='http://127.0.0.1:'+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(3);cls.temp.cleanup()

    def test_private_files_and_operator_routes_are_not_served(self):
        for path in ('/.env','/business-draft.json','/studio','/v1/jobs','/pricing','/pricing.html','/../.env','/%2e%2e/.env','/%252e%252e/.env','/assets/../.env'):
            with self.subTest(path=path),self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(self.origin+path)
            self.assertEqual(error.exception.code,404)
            self.assertNotIn(b'PRIVATE_FIXTURE',error.exception.read())

    def test_security_headers_and_loopback_binding(self):
        self.assertEqual(self.server.server_address[0],'127.0.0.1')
        with urllib.request.urlopen(self.origin) as response:
            self.assertIn(b'Public example',response.read())
            self.assertIn("connect-src 'none'",response.headers['Content-Security-Policy'])
            self.assertIn("frame-ancestors 'none'",response.headers['Content-Security-Policy'])
            self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff')
            self.assertEqual(response.headers['Referrer-Policy'],'no-referrer')

    def test_no_submissions_and_head_has_no_body(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(urllib.request.Request(self.origin,data=b'input',method='POST'))
        self.assertEqual(error.exception.code,405)
        with urllib.request.urlopen(urllib.request.Request(self.origin,method='HEAD')) as response:
            self.assertEqual(response.read(),b'')
            self.assertGreater(int(response.headers['Content-Length']),0)

    def test_foreign_host_is_rejected_for_dns_rebinding_protection(self):
        for method in ('GET','HEAD','POST'):
            request=urllib.request.Request(self.origin,headers={'Host':'attacker.example'},method=method)
            with self.subTest(method=method),self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request)
            self.assertEqual(error.exception.code,403)


class BusinessDraftTests(unittest.TestCase):
    def test_missing_details_block_readiness_and_copy_is_escaped(self):
        path=Path(__file__).resolve().parents[1]/'scripts/build_public_site_pages.py'
        spec=importlib.util.spec_from_file_location('build_site_pages',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'public-site';root.mkdir()
            data={'brand':'sW1TE','support_email':'','refund_policy':'','details_confirmed':False}
            (root/'business-draft.json').write_text(json.dumps(data),encoding='utf-8')
            result=module.build(root)
            self.assertFalse(result['business_details_ready'])
            page=(root/'business.html').read_text(encoding='utf-8')
            self.assertNotIn('<script>',page)
            self.assertNotIn('fixture',page)
            self.assertIn('sW1TE',page)
            self.assertIn('confirmation',page)

    def test_confirmed_details_render_a_safe_contact_link_without_publishing(self):
        path=Path(__file__).resolve().parents[1]/'scripts/build_public_site_pages.py'
        spec=importlib.util.spec_from_file_location('build_site_pages',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'public-site';root.mkdir()
            (root/'index.html').write_text('<p id="contact-copy">pending</p><a id="contact-link" hidden>Contact</a><p id="contact-pending">pending</p>',encoding='utf-8')
            data={'brand':'Original fixture','support_email':'fixture@example.com','refund_policy':'Fixture policy only.','details_confirmed':True}
            (root/'business-draft.json').write_text(json.dumps(data),encoding='utf-8')
            result=module.build(root)
            self.assertTrue(result['business_details_ready'])
            self.assertFalse(result['published'])
            self.assertIn('href="mailto:fixture@example.com"',(root/'index.html').read_text(encoding='utf-8'))
            self.assertFalse((root/'pricing.html').exists())
            self.assertNotIn('/pricing',ROUTES)
            self.assertNotIn('/pricing.html',ROUTES)
            for mailbox in ('support?bcc=other@example.com','support#team@example.com','support%25team@example.com'):
                data['support_email']=mailbox
                (root/'business-draft.json').write_text(json.dumps(data),encoding='utf-8')
                module.build(root)
                page=(root/'index.html').read_text(encoding='utf-8')
                url=re.search(r'href="(mailto:[^"]+)"',page)[1]
                parsed=urlsplit(url)
                self.assertEqual(parsed.query,'')
                self.assertEqual(parsed.fragment,'')
                self.assertEqual(unquote(parsed.path),mailbox)
