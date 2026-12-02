"""Versioned, editable product identities. Palette values are application-owned, never CSS input."""
import hashlib
import html
from pathlib import Path
import re
import threading

PALETTES = {
    'ocean': {'name':'Ocean blue', 'accent':'#135f92', 'paper':'#f2f8fc', 'tint':'#dfedf9', 'ink':'#183448', 'muted':'#486174'},
    'forest': {'name':'Forest green', 'accent':'#176653', 'paper':'#f4faf6', 'tint':'#e0f0e9', 'ink':'#183a30', 'muted':'#48645b'},
    'clay': {'name':'Warm terracotta', 'accent':'#a4402a', 'paper':'#fff7f2', 'tint':'#fbe3d8', 'ink':'#462e27', 'muted':'#73574a'},
    'violet': {'name':'Orchid violet', 'accent':'#6643a4', 'paper':'#f8f5fd', 'tint':'#eee4fb', 'ink':'#312345', 'muted':'#655374'},
    'amber': {'name':'Golden amber', 'accent':'#875304', 'paper':'#fffbef', 'tint':'#f8ecc7', 'ink':'#42341b', 'muted':'#6c5a37'},
    'slate': {'name':'Slate blue', 'accent':'#344e65', 'paper':'#f4f7fa', 'tint':'#e1e9f1', 'ink':'#213343', 'muted':'#536676'},
}
LAYOUTS = {'editorial':'Editorial guide', 'field-notes':'Field notes',
           'studio':'Visual studio', 'workshop':'Practice workbook', 'creator':'Creator guide'}
DEFAULT = {'palette':'auto', 'layout':'editorial'}
NEW_DEFAULT = {'palette':'auto', 'layout':'creator'}
FONT_DIRECTORY = Path(__file__).parent / 'assets' / 'fonts'
FONT_FILES = ('Manrope-Regular.ttf','Manrope-Bold.ttf','SourceSerif4-Regular.ttf','SourceSerif4-Bold.ttf',
              'Manrope-OFL.txt','SourceSerif4-OFL.txt','PROVENANCE.json')
_font_lock = threading.Lock()


def validate(value):
    if not isinstance(value, dict) or set(value) - {'palette','layout','version','accent','creator_label'}:
        raise ValueError('Choose a supported product design.')
    palette, layout = value.get('palette','auto'), value.get('layout',DEFAULT['layout'])
    if not isinstance(palette,str) or palette not in ('auto', *PALETTES) or not isinstance(layout,str) or layout not in LAYOUTS:
        raise ValueError('Choose a supported product palette and layout.')
    if type(value.get('version',1)) is not int or value.get('version',1) != 1:
        raise ValueError('Unsupported product design version.')
    clean = {'palette':palette, 'layout':layout}
    if value.get('accent'):
        accent=value['accent']
        if not isinstance(accent,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',accent):
            raise ValueError('Use a six-digit hex brand colour, such as #215ca8.')
        if contrast(accent,'#ffffff') < 4.5:
            raise ValueError('Choose a darker brand colour so white cover text remains readable.')
        clean['accent']=accent.lower()
    if value.get('creator_label'):
        from .models import text
        clean['creator_label']=text(value['creator_label'],'creator cover credit',150)
    return clean


def resolve(value, seed=''):
    clean = validate(value)
    if clean['palette'] == 'auto':
        clean['palette'] = tuple(PALETTES)[int.from_bytes(hashlib.sha256(seed.encode()).digest()[:4],'big') % len(PALETTES)]
    return {**clean, 'version':1}


def for_job(job):
    value = job['brief'].get('design')
    return resolve(value, job['brief']['topic']) if value is not None else None


def palette_for(design):
    p=dict(PALETTES[design['palette']])
    if design.get('accent'):
        p['accent']=design['accent']
        # A white reading surface preserves contrast for every accepted brand accent.
        p['paper']='#ffffff'
        rgb=[int(p['accent'][i:i+2],16) for i in (1,3,5)]
        p['tint']='#'+''.join(f'{round(c*.10+255*.90):02x}' for c in rgb)
    return p


def identity_css(design):
    if not design or not design.get('accent'):
        return ''
    p=palette_for(design)
    return 'body.theme-'+design['palette']+'{'+''.join('--pd-'+k+':'+p[k]+';' for k in ('accent','paper','tint','ink','muted'))+'}'


def contrast(a,b):
    def luminance(value):
        components = [int(value[i:i+2],16)/255 for i in (1,3,5)]
        linear = [c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in components]
        return sum(c*w for c,w in zip(linear,(.2126,.7152,.0722)))
    lighter,darker = sorted((luminance(a),luminance(b)),reverse=True)
    return (lighter+.05)/(darker+.05)


def catalog():
    return {'palettes':[{'id':key,**palette} for key,palette in PALETTES.items()],
            'layouts':[{'id':key,'name':name} for key,name in LAYOUTS.items()]}


def font_assets():
    return {'fonts/'+name:(FONT_DIRECTORY/name).read_bytes() for name in FONT_FILES}


def stylesheet():
    fonts = ''.join(f'@font-face{{font-family:"{family}";font-style:normal;font-weight:{weight};font-display:swap;src:url("fonts/{name}") format("truetype")}}'
                    for family,weight,name in [('Manrope',400,'Manrope-Regular.ttf'),('Manrope',700,'Manrope-Bold.ttf'),
                        ('Source Serif 4',400,'SourceSerif4-Regular.ttf'),('Source Serif 4',700,'SourceSerif4-Bold.ttf')])
    palettes = ''.join('.theme-'+key+'{'+''.join('--pd-'+name+':'+palette[name]+';' for name in ('accent','paper','tint','ink','muted'))+'}'
                       for key,palette in PALETTES.items())
    return fonts + palettes + '''
.design-preview{border:1px solid var(--pd-tint);border-radius:16px;overflow:hidden;background:var(--pd-paper);color:var(--pd-ink);margin-top:14px}
.design-preview-header{background:var(--pd-accent);color:white;padding:18px;font:700 18px/1.4 Manrope,sans-serif;overflow-wrap:anywhere}
.design-preview-body{padding:18px;font:17px/1.6 "Source Serif 4",Georgia,serif}.design-preview small{display:block;font:13px/1.5 Manrope,sans-serif;color:var(--pd-muted);margin-top:12px}
.design-preview.layout-field-notes .design-preview-body{font-family:Manrope,sans-serif}.design-preview.layout-field-notes{border-left:7px solid var(--pd-accent)}
.reader{margin:0;background:var(--pd-paper);color:var(--pd-ink);font:19px/1.8 "Source Serif 4",Georgia,serif}
.reader *{box-sizing:border-box}.reader main{max-width:1000px;margin:auto;padding:42px 26px 72px}
.reader h1,.reader h2,.reader h3,.reader nav,.reader .reader-label,.reader .reader-footer{font-family:Manrope,Arial,sans-serif}
.reader h1{font-size:clamp(2.4rem,6vw,4.8rem);line-height:1.12;letter-spacing:-.05em;max-width:800px;overflow-wrap:anywhere}
.reader h2{font-size:clamp(1.6rem,3vw,2.4rem);line-height:1.25;letter-spacing:-.035em;overflow-wrap:anywhere}.reader h3{line-height:1.4}
.reader-cover{padding:clamp(28px,5vw,64px);border-radius:8px 54px 8px 8px;background:var(--pd-accent);color:#fff;position:relative;margin-bottom:28px}
.reader-cover p{max-width:650px}.reader-label{font-size:12px;letter-spacing:.16em;text-transform:uppercase}.reader-status{font:13px/1.6 Manrope,sans-serif;border-top:1px solid #ffffff66;padding-top:22px;margin-top:32px}
.reader nav{padding:28px 32px;background:var(--pd-tint);border-radius:18px;margin-bottom:32px}.reader nav strong{font-size:14px}.reader nav ol{margin-bottom:0;padding-left:24px}.reader nav a{color:var(--pd-accent);text-underline-offset:4px;font-size:15px}
.reader-section{background:#fff;border:1px solid var(--pd-tint);border-radius:18px;padding:clamp(24px,5vw,58px);margin-bottom:26px;scroll-margin-top:20px}.reader-section>h2{margin-top:8px;color:var(--pd-accent)}
.reader .reader-index{font:700 13px/1.4 Manrope,sans-serif;color:var(--pd-muted);letter-spacing:.12em}.reader-prose{max-width:70ch}.reader-prose p{margin:0 0 1.25em;overflow-wrap:anywhere}.reader-prose li{margin-bottom:10px;overflow-wrap:anywhere}.reader-prose blockquote{margin:20px 0;padding:22px;border-left:4px solid var(--pd-accent);background:var(--pd-tint)}
.reader-references{font:13px/1.6 Manrope,sans-serif;color:var(--pd-muted);border-top:1px solid var(--pd-tint);padding-top:20px;margin-top:30px;overflow-wrap:anywhere}
.reader-footer{font-size:13px;color:var(--pd-muted);padding:18px 0}.reader a:focus-visible{outline:3px solid var(--pd-accent);outline-offset:5px}
.reader.layout-field-notes{font-family:Manrope,Arial,sans-serif;font-size:17px}.reader.layout-field-notes .reader-cover{border-radius:22px}.reader.layout-field-notes .reader-section{border-left:8px solid var(--pd-accent)}
.reader.layout-field-notes .reader-prose h3{background:var(--pd-tint);padding:14px 18px;border-radius:9px}
.reader.layout-studio .reader-cover{min-height:500px;border-radius:0;display:flex;flex-direction:column;justify-content:flex-end;border-bottom:18px solid var(--pd-ink);padding-top:100px}
.reader.layout-studio .reader-cover:before{content:'';position:absolute;right:8%;top:8%;width:100px;height:100px;border:18px solid #ffffff40;border-radius:50%}
.reader.layout-studio .reader-section{border-radius:0;border:0;border-top:2px solid var(--pd-accent)}
.reader.layout-studio .reader-index{float:right}.reader.layout-studio h1{font-size:clamp(2.5rem,7vw,5.7rem)}
.reader.layout-workshop{font-family:Manrope,Arial,sans-serif;font-size:17px}.reader.layout-workshop .reader-cover{background:var(--pd-tint);color:var(--pd-ink);border:2px solid var(--pd-accent);border-radius:0 32px 32px 0;border-left:18px solid var(--pd-accent)}
.reader.layout-workshop .reader-status{border-color:var(--pd-accent)}.reader.layout-workshop .reader-section{border-radius:0 24px 24px 0;border-left:8px solid var(--pd-accent)}
.reader.layout-workshop .reader-prose h3{padding:12px 16px;background:var(--pd-tint);font-size:16px}
.reader-credit{font:700 15px/1.5 Manrope,sans-serif;letter-spacing:.03em}.reader-outcome{padding:20px 24px;background:var(--pd-tint);font:600 15px/1.6 Manrope,sans-serif;border-radius:8px;margin-bottom:24px}
.reader-art{display:block;width:min(100%,420px);max-height:320px;object-fit:contain;object-position:left center;margin-top:28px;border-radius:8px}
.store-shell[class*="theme-"]{--blue:var(--pd-accent);--ink:var(--pd-ink);background:var(--pd-paper);color:var(--pd-ink);font-family:Manrope,Arial,sans-serif}
.store-shell[class*="theme-"] .store-hero{padding:52px;border-radius:24px;background:var(--pd-accent);color:white}.store-shell[class*="theme-"] .store-hero h1,.store-shell[class*="theme-"] .store-hero a,.store-shell[class*="theme-"] .store-hero .eyebrow{color:white}
.store-shell[class*="theme-"] .store-section{background:#fff;border:1px solid var(--pd-tint);padding:32px;margin-top:22px;border-radius:18px}.store-shell[class*="theme-"] .prose{font-family:"Source Serif 4",Georgia,serif}.store-shell.layout-field-notes .prose{font-family:Manrope,sans-serif}
.store-shell.layout-studio .store-hero{border-radius:0;border-bottom:15px solid var(--pd-ink)}.store-shell.layout-studio .store-section{border-radius:0;border:0;border-top:2px solid var(--pd-accent)}
.store-shell.layout-workshop .store-hero{border-radius:0 24px 24px 0;border-left:12px solid var(--pd-ink)}.store-shell.layout-workshop .store-section{border-radius:0 20px 20px 0;border-left:6px solid var(--pd-accent)}
@media(max-width:600px){.reader main{padding:16px 14px 36px}.reader-cover{border-radius:6px 32px 6px 6px}.reader nav{padding:22px}.reader-section{padding:24px}.store-shell[class*="theme-"] .store-hero,.store-shell[class*="theme-"] .store-section{padding:24px}}
@media print{.reader{background:white;color:#111}.reader main{max-width:none;padding:0}.reader-cover{background:white!important;color:#111;border:2px solid var(--pd-accent)}.reader nav{background:white}.reader-section{break-before:page;border:0;padding:0}.reader h2,.reader h3{break-after:avoid}.reader-status{border-color:#aaa}}
.reader.layout-creator{font-family:Manrope,Arial,sans-serif;font-size:17px;background:#fff}
.reader.layout-creator main{max-width:920px}.reader.layout-creator .reader-cover{background:#fff;color:var(--pd-ink);border-radius:0;border-top:3px solid var(--pd-accent);padding:48px 0 32px}
.reader.layout-creator .reader-cover h1{font-size:clamp(2.4rem,7vw,4.5rem);max-width:760px}.reader.layout-creator .reader-status{color:var(--pd-muted);border-color:var(--pd-tint);font-size:12px}
.reader.layout-creator nav{background:#fff;border:1px solid var(--pd-tint);border-radius:4px}.reader.layout-creator .reader-section{border:0;border-top:2px solid var(--pd-accent);border-radius:0;padding:36px 0}
.reader.layout-creator .reader-section h2{color:var(--pd-ink)}.reader.layout-creator .reader-prose h3{font-size:19px;margin-top:32px;color:var(--pd-accent)}
.reader.layout-creator .reader-prose pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--pd-tint);padding:20px;font-size:14px}.reader-fields{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:24px 0}
.reader-field{border:1px solid var(--pd-tint);border-radius:4px;padding:16px;min-width:0}.reader-field strong,.reader-field span{display:block;font-size:13px;overflow-wrap:anywhere}.reader-field span{font-size:12px;color:var(--pd-muted);margin-top:6px}.reader-answer{height:42px;border-bottom:1px solid var(--pd-tint)}
@media(max-width:600px){.reader-fields{grid-template-columns:1fr}.reader.layout-creator .reader-cover{padding-top:26px}.reader.layout-creator .reader-section{padding:26px 0}}
'''


def _inline(value):
    escaped = html.escape(value)
    return re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', escaped)


def prose(body):
    parts,paragraph,items = [],[],[]
    def flush():
        if paragraph:
            parts.append('<p>'+_inline(' '.join(paragraph))+'</p>');paragraph.clear()
        if items:
            parts.append('<ul>'+''.join('<li>'+_inline(item)+'</li>' for item in items)+'</ul>');items.clear()
    for line in body.splitlines():
        value = line.strip()
        if not value:
            flush()
        elif re.match(r'^#{1,6}\s',value):
            flush();parts.append('<h3>'+_inline(re.sub(r'^#{1,6}\s+','',value))+'</h3>')
        elif re.match(r'^(?:[-*]\s+|\d+[.)]\s+)',value):
            if paragraph: flush()
            items.append(re.sub(r'^(?:[-*]\s+|\d+[.)]\s+)','',value))
        else:
            if items: flush()
            paragraph.append(value)
    flush()
    return ''.join(parts)


def sections(job, document='product'):
    result = []
    if document == 'product' and job['artifacts'].get('transformation'):
        item=job['artifacts']['transformation'];result.append({'id':'start','title':'Your starting point','body':item['body'],'citations':item['citations']})
    for i in range(1,job['brief'].get('chapter_count',3)+1):
        item=job['artifacts'].get(f'chapter_{i}')
        if not item: continue
        from .learning import blocks, workbook_body
        body=item['body'] if document == 'product' else workbook_body(item)
        result.append({'id':f'chapter-{i}','title':item['title'],'body':body,'citations':item['citations'],
                       'outcome':blocks(item)['outcome'] if document=='product' else ''})
    return result


def render_html(job, document='product'):
    design=for_job(job) or resolve(DEFAULT,job['brief']['topic']);palette=design['palette'];layout=design['layout']
    title=job['brief']['topic']+(' · Working notebook' if document == 'workbook' else '')
    label='Demonstration fixture — not for sale.' if job['provider']=='demo' else 'Editorial draft — review accuracy, attribution and rights before publication.'
    content=sections(job,document)
    if layout=='creator':content=[item for item in content if item['id']!='start']
    from .creator_layout import prose as creator_prose
    render_prose=creator_prose if layout=='creator' else prose
    cover='<header class="reader-cover"><span class="reader-label">'+html.escape(job['brief']['format'])+' / '+str(job['brief'].get('chapter_count',3))+' chapters</span><h1>'+html.escape(title)+'</h1><p>'+html.escape(job['brief']['audience'])+'</p><p class="reader-status">'+label+'</p></header>'
    credit=design.get('creator_label') or (job['brief'].get('creators') or [{}])[0].get('name','')
    if credit:
        cover=cover.replace('</header>','<p class="reader-credit">'+html.escape(credit)+'</p></header>')
    art=job['artifacts'].get('cover_art',{})
    if art.get('image') and re.fullmatch(r'[A-Za-z0-9+/=]+',art['image']):
        cover=cover.replace('</header>','<img class="reader-art" alt="AI-generated cover illustration; editorial review required" src="data:image/jpeg;base64,'+art['image']+'"></header>')
    toc='<nav aria-label="Contents"><strong>Your path through this '+('notebook' if document=='workbook' else 'guide')+'</strong><ol>'+''.join('<li><a href="#'+item['id']+'">'+html.escape(item['title'])+'</a></li>' for item in content)+'</ol></nav>'
    body=''.join('<section class="reader-section" id="'+item['id']+'"><p class="reader-index">'+str(i+1).zfill(2)+' / '+str(len(content)).zfill(2)+'</p><h2>'+html.escape(item['title'])+'</h2>'+('<div class="reader-outcome">'+html.escape(item['outcome'])+'</div>' if item.get('outcome') else '')+'<div class="reader-prose">'+render_prose(item['body'])+'</div><p class="reader-references">Source references: '+html.escape(', '.join(item['citations']))+'</p></section>' for i,item in enumerate(content))
    sources='<section class="reader-section"><h2>Sources</h2><div class="reader-prose">'+''.join('<p>'+html.escape('['+source['id']+'] '+source['title']+' — '+source['url'])+'</p>' for source in job['brief']['sources'])+'</div></section>'
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+'</title><style>'+stylesheet()+identity_css(design)+'</style></head><body class="reader theme-'+palette+' layout-'+layout+'"><main>'+cover+toc+body+sources+'<footer class="reader-footer">Take one section at a time. Return to the exercises when useful.</footer></main></body></html>'


def _register_fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    with _font_lock:
        for name,file in [('StudioSans','Manrope-Regular.ttf'),('StudioSansBold','Manrope-Bold.ttf'),('StudioSerif','SourceSerif4-Regular.ttf'),('StudioSerifBold','SourceSerif4-Bold.ttf')]:
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name,str(FONT_DIRECTORY/file)))
        pdfmetrics.registerFontFamily('StudioSans',normal='StudioSans',bold='StudioSansBold',italic='StudioSans',boldItalic='StudioSansBold')
        pdfmetrics.registerFontFamily('StudioSerif',normal='StudioSerif',bold='StudioSerifBold',italic='StudioSerif',boldItalic='StudioSerifBold')


def render_pdf(job, document='product'):
    if (for_job(job) or {}).get('layout')=='creator':
        from .creator_layout import render_pdf as creator_pdf
        return creator_pdf(job,document)
    import io
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
    _register_fonts()
    design=for_job(job) or resolve(DEFAULT,job['brief']['topic']);p=palette_for(design);notes=design['layout'] in ('field-notes','workshop')
    title=job['brief']['topic']+(' · Working notebook' if document=='workbook' else '')
    label='Demonstration fixture — not for sale.' if job['provider']=='demo' else 'Editorial draft · review accuracy, attribution and rights.'
    body_font='StudioSans' if notes else 'StudioSerif'
    styles={
        'cover':ParagraphStyle('ProductCover',fontName='StudioSansBold',fontSize=32 if len(title)<90 else 23 if len(title)<180 else 19,leading=38 if len(title)<90 else 29,textColor=colors.HexColor(p['ink']) if notes else colors.white,spaceAfter=24),
        'audience':ParagraphStyle('ProductAudience',fontName='StudioSans',fontSize=13,leading=20,textColor=colors.HexColor(p['ink']) if notes else colors.white),
        'body':ParagraphStyle('ProductBody',fontName=body_font,fontSize=11,leading=17,textColor=colors.HexColor(p['ink']),spaceAfter=9,splitLongWords=True),
        'chapter':ParagraphStyle('ProductChapter',fontName='StudioSansBold',fontSize=24,leading=31,textColor=colors.HexColor(p['accent']),spaceAfter=24,keepWithNext=True),
        'sub':ParagraphStyle('ProductSubheading',fontName='StudioSansBold',fontSize=12,leading=18,textColor=colors.HexColor(p['accent']),spaceBefore=18,spaceAfter=10,keepWithNext=True),
        'small':ParagraphStyle('ProductSmall',fontName='StudioSans',fontSize=9,leading=14,textColor=colors.HexColor(p['muted']),spaceAfter=10),
        'coverSmall':ParagraphStyle('ProductCoverSmall',fontName='StudioSans',fontSize=10,leading=16,textColor=colors.HexColor(p['muted']) if notes else colors.white,spaceAfter=22),
    }
    credit=design.get('creator_label') or (job['brief'].get('creators') or [{}])[0].get('name','')
    flow=[Spacer(1,55),Paragraph(html.escape(job['brief']['format'].upper())+' / '+str(job['brief'].get('chapter_count',3))+' CHAPTERS',styles['coverSmall']),
          Paragraph(html.escape(title),styles['cover']),Paragraph(html.escape(job['brief']['audience'][:200]),styles['audience']),Spacer(1,34),Paragraph(label,styles['coverSmall']),PageBreak()]
    if credit:flow.insert(-1,Paragraph(html.escape(credit),styles['coverSmall']))
    art=job['artifacts'].get('cover_art',{})
    if art.get('image'):
        import base64
        from reportlab.platypus import Image
        image=Image(io.BytesIO(base64.b64decode(art['image'],validate=True)))
        ratio=min(260/image.imageWidth,180/image.imageHeight)
        image.drawWidth=image.imageWidth*ratio;image.drawHeight=image.imageHeight*ratio;image.hAlign='LEFT'
        flow.insert(-1,image)
    chapters=sections(job,document)
    flow.append(Paragraph('Your path through this '+('notebook' if document=='workbook' else 'guide'),styles['chapter']))
    for i,item in enumerate(chapters,1):flow.append(Paragraph(str(i).zfill(2)+'  '+html.escape(item['title']),styles['body']))
    flow.append(Spacer(1,22));flow.append(Paragraph('Read one section. Try the exercise. Check your result before moving on.',styles['small']))
    for i,item in enumerate(chapters,1):
        short_intro=item['id']=='start' and len(item['body'].split())<180
        flow.extend(([Spacer(1,24)] if short_intro else [PageBreak()])+[Paragraph(str(i).zfill(2)+' / '+str(len(chapters)).zfill(2),styles['small']),Paragraph(html.escape(item['title']),styles['chapter']),Paragraph('Source references: '+html.escape(', '.join(item['citations'])),styles['small'])])
        if item.get('outcome'):flow.append(Paragraph(html.escape(item['outcome']),styles['sub']))
        paragraph=[]
        def flush():
            if paragraph:flow.append(Paragraph(_inline(' '.join(paragraph)),styles['body']));paragraph.clear()
        for line in item['body'].splitlines():
            value=line.strip()
            if not value:flush()
            elif re.match(r'^#{1,6}\s',value):flush();flow.append(Paragraph(_inline(re.sub(r'^#{1,6}\s+','',value)),styles['sub']))
            elif re.match(r'^(?:[-*]\s+|\d+[.)]\s+)',value):flush();flow.append(Paragraph(_inline(value),styles['body']))
            else:paragraph.append(value)
        flush()
    flow.extend([Spacer(1,24),Paragraph('Sources',styles['chapter'])])
    for source in job['brief']['sources']:flow.append(Paragraph(html.escape('['+source['id']+'] '+source['title']+' — '+source['url']),styles['small']))
    def decorate(canvas,doc):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor(p['accent'] if doc.page==1 and not notes else p['paper']));canvas.rect(0,0,595,842,fill=1,stroke=0)
        if doc.page==1 and notes:
            canvas.setFillColor(colors.HexColor(p['accent']));canvas.rect(0,0,22,842,fill=1,stroke=0)
            if len(title)<150:
                canvas.setFillColor(colors.HexColor(p['tint']));canvas.roundRect(54,90,487,170,14,fill=1,stroke=0)
                canvas.setStrokeColor(colors.HexColor(p['accent']));canvas.setLineWidth(.6)
                if design['layout']=='workshop':
                    canvas.setFont('StudioSansBold',11);canvas.setFillColor(colors.HexColor(p['accent']))
                    for n,word in enumerate(('Learn','Try','Check')):
                        x=78+n*153;canvas.roundRect(x,115,132,120,9,fill=0,stroke=1)
                        canvas.drawString(x+16,205,str(n+1).zfill(2));canvas.drawString(x+16,137,word)
                else:
                    for y in range(115,246,26):canvas.line(78,y,516,y)
        elif doc.page==1 and design['layout']=='studio':
            canvas.setStrokeColor(colors.Color(1,1,1,alpha=.35));canvas.setLineWidth(18);canvas.circle(460,700,55,fill=0,stroke=1)
            canvas.setFillColor(colors.HexColor(p['ink']));canvas.rect(0,0,595,70,fill=1,stroke=0)
        elif doc.page==1:
            canvas.setStrokeColor(colors.Color(1,1,1,alpha=.25));canvas.setLineWidth(2);canvas.roundRect(390,555,250,240,36,fill=0,stroke=1)
        else:
            canvas.setFillColor(colors.HexColor(p['accent']));canvas.rect(0,0,10 if notes else 5,842,fill=1,stroke=0)
            canvas.setFont('StudioSans',8);canvas.setFillColor(colors.HexColor(p['muted']));canvas.drawString(54,810,title[:75]+('…' if len(title)>75 else ''))
        canvas.setFont('StudioSans',8);canvas.setFillColor(colors.white if doc.page==1 and not notes else colors.HexColor(p['muted']));canvas.drawString(54,28,'Draft edition');canvas.drawRightString(541,28,str(doc.page));canvas.restoreState()
    output=io.BytesIO()
    SimpleDocTemplate(output,pagesize=(595,842),leftMargin=54,rightMargin=54,topMargin=58,bottomMargin=52,title=title,author='').build(flow,onFirstPage=decorate,onLaterPages=decorate)
    return output.getvalue()
