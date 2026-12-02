import io
import json
import os
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from unittest.mock import patch

from open_service_agents import discovery, exports, mail, projects, studio
from open_service_agents.pipeline import run_one
from open_service_agents.storage import Store


class CreatorProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(self.temp.name)
        env = patch.dict(os.environ, {'OSA_MAIL_ENABLED':'false', 'OSA_IMAP_ENABLED':'false'})
        env.start()
        self.addCleanup(env.stop)

    def project(self, **changes):
        return projects.save(self.store, {'name':'Fictional Cooking Creator',
            'profile_url':'https://example.com/cook', 'product_title':'Weekly meal planning',
            'audience':'New home cooks', 'problem':'Plan one week of simple meals', **changes})

    def update(self, project, **changes):
        return projects.save(self.store, {**project, **changes})

    def source(self, project, **changes):
        return projects.source(self.store, {'project_id':project['id'], 'version':project['version'],
            'title':'Creator planning notes', 'url':'https://example.com/cook/notes', 'kind':'transcript',
            'text':'Choose meals, check the pantry, prepare a shopping list and review waste.',
            'rights':'permission', 'permission_note':'Synthetic permission fixture, not a real creator.', **changes})

    def agreed(self):
        return self.source(self.project(status='agreed', agreement_notes='Fictional adult-signed agreement fixture.'))

    def ready(self):
        p = self.agreed()
        result = projects.generate(self.store, {'id':p['id'], 'version':p['version'], 'provider':'demo'})
        run_one(self.store)
        return projects.get(self.store, p['id']), result['id']

    def test_persistence_version_conflicts_and_history(self):
        p = self.project()
        saved = self.update(p, next_action='Ask whether the product idea is useful')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.update(p, status='contacted')
        reopened = projects.get(Store(self.temp.name), p['id'])
        self.assertEqual(reopened['next_action'], saved['next_action'])
        self.assertEqual(len(reopened['activity']), 2)
        self.assertEqual(projects.listing(self.store)[0]['source_count'], 0)

    def test_generation_requires_agreement_and_adaptation_rights(self):
        p = self.source(self.project(), rights='public_reference', permission_note='')
        with self.assertRaisesRegex(ValueError, 'agreement'):
            projects.generate(self.store, {'id':p['id'],'version':p['version']})
        p = self.update(p, status='agreed', agreement_notes='Agreement fixture')
        with self.assertRaisesRegex(ValueError, 'Public-reference'):
            projects.generate(self.store, {'id':p['id'],'version':p['version']})
        with self.assertRaisesRegex(ValueError, 'permission'):
            self.source(p, permission_note='')
        self.assertEqual(self.store.jobs(), [])

    def test_queue_is_idempotent_and_preserves_source_snapshot(self):
        p = self.agreed()
        first = projects.generate(self.store, {'id':p['id'],'version':p['version'],'provider':'demo'})
        current = projects.get(self.store,p['id'])
        second = projects.generate(self.store, {'id':p['id'],'version':current['version'],'provider':'demo'})
        self.assertEqual(first['id'], second['id'])
        self.assertEqual(len(self.store.jobs()), 1)
        changed = self.source(current, title='Another permitted source')
        self.assertIsNone(changed['job_id'])
        self.assertEqual(len(self.store.job(first['id'])['brief']['sources']), 1)

    def test_outdated_draft_cannot_be_reviewed_and_new_edition_clears_approval(self):
        p, jid = self.ready()
        p = self.update(p, approval_notes='Old edition approval')
        with self.assertRaisesRegex(ValueError, 'Complete'):
            self.update(p, product_title='A different product', status='review')
        p = self.update(p, product_title='A different product')
        self.assertIsNone(p['job_id'])
        self.assertEqual(p['approval_notes'], '')
        result = projects.generate(self.store, {'id':p['id'],'version':p['version'],'provider':'demo','new_edition':True})
        self.assertNotEqual(result['id'], jid)
        self.assertEqual(projects.get(self.store,p['id'])['approval_notes'], '')

    def test_demo_launch_is_blocked_even_with_an_approval_note(self):
        p, _ = self.ready()
        with self.assertRaisesRegex(ValueError, 'real draft'):
            self.update(p,status='launched',approval_notes='Fixture approval')
        p = self.update(p,status='review')
        with self.assertRaisesRegex(ValueError, 'back to production'):
            self.source(p)

    def test_recorded_approval_is_bound_to_exact_generated_contents(self):
        p, jid = self.ready()
        # Reuse deterministic artifacts to exercise the non-demo gate without an external model.
        with self.store.connect() as db:
            db.execute("UPDATE jobs SET provider='ollama' WHERE id=?",(jid,))
        p = self.update(p,status='review',approval_notes='Creator approved these exact draft files.')
        chapter = self.store.job(jid)['artifacts']['chapter_1']
        with self.assertRaisesRegex(ValueError,'immutable'):
            self.store.edit_artifact(jid,'chapter_1',{**chapter,'body':'Changed after creator approval.'})
        p=projects.fork_edition(self.store,{'id':p['id'],'version':p['version']})
        self.store.edit_artifact(p['job_id'],'chapter_1',{**chapter,'body':'Changed in a new edition.'})
        with self.assertRaisesRegex(ValueError,'real draft'):
            self.update(p,status='launched')
        p = self.update(p,approval_notes='Creator reviewed the new edition and approved its current files.')
        self.assertEqual(self.update(p,status='launched')['status'],'launched')

    def test_opt_out_cancels_outreach_and_future_contact_imports(self):
        p = self.project()
        lead = discovery.save_lead(self.store, {'name':p['name'],'profile_url':p['profile_url'],
            'niche':'Cooking','audience_notes':'Fixture','email':'creator@example.com',
            'contact_basis':'Synthetic fixture','status':'qualified'})
        mid = mail.draft(self.store,'creator@example.com','Question','May we discuss an idea?','Fixture')
        mail.approve(self.store,mid)
        self.update(p,status='opt-out')
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM mail WHERE id=?',(mid,)).fetchone()[0],'cancelled')
            self.assertIsNotNone(db.execute('SELECT 1 FROM suppressions WHERE email=?',('creator@example.com',)).fetchone())
        changed = discovery.save_lead(self.store,{**lead,'email':'new-address@example.com','status':'qualified'})
        self.assertEqual(changed['status'],'declined')
        mid = mail.draft(self.store,'new-address@example.com','Question','Hello','Fixture')
        with self.assertRaisesRegex(ValueError,'opted out'):
            mail.approve(self.store,mid)

    def test_companion_pack_is_parseable_and_excludes_private_notes(self):
        p,jid = self.ready()
        self.update(p,notes='PRIVATE CONTACT NOTE SHOULD NEVER BE EXPORTED')
        archive = zipfile.ZipFile(io.BytesIO(exports.bundle(self.store.job(jid))))
        for name in ('workbook.md','checklist.md','mindmap.mmd','mindmap.json','mindmap.svg'):
            self.assertIn(name,archive.namelist())
            self.assertNotIn(b'PRIVATE CONTACT',archive.read(name))
        ET.fromstring(archive.read('mindmap.svg'))
        self.assertEqual(len(json.loads(archive.read('mindmap.json'))['chapters']),3)
        self.assertIn(b'NOT FOR SALE',archive.read('workbook.md'))

    def test_readiness_never_returns_credentials_or_calls_network(self):
        with patch.dict(os.environ,{'BRAVE_API_KEY':'private-test-value'}), patch('urllib.request.urlopen') as request:
            result = studio.get(self.store,'/v1/readiness')
        self.assertNotIn('private-test-value',json.dumps(result))
        request.assert_not_called()

    def test_instagram_profile_variants_share_opt_out_identity(self):
        p = self.project(profile_url='https://www.instagram.com/Example_Creator')
        lead = {'name':'Fixture','profile_url':'https://instagram.com/example_creator/?hl=en',
                'niche':'Cooking','audience_notes':'Fixture','email':'creator@example.com',
                'contact_basis':'Fixture','status':'qualified'}
        discovery.save_lead(self.store,lead)
        self.update(p,status='opt-out')
        mid = mail.draft(self.store,'creator@example.com','Question','Hello','Fixture')
        with self.assertRaises(ValueError): mail.approve(self.store,mid)
        self.assertEqual(discovery.save_lead(self.store,{**lead,'email':'new@example.com'})['status'],'declined')
        self.assertNotEqual(discovery.profile_identity('https://example.com/Case'),discovery.profile_identity('https://example.com/case'))

    def test_invalid_fields_and_source_removal_scope(self):
        for changes in ({'creator_share_bps':True},{'chapter_count':True},{'profile_url':'file:///private'}, {'status':'approved'}):
            with self.assertRaises(ValueError): self.project(**changes)
        a,b = self.source(self.project()),self.source(self.project())
        with self.assertRaisesRegex(ValueError,'Unknown project source'):
            projects.remove_source(self.store,{'project_id':a['id'],'version':a['version'],'source_id':b['sources'][0]['id']})
        self.assertEqual(len(projects.get(self.store,a['id'])['sources']),1)


if __name__ == '__main__':
    unittest.main()
