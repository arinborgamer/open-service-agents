"""Shared, editable teaching blocks for product pages, workbooks and maps."""
import re


def blocks(chapter):
    if chapter.get('learning'):
        return chapter['learning']
    # Older chapters keep their actual exercise text; never manufacture a lesson to fill a page.
    sections, heading = {}, 'Introduction'
    for line in chapter['body'].splitlines():
        if re.match(r'^#{1,6}\s+',line):
            heading=re.sub(r'^#{1,6}\s+','',line).strip()
        else:
            sections.setdefault(heading,[]).append(line)
    def extract(pattern):
        return '\n'.join('\n'.join(lines).strip() for name,lines in sections.items()
                         if re.search(pattern,name,re.I)).strip()
    def lines(pattern):
        return [re.sub(r'^(?:[-*]\s+|\d+[.)]\s+)','',line).strip()
                for line in extract(pattern).splitlines() if line.strip()][:6]
    return {'outcome':'', 'exercise':extract(r'exercise|practice|worksheet|try it|assignment'),
            'steps':lines(r'step|process|method|exercise|practice'),
            'checks':lines(r'check|review|success|acceptance'),
            'concepts':[h for h in sections if h!='Introduction'][:5]}


def worksheet(chapter):
    """Keep the actual template, including nested headings, without the next lesson."""
    result=[]
    depth=None
    fence=None
    for line in chapter['body'].splitlines():
        marker=re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$',line)
        if fence is not None:
            if depth is not None:
                result.append(line)
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                fence=None
            continue
        if marker:
            fence=(marker[1][0],len(marker[1]))
            if depth is not None:
                result.append(line)
            continue
        heading=re.match(r'^ {0,3}(#{1,6})[ \t]+(.+)',line)
        if heading:
            level=len(heading[1])
            if depth is not None and level <= depth:
                break
            if depth is None and re.search(r'\bworksheet\b',heading[2],re.I):
                depth=level
                continue
        if depth is not None:
            result.append(line)
    return '\n'.join(result).strip()


def workbook_body(chapter):
    item=blocks(chapter)
    parts=[]
    if item['outcome']:
        parts += ['### Your outcome',item['outcome']]
    parts += ['### Your assignment',item['exercise'] or
              'An assignment has not been supplied for this chapter. Add a creator-approved exercise before publication.']
    if item['steps']:
        parts += ['### Work through it','\n'.join(f'{i}. {step}' for i,step in enumerate(item['steps'],1))]
    parts += ['### Your working space',worksheet(chapter) or
              'Notes and result:\n\n________________________________________________\n\n________________________________________________']
    if item['checks']:
        parts += ['### Check your result','\n'.join('- '+s for s in item['checks'])]
    return '\n\n'.join(parts)
