"""Whop checkout, verified fulfillment, revocable access, and gross-share accounting."""
import hashlib
import hmac
import json
import os
import re
import time
import uuid
from decimal import Decimal, InvalidOperation
from .models import email, identifier
from .exports import bundle


def secret(name):
    value = os.environ.get(name, "")
    if len(value) < 32:
        raise ValueError(f"{name} must have at least 32 characters.")
    return value


def token(order_id, ttl=604800):
    payload = f"{order_id}.{int(time.time()) + ttl}"
    signature = hmac.new(secret("OSA_DOWNLOAD_SECRET").encode(), payload.encode(), hashlib.sha256).hexdigest()
    return payload + "." + signature


def prepare_delivery(db, mail_id):
    """Refresh a delivery link only while its paid entitlement remains active."""
    if not isinstance(mail_id, str) or not mail_id.startswith('delivery_'):
        return None
    order_id = mail_id[len('delivery_'):]
    order = db.execute("SELECT o.id FROM orders o JOIN products p ON p.id=o.product_id "
                       "WHERE o.id=? AND o.state='paid' AND p.approved=1", (order_id,)).fetchone()
    if not order:
        return None
    base = os.environ.get('OSA_PUBLIC_URL', 'http://127.0.0.1:8787').rstrip('/')
    return f"Your product is ready. Download within seven days: {base}/download/{token(order_id)}"


def _cancel_delivery(db, payment_id, mode):
    db.execute("UPDATE mail SET state='cancelled',error='Paid entitlement was refunded or disputed' "
               "WHERE state IN ('draft','approved') AND id IN "
               "(SELECT 'delivery_'||id FROM orders WHERE payment_id=? AND mode=?)", (payment_id, mode))


def download(store, signed):
    try:
        oid, expires, signature = signed.split(".")
        expected = hmac.new(secret("OSA_DOWNLOAD_SECRET").encode(), f"{oid}.{expires}".encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected) or int(expires) <= time.time():
            raise ValueError("Invalid or expired download.")
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid or expired download.") from exc
    with store.connect() as db:
        row = db.execute("SELECT p.job_id,p.approved FROM orders o JOIN products p ON p.id=o.product_id WHERE o.id=? AND o.state='paid'", (oid,)).fetchone()
        if not row or not row["approved"]:
            raise ValueError("Order has no active entitlement.")
    return store.product_bundle(row['job_id'])


def revenue_split(store, job_id):
    """Proposed affiliate commission terms, or the workspace default for a new project."""
    store.job(job_id)
    with store.connect() as db:
        row=db.execute('SELECT p.content FROM creator_editions e JOIN creator_projects p ON p.id=e.project_id WHERE e.job_id=?',(job_id,)).fetchone()
    share=json.loads(row['content'])['creator_share_bps'] if row else 6000
    return {'creator_bps':share,'business_bps':10000-share,
            'basis':'Whop affiliate commission on eligible checkout attributed by the creator code; not a guaranteed net split',
            'collaboration_linked':bool(row),'automatic_payouts':False,
            'provider_credit':'Whop may credit eligible, attributed affiliate commissions to the creator balance; verify affiliate status and transaction records.'}


def approve_product(store, job_id, pid, amount, currency="USD", partner_bps=None):
    identifier(pid)
    if type(amount) is not int or not 50 <= amount <= 100_000_000:
        raise ValueError("Amount must be USD cents, from 50 to 100000000.")
    if currency != "USD":
        raise ValueError("Whop storefront products use USD.")
    if partner_bps is not None and (type(partner_bps) is not int or not 0 <= partner_bps <= 10000):
        raise ValueError("Invalid currency or partner share (basis points 0-10000).")
    job = store.job(job_id)
    if job["state"] != "ready":
        raise ValueError("Complete and review all stages first.")
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        from .projects import _edition_digest
        if db.execute('SELECT 1 FROM products WHERE id=?', (pid,)).fetchone():
            raise ValueError('This product URL slug is already in use. Choose a different slug.')
        terms=db.execute('SELECT p.content FROM creator_editions e JOIN creator_projects p ON p.id=e.project_id WHERE e.job_id=?',(job_id,)).fetchone()
        expected=json.loads(terms['content'])['creator_share_bps'] if terms else 6000
        if partner_bps is None:partner_bps=expected
        if terms and partner_bps!=expected:
            raise ValueError('Creator share differs from the saved collaboration. Update the agreed share there before approving this product.')
        if db.execute('SELECT 1 FROM creator_editions WHERE job_id=?',(job_id,)).fetchone():
            digest=_edition_digest(db,job_id)
            if not db.execute('SELECT 1 FROM creator_reviews WHERE job_id=? AND digest=?',(job_id,digest)).fetchone():
                raise ValueError('This creator edition needs approval of its exact current files before product approval.')
        # Immutable approval snapshot: new contents/prices need a new product ID.
        from .storage import freeze_edition
        freeze_edition(db,job_id)
        db.execute("INSERT INTO products VALUES(?,?,?,?,?,1)", (pid, job_id, amount, currency, partner_bps))
    return pid


def checkout(store, pid, customer_email, mode=None):
    customer_email = email(customer_email)
    mode = mode or os.environ.get("OSA_PAYMENT_MODE", "demo")
    if mode not in ("demo", "live"):
        raise ValueError("Invalid payment mode.")
    with store.connect() as db:
        p = db.execute("SELECT * FROM products WHERE id=? AND approved=1", (pid,)).fetchone()
    if not p:
        raise ValueError("Product is not approved.")
    affiliate_code = None
    if mode != "demo":
        with store.connect() as db:
            creator = db.execute("SELECT p.content FROM creator_editions e JOIN creator_projects p ON p.id=e.project_id WHERE e.job_id=?", (p["job_id"],)).fetchone()
        if creator:
            affiliate_code = json.loads(creator["content"]).get("whop_affiliate_code")
        if not affiliate_code:
            raise ValueError("Add and verify the creator's Whop affiliate code on their project before checkout so the commission is attributed correctly.")
    if mode != "demo" and store.job(p["job_id"])["provider"] == "demo":
        raise ValueError("Demo fixtures cannot be sold through a payment provider.")
    if mode != "demo":
        if mode != "live" or not os.environ.get("WHOP_API_KEY") or not os.environ.get("WHOP_ACCOUNT_ID"):
            raise ValueError("Whop live credentials are missing or payment mode is invalid.")
        if os.environ.get("OSA_LIVE_PAYMENTS") != "true":
            raise ValueError("Live payments have not been enabled.")
        if not os.environ.get("WHOP_WEBHOOK_SECRET"):
            raise ValueError("Configure the Whop webhook signing secret before issuing a live checkout.")
    oid = uuid.uuid4().hex
    with store.connect() as db:
        db.execute("INSERT INTO orders(id,product_id,email,amount,currency,state,mode,created) VALUES(?,?,?,?,?,'creating',?,?)",
                   (oid, pid, customer_email, p["amount"], p["currency"], mode, time.time()))
        if affiliate_code:
            db.execute("INSERT INTO order_affiliates VALUES(?,?)",(oid,affiliate_code))
    try:
        if mode == "demo":
            response = {"id": "plink_demo_" + oid, "short_url": "demo://" + oid}
        else:
            from . import whop_client
            with store.connect() as db:
                page = db.execute("SELECT content FROM storefronts WHERE product_id=?", (pid,)).fetchone()
                creator = db.execute("SELECT p.content FROM creator_editions e JOIN creator_projects p ON p.id=e.project_id WHERE e.job_id=?", (p["job_id"],)).fetchone()
            if not page:
                raise ValueError("Create the approved digital product page before its Whop listing.")
            page_content=json.loads(page["content"])
            creator_content=json.loads(creator["content"]) if creator else {}
            handle=creator_content.get("name") or pid
            with store.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                catalog = db.execute("SELECT * FROM whop_catalog WHERE product_id=?", (pid,)).fetchone()
                if catalog is None:
                    db.execute("INSERT INTO whop_catalog(product_id,state,created) VALUES(?,'creating',?)", (pid,time.time()))
                    create_catalog = True
                else:
                    create_catalog = False
            if catalog is None and create_catalog:
                try:
                    catalog = whop_client.create_creator_catalog(page_content["headline"], page_content["description"], p["amount"] / 100, str(handle))
                    with store.connect() as db:
                        db.execute("UPDATE whop_catalog SET provider_product_id=?,variant_id=?,state='ready' WHERE product_id=?", (catalog["product_id"],catalog["variant_id"],pid))
                except Exception:
                    with store.connect() as db:
                        db.execute("UPDATE whop_catalog SET state='uncertain' WHERE product_id=?", (pid,))
                    raise
            elif catalog is not None:
                if catalog["state"] != "ready":
                    raise ValueError("Whop product creation is pending or uncertain; inspect the Whop dashboard before retrying.")
                catalog = {"product_id":catalog["provider_product_id"],"variant_id":catalog["variant_id"]}
            checkout_result = whop_client.create_creator_checkout(
                page_content["headline"],
                page_content["description"],
                p["amount"] / 100,
                str(handle),
                affiliate_code=affiliate_code,
                existing_catalog=catalog,
                order_id=oid,
            )
            response = {"id":checkout_result["checkout_id"],"short_url":checkout_result["purchase_url"]}
        with store.connect() as db:
            db.execute("UPDATE orders SET link_id=?,url=?,state='pending' WHERE id=?", (response["id"], response["short_url"], oid))
    except Exception:
        with store.connect() as db:
            db.execute("UPDATE orders SET state='uncertain' WHERE id=?", (oid,))
        raise ValueError("Checkout outcome uncertain. Inspect Whop before creating another checkout.") from None
    return {"id": oid, "url": response["short_url"], "mode": mode}


def webhook(store, raw, signature, event_id, mode=None, *, timestamp=None):
    mode = mode or os.environ.get("OSA_PAYMENT_MODE", "demo")
    if mode not in ("demo", "live"):
        raise ValueError("Whop webhook mode must be demo or live.")
    if mode != "demo":
        from whop_sdk.lib.verify_webhook import unwrap
        secret_value = os.environ.get("WHOP_WEBHOOK_SECRET", "")
        if not secret_value:
            raise ValueError("WHOP_WEBHOOK_SECRET is not configured.")
        try:
            event = unwrap(raw, headers={"webhook-id":str(event_id or ""), "webhook-timestamp":str(timestamp or ""),
                          "webhook-signature":str(signature or "")}, key=secret_value)
        except Exception:
            raise PermissionError("Invalid Whop webhook signature or timestamp.") from None
    else:
        expected = hmac.new(secret("OSA_DOWNLOAD_SECRET").encode(), raw, hashlib.sha256).hexdigest()
        if not isinstance(signature, str) or not hmac.compare_digest(signature, expected):
            raise PermissionError("Invalid demo webhook signature.")
        event = json.loads(raw)
    if not isinstance(event_id, str) or not event_id or len(event_id) > 200:
        raise ValueError("Missing event ID.")
    if not isinstance(event, dict):
        raise ValueError("Invalid Whop event envelope.")
    kind = event.get("type") if mode != "demo" else event.get("event")
    payload = event.get("data", {}) if mode != "demo" else event.get("payload", {})
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS revoked_payments (payment_id TEXT PRIMARY KEY)")
        if db.execute("SELECT 1 FROM events WHERE id=?", (mode + ":" + event_id,)).fetchone():
            return {"status": "duplicate"}
        if kind == "payment.succeeded":
            payment = payload
            metadata = payment.get("metadata") or {}
            order_id = metadata.get("order_id")
            checkout_id = payment.get("checkout_configuration_id")
            if not isinstance(checkout_id, str) or not checkout_id.startswith("ch_"):
                raise ValueError("Whop payment is missing a hosted checkout ID.")
            order = db.execute("SELECT o.*,p.partner_bps FROM orders o JOIN products p ON p.id=o.product_id WHERE o.link_id=?", (checkout_id,)).fetchone()
            amount = payment.get("total") or payment.get("amount_charged") or {}
            try:
                paid_minor = Decimal(str(amount["amount"])) * 100
            except (TypeError, KeyError, InvalidOperation):
                paid_minor = Decimal(-1)
            if (not order or order["mode"] != "live" or (order_id is not None and order_id != order["id"])
                    or payment.get("status") != "paid"
                    or payment.get("currency") != "usd" or not paid_minor.is_finite() or paid_minor != order["amount"]
                    or payment.get("account_id") not in (None,os.environ.get("WHOP_ACCOUNT_ID"))):
                raise ValueError("Whop payment does not match a pending USD checkout.")
            payment_id = payment.get("id")
            if not isinstance(payment_id,str) or not payment_id.startswith("pay_"):
                raise ValueError("Whop payment ID is invalid.")
            if order["payment_id"] and order["payment_id"] != payment_id:
                raise ValueError("Order already has another payment.")
            revoked = db.execute("SELECT 1 FROM revoked_payments WHERE payment_id=?",(payment_id,)).fetchone()
            if revoked or order["state"] == "refunded":
                db.execute("UPDATE orders SET state='refunded',payment_id=? WHERE id=?",(payment_id,order["id"]))
                _cancel_delivery(db,payment_id,mode)
                db.execute("DELETE FROM ledger WHERE payment_id=?",(payment_id,))
            else:
                db.execute("UPDATE orders SET state='paid',payment_id=? WHERE id=?",(payment_id,order["id"]))
                attributed=db.execute("SELECT 1 FROM order_affiliates WHERE order_id=?",(order["id"],)).fetchone() is not None
                commission=order["amount"]*order["partner_bps"]//10000 if attributed else 0
                db.execute("INSERT OR IGNORE INTO ledger VALUES(?,?,?,?,?,?)",(payment_id,order["id"],order["amount"],commission,"USD",mode))
                body=prepare_delivery(db,'delivery_'+order["id"])
                db.execute("INSERT OR IGNORE INTO mail(id,recipient,subject,body,state,evidence,due) VALUES(?,?,?,?,?,?,?)",("delivery_"+order["id"],order["email"],"Your digital product",body,"approved","paid order "+order["id"],time.time()))
        elif mode == "demo" and kind == "payment_link.paid":
            link = payload["payment_link"]["entity"]
            payment = payload["payment"]["entity"]
            order = db.execute("SELECT o.*,p.partner_bps FROM orders o JOIN products p ON p.id=o.product_id WHERE o.link_id=?", (link["id"],)).fetchone()
            if not order or order["mode"] != mode:
                raise ValueError("Unknown order or payment-mode mismatch.")
            if (link.get("status") != "paid" or link.get("amount_paid") != order["amount"]
                    or link.get("amount") != order["amount"] or link.get("currency") != order["currency"]
                    or payment.get("status") != "captured" or payment.get("captured") is not True
                    or payment.get("amount") != order["amount"] or payment.get("currency") != order["currency"]
                    or not link.get("order_id") or payment.get("order_id") != link["order_id"]):
                raise ValueError("Payment is not a full matching captured payment.")
            if order["payment_id"] and order["payment_id"] != payment["id"]:
                raise ValueError("Order already has another payment.")
            revoked = payment.get("amount_refunded", 0) > 0 or db.execute("SELECT 1 FROM revoked_payments WHERE payment_id=?", (payment["id"],)).fetchone()
            if revoked or order["state"] == "refunded":
                db.execute("UPDATE orders SET state='refunded',payment_id=? WHERE id=?", (payment["id"], order["id"]))
                _cancel_delivery(db, payment['id'], mode)
                db.execute("DELETE FROM ledger WHERE payment_id=?", (payment["id"],))
            else:
                db.execute("UPDATE orders SET state='paid',payment_id=? WHERE id=?", (payment["id"], order["id"]))
                attributed = db.execute("SELECT 1 FROM order_affiliates WHERE order_id=?", (order["id"],)).fetchone() is not None
                commission = order["amount"] * order["partner_bps"] // 10000 if attributed else 0
                db.execute("INSERT OR IGNORE INTO ledger VALUES(?,?,?,?,?,?)", (payment["id"], order["id"], order["amount"], commission, order["currency"], mode))
                # Transactional fulfillment uses the checkout email, never an event-supplied address.
                if mode == "live":
                    body = prepare_delivery(db, 'delivery_' + order['id'])
                    db.execute("INSERT OR IGNORE INTO mail(id,recipient,subject,body,state,evidence,due) VALUES(?,?,?,?,?,?,?)",
                               ("delivery_" + order["id"], order["email"], "Your digital product", body, "approved", "paid order " + order["id"], time.time()))
        elif kind in ("refund.created", "refund.updated", "dispute.created", "payment.dispute.created"):
            if kind.startswith("refund."):
                payment_id = payload.get("payment_id") or payload.get("payment",{}).get("id")
            elif kind in ("dispute.created", "payment.dispute.created"):
                payment_id = payload.get("payment_id") or payload.get("payment",{}).get("id")
            else:
                payment_id = payload.get("id")
            if not payment_id:
                raise ValueError("Whop refund or dispute event is missing its payment ID.")
            db.execute("INSERT OR IGNORE INTO revoked_payments VALUES(?)", (payment_id,))
            # Conservative: any refund/dispute suspends download and accrued share for manual reconciliation.
            db.execute("UPDATE orders SET state='refunded' WHERE payment_id=? AND mode=?", (payment_id, mode))
            _cancel_delivery(db, payment_id, mode)
            db.execute("DELETE FROM ledger WHERE payment_id=? AND mode=?", (payment_id, mode))
        db.execute("INSERT INTO events VALUES(?,?)", (mode + ":" + event_id, time.time()))
    return {"status": "processed"}


def ledger(store):
    with store.connect() as db:
        rows = [dict(r) for r in db.execute("SELECT mode,currency,SUM(gross) gross_minor,SUM(partner_share) accrued_partner_share_minor FROM ledger GROUP BY mode,currency")]
    for row in rows:
        row['accrued_business_share_minor']=row['gross_minor']-row['accrued_partner_share_minor']
    return {"basis": "Gross receipts from verified payment events. The creator share is an estimate for checkouts created with a stored affiliate code; verify Whop attribution and actual balances in Whop. These totals are not net settlement or proof of payout.", "totals": rows}
