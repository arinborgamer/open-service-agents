"""Run a temporary, fictional-data preview. No saved owner configuration is loaded."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from open_service_agents import projects
from open_service_agents.pipeline import run_one
from open_service_agents.server import make_server
from open_service_agents.storage import Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8789)
    args = parser.parse_args()
    # Configuration changes affect this preview process only. Never read runtime.env.
    for key in tuple(os.environ):
        if key.startswith(('OSA_', 'RAZORPAY_')) or key == 'BRAVE_API_KEY':
            os.environ.pop(key, None)
    os.environ.update({'OSA_API_TOKEN':'creator-preview-only-token-000000000000000000',
        'OSA_DOWNLOAD_SECRET':'creator-preview-only-download-00000000000000',
        'RAZORPAY_WEBHOOK_SECRET':'creator-preview-only-webhook-00000000000000',
        'OSA_MAIL_ENABLED':'false','OSA_IMAP_ENABLED':'false','OSA_ROUTE_ENABLED':'false',
        'OSA_LIVE_TRANSFERS':'false','OSA_LIVE_PAYMENTS':'false','OSA_PAYMENT_MODE':'test',
        'OSA_PUBLIC_URL':f'http://127.0.0.1:{args.port}'})
    with tempfile.TemporaryDirectory(prefix='osa-creator-preview-') as folder:
        store = Store(folder)
        examples = [
            ('The study desk', 'A calmer revision week', 'Students planning a revision week', 'shortlist', 'Review whether a workbook would help.'),
            ('Kitchen table', 'A week of simpler meals', 'New home cooks', 'discussion', 'Ask which reader questions repeat most often.'),
            ('Small studio', 'Your first content workflow', 'Independent educational creators', 'agreed', 'Collect the permitted source notes.'),
            ('Dev notebook', 'A practical project journal', 'Beginner developers', 'agreed', 'Review the sample product pack.')]
        for index, (name, title, audience, stage, action) in enumerate(examples):
            p = projects.save(store, {'name':name,'profile_url':f'https://example.com/fictional-creator-{index}',
                'product_title':title,'audience':audience,'problem':'Turn scattered knowledge into a repeatable weekly practice.',
                'status':stage,'next_action':action,'notes':'Fictional preview record. No real creator or business agreement.',
                'agreement_notes':'Fictional agreement fixture for interface testing only.' if stage=='agreed' else ''})
            if index == 3:
                p = projects.source(store, {'project_id':p['id'],'version':p['version'],'title':'Fictional project-journal notes',
                    'url':p['profile_url']+'/notes','text':'Start with a small goal. Record the problem, your approach and what you learned. Review the evidence at the end of each week.',
                    'kind':'notes','rights':'owned','permission_note':'Synthetic preview material.'})
                result = projects.generate(store,{'id':p['id'],'version':p['version'],'provider':'demo'})
                run_one(store)
                p = projects.get(store,p['id'])
                projects.save(store,{**p,'status':'review'})
        print(f'Fictional preview: http://127.0.0.1:{args.port}/studio?preview=1', flush=True)
        print('No background sending, generation, or payment workers are started.', flush=True)
        make_server(store,port=args.port,preview=True).serve_forever()


if __name__ == '__main__':
    main()
