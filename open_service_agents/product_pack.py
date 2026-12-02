"""Editable companions derived from saved chapters; no extra model or network calls."""
import html
import json
import re
import textwrap
from .learning import blocks, workbook_body


def _chapters(job):
    return [job['artifacts'][f'chapter_{i}'] for i in range(1, job['brief'].get('chapter_count', 3) + 1)
            if f'chapter_{i}' in job['artifacts']]


def _topics(chapter):
    if chapter.get('learning'):
        return chapter['learning']['concepts']
    lines = chapter['body'].splitlines()
    topics = [re.sub(r'^(?:#{1,6}\s+|[-*]\s+|\d+[.)]\s+)', '', line).strip()
              for line in lines if re.match(r'^(?:#{1,6}\s+|[-*]\s+|\d+[.)]\s+)', line)]
    return list(dict.fromkeys(t for t in topics if t))[:4]


def companions(job):
    if job['state'] != 'ready':
        raise ValueError('Complete the draft before exporting its companions.')
    title = job['brief']['topic']
    chapters = _chapters(job)
    label = 'DEMONSTRATION FIXTURE — NOT FOR SALE' if job['provider'] == 'demo' else 'EDITORIAL DRAFT — creator review required'
    workbook = [f'# {title} · working notebook', label,
                'Assignments and success checks from the current chapter edition. Review with the creator before publication.']
    checklist = [f'# {title} · review checklist', label]
    mindmap = ['mindmap', '  root["' + _mermaid(title) + '"]']
    tree = {'title': title, 'status': label, 'chapters': []}
    for index, chapter in enumerate(chapters, 1):
        topics = _topics(chapter)
        teaching = blocks(chapter)
        workbook += [f'## {index}. {chapter["title"]}',
                     'Source references: ' + ', '.join(chapter['citations']),
                     workbook_body(chapter)]
        checklist.append(f'## {index}. {chapter["title"]}')
        checklist.extend('- [ ] '+check for check in teaching['checks'])
        if not teaching['checks']:
            checklist.append('- [ ] Ask the creator to supply observable success checks for this section.')
        mindmap.append('    ["' + _mermaid(chapter['title']) + '"]')
        mindmap.extend('      ["' + _mermaid(topic) + '"]' for topic in topics)
        tree['chapters'].append({'title': chapter['title'], 'topics': topics, 'citations': chapter['citations'],
                                'outcome':teaching['outcome'],'exercise':teaching['exercise'],'checks':teaching['checks']})
    checklist += ['- [ ] Check factual claims against the supplied sources.',
                  '- [ ] Confirm permission for text, artwork and branding.',
                  '- [ ] Have the creator review the actual final files.',
                  '- [ ] Verify delivery and customer support before launch.']
    return {'workbook.md': '\n\n'.join(workbook), 'checklist.md': '\n'.join(checklist),
            'mindmap.mmd': '\n'.join(mindmap), 'mindmap.json': json.dumps(tree, ensure_ascii=False, indent=2),
            'learning-blocks.json':json.dumps([{'title':c['title'],**blocks(c)} for c in chapters],ensure_ascii=False,indent=2),
            'mindmap.svg': _svg(title, chapters, label, job['brief'].get('design'))}


def _mermaid(value):
    # Encode syntax delimiters as Mermaid entities; never interpolate executable directives.
    return ''.join(c if c.isalnum() or c in ' .,!?/-' else f'#{ord(c)};' for c in value.replace('\n', ' '))[:1000]


def _svg(title, chapters, label, design=None):
    if design:
        from .product_design import palette_for, resolve
        palette=palette_for(resolve(design,title))
    else:
        palette={'paper':'#f1f5fa','ink':'#173557','muted':'#485f7c','accent':'#91abc8','tint':'#c8d6e6'}
    height = 180 + 190 * max(1, len(chapters))
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" aria-labelledby="title desc">',
             '<title id="title">' + html.escape(title) + ' — chapter map</title>',
             '<desc id="desc">Chapter concepts connect to their practical exercises and outcomes. Full text is available in mindmap.json.</desc>',
             f'<rect width="1200" height="{height}" fill="{palette["paper"]}"/>',
             f'<text x="44" y="42" font-family="sans-serif" font-size="13" fill="{palette["muted"]}">' + html.escape(label) + '</text>',
             f'<text x="44" y="85" font-family="sans-serif" font-size="25" fill="{palette["ink"]}">' + html.escape(title[:65]) + '</text>',
             f'<path d="M60 120 V{height-70}" fill="none" stroke="{palette["accent"]}" stroke-width="3"/>']
    for index, chapter in enumerate(chapters):
        y = 150 + index * 190
        teaching=blocks(chapter)
        parts += [f'<path d="M60 {y+55} H90 M440 {y+55} H470" fill="none" stroke="{palette["accent"]}" stroke-width="2"/>',
                  f'<rect x="90" y="{y}" width="350" height="145" rx="12" fill="white" stroke="{palette["tint"]}"/>']
        for n,line in enumerate(textwrap.wrap(chapter['title'],32)[:3]):
            parts.append(f'<text x="110" y="{y+30+n*23}" font-family="sans-serif" font-size="17" fill="{palette["ink"]}">'+html.escape(line)+'</text>')
        parts.append(f'<text x="110" y="{y+126}" font-family="sans-serif" font-size="12" fill="{palette["muted"]}">Sources: '+html.escape(', '.join(chapter['citations']))+'</text>')
        nodes=[('CONCEPTS', ' · '.join(_topics(chapter))),('PRACTICE',teaching['exercise']),('OUTCOME',teaching['outcome'])]
        for col,(heading,text) in enumerate(nodes):
            x=470+col*235
            if col:parts.append(f'<path d="M{x-15} {y+55} H{x}" stroke="{palette["accent"]}" stroke-width="2"/>')
            parts.append(f'<rect x="{x}" y="{y}" width="220" height="145" rx="12" fill="{palette["tint"]}"/>')
            parts.append(f'<text x="{x+14}" y="{y+24}" font-family="sans-serif" font-size="10" fill="{palette["accent"]}">'+heading+'</text>')
            for n,line in enumerate(textwrap.wrap(text or 'Creator input needed',25)[:5]):
                parts.append(f'<text x="{x+14}" y="{y+48+n*18}" font-family="sans-serif" font-size="12" fill="{palette["ink"]}">'+html.escape(line)+'</text>')
    return ''.join(parts) + '</svg>'
