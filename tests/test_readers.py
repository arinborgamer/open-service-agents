import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from open_service_agents import integrations, media, providers, projects, studio, watch_bridge
from open_service_agents.storage import Store
from open_service_agents.server import make_server


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=Store(self.temp.name)
        self.env=patch.dict(os.environ,{'OSA_INSTAGRAM_ENABLED':'false','OSA_VIDEO_SPEECH_ENABLED':'false',
            'OSA_API_TOKEN':'a'*48,'OSA_SEARCH_PROVIDER':'agent-reach'})
        self.env.start();self.addCleanup(self.env.stop)
        self.installed=patch('open_service_agents.integrations.watch_script',return_value=Path(__file__))
        self.installed.start();self.addCleanup(self.installed.stop)
        self.uv=patch('open_service_agents.media.shutil.which',return_value='uv')
        self.uv.start();self.addCleanup(self.uv.stop)

    def task(self,**changes):
        return media.enqueue(self.store,{'url':'https://www.instagram.com/reel/Fixture_123/',
            'permission_confirmed':True,'visual_review_confirmed':True,'rights':'permission',
            'permission_note':'Fictional test permission.',**changes})

    def test_default_search_never_requires_brave_or_falls_back_silently(self):
        with patch('open_service_agents.integrations.search',return_value=[{'title':'Fixture'}]) as search,patch('open_service_agents.providers.request_json') as request:
            self.assertEqual(providers.search('fixture')[0]['title'],'Fixture')
        search.assert_called_once_with('fixture');request.assert_not_called()
        with self.assertRaises(ValueError):providers.search('fixture','unknown')

    def test_reader_query_is_literal_and_only_fixed_actions_allowed(self):
        with patch('open_service_agents.integrations.executable',return_value=Path(__file__)),patch('open_service_agents.integrations.run_tool',return_value=(0,json.dumps({'ok':True,'items':[]}))) as run:
            integrations.reach('web','search','--proxy malicious & command')
            self.assertEqual(run.call_args.args[0][-2:],['--','--proxy malicious & command'])
            with self.assertRaises(ValueError):integrations.reach('web','configure','value')

    def test_instagram_does_not_access_browser_when_disabled(self):
        with patch('open_service_agents.integrations.executable',return_value=Path(__file__)),patch('open_service_agents.integrations.run_tool') as run:
            with self.assertRaisesRegex(ValueError,'session access is off'):
                integrations.reach('instagram','posts','fixture')
        run.assert_not_called()

    def test_provider_failure_is_not_an_empty_success_and_logs_stay_private(self):
        error={'ok':False,'error':{'code':'RATE_LIMITED','message':'PRIVATE TOKEN SHOULD NOT APPEAR'}}
        with patch('open_service_agents.integrations.executable',return_value=Path(__file__)),patch('open_service_agents.integrations.run_tool',return_value=(1,json.dumps(error))):
            with self.assertRaises(ValueError) as raised:integrations.reach('web','search','fixture')
        self.assertNotIn('PRIVATE TOKEN',str(raised.exception))

    def test_malformed_reader_json_has_controlled_errors(self):
        for result in (None,[],{'ok':False,'error':'bad'},{'ok':True,'items':None}):
            with patch('open_service_agents.integrations.executable',return_value=Path(__file__)),patch('open_service_agents.integrations.run_tool',return_value=(0,json.dumps(result))):
                with self.assertRaises(ValueError):integrations.reach('web','search','fixture')
        for result in (None,[],{'ok':True,'videos':'bad'},{'ok':True,'videos':[None]}):
            with patch('open_service_agents.integrations.run_tool',return_value=(0,'WFM_RESULT '+json.dumps(result))):
                with self.assertRaises(ValueError):media.watch('https://youtu.be/abcdefghijk',Path(self.temp.name)/'cache')

    def test_bridge_disables_user_configs_cookies_plugins_and_oversize_videos(self):
        proc=SimpleNamespace()
        ingest=SimpleNamespace(refusal=lambda info,opts:None)
        watch_bridge.configure(proc,ingest,lambda code,message:ValueError(message))
        for command in (proc.ytdlp_base(),proc.ytdlp_latest_base()):
            for flag in ('--ignore-config','--no-cookies','--no-cookies-from-browser','--no-plugin-dirs','--max-filesize'):
                self.assertIn(flag,command)
        opts=SimpleNamespace(cookies=None,to_s=180)
        self.assertIsNone(ingest.refusal({'duration':60},opts))
        self.assertIsInstance(ingest.refusal({'duration':3600},opts),ValueError)
        self.assertIsInstance(ingest.refusal({'duration':None},opts),ValueError)
        self.assertIsInstance(ingest.refusal({'duration':60},SimpleNamespace(cookies='chrome')),ValueError)

    def test_child_environment_excludes_owner_secrets_and_python_hooks(self):
        with patch.dict(os.environ,{'OSA_API_TOKEN':'private','RAZORPAY_KEY_SECRET':'private','HF_TOKEN':'private','PYTHONPATH':'bad','OPENAI_API_KEY':'private'}):
            env=integrations.child_env()
        self.assertFalse(any(key in env for key in ('OSA_API_TOKEN','RAZORPAY_KEY_SECRET','HF_TOKEN','PYTHONPATH','OPENAI_API_KEY')))
        self.assertIn('PATH',env)

    def test_video_input_rejects_arbitrary_urls_paths_playlists_and_credentials(self):
        for url in ('file:///etc/passwd','http://127.0.0.1/video','https://example.com/a.mp4',
                    'https://www.youtube.com/playlist?list=abc','https://user:password@www.instagram.com/reel/abc/',
                    'https://www.instagram.com:8787/reel/abc/','https://www.instagram.com.evil.example/reel/abc/'):
            with self.assertRaises(ValueError,msg=url):media.video_url(url)
        self.assertEqual(media.video_url('https://youtu.be/abcdefghijk?si=tracking'),'https://www.youtube.com/watch?v=abcdefghijk')
        self.assertEqual(media.video_url('https://www.instagram.com/reel/abc/?igsh=tracking'),'https://www.instagram.com/reel/abc/')

    def test_queue_requires_permission_and_speech_setup(self):
        with self.assertRaises(ValueError):self.task(permission_confirmed=False)
        with self.assertRaisesRegex(ValueError,'Confirm visual review'):
            media.enqueue(self.store,{'url':'https://www.instagram.com/reel/Fixture_123/',
                'permission_confirmed':True,'rights':'permission','permission_note':'Fictional test permission.'})
        with self.assertRaises(ValueError):self.task(permission_note='')
        with self.assertRaisesRegex(ValueError,'frames-only'):self.task(mode='speech')
        self.assertEqual(media.listing(self.store),[])

    def test_queue_is_durable_and_duplicate_click_is_idempotent(self):
        task=self.task();same=self.task()
        self.assertEqual(task['id'],same['id'])
        self.assertEqual(len(media.listing(Store(self.temp.name))),1)

    def fake_watch(self,url,cache,mode):
        cache.mkdir(parents=True,exist_ok=True)
        (cache/'sheet.jpg').write_bytes(b'\xff\xd8fixture\xff\xd9')
        (cache/'transcript.md').write_text('An original test transcript.',encoding='utf-8')
        return {'title':'Original fixture','duration':4,'sheets':[str(cache/'sheet.jpg')],
                'transcript_md':str(cache/'transcript.md')}

    def test_visual_sampling_frontloads_frames_and_spreads_the_rest(self):
        times=media._sample_times(45)
        self.assertEqual(len(times),10)
        self.assertEqual(len(set(times)),10)
        self.assertTrue(all(t<8 for t in times[:5]))
        self.assertTrue(all(t>=8 for t in times[5:]))
        self.assertGreater(times[6]-times[5],times[1]-times[0])
        self.assertLessEqual(times[-1],45)
        for duration in (8.1,10.1,10.3,12):
            samples=media._sample_times(duration)
            self.assertEqual(len(samples),10)
            self.assertTrue(all(0 <= timestamp < duration for timestamp in samples))

    def test_cloud_visual_request_contains_images_not_video_or_audio(self):
        from unittest.mock import Mock
        from open_service_agents import gemini
        temp=Path(self.temp.name)
        frames=[]
        for index in range(10):
            path=temp/f'frame-{index}.jpg';path.write_bytes(b'jpeg-fixture')
            frames.append({'timestamp':float(index),'path':path})
        response=Mock()
        response.__enter__=Mock(return_value=SimpleNamespace(read=lambda limit:json.dumps({'candidates':[{
            'finishReason':'STOP','content':{'parts':[{'text':'0.0s — visible test card.'}]}}]}).encode()))
        response.__exit__=Mock(return_value=False)
        opener=Mock();opener.open.return_value=response
        with patch.dict(os.environ,{'OSA_GEMINI_API_KEY':'x'*30,'OSA_GEMINI_MODEL':'gemini-3.5-flash-lite'}), \
             patch('open_service_agents.media._local_model_supports_vision',return_value=False), \
             patch('open_service_agents.media.urllib.request.build_opener',return_value=opener):
            result=media._model_visual_review(frames)
        self.assertEqual(result['provider'],'gemini')
        sent=json.loads(opener.open.call_args.args[0].data)
        parts=sent['contents'][0]['parts']
        self.assertEqual(sum('inline_data' in part for part in parts),10)
        self.assertTrue(all(part.get('inline_data',{}).get('mime_type')=='image/jpeg'
                            for part in parts if 'inline_data' in part))
        self.assertFalse(any('file_data' in part for part in parts))

    def test_visual_result_is_persisted_as_visual_only_evidence(self):
        result=media.collect({'title':'Silent fixture','duration':12,'sheets':[],
            'visual_review':{'provider':'gemini','model':'gemini-3.5-flash-lite',
                'text':'0.2s — colored test card.','timestamps':[0.2,1.0]}},
            Path(self.temp.name)/'cache',Path(self.temp.name)/'saved')
        self.assertEqual(result['visual_review']['timestamps'],[0.2,1.0])
        self.assertEqual(result['transcript'],'')

    def test_worker_stores_evidence_without_creating_sources_or_drafts(self):
        task=self.task()
        with patch('open_service_agents.media.watch',side_effect=self.fake_watch), \
             patch('open_service_agents.media.review_video',return_value={'provider':'test','model':'fixture-vision',
                 'text':'0.0s — test image description.','timestamps':[0.0]}):
            self.assertEqual(media.run_one(self.store),task['id'])
        saved=media.get(self.store,task['id'])
        self.assertEqual(saved['state'],'ready')
        self.assertEqual(saved['result']['transcript'],'An original test transcript.')
        self.assertEqual(saved['result']['visual_review']['model'],'fixture-vision')
        self.assertNotIn(self.temp.name,json.dumps(saved['result']))
        self.assertEqual(self.store.jobs(),[])
        self.assertTrue(media.sheet(self.store,task['id'],0).startswith(b'\xff\xd8'))

    def test_worker_failure_is_explicit_and_has_no_automatic_retry(self):
        task=self.task()
        with patch('open_service_agents.media.watch',side_effect=RuntimeError('PRIVATE UPSTREAM LOG')):
            media.run_one(self.store)
        saved=media.get(self.store,task['id'])
        self.assertEqual(saved['state'],'failed')
        self.assertNotIn('PRIVATE',saved['error'])
        self.assertIsNone(media.run_one(self.store))

    def test_closed_creator_is_rechecked_before_processing(self):
        project=projects.save(self.store,{'name':'Fixture','profile_url':'https://example.com/creator',
            'product_title':'Fixture guide','audience':'Creators','problem':'Organize source material'})
        task=self.task(project_id=project['id'])
        projects.save(self.store,{**project,'status':'opt-out'})
        with patch('open_service_agents.media.watch') as watch:
            media.run_one(self.store)
        watch.assert_not_called()
        self.assertEqual(media.get(self.store,task['id'])['state'],'failed')

    def test_two_workers_claim_one_task_once(self):
        self.task()
        with patch('open_service_agents.media.watch',side_effect=self.fake_watch) as watch, \
             patch('open_service_agents.media.review_video',return_value={'provider':'test','model':'fixture-vision',
                 'text':'Frame description.','timestamps':[0.0]}):
            threads=[threading.Thread(target=media.run_one,args=(self.store,)) for _ in range(2)]
            for thread in threads:thread.start()
            for thread in threads:thread.join(timeout=5)
            self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(watch.call_count,1)

    def test_cache_path_escape_and_invalid_frame_index_are_rejected(self):
        outside=Path(self.temp.name)/'private.txt';outside.write_text('private')
        with self.assertRaises(ValueError):media.collect({'transcript_md':str(outside)},Path(self.temp.name)/'cache',Path(self.temp.name)/'dest')
        task=self.task()
        with self.assertRaises(ValueError):media.sheet(self.store,task['id'],-1)

    def test_video_command_never_passes_cookies_or_repository_execution(self):
        with patch('open_service_agents.integrations.run_tool',return_value=(0,'WFM_RESULT '+json.dumps({'ok':True,'videos':[{'status':'done','sheets':[]}]}))) as run:
            media.watch('https://www.instagram.com/reel/Fixture_123/',Path(self.temp.name)/'cache')
        args=run.call_args.args[0]
        self.assertIn('--no-repo',args);self.assertIn('--video-only',args)
        self.assertNotIn('--cookies',args);self.assertNotIn('--detach',args)

    def test_speech_path_combines_frames_and_local_segments(self):
        cache=Path(self.temp.name)/'cache'
        output={'ok':True,'videos':[{'status':'done','sheets':[]}]}
        speech={'segments':[{'start':0,'text':'An original local test.'}]}
        with patch('open_service_agents.integrations.run_tool',side_effect=[(0,'WFM_RESULT '+json.dumps(output)),(0,json.dumps(speech))]) as run:
            video=media.watch('https://youtu.be/abcdefghijk',cache,'speech')
        self.assertEqual(run.call_count,2)
        self.assertIn('original local test',Path(video['transcript_md']).read_text())
        self.assertTrue(Path(video['transcript_md']).resolve().is_relative_to(cache.resolve()))

    def test_failed_speech_does_not_become_a_successful_transcript(self):
        cache=Path(self.temp.name)/'cache'
        output={'ok':True,'videos':[{'status':'done','sheets':[]}]}
        with patch('open_service_agents.integrations.run_tool',side_effect=[(0,'WFM_RESULT '+json.dumps(output)),(1,'')]):
            with self.assertRaisesRegex(ValueError,'speech could not be read'):
                media.watch('https://youtu.be/abcdefghijk',cache,'speech')

    def test_no_recognized_speech_retains_frames_without_fake_transcript(self):
        output={'ok':True,'videos':[{'status':'done','sheets':[]}]}
        with patch('open_service_agents.integrations.run_tool',side_effect=[(0,'WFM_RESULT '+json.dumps(output)),(0,json.dumps({'segments':[]}))]):
            video=media.watch('https://youtu.be/abcdefghijk',Path(self.temp.name)/'cache','speech')
        self.assertFalse(video.get('transcript_md'))

    def test_media_api_and_sheets_require_operator_authentication(self):
        server=make_server(self.store,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base='http://127.0.0.1:'+str(server.server_port)
        for path in ('/v1/readers','/v1/video-tasks','/v1/video-sheet/no-task/0'):
            with self.assertRaises(urllib.error.HTTPError) as response:urllib.request.urlopen(base+path)
            self.assertEqual(response.exception.code,401)
        request=urllib.request.Request(base+'/v1/readers',headers={'Authorization':'Bearer '+'a'*48})
        self.assertEqual(len(json.load(urllib.request.urlopen(request))['tools']),3)


if __name__=='__main__':unittest.main()
