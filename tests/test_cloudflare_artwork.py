import base64
import io
import json
import os
import tempfile
import unittest
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from unittest.mock import patch

from PIL import Image

from open_service_agents import artwork
from open_service_agents import models
from open_service_agents.pipeline import run_one
from open_service_agents.storage import Store
from pathlib import Path


class Response(io.BytesIO):
    def __init__(self, body, mime):
        super().__init__(body)
        self.headers=Message()
        self.headers['Content-Type']=mime


class CloudflareArtworkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=Store(self.temp.name)
        env=patch.dict(os.environ,{'OSA_CLOUDFLARE_ACCOUNT_ID':'a'*32,
            'OSA_CLOUDFLARE_API_TOKEN':'private-test-token-not-a-real-secret'},clear=True)
        env.start()
        self.addCleanup(env.stop)

    def png(self,size):
        out=io.BytesIO()
        Image.new('RGB',size,'blue').save(out,format='PNG')
        return out.getvalue()

    def dimensions(self,image):
        with Image.open(io.BytesIO(base64.b64decode(image))) as decoded:
            return decoded.size

    def test_supported_payload_forces_four_steps_and_caps_saved_square_image(self):
        with patch.object(artwork.urllib.request,'urlopen',return_value=Response(self.png((1024,1024)),'image/png')) as send:
            result=artwork._generate('An original geometric cover')
        request=send.call_args.args[0]
        payload=json.loads(request.data)
        self.assertEqual(payload['steps'],4)
        # Width/height are not supported by the published provider schema.
        self.assertEqual(set(payload),{'prompt','steps'})
        self.assertTrue(request.full_url.endswith('@cf/black-forest-labs/flux-1-schnell'))
        self.assertEqual(self.dimensions(result),(768,768))

    def test_portrait_is_bounded_without_upscaling_or_cropping(self):
        for source, expected in [((1536,2048),(768,1024)),((2048,1024),(768,384)),((320,480),(320,480))]:
            response=json.dumps({'success':True,'result':{'image':base64.b64encode(self.png(source)).decode()}}).encode()
            with self.subTest(source=source),patch.object(artwork.urllib.request,'urlopen',return_value=Response(response,'application/json')):
                self.assertEqual(self.dimensions(artwork._generate('Original shape study')),expected)

    def test_cached_identical_prompt_uses_no_second_request_or_daily_attempt(self):
        with patch.object(artwork,'_generate',return_value='canonical-fixture') as send:
            first=artwork._cloudflare_image(self.store,'Original cover direction')
            reopened=Store(self.temp.name)
            second=artwork._cloudflare_image(reopened,'Original cover direction')
        self.assertEqual(first,second)
        self.assertEqual(send.call_count,1)
        status=artwork.status(self.store)
        self.assertEqual(status['primary_provider'],'cloudflare')
        self.assertEqual(status['cloudflare_budget']['attempts_today'],1)

    def test_failed_or_timed_out_request_is_counted_and_never_retried(self):
        with patch.object(artwork,'_generate',side_effect=TimeoutError) as send:
            with self.assertRaises(TimeoutError):artwork._cloudflare_image(self.store,'A new illustration')
        self.assertEqual(send.call_count,1)
        self.assertEqual(artwork.status(self.store)['cloudflare_budget']['attempts_today'],1)

    def test_concurrent_reservations_cannot_exceed_daily_request_limit(self):
        with patch.object(artwork,'DAILY_ATTEMPT_LIMIT',3),patch.object(artwork,'_generate',return_value='fixture') as send:
            def attempt(index):
                try:
                    artwork._cloudflare_image(self.store,'Distinct direction '+str(index))
                    return True
                except artwork.ArtworkBudgetError:
                    return False
            with ThreadPoolExecutor(max_workers=8) as pool:
                results=list(pool.map(attempt,range(10)))
            self.assertEqual(sum(results),3)
            self.assertEqual(send.call_count,3)
            self.assertEqual(artwork.status(self.store)['cloudflare_budget']['attempts_today'],3)

    def test_provider_429_pauses_new_requests_but_cached_images_remain_usable(self):
        with patch.object(artwork,'_generate',return_value='fixture'):
            artwork._cloudflare_image(self.store,'Cached direction')
        error=urllib.error.HTTPError('https://api.cloudflare.com',429,'quota',{},None)
        with patch.object(artwork,'_generate',side_effect=error) as send:
            with self.assertRaises(artwork.ArtworkBudgetError):artwork._cloudflare_image(self.store,'New direction')
            with self.assertRaises(artwork.ArtworkBudgetError):artwork._cloudflare_image(self.store,'Another direction')
            self.assertEqual(artwork._cloudflare_image(self.store,'Cached direction'),'fixture')
            self.assertEqual(send.call_count,1)
        self.assertTrue(artwork.status(self.store)['cloudflare_budget']['paused'])

    def test_cache_is_separated_by_account_and_new_utc_day_resets_attempts(self):
        with patch.object(artwork,'_generate',return_value='fixture') as send:
            artwork._cloudflare_image(self.store,'Direction')
            with patch.dict(os.environ,{'OSA_CLOUDFLARE_ACCOUNT_ID':'b'*32}):
                artwork._cloudflare_image(self.store,'Direction')
            with patch.object(artwork.time,'time',return_value=1893456000):
                artwork._cloudflare_image(self.store,'New day direction')
                self.assertEqual(artwork.status(self.store)['cloudflare_budget']['attempts_today'],1)
        self.assertEqual(send.call_count,3)

    def test_two_editable_jobs_reuse_image_through_the_normal_queue(self):
        brief=models.brief(json.loads(Path('examples/brief.json').read_text()))
        jobs=[self.store.enqueue(brief,'demo') for _ in range(2)]
        for _ in jobs:run_one(self.store)
        image=base64.b64encode(self.png((20,20))).decode()
        with patch.object(artwork,'_generate',return_value=image) as send:
            for job_id in jobs:
                task=artwork.enqueue(self.store,{'job_id':job_id,'prompt':'Same original art direction','reviewed':True})
                self.assertEqual(artwork.run_one(self.store),task['id'])
                self.assertEqual(self.store.job(job_id)['artifacts']['cover_art']['image'],image)
        self.assertEqual(send.call_count,1)
        self.assertEqual(artwork.status(self.store)['cloudflare_budget']['attempts_today'],1)


if __name__=='__main__':
    unittest.main()
