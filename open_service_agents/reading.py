"""Small shared reader blocks; source text is data, never executable markup."""
import re


def blank_field(line):
    value=re.sub(r'^\s*[-*]\s+','',line).strip()
    match=re.fullmatch(r'(?:\*\*)?([^:\n]{1,160}):(?:\*\*)?\s*(.+)',value)
    if not match:
        return None
    answer=match[2].strip()
    if len(answer)>240:
        return None
    if not re.fullmatch(r'_{3,}|\[(?:fill\b|your\b|write\b|record\b|name\b|state\b|list\b|supported\b|select\b|choose\b|enter\b|note\b|specify\b|explain\b)[^\]]*\]',answer,re.I):
        return None
    return {'label':match[1].replace('**','').strip(),'hint':answer.strip('[]')}


def blocks(body):
    result=[]; paragraph=[]; fields=[]; code=[]; fence=None
    def flush():
        if paragraph:
            result.append({'kind':'paragraph','text':' '.join(paragraph)});paragraph.clear()
        if fields:
            result.append({'kind':'fields','items':fields.copy()});fields.clear()
    for line in body.splitlines():
        marker=re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$',line)
        if fence:
            if marker and marker[1][0]==fence[0] and len(marker[1])>=fence[1] and not marker[2].strip():
                result.append({'kind':'code','text':'\n'.join(code)});code=[];fence=None
            else:
                code.append(line)
            continue
        if marker:
            flush();fence=(marker[1][0],len(marker[1]));continue
        if not line.strip():
            # Blank lines between worksheet entries are normal, not separate cards.
            if paragraph:flush()
            continue
        row=re.match(r'^\s*[-*]\s+(Row\s+\d{1,5})\s*[-–]\s*(.+)',line,re.I)
        if row and 2<=len(row[2].split('|'))<=12:
            cells=[blank_field(part) for part in row[2].split('|')]
            if all(cells) and all(len(row[1])+3+len(cell['label'])<=160 for cell in cells):
                if paragraph:flush()
                fields.extend({**cell,'label':row[1]+' · '+cell['label']} for cell in cells)
                continue
        field=blank_field(line)
        if field:
            if paragraph:flush()
            fields.append(field);continue
        flush_fields=bool(fields)
        if flush_fields:flush()
        heading=re.match(r'^ {0,3}#{1,6}\s+(.+)',line)
        bullet=re.match(r'^\s*(?:[-*]\s+|\d+[.)]\s+)(.+)',line)
        if heading:
            flush();result.append({'kind':'heading','text':heading[1]})
        elif bullet:
            flush();result.append({'kind':'bullet','text':line.strip()})
        else:
            paragraph.append(line.strip())
    flush()
    if fence:result.append({'kind':'code','text':'\n'.join(code)})
    return result
