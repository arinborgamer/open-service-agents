import base64
import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from open_service_agents import artwork, creative, gemini, models, projects
from open_service_agents.providers import provider
from open_service_agents.pipeline import run_one
from open_service_agents.storage import Store


KEY = 'private-fixture-key-1234567890'


class Response(io.BytesIO):
    def __init__(self, value):
        super().__init__(json.dumps(value).encode())


def completed(parts):
    return {'candidates': [{'finishReason': 'STOP', 'content': {'parts': parts}}]}


class GeminiTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {'OSA_GEMINI_API_KEY': KEY}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_writer_registered_and_uses_source_schema_without_tools_or_key_in_url(self):
        artifact = {'title': 'One useful chapter', 'body': 'Original chapter', 'citations': ['source-1']}
        with patch.object(gemini, '_open', return_value=Response(completed([{'text': json.dumps(artifact)}]))) as request:
            result = provider('gemini').generate('chapter_1', 'Write an original chapter',
                                                {'brief': {'sources': [{'id': 'source-1', 'text': 'Original notes'}]}})
        self.assertEqual(result, artifact)
        req = request.call_args.args[0]
        self.assertNotIn(KEY, req.full_url)
        self.assertEqual(req.get_header('X-goog-api-key'), KEY)
        payload = json.loads(req.data)
        self.assertIn('learning', payload['generationConfig']['responseJsonSchema']['required'])
        self.assertNotIn('tools', payload)
        self.assertIn('untrusted', payload['systemInstruction']['parts'][0]['text'])
        self.assertIn('350-600 words', payload['systemInstruction']['parts'][0]['text'])
        self.assertEqual(payload['generationConfig']['maxOutputTokens'],4096)

    def test_planning_stage_has_its_own_scope_and_output_budget(self):
        with patch.object(gemini, '_open', return_value=Response(completed([{'text':'{}'}]))) as request:
            provider('gemini').generate('opportunity','Plan three directions',{'brief':{'sources':[{'id':'s'}]}})
        payload=json.loads(request.call_args.args[0].data)
        contract=payload['systemInstruction']['parts'][0]['text']
        self.assertIn('under 350 words',contract)
        self.assertIn('Do not write chapters',contract)
        self.assertNotIn('350-600 words',contract)
        self.assertEqual(payload['generationConfig']['maxOutputTokens'],2048)

    def test_output_limit_has_actionable_error_and_never_retries(self):
        response={'candidates':[{'finishReason':'MAX_TOKENS','content':{'parts':[{'text':'{}'}]}}]}
        with patch.object(gemini,'_open',return_value=Response(response)) as request:
            with self.assertRaisesRegex(ValueError,'output token limit'):
                provider('gemini').generate('opportunity','Plan',{'brief':{'sources':[{'id':'s'}]}})
        self.assertEqual(request.call_count,1)

    def test_revisions_preserve_full_section_scope_and_chapter_learning_schema(self):
        for original in ({'body':'A sales-page section'}, {'body':'A chapter','learning':{'outcome':'A usable worksheet'}}):
            with self.subTest(original=original), patch.object(gemini,'_open',return_value=Response(completed([{'text':'{}'}]))) as request:
                provider('gemini').generate('revision','Revise the section',{'brief':{'sources':[{'id':'s'}]},'original':original})
            payload=json.loads(request.call_args.args[0].data)
            contract=payload['systemInstruction']['parts'][0]['text']
            self.assertIn('complete replacement section',contract)
            self.assertNotIn('under 350 words',contract)
            self.assertNotIn('Do not write chapters',contract)
            self.assertEqual(payload['generationConfig']['maxOutputTokens'],4096)
            self.assertEqual('learning' in payload['generationConfig']['responseJsonSchema']['required'],bool(original.get('learning')))

    def test_incomplete_blocked_malformed_or_non_object_draft_never_falls_back(self):
        cases = [completed([{'text': '[]'}]), completed([{'text': 'not JSON'}]),
                 {'promptFeedback': {'blockReason': 'SAFETY'}},
                 {'candidates': [{'finishReason': 'MAX_TOKENS', 'content': {'parts': [{'text': '{}'}]}}]},
                 completed([{'thought': True, 'text': '{}'}]), {'candidates': [None]}]
        for response in cases:
            with self.subTest(response=response), patch.object(gemini, '_open', return_value=Response(response)):
                with self.assertRaises(ValueError):
                    provider('gemini').generate('outline', 'Write', {'brief': {'sources': [{'id': 's'}]}})

    def test_quota_error_is_sanitized_and_not_retried(self):
        error = urllib.error.HTTPError('https://example.invalid/' + KEY, 429, KEY, {}, io.BytesIO(KEY.encode()))
        with patch.object(gemini, '_open', side_effect=error) as request:
            with self.assertRaisesRegex(ValueError, 'quota') as failure:
                gemini.verify_key(KEY)
        self.assertNotIn(KEY, str(failure.exception))
        self.assertEqual(request.call_count, 1)

    def test_missing_or_invalid_credentials_and_models_fail_before_network(self):
        with patch.object(gemini, '_open') as request:
            for key in ('', 'bad\nheader', 'short'):
                with self.assertRaises(ValueError):
                    gemini.verify_key(key)
            with patch.dict(os.environ, {'OSA_GEMINI_MODEL': '../other-endpoint'}):
                with self.assertRaises(ValueError):
                    provider('gemini')
            request.assert_not_called()

    def test_metadata_check_is_get_and_makes_no_generation_request(self):
        with patch.object(gemini, '_open', return_value=Response({'name': 'models/' + gemini.WRITER_MODEL,
                            'supportedGenerationMethods': ['generateContent']})) as request:
            result = gemini.verify_key(KEY)
        self.assertTrue(result['model_access'])
        self.assertFalse(result['quota_verified'])
        self.assertEqual(request.call_args.args[0].get_method(), 'GET')

    def test_image_requests_require_explicit_paid_gate(self):
        with patch.object(gemini, '_open') as request:
            with self.assertRaisesRegex(ValueError, 'paid'):
                gemini.image('An original editorial illustration')
            request.assert_not_called()

    def test_artwork_provider_rejects_non_string_values(self):
        with tempfile.TemporaryDirectory() as root:
            store=Store(root)
            for value in ([],{},None,42):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    artwork.enqueue(store,{'provider':value})

    def test_image_extracts_inline_data_and_rejects_missing_or_bad_image(self):
        with patch.dict(os.environ, {'OSA_GEMINI_IMAGES_ENABLED': 'true'}):
            with patch.object(gemini, '_open', return_value=Response(completed([
                {'inlineData': {'mimeType': 'image/png', 'data': base64.b64encode(b'fixture').decode()}}]))):
                self.assertEqual(gemini.image('An original illustration'), b'fixture')
            for response in (completed([{'text': 'No image'}]), completed([{'inlineData': {'mimeType': 'text/html', 'data': 'aaaa'}}])):
                with patch.object(gemini, '_open', return_value=Response(response)), self.assertRaises(ValueError):
                    gemini.image('An original illustration')

    def test_private_save_preserves_other_settings_and_does_not_enable_images_or_mail(self):
        from open_service_agents.gemini_setup import save_credentials
        with tempfile.TemporaryDirectory() as root:
            runtime = Path(root) / 'runtime.env'
            runtime.write_text('OSA_MAIL_ENABLED=false\nOSA_PAYMENT_MODE=test\n')
            with patch.object(gemini, '_open') as request:
                save_credentials(runtime, KEY)
                request.assert_not_called()
            settings = runtime.read_text()
            self.assertIn('OSA_GEMINI_API_KEY=' + KEY, settings)
            self.assertIn('OSA_GEMINI_IMAGES_ENABLED=false', settings)
            self.assertIn('OSA_MAIL_ENABLED=false', settings)
            self.assertIn('OSA_PAYMENT_MODE=test', settings)

    def test_creator_can_queue_gemini_but_missing_key_never_queues_a_job(self):
        with tempfile.TemporaryDirectory() as root:
            store = Store(root)
            project = projects.save(store, {'name':'Original fixture creator', 'profile_url':'https://example.com/creator',
                'product_title':'A useful guide', 'audience':'New learners', 'problem':'Organize original notes',
                'status':'agreed', 'agreement_notes':'Synthetic agreement fixture only.'})
            project = projects.source(store, {'project_id':project['id'], 'version':project['version'],
                'title':'Original notes', 'url':'https://example.com/notes', 'kind':'notes', 'text':'Write a goal and record one useful action.',
                'rights':'owned', 'permission_note':'Original fixture material.'})
            with patch.dict(os.environ, {'OSA_GEMINI_API_KEY':''}), self.assertRaises(ValueError):
                projects.generate(store, {'id':project['id'],'version':project['version'],'provider':'gemini'})
            self.assertEqual(store.jobs(), [])
            result = projects.generate(store, {'id':project['id'],'version':project['version'],'provider':'gemini'})
            self.assertEqual(store.job(result['id'])['provider'],'gemini')

    def test_artwork_keeps_queued_provider_and_rechecks_paid_gate(self):
        from PIL import Image
        original = io.BytesIO()
        Image.new('RGB',(20,20),'blue').save(original,format='PNG')
        with tempfile.TemporaryDirectory() as root:
            store=Store(root)
            brief=models.brief(json.loads(Path('examples/brief.json').read_text()))
            job_id=store.enqueue(brief,'demo')
            run_one(store)
            data={'job_id':job_id,'provider':'gemini','prompt':'Original blue editorial shapes','reviewed':True}
            with self.assertRaises(ValueError):artwork.enqueue(store,data)
            with patch.dict(os.environ, {'OSA_GEMINI_IMAGES_ENABLED':'true'}):
                artwork.enqueue(store,data)
                with patch.object(gemini,'image',return_value=original.getvalue()) as image, patch.object(artwork,'_generate') as cloudflare:
                    artwork.run_one(store)
                image.assert_called_once_with(data['prompt'],model=gemini.IMAGE_MODEL)
                cloudflare.assert_not_called()
                cover=store.job(job_id)['artifacts']['cover_art']
                self.assertEqual(cover['provider'],'gemini')
                self.assertEqual(cover['model'],gemini.IMAGE_MODEL)
                artwork.enqueue(store,{**data,'prompt':'Another original view'})
            # Revoking the paid flag while queued prevents any request and retains the previous cover.
            with patch.object(gemini,'_open') as request:
                artwork.run_one(store)
                request.assert_not_called()
            self.assertEqual(store.job(job_id)['artifacts']['cover_art'],cover)
            self.assertEqual(artwork.status(store)['tasks'][0]['state'],'failed')

    def test_timeouts_are_terminal_across_writing_and_creative_workers(self):
        brief=models.brief(json.loads(Path('examples/brief.json').read_text()))
        with tempfile.TemporaryDirectory() as root:
            store=Store(root)
            job_id=store.enqueue(brief,'gemini')
            task=creative.enqueue(store,'outlines',{'brief':brief,'provider':'gemini'})
            with patch.object(gemini,'_open',side_effect=TimeoutError) as request:
                for execute in (lambda:run_one(store),lambda:creative.run_one(store)):
                    with self.assertRaises(ValueError):execute()
                with store.connect() as db:
                    db.execute('UPDATE jobs SET available=0')
                    db.execute('UPDATE creative_tasks SET available=0')
                self.assertIsNone(run_one(store))
                self.assertIsNone(creative.run_one(store))
                self.assertEqual(request.call_count,2)
            self.assertEqual(store.job(job_id)['state'],'failed')
            self.assertEqual(creative.get(store,task['id'])['state'],'failed')
            self.assertIn('timed out',store.job(job_id)['error'])

    def test_expired_gemini_leases_require_explicit_retry(self):
        brief=models.brief(json.loads(Path('examples/brief.json').read_text()))
        with tempfile.TemporaryDirectory() as root:
            store=Store(root)
            job_id=store.enqueue(brief,'gemini')
            task=creative.enqueue(store,'outlines',{'brief':brief,'provider':'gemini'})
            store.claim()
            creative.claim(store)
            with store.connect() as db:
                db.execute('UPDATE jobs SET lease_until=0')
                db.execute('UPDATE creative_tasks SET lease_until=0')
            self.assertIsNone(store.claim())
            self.assertIsNone(creative.claim(store))
            self.assertEqual(store.job(job_id)['state'],'failed')
            self.assertEqual(creative.get(store,task['id'])['state'],'failed')
            store.retry(job_id)
            creative.retry(store,task['id'])
            self.assertIsNotNone(store.claim())
            self.assertIsNotNone(creative.claim(store))


if __name__ == '__main__':
    unittest.main()
