"""Explicit mail approval, suppression, scheduling, and conservative SMTP delivery."""
import os
import smtplib
import ssl
import time
import uuid
from email.message import EmailMessage
from .models import email, text


def draft(store, recipient, subject, body, evidence, due=None):
    recipient = email(recipient)
    subject = text(subject, "subject", 200)
    if "\r" in subject or "\n" in subject:
        raise ValueError("Mail subject cannot contain line breaks.")
    body = text(body, "body", 15000)
    evidence = text(evidence, "contact basis", 1000)
    mid = uuid.uuid4().hex
    with store.connect() as db:
        db.execute("INSERT INTO mail(id,recipient,subject,body,state,evidence,due) VALUES(?,?,?,?,?,?,?)",
                   (mid, recipient, subject, body, "draft", evidence, due or time.time()))
    return mid


def approve(store, mid):
    with store.connect() as db:
        row = db.execute("SELECT * FROM mail WHERE id=?", (mid,)).fetchone()
        if not row or row["state"] != "draft":
            raise ValueError("Only an existing draft can be approved.")
        if "[creator]" in row["body"].lower() or "[name]" in row["body"].lower():
            raise ValueError("Replace recipient placeholders before approving.")
        if db.execute("SELECT 1 FROM suppressions WHERE email=?", (row["recipient"],)).fetchone():
            raise ValueError("Recipient has opted out or already replied.")
        db.execute("UPDATE mail SET state='approved' WHERE id=?", (mid,))


def suppress(store, recipient, reason="opt-out"):
    recipient = email(recipient)
    with store.connect() as db:
        db.execute("INSERT OR REPLACE INTO suppressions VALUES(?,?)", (recipient, reason))
        db.execute("UPDATE mail SET state='cancelled' WHERE recipient=? AND state IN ('draft','approved') AND id NOT LIKE 'delivery_%'", (recipient,))


def _delivery_body(db, row):
    """Prepare verified fulfillment or cancel it before any SMTP handoff."""
    from .payments import prepare_delivery
    body = prepare_delivery(db, row['id'])
    if body is None:
        db.execute("UPDATE mail SET state='cancelled',error='Delivery entitlement is no longer active.' WHERE id=?", (row['id'],))
        return None
    db.execute('UPDATE mail SET body=? WHERE id=?', (body, row['id']))
    return body


def _handoff_body(store, mid):
    """Recheck decisions made while SMTP was connecting, before sending DATA."""
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT * FROM mail WHERE id=?', (mid,)).fetchone()
        if not row or row['state'] != 'sending':
            return None
        if mid.startswith('delivery_'):
            return _delivery_body(db, row)
        if db.execute('SELECT 1 FROM suppressions WHERE email=?', (row['recipient'],)).fetchone():
            db.execute("UPDATE mail SET state='cancelled',error='Recipient replied or opted out before SMTP handoff.' WHERE id=?", (mid,))
            return None
        return row['body']


def send_one(store):
    outreach_enabled = os.environ.get("OSA_MAIL_ENABLED") == "true"
    delivery_enabled = outreach_enabled or os.environ.get("OSA_DELIVERY_ENABLED") == "true"
    if not delivery_enabled:
        return None
    auth = os.environ.get('OSA_MAIL_AUTH', 'password')
    if auth not in ('password', 'microsoft'):
        raise ValueError('Unknown mail authentication method.')
    required = ("OSA_SMTP_HOST", "OSA_SMTP_USER", "OSA_FROM_EMAIL") + (() if auth == 'microsoft' else ('OSA_SMTP_PASSWORD',))
    if any(not os.environ.get(k) for k in required):
        raise ValueError("SMTP configuration is incomplete.")
    sender = email(os.environ["OSA_FROM_EMAIL"])
    oauth = None
    if auth == 'microsoft':
        from . import microsoft_auth
        microsoft_auth.validate_endpoint('smtp', os.environ['OSA_SMTP_HOST'], os.environ.get('OSA_SMTP_PORT', '587'), os.environ['OSA_SMTP_USER'])
        # Missing/revoked authorization fails before claiming a message.
        oauth = microsoft_auth.xoauth2(sender, microsoft_auth.access_token(sender, microsoft_auth.SMTP_SCOPE))
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        count = db.execute("SELECT COUNT(*) FROM mail WHERE state IN ('sending','sent','uncertain') AND sent>?", (time.time() - 86400,)).fetchone()[0]
        if count >= int(os.environ.get("OSA_MAIL_DAILY_LIMIT", "10")):
            return None
        for _ in range(100):
            row = db.execute("""SELECT m.* FROM mail m WHERE state='approved' AND due<=?
            AND (? OR substr(id, 1, 9) = 'delivery_')
            AND (id LIKE 'delivery_%' OR recipient NOT IN (SELECT email FROM suppressions))
            AND NOT EXISTS (SELECT 1 FROM campaign_mail follow WHERE follow.mail_id=m.id AND follow.variant LIKE '%-followup'
                AND NOT EXISTS (SELECT 1 FROM campaign_mail first JOIN mail initial ON initial.id=first.mail_id
                    WHERE first.campaign_id=follow.campaign_id AND first.lead_id=follow.lead_id
                    AND first.variant IN ('A','B') AND initial.state='sent'
                    AND initial.sent + COALESCE((SELECT delay_seconds FROM campaign_followup_delays WHERE mail_id=m.id),
                        MAX(86400,m.due-initial.due))<=?))
            ORDER BY due LIMIT 1""", (time.time(), outreach_enabled, time.time())).fetchone()
            if not row:
                return None
            try:
                email(row['recipient'])
            except ValueError:
                db.execute("UPDATE mail SET state='cancelled',error='Recipient must be one valid email address.' WHERE id=?", (row['id'],))
                continue
            if not row['id'].startswith('delivery_') or _delivery_body(db, row) is not None:
                break
        else:
            return None
        # A process death after this point is 'sending', never automatically retried.
        db.execute("UPDATE mail SET state='sending',sent=? WHERE id=?", (time.time(), row["id"]))
    message = EmailMessage()
    message["From"] = sender
    message["To"] = row["recipient"]
    message["Subject"] = row["subject"]
    message["Message-ID"] = f"<{row['id']}@{sender.split('@')[1]}>"
    with store.connect() as db:
        db.execute('INSERT OR REPLACE INTO mail_headers VALUES(?,?)', (row['id'], message['Message-ID']))
    skipped = False
    try:
        with smtplib.SMTP(os.environ["OSA_SMTP_HOST"], int(os.environ.get("OSA_SMTP_PORT", "587")), timeout=30) as client:
            client.starttls(context=ssl.create_default_context())
            if oauth is not None:
                client.auth('XOAUTH2', lambda challenge=None: oauth if challenge is None else '')
            else:
                client.login(os.environ["OSA_SMTP_USER"], os.environ["OSA_SMTP_PASSWORD"])
            body = _handoff_body(store, row['id'])
            if body is None:
                skipped = True
            else:
                message.set_content(body + ('' if row['id'].startswith('delivery_') else
                    "\n\nReply to this email if you do not want further messages."))
                client.send_message(message)
        state, error = ('cancelled' if skipped else 'sent'), None
    except Exception:
        state, error = ('cancelled', None) if skipped else ("uncertain", "SMTP outcome uncertain; inspect provider before retrying manually.")
    with store.connect() as db:
        db.execute("UPDATE mail SET state=?,error=?,sent=CASE WHEN ?='sent' THEN ? ELSE sent END WHERE id=? AND state='sending'",
                   (state, error, state, time.time(), row["id"]))
    return {"id": row["id"], "state": state}
