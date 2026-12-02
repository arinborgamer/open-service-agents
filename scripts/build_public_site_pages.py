"""Generate escaped local business-policy drafts. This never publishes anything."""
import argparse
import html
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from open_service_agents.models import email
from open_service_agents.brand import BRAND_NAME


def build(root):
    data=json.loads((root/'business-draft.json').read_text(encoding='utf-8'))
    keys={'brand','support_email','refund_policy','details_confirmed'}
    if not isinstance(data,dict) or set(data)!=keys or type(data['details_confirmed']) is not bool:
        raise ValueError('Business draft has unexpected fields.')
    for key in keys-{'details_confirmed'}:
        if not isinstance(data[key],str) or len(data[key])>3000:
            raise ValueError('Business details must be text of at most 3000 characters.')
        data[key]=data[key].strip()
    if data['support_email']:data['support_email']=email(data['support_email'])
    escape=lambda value:html.escape(value,quote=True)
    missing=[key for key in ('brand','support_email','refund_policy') if not data[key]]
    ready=not missing and data['details_confirmed']
    public_brand = escape(BRAND_NAME)
    index=root/'index.html'
    if index.is_file():
        page=index.read_text(encoding='utf-8')
        contact_ready=bool(data['support_email'])
        contact='Send your idea and a few times that work for you to '+escape(data['support_email'])+'.'
        link='<a id="contact-link" class="button primary ink-button"'+(' href="mailto:'+escape(quote(data['support_email'],safe='@'))+'"' if contact_ready else ' hidden')+'><span>Request a discovery call</span><span aria-hidden="true">↗</span></a>'
        page=re.sub(r'<p id="contact-copy">.*?</p>',lambda _: '<p id="contact-copy">'+contact+'</p>',page,flags=re.S)
        page=re.sub(r'<a id="contact-link"[^>]*>.*?</a>',lambda _:link,page,flags=re.S)
        page=re.sub(r'<p id="contact-pending"[^>]*>.*?</p>',lambda _:'<p id="contact-pending" class="contact-pending"'+(' hidden' if contact_ready else '')+'>Contact opening after business details are approved.</p>',page,flags=re.S)
        index.write_text(page,encoding='utf-8')
    def value(key):return escape(data[key]) if data[key] else 'Awaiting merchant confirmation.'
    contact_details='Email: '+value('support_email')
    pages={
        'about':('About sW1TE',[
            ('Your perspective, in a useful format','sW1TE is developing a creator collaboration service for original written digital resources. We help shape a creator’s own material into guides, workbooks and practical tools, with room for their edits and exact-edition review.'),
            ('Across creator niches','The starting point can come from food, gaming, photography, music, fitness, fashion, travel, business or another creator field. The resource should fit its audience and creator rather than assume every audience needs the same thing.'),
            ('Business operator',public_brand+'<br>'+contact_details)]),
        'contact':('Contact',[
            ('Talk about an idea',contact_details),
            ('Business details','Digital-first studio · Operating globally'),
            ('For an order','For an existing agreement or invoice, include the reference and a description of the issue.')]),
        'business':('Business details',[
            ('Who operates the business','Brand: '+public_brand+'<br>Digital-first studio · Operating globally'),
            ('How to contact us',contact_details),
            ('What we do','We collaborate with creators to develop original written digital resources, including guides, workbooks and planning tools. The creator supplies permitted material and reviews the edition. We discuss each collaboration on a discovery call.'),
            ('Current availability','Request a discovery call to discuss your audience, materials and possible formats.')]),
        'terms':('Terms',[
            ('About these terms','Seller: '+public_brand+'. Contact: '+contact_details),
            ('Product information','We confirm deliverables, usage rights, any fees and delivery terms in a written agreement after discussing the project.'),
            ('Creator collaborations','Scope, fees or revenue shares, material permissions, promotion, support, payouts and termination must be agreed with the merchant and creator in writing. You can contribute original notes, edit the work and review the exact edition.'),
            ('Editorial responsibility','AI may assist drafting or illustration. Materials require editorial and rights review. No sales, audience growth, professional qualification or other result is guaranteed.'),
            ('Rights and purchases','Creators must supply material they own or are permitted to use. A buyer’s permitted use will be stated for the actual product. Applicable consumer rights remain unaffected; the merchant must review the final terms for the intended sales regions.')]),
        'privacy':('Privacy',[
            ('Who to contact','Business operator: '+public_brand+'. Privacy queries: '+contact_details),
            ('This website','This local design has no analytics trackers, account registration, advertising pixels or contact forms. The visual animation runs in your browser. It does not send camera, microphone or location information.'),
            ('Messages and purchases','If you email the business, your email address and message will be used to respond. Future orders may require contact, transaction and delivery details. Payment card details would be handled by the selected payment provider, not collected through this site.'),
            ('Creator material and AI assistance','Where AI-assisted work is agreed, permitted material supplied for that purpose may be processed by Google Gemini and Cloudflare Workers AI. Unpaid Gemini services may use submitted material and outputs to improve products, and human reviewers may review them. Do not submit sensitive, confidential or personal information to unpaid AI services. A suitable permitted processing route must be agreed before other material is shared. This public site does not automatically send visitor messages to an AI model.'),
            ('Provider information','Read the applicable <a href="https://ai.google.dev/gemini-api/terms">Google Gemini terms</a> and <a href="https://www.cloudflare.com/privacypolicy/">Cloudflare privacy policy</a>. A website visitor does not need to use these AI services to browse this site.'),
            ('Service providers','Email correspondence is handled through Gmail. A future hosting provider may process standard request information such as IP address and browser metadata for site operation and security. Payment providers process their own checkout data under their privacy terms. The actual public hosting provider must be identified before publication.'),
            ('Retention','We review ordinary enquiries for deletion after 12 months without an ongoing business purpose. Creator source material is reviewed for return or deletion within 90 days after a collaboration ends, subject to the agreement and legitimate dispute or legal needs. Order and accounting records are retained as required by applicable law. These are manual review targets, not a claim that automatic deletion is implemented.'),
            ('Choices','You can choose not to send a message or make a purchase. For access, correction or deletion requests concerning data the business holds, contact the confirmed support address. Legal retention requirements may affect what can be removed.')]),
        'refunds':('Refunds & delivery',[
            ('Refund terms',value('refund_policy')),
            ('Digital delivery','File formats, delivery and any payment arrangements are set out in the agreed project scope. Contact sW1TE for help accessing an agreed deliverable.'),
            ('Problems with access','For an actual future order, contact the seller with the order reference and a description of the problem. Do not send card numbers, account passwords or payment secrets.'),
            ('Contact','Seller: '+public_brand+'<br>'+contact_details)]),
    }
    for name,(title,sections) in pages.items():
        body=''.join('<section><h2>'+escape(heading)+'</h2><p>'+copy+'</p></section>' for heading,copy in sections)
        notice='Last updated 2 December 2026.'
        footer='<footer class="legal-footer"><p>'+public_brand+' · '+value('support_email')+'</p><nav aria-label="Business policies"><a href="/contact">Contact Us</a><a href="/privacy">Privacy Policy</a><a href="/terms">Terms of Service</a><a href="/refunds">Refund &amp; Cancellation Policy</a></nav></footer>'
        document='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(title)+' · sW1TE</title><link rel="stylesheet" href="/site.css"><link rel="icon" href="/assets/mark.svg"></head><body><header class="header wrap"><a class="wordmark" href="/" aria-label="sW1TE home">sW1TE<span class="brand-mark" aria-hidden="true">↗</span></a><a href="/contact">Contact Us</a></header><main class="legal-main"><a class="legal-back" href="/">← Back to sW1TE</a><h1>'+escape(title)+'</h1><p class="draft-notice">'+escape(notice)+'</p>'+body+'</main>'+footer+'</body></html>'
        (root/(name+'.html')).write_text(document,encoding='utf-8')
    report={'business_details_ready':ready,'missing_fields':missing,'details_confirmed':data['details_confirmed'],'published':False,
            'other_requirements':['Review genuine product availability and creator collaboration terms.','Confirm final policies and hosting/privacy details.','Obtain explicit publication approval.','Configure payments/delivery separately.']}
    (root.parent/'.local/site-reference/publication-check.json').parent.mkdir(parents=True,exist_ok=True)
    (root.parent/'.local/site-reference/publication-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=ROOT/'public-site');args=parser.parse_args()
    print(json.dumps(build(args.root),indent=2))
