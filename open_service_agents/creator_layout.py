"""Niche-neutral reader layout shared by live exports, without model calls."""
import html
import io

from .reading import blocks


def prose(body):
    from .product_design import _inline
    result=[]
    for block in blocks(body):
        kind=block['kind']
        if kind=='fields':
            result.append('<div class="reader-fields">'+''.join(
                '<div class="reader-field"><strong>'+html.escape(f['label'])+'</strong><span>'+html.escape(f['hint'])+'</span><div class="reader-answer" aria-hidden="true"></div></div>' for f in block['items'])+'</div>')
        elif kind=='code':
            result.append('<pre><code>'+html.escape(block['text'])+'</code></pre>')
        else:
            tag='h3' if kind=='heading' else 'p'
            result.append('<'+tag+(' class="reader-bullet"' if kind=='bullet' else '')+'>'+_inline(block['text'])+'</'+tag+'>')
    return ''.join(result)


def render_pdf(job, document='product'):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Preformatted
    from . import product_design as design
    design._register_fonts()
    identity=design.for_job(job) or design.resolve(design.DEFAULT,job['brief']['topic'])
    p=design.palette_for(identity); width=483
    styles={
        'cover':ParagraphStyle('CreatorCover',fontName='StudioSansBold',fontSize=34 if len(job['brief']['topic'])<100 else 25,leading=40 if len(job['brief']['topic'])<100 else 31,textColor=colors.HexColor(p['ink']),spaceAfter=20),
        'title':ParagraphStyle('CreatorTitle',fontName='StudioSansBold',fontSize=25,leading=32,textColor=colors.HexColor(p['ink']),spaceAfter=20,keepWithNext=True),
        'body':ParagraphStyle('CreatorBody',fontName='StudioSans',fontSize=11,leading=18,textColor=colors.HexColor(p['ink']),spaceAfter=10,splitLongWords=True),
        'sub':ParagraphStyle('CreatorSub',fontName='StudioSansBold',fontSize=13,leading=19,textColor=colors.HexColor(p['accent']),spaceBefore=16,spaceAfter=10,keepWithNext=True),
        'small':ParagraphStyle('CreatorSmall',fontName='StudioSans',fontSize=9,leading=14,textColor=colors.HexColor(p['muted']),spaceAfter=8,splitLongWords=True),
        'code':ParagraphStyle('CreatorCode',fontName='Courier',fontSize=8,leading=12,textColor=colors.HexColor(p['ink']),spaceAfter=12),
    }
    def para(text,style='body'):
        return Paragraph(design._inline(text),styles[style])
    title=job['brief']['topic']+(' · Working notebook' if document=='workbook' else '')
    status='Demonstration fixture — not for sale.' if job['provider']=='demo' else 'Editorial draft · creator review required.'
    content=[s for s in design.sections(job,document) if s['id']!='start']
    flow=[Spacer(1,35),para(job['brief']['format'].upper()+' / '+str(len(content))+' SECTIONS','small'),para(title,'cover'),para(job['brief']['audience']),Spacer(1,12),para(status,'small')]
    credit=identity.get('creator_label') or (job['brief'].get('creators') or [{}])[0].get('name','')
    if credit:flow.append(para(credit,'small'))
    outcome=job['brief'].get('creative_brief',{}).get('outcome')
    if outcome:flow.append(para(outcome))
    art=job['artifacts'].get('cover_art',{})
    if art.get('image'):
        import base64
        from reportlab.platypus import Image
        image=Image(io.BytesIO(base64.b64decode(art['image'],validate=True)))
        ratio=min(240/image.imageWidth,130/image.imageHeight)
        image.drawWidth=image.imageWidth*ratio;image.drawHeight=image.imageHeight*ratio;image.hAlign='LEFT';flow.append(image)
    # Large books get a dedicated contents page; titles are the actual draft titles.
    flow.extend([PageBreak() if len(content)>5 else Spacer(1,24),para('Inside this '+('notebook' if document=='workbook' else 'guide'),'sub')])
    rows=[[para(f'{i:02d}','small'),para(s['title'])] for i,s in enumerate(content,1)]
    if rows:
        table=Table(rows,colWidths=[32,width-32],hAlign='LEFT')
        table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,-1),.5,colors.HexColor(p['tint'])),('TOPPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),10)]));flow.append(table)
    def field_card(field):
        hint=field['hint'] if field['hint'].strip('_') else ' '
        card=Table([[para(field['label'],'small')],[para(hint,'small')],[Spacer(1,24)]],colWidths=[(width-20)/2-16],hAlign='LEFT')
        card.setStyle(TableStyle([('BOX',(0,0),(-1,-1),.5,colors.HexColor(p['tint'])),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8)]))
        return card
    for index,section in enumerate(content,1):
        flow.extend([PageBreak(),para(f'{index:02d} / {len(content):02d}','small'),para(section['title'],'title'),para('Source references: '+', '.join(section['citations']),'small')])
        if section.get('outcome'):flow.append(para(section['outcome']))
        for block in blocks(section['body']):
            kind=block['kind']
            if kind=='fields':
                fields=block['items']
                rows=[[field_card(fields[i]),field_card(fields[i+1]) if i+1<len(fields) else ''] for i in range(0,len(fields),2)]
                table=Table(rows,colWidths=[width/2,width/2],hAlign='LEFT')
                table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),12)]));flow.append(table)
            elif kind=='code':
                flow.append(Preformatted(block['text'],styles['code'],maxLineLength=85))
            else:
                flow.append(para(block['text'],'sub' if kind=='heading' else 'body'))
    flow.extend([Spacer(1,24),para('Sources','title')])
    for source in job['brief']['sources']:
        flow.append(para('['+source['id']+'] '+source['title']+' — '+source['url'],'small'))
    def decorate(canvas,doc):
        canvas.saveState();canvas.setFillColor(colors.HexColor(p['accent']));canvas.rect(56,795,483,2,fill=1,stroke=0)
        canvas.setFont('StudioSans',8);canvas.setFillColor(colors.HexColor(p['muted']));canvas.drawString(56,28,'Draft edition · creator review required');canvas.drawRightString(539,28,str(doc.page));canvas.restoreState()
    output=io.BytesIO()
    SimpleDocTemplate(output,pagesize=(595,842),leftMargin=56,rightMargin=56,topMargin=62,bottomMargin=55,title=title,author='').build(flow,onFirstPage=decorate,onLaterPages=decorate)
    return output.getvalue()
