import io
import os
import tempfile
import threading
import time
import unittest
import urllib.error
from unittest.mock import patch

from open_service_agents import discovery, media, projects, studio
from open_service_agents.storage import Store


class FullAutoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(self.temp.name)

    def project(self, url='https://www.instagram.com/examplecreator/'):
        return projects.save(self.store, {'name':'Example creator', 'profile_url':url,
            'product_title':'Example resource', 'audience':'People following the creator',
            'problem':'A possible problem to validate'})

    def test_auto_queries_rotate_without_repeating_and_include_optional_theme(self):
        plan = discovery.auto_query_plan('independent creators')
        first_pass = [discovery.next_auto_query(self.store, 'independent creators') for _ in plan]
        self.assertEqual(len(first_pass), len(set(first_pass)))
        self.assertTrue(all('independent creators' in query for query in first_pass))
        self.assertEqual(discovery.next_auto_query(self.store, 'independent creators'), first_pass[0])

    def test_blank_theme_uses_the_fully_automatic_query_plan(self):
        plan = discovery.auto_query_plan('')
        self.assertGreaterEqual(len(plan), 12)
        self.assertTrue(all('site:instagram.com' in query for query in plan))
        self.assertIn(discovery.next_auto_query(self.store), plan)

    def test_auto_discovery_deduplicates_handles_against_projects_and_each_other(self):
        self.project()
        rows = [{'name':'Existing','profile_url':'https://instagram.com/EXAMPLECREATOR'},
                {'name':'New','profile_url':'https://instagram.com/newcreator/'},
                {'name':'Duplicate','profile_url':'https://www.instagram.com/newcreator'}]
        self.assertEqual([row['name'] for row in discovery.deduplicate_auto_creators(self.store, rows)], ['New'])

    def test_full_auto_cycle_enforces_cycle_and_daily_caps_and_stop(self):
        candidates = [{'name':f'Creator {i}','profile_url':f'https://instagram.com/creator{i}/'} for i in range(5)]
        with patch('open_service_agents.studio.discovery.discover_auto_creators', return_value=('keyword', candidates)), \
             patch('open_service_agents.studio._process_auto_creator', return_value=('skipped', None)) as process:
            count = studio._full_auto_cycle(self.store, threading.Event(), '', 2, 15,
                                             delay=lambda seconds, event: None)
        self.assertEqual(count, 2)
        self.assertEqual(process.call_count, 2)

        with self.store.connect() as db:
            discovery._auto_tables(db)
            for i in range(2):
                db.execute('INSERT INTO full_auto_runs VALUES(?,?,?,?,?,?)',
                    (f'run{i}',f'profile{i}',None,'skipped',time.time(),time.time()))
        with patch('open_service_agents.studio.discovery.discover_auto_creators') as discover:
            self.assertEqual(studio._full_auto_cycle(self.store, threading.Event(), '', 5, 2), 0)
            discover.assert_not_called()
            stopped = threading.Event(); stopped.set()
            self.assertEqual(studio._full_auto_cycle(self.store, stopped, '', 5, 15), 0)
            discover.assert_not_called()

    def test_unavailable_reel_is_recorded_as_skipped_and_not_pitch_ready(self):
        project = self.project()
        creator = {'name':project['name'],'profile_url':project['profile_url'],'niche':'fitness coach creator',
                   'audience_notes':'Fitness coaching for beginners.'}
        with patch('open_service_agents.studio._create_auto_project', return_value=project), \
             patch('open_service_agents.studio._public_reels', return_value=[]):
            result, project_id = studio._process_auto_creator(self.store, creator, 'fitness coach creator', threading.Event())
        saved = projects.get(self.store, project_id)
        self.assertEqual(result, 'skipped')
        self.assertEqual(saved['status'], 'shortlist')
        self.assertEqual(saved['full_auto']['review_status'], 'skipped')
        self.assertIn('Not drafted', saved['full_auto']['pitch_draft'])

    def test_quota_pause_saves_project_for_manual_follow_up_without_auto_retry(self):
        project = self.project()
        creator = {'name':project['name'],'profile_url':project['profile_url'],'niche':'fitness coach creator',
                   'audience_notes':'Fitness coaching for beginners.'}
        with patch('open_service_agents.studio._create_auto_project', return_value=project), \
             patch('open_service_agents.studio._public_reels', return_value=['https://www.instagram.com/reel/AbCd123/']), \
             patch('open_service_agents.studio.media.review_public_reel', side_effect=media.RateLimitError('quota')):
            with self.assertRaises(media.RateLimitError):
                studio._process_auto_creator(self.store, creator, 'fitness coach creator', threading.Event())
        saved = projects.get(self.store, project['id'])
        self.assertEqual(saved['full_auto']['review_status'], 'quota_paused')
        self.assertEqual(saved['status'], 'shortlist')
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT status FROM full_auto_runs WHERE project_id=?',(project['id'],)).fetchone()[0], 'quota_paused')

    def test_gemini_429_becomes_quota_pause_signal_without_retry(self):
        from open_service_agents import gemini
        def raise_429(*args, **kwargs):
            raise urllib.error.HTTPError('https://example.test', 429, 'quota', {}, io.BytesIO(b''))
        with patch('open_service_agents.media._local_model_supports_vision', return_value=False), \
             patch.object(gemini, 'credential', return_value='fixture-key'), \
             patch.object(gemini, 'model_name', return_value='gemini-3.5-flash-lite'), \
             patch('open_service_agents.media.urllib.request.build_opener') as opener:
            opener.return_value.open.side_effect = raise_429
            with self.assertRaises(media.RateLimitError):
                media._model_visual_review([], force_gemini=True, model_override='gemini-3.5-flash-lite')
            self.assertEqual(opener.call_count, 1)

        with self.store.connect() as db:
            discovery._auto_tables(db)
            db.execute('INSERT OR REPLACE INTO full_auto_config(id,opted_in,running,updated) VALUES(1,1,1,?)', (time.time(),))
        with patch('open_service_agents.studio._full_auto_cycle', side_effect=media.RateLimitError('quota')) as cycle:
            studio._full_auto_loop(self.store, threading.Event())
            self.assertEqual(cycle.call_count, 1)
        self.assertIn('429 RESOURCE_EXHAUSTED', studio.full_auto_status(self.store)['paused_reason'])

    def test_start_requires_one_time_opt_in_and_enforces_hard_caps(self):
        with self.assertRaisesRegex(ValueError, 'opt-in'):
            studio.start_full_auto(self.store, {'seed':'fitness'})
        with self.assertRaisesRegex(ValueError, 'cycle cap'):
            studio.start_full_auto(self.store, {'gemini_free_tier_opt_in':True,'cycle_cap':6,'daily_cap':15})
        with self.assertRaisesRegex(ValueError, 'daily cap'):
            studio.start_full_auto(self.store, {'gemini_free_tier_opt_in':True,'cycle_cap':5,'daily_cap':16})

    def test_stop_requests_cancellation_without_starting_another_creator(self):
        event = threading.Event()
        studio._auto_update(self.store, opted_in=1, running=1, paused_reason='')
        class ActiveThread:
            def is_alive(self): return True
        with patch.object(studio,'_FULL_AUTO_STOP',event), patch.object(studio,'_FULL_AUTO_THREAD',ActiveThread()):
            status = studio.stop_full_auto(self.store)
        self.assertTrue(event.is_set())
        self.assertTrue(status['stopping'])

    def test_score_and_pitch_quote_timestamped_visual_evidence(self):
        analysis = projects.full_auto_analysis(
            {'name':'Example coach','niche':'fitness coach creator','audience_notes':'A coach teaching beginner fitness clients.'},
            'fitness coach creator', {'text':'Timeline\n00:02 — A checklist appears beside a workout demonstration.\nVisual Summary\nA workout checklist.',
                                     'timestamps':[2.0]})
        self.assertGreaterEqual(analysis['score'], 50)
        self.assertIn('00:02', analysis['pitch_draft'])
        self.assertIn('permission', analysis['product_brief'].lower())

    def test_project_saves_full_timestamped_review_and_only_queues_supported_fit(self):
        project = self.project()
        creator = {'name':project['name'],'profile_url':project['profile_url'],'niche':'fitness coach creator',
                   'audience_notes':'Fitness program for beginner clients who struggle with consistency.'}
        review = {'provider':'gemini','model':'gemini-3.5-flash-lite',
                  'text':'Timeline\n00:02 — A checklist appears beside a workout demonstration.\nVisual Summary\nA workout checklist.',
                  'timestamps':[2.0, 6.0]}
        with patch('open_service_agents.studio._create_auto_project', return_value=project), \
             patch('open_service_agents.studio._public_reels', return_value=['https://www.instagram.com/reel/AbCd123/']), \
             patch('open_service_agents.studio.media.review_public_reel', return_value={'visual_review':review}):
            status, project_id = studio._process_auto_creator(self.store, creator, 'fitness coach creator', threading.Event())
        saved = projects.get(self.store, project_id)
        self.assertEqual(status, 'reviewed')
        self.assertEqual(saved['status'], 'ready_to_pitch')
        self.assertEqual(saved['full_auto']['review_timestamps'], [2.0, 6.0])
        self.assertIn('00:02', saved['full_auto']['review_observations'])
        self.assertIn('discovery call', saved['full_auto']['pitch_draft'])

    def test_low_evidence_fit_stays_out_of_ready_to_pitch(self):
        project = self.project()
        review = {'text':'00:02 — A person walks through a plain background.', 'timestamps':[2.0]}
        analysis = projects.full_auto_analysis({'name':'Example coach','niche':'fitness coach creator'},
                                                'fitness coach creator', review)
        self.assertLess(analysis['score'], 60)
        saved = projects.save_full_auto_result(self.store, project['id'], project['version'],
            {**analysis, 'review_status':'complete', 'reviewed_reel':'https://www.instagram.com/reel/AbCd123/'})
        self.assertEqual(saved['status'], 'shortlist')


if __name__ == '__main__':
    unittest.main()
