"""Explainable editorial diagnostics. These checks cannot certify factual accuracy."""
import re


def report(job):
    artifacts = job['artifacts']
    count = job['brief'].get('chapter_count', 3)
    chapters, findings = [], []
    source_use = {s['id']: [] for s in job['brief']['sources']}
    seen = {}
    seen_paragraphs = {}
    if job['state'] != 'ready':
        findings.append({'level': 'attention', 'stage': 'product', 'message': 'Generation is not complete.'})
    if job['provider'] == 'demo':
        findings.append({'level': 'attention', 'stage': 'product', 'message': 'Demonstration fixture. This edition cannot be sold through checkout.'})
    for i in range(1, count + 1):
        stage = f'chapter_{i}'
        a = artifacts.get(stage)
        if not a:
            findings.append({'level': 'attention', 'stage': stage, 'message': 'Chapter is missing.'})
            continue
        words = len(re.findall(r'\b\w+\b', a['body']))
        chapters.append({'stage': stage, 'title': a['title'], 'words': words, 'citations': a['citations']})
        if words < 250:
            findings.append({'level': 'review', 'stage': stage, 'message': f'Short section ({words} words). Check whether the exercise and worked example are usable.'})
        from .learning import blocks
        teaching=blocks(a)
        if not teaching['exercise'] or not teaching['checks']:
            findings.append({'level':'review','stage':stage,'message':'Add a chapter-specific assignment and observable success checks before publication.'})
        elif any(len(re.findall(r'\b\w+\b',check))<5 for check in teaching['checks']):
            findings.append({'level':'review','stage':stage,'message':'Some success checks are short labels. Replace them with observable pass/fail statements.'})
        # Headings are a review aid, not a semantic quality verdict. A paragraph that
        # merely tells the reader to make an example must not satisfy this check.
        labelled = {name: bool(re.search(pattern, a['body'], re.I | re.M)) for name, pattern in {
            'worked example': r'^\s*(?:#{1,6}\s+|\*\*)(?:hypothetical\s+)?(?:worked\s+example|example\s+walkthrough)\b',
            'worksheet': r'^\s*(?:#{1,6}\s+|\*\*)(?:reusable\s+|fillable\s+)?(?:worksheet|template)\b'
        }.items()}
        for name, present in labelled.items():
            if not present:
                findings.append({'level':'review','stage':stage,
                    'message':f'No clearly labelled {name} detected. Confirm that the chapter includes the actual completed example or fillable tool, rather than only instructions to create one.'})
        if teaching['steps'] and any(len(re.findall(r'\b\w+\b', step)) < 5 for step in teaching['steps']):
            findings.append({'level':'review','stage':stage,'message':'Some learning steps are short labels. Check that each gives a specific action and reader output.'})
        normalized = re.sub(r'\W+', ' ', a['body']).lower().strip()
        if normalized in seen:
            findings.append({'level': 'attention', 'stage': stage, 'message': f'Body repeats {seen[normalized]} exactly apart from punctuation. Replace duplicate material.'})
        seen[normalized] = stage
        # These are review prompts, not semantic or factual certification.
        for paragraph in a['body'].split('\n\n'):
            if paragraph.lstrip().startswith(('#','-','*','```','~~~')):
                continue
            key=re.sub(r'\W+',' ',paragraph).lower().strip()
            if len(key.split())<25:
                continue
            if key in seen_paragraphs:
                findings.append({'level':'review','stage':stage,'message':'A substantial paragraph repeats '+seen_paragraphs[key]+'. Check for filler or accidental duplication.'})
                break
            seen_paragraphs[key]=stage
        from .reading import blocks as reading_blocks
        citation_text='\n'.join(block['text'] for block in reading_blocks(a['body']) if block['kind']!='code' and 'text' in block)
        inline_ids={source for marker in re.findall(r'\[(S\d+(?:\s*,\s*S\d+)*)\]',citation_text)
                    for source in re.findall(r'S\d+',marker)}
        if inline_ids-set(source_use):
            findings.append({'level':'attention','stage':stage,'message':'The body mentions source IDs absent from the supplied evidence. Check citation support.'})
        elif inline_ids-set(a['citations']):
            findings.append({'level':'review','stage':stage,'message':'Some source IDs in the body are missing from this section\'s citation list.'})
        for source in a['citations']:
            if source in source_use:
                source_use[source].append(stage)
            else:
                findings.append({'level': 'attention', 'stage': stage, 'message': f'Unknown citation: {source}.'})
        from .reading import blank_field
        editorial_lines='\n'.join(line for line in a['body'].splitlines() if not blank_field(line))
        if re.search(r'\[(?:insert|todo|tbd|creator|your\b)[^\]]*\]|\b(?:TODO|TBD)\b', editorial_lines, re.I):
            findings.append({'level': 'attention', 'stage': stage, 'message': 'Possible unfinished placeholder. Review before publishing.'})
    sources = [{'id': s['id'], 'title': s['title'], 'url': s['url'], 'rights': s['rights'], 'chapters': source_use[s['id']]}
               for s in job['brief']['sources']]
    return {'job_id': job['id'], 'chapters': chapters, 'total_words': sum(c['words'] for c in chapters),
            'expected_chapters': count, 'findings': findings, 'sources': sources,
            'note': 'Structural checks only. Citation presence is not proof that a claim is supported; word count is not a quality score. Review evidence, rights and reader outcomes yourself.'}
