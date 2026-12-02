"""Build an isolated three-page design study; never edits Studio or calls providers."""
import argparse
import html
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = {
    'title': 'From idea to publication',
    'subtitle': 'One guide. A clear next step.',
    'audience': 'A practical starting point for independent educational creators.',
    'credit': 'Original workflow sample',
    'source': 'Original internal author notes S1–S3. No real creator material used.',
    'phases': [
        ['Prepare', 'Name the reader and check your evidence.', 'Reader & evidence card'],
        ['Publish', 'Give each check an owner and a next action.', 'Publication tracker'],
        ['Review', 'Record what happened. Choose one adjustment.', 'Review memo'],
    ],
    'lesson_title': 'Choose the question before you write.',
    'lesson_intro': 'Start with one person and one question. Then name what that person will make or decide after reading. This gives your draft a clear boundary.',
    'steps': [
        ['Name your reader', 'Choose a specific person in a specific situation.'],
        ['Define the useful result', 'Write down the card, decision or task the reader will finish.'],
        ['Check the promise', 'Connect factual claims to a genuine source. Mark anything unsupported as needs checking.'],
    ],
    'example': [
        ['Reader', 'A solo educational creator preparing one guide.'],
        ['Question', 'Which checks should I finish before publication?'],
        ['Result', 'A completed publication card and a short task list.'],
    ],
    'hold': '“This process doubles audience growth” has no support in these notes. Hold that claim out of the draft.',
    'next': 'Complete the card on the next page. If you cannot support a claim, mark it needs checking and name the next action.',
    'groups': [
        ['01', 'People & purpose', ['Working topic', 'Intended reader', 'Reader question', 'Intended reader output', 'Scope / exclusions']],
        ['02', 'Evidence', ['Factual claim', 'Supporting note / source ID', 'Support status: supported / inference / needs checking']],
        ['03', 'Your next move', ['Accuracy checker', 'Next action']],
    ],
}

CSS = '''
@font-face{font-family:Manrope;src:url(fonts/Manrope-Regular.ttf);font-weight:400}
@font-face{font-family:Manrope;src:url(fonts/Manrope-Bold.ttf);font-weight:700}
@font-face{font-family:SourceSerif;src:url(fonts/SourceSerif4-Regular.ttf)}
:root{--ink:#19352e;--accent:#176653;--muted:#49685d;--line:#bbd5c9;--tint:#edf5ef}
*{box-sizing:border-box}body{margin:0;background:#dce5df;color:var(--ink);font:16px/1.6 Manrope,Arial,sans-serif}
.sheet{position:relative;width:210mm;min-height:297mm;margin:28px auto;padding:19mm 18mm 22mm;background:#fff;box-shadow:0 12px 60px #19352e18;overflow-wrap:anywhere}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
h1,h2,h3,p{margin:0}h1{font-size:73px;line-height:1.04;letter-spacing:-.065em;max-width:610px;margin:36px 0 24px}h2{font-size:40px;line-height:1.15;letter-spacing:-.04em;margin:21px 0}h3{font-size:17px;line-height:1.4}
.dek{font:25px/1.4 SourceSerif,Georgia,serif;max-width:540px}.audience{color:var(--muted);font-size:14px;margin-top:16px;max-width:480px}.credit{margin-top:28px;font-size:12px}
.route{margin-top:60px;border-top:2px solid var(--accent)}.phase{display:grid;grid-template-columns:44px 1fr 180px;align-items:center;gap:16px;padding:25px 0;border-bottom:1px solid var(--line)}.phase-number{font-size:13px;color:var(--accent)}.phase p{font-size:13px;color:var(--muted);margin-top:3px}.tool{font-size:12px;font-weight:700;padding:10px 12px;border:1px solid var(--line);border-radius:4px}
.edition{position:absolute;bottom:15mm;left:18mm;right:18mm;display:flex;justify-content:space-between;gap:20px;border-top:1px solid var(--line);padding-top:10px;font-size:10px;color:var(--muted)}
.intro{font:19px/1.65 SourceSerif,Georgia,serif;max-width:590px}.steps{margin:25px 0}.step{display:grid;grid-template-columns:28px 1fr;gap:12px;margin:18px 0}.step b{color:var(--accent)}.step p{font-size:14px;color:var(--muted);margin-top:3px}
.example{background:var(--tint);border-radius:6px;padding:24px;margin:20px 0}.example h3{margin-bottom:16px}.example dl{margin:0}.example dl div{display:grid;grid-template-columns:76px 1fr;gap:16px;margin-top:12px}.example dt{font-size:12px;font-weight:700;color:var(--accent)}.example dd{margin:0;font-size:14px}.hold{border-left:3px solid var(--accent);padding-left:16px;margin:21px 0;font-size:13px}.next{font-size:14px;margin-top:22px}.note{font-size:11px;color:var(--muted);margin-top:17px}
.worksheet h2{max-width:540px;font-size:37px}.worksheet .intro{font-size:17px}.field-group{margin-top:24px}.group-title{display:flex;gap:12px;align-items:center;border-bottom:2px solid var(--accent);padding-bottom:8px;margin-bottom:12px}.group-title span{font-size:11px;color:var(--accent)}.fields{display:grid;grid-template-columns:1fr 1fr;gap:14px 24px}.field:last-child:nth-child(odd){grid-column:1/-1}.field label{display:block;font-size:11px;color:var(--muted)}.answer{height:31px;border-bottom:1px solid var(--line)}.worksheet .note{padding:12px 14px;background:var(--tint);margin-top:23px;border-radius:4px}
@media(max-width:700px){.sheet{width:100%;min-height:0;margin:0 0 18px;padding:30px 24px 90px;box-shadow:none}h1{font-size:52px}h2{font-size:32px}.route{margin-top:35px}.phase{grid-template-columns:24px 1fr;gap:10px}.tool{grid-column:2;width:fit-content}.edition{left:24px;right:24px;bottom:22px}.fields{grid-template-columns:1fr}.field:last-child:nth-child(odd){grid-column:auto}.example{padding:19px}.example dl div{grid-template-columns:1fr;gap:3px}.worksheet h2{font-size:32px}}
@page{size:A4;margin:0}@media print{body{background:white}.sheet{width:210mm;height:297mm;min-height:0;margin:0;box-shadow:none;break-after:page}.sheet:last-child{break-after:auto}}
'''


def render(data):
    def text(value):
        if not isinstance(value, str) or not value.strip() or len(value) > 600:
            raise ValueError('Sample copy must be nonempty text of at most 600 characters.')
        return html.escape(value)

    def footer(page):
        return f'<footer class="edition"><span>Internal design sample · editorial review required</span><span>{page} / 3</span></footer>'

    phases=''.join(f'<div class="phase"><span class="phase-number">{i:02d}</span><div><h3>{text(name)}</h3><p>{text(description)}</p></div><span class="tool">{text(tool)}</span></div>' for i,(name,description,tool) in enumerate(data['phases'],1))
    steps=''.join(f'<div class="step"><b>{i:02d}</b><div><h3>{text(title)}</h3><p>{text(body)}</p></div></div>' for i,(title,body) in enumerate(data['steps'],1))
    example=''.join(f'<div><dt>{text(label)}</dt><dd>{text(value)}</dd></div>' for label,value in data['example'])
    groups=''.join('<section class="field-group"><div class="group-title"><span>'+text(number)+'</span><h3>'+text(title)+'</h3></div><div class="fields">'+''.join('<div class="field"><label>'+text(label)+'</label><div class="answer" aria-hidden="true"></div></div>' for label in labels)+'</div></section>' for number,title,labels in data['groups'])
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+text(data['title'])+' · design sample</title><link rel="stylesheet" href="sample.css"></head><body><main>'+f'''
<section class="sheet cover" aria-label="Cover"><p class="eyebrow">A working guide for creators</p><h1>{text(data['title'])}</h1><p class="dek">{text(data['subtitle'])}</p><p class="audience">{text(data['audience'])}</p><p class="credit">{text(data['credit'])}</p><div class="route" aria-label="Three-phase workflow">{phases}</div>{footer(1)}</section>
<section class="sheet lesson" aria-label="Lesson"><p class="eyebrow">Prepare / Lesson 01</p><h2>{text(data['lesson_title'])}</h2><p class="intro">{text(data['lesson_intro'])}</p><div class="steps">{steps}</div><aside class="example"><h3>A filled-in example <span class="eyebrow">/ hypothetical</span></h3><dl>{example}</dl></aside><p class="hold">{text(data['hold'])}</p><p class="next"><strong>Your next step.</strong> {text(data['next'])}</p><p class="note">Source: original internal notes S1. Example adapted from those notes.</p>{footer(2)}</section>
<section class="sheet worksheet" aria-label="Worksheet"><p class="eyebrow">Prepare / Your working page</p><h2>Reader &amp; evidence card</h2><p class="intro">Choose one piece you plan to publish. Use short answers. Start with people and purpose, then check the claim.</p>{groups}<p class="note"><strong>Before you move on:</strong> Can you name the reader, the useful result and the next action? Keep unsupported claims out of the draft.</p>{footer(3)}</section>
</main></body></html>'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--content',type=Path,help='Optional edited copy of the generated content.json.')
    args=parser.parse_args()
    data=json.loads(args.content.read_text(encoding='utf-8')) if args.content else SAMPLE
    document=render(data)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'index.html').write_text(document,encoding='utf-8')
    (args.output/'sample.css').write_text(CSS,encoding='utf-8')
    (args.output/'content.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    fonts=args.output/'fonts';fonts.mkdir(exist_ok=True)
    for name in ('Manrope-Regular.ttf','Manrope-Bold.ttf','SourceSerif4-Regular.ttf','Manrope-OFL.txt','SourceSerif4-OFL.txt','PROVENANCE.json'):
        shutil.copy2(ROOT/'open_service_agents/assets/fonts'/name,fonts/name)
    (args.output/'README.txt').write_text('Internal three-page design study, not a published creator product.\nOpen index.html to read. Edit content.json and rebuild with --content to change copy; sample.css controls the design.\nSources: existing original internal S1–S3 notes from job 60170822d8954d2faa840fadb3c7bd0c. Hypothetical examples are labelled. No provider calls or Studio changes.\nPDF, if present, is a printable worksheet, not an interactive form.\n',encoding='utf-8')
    print(args.output.resolve()/'index.html')


if __name__ == '__main__':
    main()
