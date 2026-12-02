"""Original portable outputs; public product bundles exclude creator records and private sources."""
import html
import importlib.util
import io
import json
import re
import zipfile
from pathlib import Path


def manuscript(job):
    sections = ['transformation'] + [f'chapter_{i}' for i in range(1, job['brief'].get('chapter_count', 3) + 1)]
    chunks = ["# " + job["brief"]["topic"], "Status: editorial draft. Review accuracy and rights before publication."]
    if job["provider"] == "demo":
        chunks.insert(1, "DEMO FIXTURE - NOT FOR SALE")
    for stage in sections:
        a = job["artifacts"].get(stage)
        if a:
            chunks.extend(["## " + a["title"], a["body"], "References: " + ", ".join(a["citations"])])
    chunks.append("## Sources")
    chunks.extend(f"- [{s['id']}] {s['title']}: {s['url']}" for s in job["brief"]["sources"])
    return "\n\n".join(chunks)


def html_document(title, body):
    paragraphs = []
    for block in body.split("\n\n"):
        heading = re.match(r"^(#{1,3}) (.+)$", block)
        if heading:
            level = len(heading[1])
            paragraphs.append(f"<h{level}>{html.escape(heading[2])}</h{level}>")
        else:
            paragraphs.append("<p>" + html.escape(block).replace("\n", "<br>") + "</p>")
    return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>' + html.escape(title) + '</title><style>body{max-width:760px;margin:60px auto;padding:0 24px;color:#20382f;background:#fcfaf4;font:18px/1.7 Georgia,serif}h1,h2,h3{font-family:Arial,sans-serif;line-height:1.2}h1{font-size:44px}h2{margin-top:48px}p{overflow-wrap:anywhere}@media print{body{margin:0;max-width:none}h2{break-after:avoid}}</style><main>' + "".join(paragraphs) + "</main></html>"


def bundle(job):
    if job["state"] != "ready":
        raise ValueError("Product generation is not complete.")
    content = manuscript(job)
    from . import product_design
    design=product_design.for_job(job)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("product.md", content)
        archive.writestr("product.html", product_design.render_html(job) if design else html_document(job["brief"]["topic"], content))
        from .product_pack import companions
        for name, value in companions(job).items():
            archive.writestr(name, value)
        has_pdf = pdf_available()
        if has_pdf:
            archive.writestr('product.pdf', pdf_bytes(job))
        extra=[]
        if design:
            archive.writestr('design.json',json.dumps(design,indent=2))
            archive.writestr('workbook.html',product_design.render_html(job,'workbook'));extra.append('workbook.html')
            if has_pdf:
                archive.writestr('workbook.pdf',product_design.render_pdf(job,'workbook'));extra.append('workbook.pdf')
            for name,value in product_design.font_assets().items():archive.writestr(name,value)
        archive.writestr('CONTENTS.json', json.dumps({'edition_id': job['id'], 'topic': job['brief']['topic'],
            'chapters': job['brief'].get('chapter_count', 3), 'demo': job['provider'] == 'demo',
            'formats': ['Markdown', 'HTML'] + (['PDF'] if has_pdf else []),
            'companions': ['workbook.md', 'checklist.md', 'mindmap.mmd', 'mindmap.json', 'mindmap.svg','learning-blocks.json']+extra,
            **({'design':design} if design else {})}, indent=2))
        archive.writestr("README.txt", "Original editorial draft. Includes a readable HTML edition and Markdown source.\n" +
            ('PDF edition included.\n' if has_pdf else 'PDF was not included: the operator has not installed the optional PDF dependency.\n'))
    return out.getvalue()


def export_job(store, job_id, destination):
    job = store.job(job_id)
    if job["state"] != "ready":
        raise ValueError("Wait for the job to become ready.")
    dest = Path(destination)
    dest.mkdir(parents=True, exist_ok=True)
    for stage, a in job["artifacts"].items():
        (dest / (stage + ".md")).write_text("# " + a["title"] + "\n\n" + a["body"], encoding="utf-8")
    content=store.product_bundle(job_id)
    (dest / "product.zip").write_bytes(content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for name in archive.namelist():
            target=(dest/name).resolve()
            if not target.is_relative_to(dest.resolve()):raise ValueError('Invalid approved bundle path.')
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read(name))
    funnel = {"version": 1, "pages": [
        {"id": "sample", "type": "lead-magnet", "next": "offer"},
        {"id": "offer", "type": "sales", "next": "checkout"},
        {"id": "checkout", "type": "provider-checkout", "next": "delivery"},
        {"id": "delivery", "type": "verified-download", "next": "feedback"},
        {"id": "feedback", "type": "feedback", "next": None}],
        "copy": job["artifacts"]["storefront"], "launch": job["artifacts"]["launch"],
        "status": "planning export; pages require implementation and hosting"}
    (dest / "funnel.json").write_text(json.dumps(funnel, indent=2), encoding="utf-8")
    with zipfile.ZipFile(dest / "funnel-brief.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("funnel.json", json.dumps(funnel, indent=2))
        archive.writestr("BUILD-PROMPT.md", "Build an original accessible funnel using this graph and copy. Use verified provider webhooks for delivery. Never unlock downloads from browser success parameters. Ask for real business/refund details before publishing.")
    return str(dest.resolve())


def pdf_available():
    return importlib.util.find_spec('reportlab') is not None


def pdf_bytes(job):
    if job['state'] != 'ready':
        raise ValueError('Wait for the job to become ready.')
    if job['brief'].get('design') is not None:
        from .product_design import render_pdf
        try:
            return render_pdf(job)
        except ImportError as exc:
            raise ValueError('Install PDF support: pip install -e .[pdf]') from exc
    return _legacy_pdf_bytes(job)


def _legacy_pdf_bytes(job):
    try:
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT
    except ImportError as exc:
        raise ValueError("Install PDF support: pip install -e .[pdf]") from exc
    if job["state"] != "ready":
        raise ValueError("Wait for the job to become ready.")
    destination = io.BytesIO()
    styles = getSampleStyleSheet()
    for name in ("BodyText", "Normal"):
        styles[name].fontSize = 11
        styles[name].leading = 17
        styles[name].alignment = TA_LEFT
    styles["Title"].textColor = colors.HexColor("#214c3b")
    styles["Heading2"].spaceBefore = 18
    styles['Heading2'].keepWithNext = True
    styles['Heading3'].keepWithNext = True
    flow = [Paragraph("OPEN SERVICE AGENTS / EDITORIAL DRAFT", styles["Heading3"]), Spacer(1, 40),
            Paragraph(html.escape(job["brief"]["topic"]), styles["Title"]), Spacer(1, 24),
            Paragraph(html.escape(job["brief"]["audience"]), styles["BodyText"]), Spacer(1, 36),
            Paragraph("Demonstration fixture - not for sale." if job["provider"] == "demo" else "Review accuracy, attribution, and reader outcomes before publication.", styles["BodyText"]), PageBreak()]
    for line in manuscript(job).splitlines():
        if not line.strip():
            space = Spacer(1, 7)
            space.keepWithNext = True
            flow.append(space)
            continue
        value = line.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
        style = "BodyText"
        if value.startswith("# "):
            continue
        if value.startswith("## "):
            style, value = "Heading2", value[3:]
        elif value.startswith("### "):
            style, value = "Heading3", value[4:]
        flow.append(Paragraph(html.escape(value), styles[style]))
    def footer(canvas, doc):
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(colors.HexColor("#60736b"))
        canvas.drawString(48, 30, "Open Service Agents - draft edition")
        canvas.drawRightString(547, 30, str(doc.page))
    SimpleDocTemplate(destination, pagesize=(595, 842), rightMargin=48, leftMargin=48,
                      topMargin=48, bottomMargin=52, title=job["brief"]["topic"], author="Open Service Agents").build(flow, onFirstPage=footer, onLaterPages=footer)
    return destination.getvalue()


def pdf_export(store, job_id, destination):
    content = store.product_pdf(job_id)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    return str(destination.resolve())
