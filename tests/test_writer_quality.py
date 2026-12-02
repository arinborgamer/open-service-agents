"""Writer contract and failure regressions; no network or generated fixtures."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from open_service_agents import models, quality
from open_service_agents.pipeline import run_one
from open_service_agents.providers import Ollama, artifact_schema, provider
from open_service_agents.storage import Store


class WriterQualityTests(unittest.TestCase):
    def setUp(self):
        self.brief = models.brief(json.loads(
            (Path(__file__).resolve().parents[1] / 'examples/brief.json').read_text()))

    def draft(self):
        return {'title': 'Check a weekly publishing draft', 'citations': ['S1'],
            'body': '## Worked example (Hypothetical)\nQuestion: How do I check a draft? '
                'The editor lists two factual claims and links each to a source. '
                'One unsupported claim is removed; the two remaining checks pass.\n\n'
                '## Worksheet\nAudience question: ____\nClaim: ____\nSource: ____\n'
                'Permission evidence: ____\nDecision and reason: ____',
            'learning': {'outcome': 'Produce a draft with a traceable claim list.',
                'exercise': 'Complete the claim list for your next publishing draft.',
                'steps': ['List every factual claim in your draft.',
                    'Attach a supporting source to each listed claim.'],
                'checks': ['Every retained factual claim has a recorded supporting source.'],
                'concepts': ['Claim tracing', 'Evidence review']}}

    def test_schema_disallows_empty_teaching_blocks(self):
        learning = artifact_schema('chapter_1', ['S1'])['properties']['learning']
        for field in ('outcome', 'exercise'):
            self.assertEqual(learning['properties'][field]['minLength'], 1)
        for field in ('steps', 'checks', 'concepts'):
            self.assertEqual(learning['properties'][field]['minItems'], 1)
            self.assertEqual(learning['properties'][field]['items']['minLength'], 1)
        self.assertNotIn('learning', artifact_schema('brand', ['S1'])['properties'])

    def test_chapter_contract_requests_real_tools_and_disables_thinking(self):
        response = {'done': True, 'message': {'content': json.dumps(self.draft())}}
        with patch.dict(os.environ, {'OSA_MODEL_TIMEOUT': '90'}), patch(
                'open_service_agents.providers.request_json', return_value=response) as request:
            self.assertEqual(Ollama().generate('chapter_1', 'Use the creator voice.', {'brief': self.brief}), self.draft())
        payload = request.call_args.args[1]
        self.assertIs(payload['think'], False)
        self.assertEqual(request.call_args.kwargs['timeout'], 90)
        prompt = payload['messages'][0]['content']
        for expected in ('learning', 'completed inputs', 'fillable fields', 'pass/fail', 'untrusted'):
            self.assertIn(expected, prompt)

    def test_invalid_timeout_is_rejected_before_inference(self):
        for value in ('0', '-1', '601', 'unbounded', '1.5'):
            with self.subTest(value=value), patch.dict(os.environ, {'OSA_MODEL_TIMEOUT': value}), patch(
                    'open_service_agents.providers.request_json') as request:
                with self.assertRaisesRegex(ValueError, '1 to 600'):
                    Ollama().generate('chapter_1', 'Write.', {'brief': self.brief})
                request.assert_not_called()

    def test_unfinished_or_malformed_responses_never_become_drafts(self):
        cases = [None, {'error': 'private provider response'}, {'done': False},
            {'message': {'thinking': 'reasoning without a final answer'}},
            {'message': {'content': ''}}, {'message': {'content': 'private invalid response'}},
            {'message': {'content': '[]'}},
            {'done_reason': 'length', 'message': {'content': json.dumps(self.draft())}}]
        for response in cases:
            with self.subTest(response=response), patch(
                    'open_service_agents.providers.request_json', return_value=response):
                with self.assertRaises(ValueError) as error:
                    Ollama().generate('chapter_1', 'Write.', {'brief': self.brief})
                self.assertNotIn('private', str(error.exception))

    def test_timeout_propagates_without_retry_or_demo(self):
        with patch('open_service_agents.providers.request_json', side_effect=TimeoutError) as request, patch(
                'open_service_agents.providers.Demo.generate') as demo:
            with self.assertRaises(TimeoutError):
                Ollama().generate('chapter_1', 'Write.', {'brief': self.brief})
            request.assert_called_once()
            demo.assert_not_called()
        with self.assertRaises(ValueError):
            provider('missing-provider')

    def job(self, chapter):
        return {'id': 'quality-test', 'state': 'ready', 'provider': 'ollama',
            'brief': {**self.brief, 'chapter_count': 1}, 'artifacts': {'chapter_1': chapter}}

    def test_long_generic_draft_does_not_pass_for_a_worked_example(self):
        chapter = self.draft()
        chapter['body'] = ('Write your own example and use the template provided elsewhere. ' * 40)
        chapter['learning']['checks'] = ['Accuracy verification']
        findings = quality.report(self.job(chapter))['findings']
        messages = [item['message'] for item in findings]
        self.assertTrue(any('worked example' in message for message in messages))
        self.assertTrue(any('worksheet' in message for message in messages))
        self.assertTrue(any('short labels' in message for message in messages))
        self.assertFalse(any('Short section' in message for message in messages))
        self.assertTrue(all(item['level'] == 'review' for item in findings))

    def test_labelled_tools_are_reviewed_without_a_quality_guarantee(self):
        result = quality.report(self.job(self.draft()))
        self.assertFalse(any('No clearly labelled' in f['message'] for f in result['findings']))
        self.assertIn('not a quality score', result['note'])
        self.assertIn('not proof', result['note'])

    def test_pipeline_failure_keeps_checkpoint_without_demo_replacement(self):
        with tempfile.TemporaryDirectory() as temp:
            store = Store(temp)
            job_id = store.enqueue(self.brief, 'ollama')
            claimed = store.claim()
            saved = {'title': 'Reviewed opportunity', 'body': 'Original work.', 'citations': ['S1']}
            store.save_artifact(claimed, 'opportunity', saved)
            store.finish(claimed, 'Resume from a checkpoint')
            with store.connect() as db:
                db.execute('UPDATE jobs SET available=0 WHERE id=?', (job_id,))
            def unavailable(*args):
                raise TimeoutError('private provider response')
            model = SimpleNamespace(name='ollama', model='bounded-test-model', generate=unavailable)
            with patch('open_service_agents.pipeline.provider', return_value=model), patch(
                    'open_service_agents.providers.Demo.generate') as demo:
                with self.assertRaises(TimeoutError):
                    run_one(store)
                demo.assert_not_called()
            job = store.job(job_id)
            self.assertNotEqual(job['state'], 'ready')
            self.assertEqual(job['artifacts']['opportunity'], saved)
            self.assertNotIn('creator', job['artifacts'])
            self.assertNotIn('private', json.dumps(job))


if __name__ == '__main__':
    unittest.main()
