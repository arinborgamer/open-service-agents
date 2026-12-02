import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from open_service_agents import collaboration as c, projects
from open_service_agents.pipeline import run_one
from open_service_agents.server import make_server
from open_service_agents.storage import Store


class CollaborationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(self.temp.name)
        self.p = projects.save(self.store, {'name':'Test filmmaker','profile_url':'https://example.com/film',
            'product_title':'Shoot a clear scene','audience':'First-time filmmakers','problem':'Stage a two-person scene',
            'agreement_notes':'PRIVATE SIGNED REFERENCE','notes':'PRIVATE OPERATOR NOTES','status':'agreed'})

    def invite(self):
        return c.invite(self.store, {'project_id':self.p['id'],'version':self.p['version']})

    def ready(self):
        p = projects.source(self.store, {'project_id':self.p['id'],'version':self.p['version'],
            'title':'Camera notes','url':'https://example.com/film','kind':'notes','rights':'owned',
            'text':'Draw the camera axis. Keep both camera angles on the same side. Check eyelines before recording.'})
        jid = projects.generate(self.store, {'id':p['id'],'version':p['version'],'provider':'demo'})['id']
        run_one(self.store)
        return c.snapshot(self.store,p['id']), jid

    def test_access_hash_rotation_revocation_and_expiry(self):
        first = self.invite()
        self.assertEqual(c.authenticate(self.store,first['token']),self.p['id'])
        with self.store.connect() as db:
            self.assertNotIn(first['token'],json.dumps(dict(db.execute('SELECT * FROM creator_access').fetchone())))
        second = self.invite()
        with self.assertRaises(PermissionError):
            c.authenticate(self.store,first['token'])
        with self.store.connect() as db:
            db.execute('UPDATE creator_access SET expires=0')
        with self.assertRaises(PermissionError):
            c.authenticate(self.store,second['token'])
        third = self.invite()
        c.revoke(self.store,{'project_id':self.p['id'],'version':self.p['version']})
        with self.assertRaises(PermissionError):
            c.authenticate(self.store,third['token'])

    def test_snapshot_excludes_operator_material_and_foreign_projects(self):
        snap = c.snapshot(self.store,self.p['id'])
        raw = json.dumps(snap)
        self.assertNotIn('PRIVATE',raw)
        self.assertNotIn('agreement_notes',snap)
        self.assertNotIn('activity',snap)
        self.assertNotIn('creator_share_bps',snap)

    def test_extra_original_material_versions_and_invalidates_approval(self):
        snap,jid = self.ready()
        c.approve(self.store,self.p['id'],{'version':snap['version'],'job_id':jid,'digest':snap['draft']['digest'],'note':'Reviewed fixture'})
        snap=c.snapshot(self.store,self.p['id'])
        changed = c.add_material(self.store,self.p['id'],{'version':snap['version'],'title':'Extra examples',
            'text':'Use a low camera to show the table edge.','authorized':True})
        self.assertIsNone(changed['draft'])
        self.assertEqual(changed['status'],'agreed')
        self.assertEqual(self.store.job(jid)['state'],'ready')
        with self.assertRaisesRegex(ValueError,'changed'):
            c.add_material(self.store,self.p['id'],{'version':snap['version'],'title':'Stale','text':'No','authorized':True})

    def test_saving_unchanged_direction_preserves_approved_edition(self):
        snap, jid = self.ready()
        approved = c.approve(self.store, self.p['id'], {
            'version': snap['version'], 'job_id': jid, 'digest': snap['draft']['digest'], 'note': 'Reviewed',
        })
        saved = c.save_brief(self.store, self.p['id'], {
            'version': approved['version'], 'product_title': approved['product_title'],
            'creative_brief': {'voice': ''}, 'design': approved['design'],
        })
        self.assertEqual(saved['draft'], approved['draft'])
        self.assertEqual(saved['version'], approved['version'])
        self.assertEqual(saved['status'], approved['status'])

    def test_new_creator_layout_is_explicit_and_switching_it_needs_a_new_edition(self):
        self.assertEqual(self.p['design']['layout'],'creator')
        snap,jid=self.ready()
        approved=c.approve(self.store,self.p['id'],{'version':snap['version'],'job_id':jid,'digest':snap['draft']['digest'],'note':'Reviewed'})
        changed=c.save_brief(self.store,self.p['id'],{'version':approved['version'],'design':{'palette':'auto','layout':'editorial'}})
        self.assertIsNone(changed['draft'])
        self.assertEqual(changed['design']['layout'],'editorial')

    def test_legacy_missing_design_keeps_its_historical_fallback(self):
        # Reproduce an older persisted project created before design was stored.
        with self.store.connect() as db:
            row=db.execute('SELECT content FROM creator_projects WHERE id=?',(self.p['id'],)).fetchone()
            legacy=json.loads(row['content']);legacy.pop('design',None)
            db.execute('UPDATE creator_projects SET content=? WHERE id=?',(json.dumps(legacy),self.p['id']))
        snapshot=c.snapshot(self.store,self.p['id'])
        saved=c.save_brief(self.store,self.p['id'],{'version':snapshot['version'],'design':{'palette':'auto','layout':'editorial'}})
        self.assertEqual(saved['version'],snapshot['version'])

    def test_creator_edit_copies_edition_preserves_content_and_checks_digest(self):
        snap,jid = self.ready()
        original=self.store.job(jid)['artifacts']['chapter_1']
        request={'version':snap['version'],'job_id':jid,'digest':snap['draft']['digest'],'stage':'chapter_1',
                 'artifact':{**original,'body':'An extra creator-authored worked example.'}}
        changed=c.edit_section(self.store,self.p['id'],request)
        self.assertNotEqual(changed['draft']['id'],jid)
        self.assertFalse(changed['draft']['approved'])
        self.assertEqual(self.store.job(jid)['artifacts']['chapter_1'],original)
        with self.assertRaisesRegex(ValueError,'changed'):
            c.edit_section(self.store,self.p['id'],request)
        approved=c.approve(self.store,self.p['id'],{'version':changed['version'],'job_id':changed['draft']['id'],
            'digest':changed['draft']['digest'],'note':'I checked the changed edition.'})
        self.assertTrue(approved['draft']['approved'])
        # Existing project review validation must also accept the copied edition.
        p=projects.get(self.store,self.p['id'])
        projects.save(self.store,{**p,'status':'review'})

    def test_creator_brief_does_not_write_operator_fields(self):
        saved=c.save_brief(self.store,self.p['id'],{'version':self.p['version'],
            'creative_brief':{'voice':'Direct and practical','signature':'Draw the axis first'},
            'agreement_notes':'FORGED','status':'launched','notes':'FORGED'})
        actual=projects.get(self.store,self.p['id'])
        self.assertEqual(actual['notes'],'PRIVATE OPERATOR NOTES')
        self.assertEqual(actual['status'],'agreed')
        self.assertEqual(saved['creative_brief']['voice'],'Direct and practical')

    def test_message_idempotency_and_sensitive_escalation(self):
        req={'body':'Can we agree a 90% split?','request_key':'test-message-key-0001'}
        snap=c.send_message(self.store,self.p['id'],req)
        again=c.send_message(self.store,self.p['id'],req)
        self.assertEqual(len(snap['messages']),len(again['messages']))
        self.assertEqual(len(c.listing(self.store)['needs_answer']),1)
        self.assertEqual(snap['assistant'],[])
        with self.assertRaisesRegex(ValueError,'different message'):
            c.send_message(self.store,self.p['id'],{**req,'body':'Changed'})

    def test_equal_timestamps_preserve_question_then_answer_order(self):
        with patch('open_service_agents.collaboration.time.time',return_value=123.0):
            snap=c.send_message(self.store,self.p['id'],{'body':'How do I add my own notes?','request_key':'same-time-message-0001'})
        self.assertEqual([m['actor'] for m in snap['messages']],['creator','assistant'])

    def test_assistant_answer_and_owner_reply_cancels_pending_ai(self):
        c.send_message(self.store,self.p['id'],{'body':'How do I add my own notes?','request_key':'test-message-key-0002'})
        with patch('open_service_agents.providers.Ollama.conversation',return_value={'reply':'Use Material to add your notes.','needs_owner':False}):
            self.assertIsNone(c.run_one(self.store))
        snap=c.snapshot(self.store,self.p['id'])
        self.assertIn('automated assistant',snap['messages'][-1]['body'])
        self.assertEqual(c.listing(self.store)['needs_answer'],[])
        c.send_message(self.store,self.p['id'],{'body':'Can you explain this step?','request_key':'test-message-key-0003'})
        snap=c.snapshot(self.store,self.p['id'])
        c.send_message(self.store,self.p['id'],{'body':'Here is my answer.','reply_to':snap['messages'][-1]['id'],
            'request_key':'operator-message-key-0001'},actor='operator')
        self.assertIsNone(c.run_one(self.store))

    def test_free_form_ai_is_a_private_operator_draft_and_cost_goes_to_owner(self):
        c.send_message(self.store,self.p['id'],{'body':'What does it cost?','request_key':'cost-message-key-0001'})
        self.assertIsNone(c.run_one(self.store))
        c.send_message(self.store,self.p['id'],{'body':'Explain the difference between the chapters','request_key':'draft-message-key-0001'})
        with patch('open_service_agents.providers.Ollama.conversation',return_value={'reply':'A speculative answer','needs_owner':False}):c.run_one(self.store)
        creator=c.snapshot(self.store,self.p['id'])
        self.assertNotIn('A speculative answer',json.dumps(creator))
        self.assertEqual(c.owner_snapshot(self.store,self.p['id'])['assistant'][0]['result']['reply'],'A speculative answer')
        self.assertEqual(len(c.listing(self.store)['needs_answer']),2)
        c.send_message(self.store,self.p['id'],{'body':'How do I edit the chapter, and is 50 USD acceptable?','request_key':'compound-message-key-0001'})
        self.assertEqual(len(c.listing(self.store)['needs_answer']),3)

    def test_answered_failed_ai_cannot_be_retried(self):
        c.send_message(self.store,self.p['id'],{'body':'Explain the outline','request_key':'retry-message-key-0001'})
        with patch('open_service_agents.providers.Ollama.conversation',side_effect=RuntimeError):c.run_one(self.store)
        snap=c.owner_snapshot(self.store,self.p['id']);task=snap['assistant'][0]
        original=next(m for m in snap['messages'] if m['actor']=='creator')
        c.send_message(self.store,self.p['id'],{'body':'Here is the answer.','reply_to':original['id'],'request_key':'retry-operator-key-0001'},actor='operator')
        with self.assertRaises(ValueError):c.retry_assistant(self.store,{'id':task['id']})

    def test_ai_draft_is_discarded_if_project_changes_during_generation(self):
        c.send_message(self.store,self.p['id'],{'body':'Explain this teaching direction','request_key':'stale-assistant-key-0001'})
        def change(*_):
            p=projects.get(self.store,self.p['id']);projects.save(self.store,{**p,'next_action':'A different next step'})
            return {'reply':'STALE GENERATED TEXT','needs_owner':False}
        with patch('open_service_agents.providers.Ollama.conversation',side_effect=change):c.run_one(self.store)
        snap=c.snapshot(self.store,self.p['id'])
        self.assertNotIn('STALE GENERATED TEXT',json.dumps(snap))
        self.assertEqual(snap['assistant'][0]['state'],'failed')
        self.assertEqual(len(c.listing(self.store)['needs_answer']),1)

    def test_approved_history_cannot_be_edited_or_reapproved_without_new_review(self):
        from open_service_agents import payments
        snap,jid=self.ready()
        c.approve(self.store,self.p['id'],{'version':snap['version'],'job_id':jid,'digest':snap['draft']['digest'],'note':'Approved fixture'})
        original=self.store.job(jid)['artifacts']['chapter_1']
        with self.assertRaisesRegex(ValueError,'immutable'):self.store.edit_artifact(jid,'chapter_1',original)
        p=projects.get(self.store,self.p['id']);copied=projects.fork_edition(self.store,{'id':p['id'],'version':p['version']})
        with self.assertRaisesRegex(ValueError,'immutable'):self.store.edit_artifact(jid,'chapter_1',original)
        with self.assertRaisesRegex(ValueError,'needs approval'):payments.approve_product(self.store,copied['job_id'],'unapproved-copy',1000)
        generic_copy=self.store.fork_draft(jid)
        with self.assertRaisesRegex(ValueError,'needs approval'):payments.approve_product(self.store,generic_copy,'unapproved-generic',1000)

    def test_ai_failure_is_visible_and_never_closes_owner_request(self):
        c.send_message(self.store,self.p['id'],{'body':'Please help with the outline','request_key':'test-message-key-0004'})
        with patch('open_service_agents.providers.Ollama.conversation',side_effect=RuntimeError('secret error')):
            c.run_one(self.store)
        snap=c.snapshot(self.store,self.p['id'])
        self.assertEqual(snap['assistant'][0]['state'],'failed')
        self.assertNotIn('secret error',json.dumps(snap))
        self.assertEqual(len(c.listing(self.store)['needs_answer']),1)

    def test_meeting_requires_operator_availability_and_rejects_overlap(self):
        req={'topic':'Discuss workbook','timezone':'Asia/Kolkata','preferences':'Next Tuesday afternoon',
             'request_key':'meeting-request-key-0001'}
        snap=c.request_meeting(self.store,self.p['id'],req)
        meeting=snap['meetings'][0]
        self.assertEqual(meeting['state'],'requested')
        self.assertEqual(len(c.request_meeting(self.store,self.p['id'],req)['meetings']),1)
        start=datetime.now(timezone.utc)+timedelta(days=2)
        decision={'id':meeting['id'],'version':meeting['version'],'state':'confirmed','starts':start.isoformat(),
                  'ends':(start+timedelta(minutes=30)).isoformat(),'location':'https://example.com/call'}
        with self.assertRaisesRegex(ValueError,'availability'):
            c.decide_meeting(self.store,decision)
        result=c.decide_meeting(self.store,{**decision,'availability_checked':True})
        self.assertEqual(result['meetings'][0]['state'],'confirmed')
        other=c.request_meeting(self.store,self.p['id'],{**req,'request_key':'meeting-request-key-0002'})['meetings'][0]
        with self.assertRaisesRegex(ValueError,'overlaps'):
            c.decide_meeting(self.store,{**decision,'id':other['id'],'version':other['version'],'availability_checked':True})

    def test_http_token_cannot_access_owner_api_or_choose_another_project(self):
        invite=self.invite()
        with patch.dict(os.environ,{'OSA_API_TOKEN':'operator-test-token-0000000000000000000'}):
            server=make_server(self.store,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base='http://127.0.0.1:'+str(server.server_port)
        def request(path,body=None):
            return urllib.request.urlopen(urllib.request.Request(base+path,
                data=json.dumps(body).encode() if body is not None else None,
                headers={'Authorization':'Bearer '+invite['token'],'Content-Type':'application/json'}))
        with request('/creator-api/workspace') as response:
            self.assertEqual(json.load(response)['id'],self.p['id'])
        with self.assertRaises(urllib.error.HTTPError) as denied:
            request('/v1/creator-projects')
        self.assertEqual(denied.exception.code,401)
        with request('/creator-api/message',{'project_id':'some-other-project','body':'Hello','request_key':'http-message-key-00001'}) as response:
            self.assertEqual(json.load(response)['id'],self.p['id'])
        self.assertEqual(c.snapshot(self.store,self.p['id'])['messages'][0]['body'],'Hello')


if __name__=='__main__':
    unittest.main()
