"""Editable, escaped product pages and replay-safe public checkout initiation."""
import hashlib
from .brand import BRAND_NAME
from urllib.parse import quote
import hmac
import html
import json
import os
import secrets
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit
from . import payments
from .models import identifier, text, email


TEMPLATES = (
    {'id': 'field-guide', 'name': 'Practical guide', 'description': 'Lead with the reader problem, contents and a sample.'},
    {'id': 'workbook', 'name': 'Hands-on workbook', 'description': 'Lead with exercises, outcomes and a repeatable review process.'},
    {'id': 'curriculum', 'name': 'Written curriculum', 'description': 'Present modules and prerequisites; no claim that videos or coaching exist.'},
)


def template(store, pid, template_id):
    """Return editable copy from the actual edition. Never save or publish implicitly."""
    if template_id not in {t['id'] for t in TEMPLATES}:
        raise ValueError('Unknown page template.')
    with store.connect() as db:
        product = db.execute('SELECT job_id FROM products WHERE id=? AND approved=1', (pid,)).fetchone()
    if not product:
        raise ValueError('Choose an approved product.')
    job = store.job(product['job_id'])
    brief, artifacts = job['brief'], job['artifacts']
    chapters = [artifacts[f'chapter_{i}'] for i in range(1, brief.get('chapter_count', 3) + 1)]
    contents = '\n'.join(f'{i}. {chapter["title"]}' for i, chapter in enumerate(chapters, 1))
    blocks = [
        {'heading': 'Who this is for', 'body': brief['audience'] + '\n\nThe problem: ' + brief['problem']},
        {'heading': 'Inside the product', 'body': contents},
        {'heading': 'Your starting point and outcome', 'body': artifacts['transformation']['body'][:5000]},
        {'heading': 'How to use it', 'body': 'Read one section, try its exercise and compare the result with the supplied references. Adapt it to your situation. This is a written digital resource; live coaching, recorded videos and guaranteed results are not included.'},
    ]
    if template_id == 'workbook':
        blocks = [blocks[2], blocks[1], blocks[3], blocks[0]]
    elif template_id == 'curriculum':
        blocks[1]['heading'] = 'Your learning modules'
        blocks = [blocks[0], blocks[1], blocks[3], blocks[2]]
    return {'product_id': pid, 'template_id': template_id, 'headline': brief['topic'][:200],
            'description': artifacts['storefront']['body'][:2000], 'sample': chapters[0]['body'][:10000],
            'blocks': blocks, 'published': False}


def configure(store, data):
    pid = identifier(data.get('product_id'))
    with store.connect() as db:
        product = db.execute('SELECT * FROM products WHERE id=? AND approved=1', (pid,)).fetchone()
    if not product:
        raise ValueError('Approve a completed product before building its page.')
    config=_content(data)
    published = data.get('published') is True
    if published and data.get('reviewed') is not True:
        raise ValueError('Confirm editorial, rights and merchant-detail review before publishing.')
    with store.connect() as db:
        db.execute('INSERT INTO storefronts VALUES(?,?,?,?) ON CONFLICT(product_id) DO UPDATE SET content=excluded.content,published=excluded.published,updated=excluded.updated',
                   (pid, json.dumps(config), int(published), time.time()))
    return {'product_id': pid, 'published': published, 'url': '/p/' + pid}


def _content(data):
    blocks = data.get('blocks', [])
    if not isinstance(blocks, list) or not 1 <= len(blocks) <= 12:
        raise ValueError('Add 1-12 page sections.')
    config = {'headline': text(data.get('headline'), 'headline', 200),
              'description': text(data.get('description'), 'description', 2000),
              'sample': text(data.get('sample'), 'free sample', 10000),
              'support_email': email(data.get('support_email')),
              'seller_name': text(data.get('seller_name'), 'seller display name', 150),
              'refund_policy': text(data.get('refund_policy'), 'refund policy', 3000),
              'terms': text(data.get('terms'), 'sale terms', 4000),
              'blocks': [{'heading': text(b.get('heading'), 'section heading', 150),
                          'body': text(b.get('body'), 'section body', 5000)} for b in blocks]}
    template_id = data.get('template_id', 'field-guide')
    if template_id not in {t['id'] for t in TEMPLATES}:
        raise ValueError('Unknown page template.')
    config['template_id'] = template_id
    return config


def editor_preview(store,data):
    """The actual page renderer, with unsaved copy, no persistence and disabled checkout."""
    pid=identifier(data.get('product_id'))
    defaults={'headline':'Your product headline','description':'Product description to be completed.',
              'sample':'Sample to be completed.','support_email':'preview@example.invalid',
              'seller_name':'Creator edition','refund_policy':'Refund policy to be completed before publication.',
              'terms':'Sale terms to be completed before publication.'}
    draft={**data,**{k:data.get(k) or v for k,v in defaults.items()}}
    with store.connect() as db:
        product=db.execute('SELECT * FROM products WHERE id=? AND approved=1',(pid,)).fetchone()
    if not product:raise ValueError('Choose an approved product before previewing its page.')
    job=store.job(product['job_id'])
    from .product_design import for_job,palette_for
    design=for_job(job)
    page={**dict(product),'content':_content(draft),'demo':job['provider']=='demo','design':design}
    raw=render(store,pid,preview=True,editor_page=page).decode()
    raw=raw.replace('/product-themes.css?product='+pid,'/product-themes.css')
    sample=render(store,pid,'sample',preview=True,editor_page=page).decode().replace('/product-themes.css?product='+pid,'/product-themes.css')
    return {'html':raw,'sample_html':sample,'product_id':pid,'colours':palette_for(design) if design else None}


def get_page(store, pid, preview=False):
    identifier(pid)
    with store.connect() as db:
        row = db.execute('SELECT s.*,p.amount,p.currency,p.job_id FROM storefronts s JOIN products p ON p.id=s.product_id WHERE s.product_id=? AND p.approved=1', (pid,)).fetchone()
    if not row or (not preview and not row['published']):
        raise ValueError('Product page is unavailable.')
    from .product_design import for_job
    job=store.job(row['job_id'])
    return {**dict(row), 'content': json.loads(row['content']), 'demo': job['provider'] == 'demo', 'design':for_job(job)}


def checkout_nonce(pid):
    value = f'{pid}.{int(time.time()) + 1800}.{secrets.token_hex(16)}'
    signature = hmac.new(payments.secret('OSA_DOWNLOAD_SECRET').encode(), value.encode(), hashlib.sha256).hexdigest()
    return value + '.' + signature


def start_checkout(store, pid, customer, nonce):
    page = get_page(store, pid)
    if page['demo']:
        raise ValueError('Demonstration products cannot be purchased.')
    if os.environ.get('OSA_PAYMENT_MODE','demo') == 'live':
        credentials = 'OSA_MICROSOFT_CLIENT_ID' if os.environ.get('OSA_MAIL_AUTH') == 'microsoft' else 'OSA_SMTP_PASSWORD'
        configured = all(os.environ.get(k) for k in ('OSA_SMTP_HOST','OSA_SMTP_USER',credentials,'OSA_FROM_EMAIL'))
        delivery_enabled = any(os.environ.get(name) == 'true' for name in ('OSA_MAIL_ENABLED', 'OSA_DELIVERY_ENABLED'))
        if not delivery_enabled or not configured or urlsplit(os.environ.get('OSA_PUBLIC_URL','')).scheme != 'https':
            raise ValueError('Live public checkout requires configured delivery email and a public HTTPS URL.')
    customer = email(customer)
    try:
        value, signature = nonce.rsplit('.', 1)
        actual_pid, expiry, unique = value.split('.')
        expected = hmac.new(payments.secret('OSA_DOWNLOAD_SECRET').encode(), value.encode(), hashlib.sha256).hexdigest()
        if actual_pid != pid or int(expiry) <= time.time() or not hmac.compare_digest(signature, expected):
            raise ValueError()
    except (ValueError, AttributeError):
        raise ValueError('Checkout form expired. Reload the product page.') from None
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT * FROM checkout_requests WHERE nonce=?', (nonce,)).fetchone()
        if old:
            if old['email'] != customer or old['product_id'] != pid:
                raise ValueError('Checkout form already belongs to another request.')
            order = db.execute('SELECT url FROM orders WHERE id=?', (old['order_id'],)).fetchone()
            if order:
                return {'url': order['url']}
            raise ValueError('Checkout creation is pending or uncertain. Contact support before retrying.')
        db.execute('INSERT INTO checkout_requests VALUES(?,?,?,NULL,?)', (nonce, pid, customer, 'creating'))
    try:
        order = payments.checkout(store, pid, customer)
        with store.connect() as db:
            db.execute("UPDATE checkout_requests SET order_id=?,state='ready' WHERE nonce=?", (order['id'], nonce))
        return order
    except Exception:
        with store.connect() as db:
            db.execute("UPDATE checkout_requests SET state='uncertain' WHERE nonce=?", (nonce,))
        raise


def render(store, pid, step='offer', preview=False, *, editor_page=None):
    if editor_page is not None and not preview:raise ValueError('Unsaved page data is available only in private preview.')
    page = editor_page if editor_page is not None else get_page(store, pid, preview)
    config = page['content']
    esc = html.escape
    contact = esc(quote(config['support_email'], safe='@'))
    root = '/p/' + pid
    if not preview:
        with store.connect() as db:
            day = datetime.now(timezone.utc).date().isoformat()
            db.execute('INSERT INTO visits VALUES(?,?,?,1) ON CONFLICT(product_id,day,page) DO UPDATE SET count=count+1', (pid, day, step))
    banner = '<p class="sale-note">DEMONSTRATION · Not for sale. This fixture is not an AI-generated product.</p>' if page['demo'] else ''
    if preview:
        banner += '<p class="sale-note">Private editor preview. Publishing is a separate action.</p>'
    if step == 'sample':
        content = '<h1>Try a sample</h1><div class="prose">' + esc(config['sample']) + '</div><p><a class="button" href="' + root + '">View the full product</a></p>'
    elif step == 'thanks':
        content = '<h1>Payment confirmation</h1><p>Access is issued only after the payment provider verifies a captured payment. A browser redirect does not grant access. Check your email after payment, or contact support if delivery is delayed.</p>'
    else:
        content = '<section class="store-hero"><span class="eyebrow">' + BRAND_NAME + '</span><h1>' + esc(config['headline']) + '</h1><p>' + esc(config['description']) + '</p></section>'
        if preview:
            content += '<p><a href="' + root + '/sample">Read a sample</a></p>'
        for block in config['blocks']:
            content += '<section class="store-section"><h2>' + esc(block['heading']) + '</h2><div class="prose">' + esc(block['body']) + '</div></section>'
        content += '<p><a class="button" href="mailto:' + contact + '">Request a discovery call</a></p>'
    content += '<section class="store-section"><h2>Refund policy</h2><div class="prose">' + esc(config['refund_policy']) + '</div><h2>Sale terms</h2><div class="prose">' + esc(config['terms']) + '</div><p>Support: <a href="mailto:' + contact + '">' + esc(config['support_email']) + '</a></p></section>'
    design=page['design']
    theme_link='<link rel="stylesheet" href="/product-themes.css?product='+pid+'">' if design else ''
    theme_class=' theme-'+design['palette']+' layout-'+design['layout'] if design else ''
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>' + esc(config['headline']) + '</title><link rel="stylesheet" href="/style.css">'+theme_link+'</head><body class="store-shell'+theme_class+'"><main>' + banner + content + '</main></body></html>').encode()


def funnel_bundle(store, pid):
    import io
    import zipfile
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w', zipfile.ZIP_DEFLATED) as archive:
        for step, filename in (('offer','index.html'),('sample','sample.html'),('thanks','thanks.html')):
            # Portable export retains private editor navigation.
            archive.writestr(filename, render(store, pid, step, preview=True).replace(('/p/'+pid+'/sample').encode(), b'sample.html').replace(('/p/'+pid).encode(), b'index.html').replace(b'href="/style.css"', b'href="style.css"').replace(('href="/product-themes.css?product='+pid+'"').encode(),b'href="product-themes.css"'))
        from pathlib import Path
        archive.writestr('style.css', (Path(__file__).parent / 'web/style.css').read_bytes())
        if get_page(store,pid,preview=True)['design']:
            from .product_design import stylesheet,font_assets,identity_css
            archive.writestr('product-themes.css',stylesheet()+identity_css(get_page(store,pid,preview=True)['design']))
            for name,value in font_assets().items():archive.writestr(name,value)
        archive.writestr('README.txt', 'Portable page preview. Checkout is deliberately disabled in this static export. Arrange payment separately after a project agreement.\n')
    return result.getvalue()
