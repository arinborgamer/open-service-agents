"""Minimal Whop storefront client for creator-approved digital products."""
from __future__ import annotations

import math
import os
from pathlib import Path
import uuid
from urllib.parse import urlsplit

from dotenv import load_dotenv
import requests


API_ROOT = "https://api.whop.com/api/v1"
ACCOUNT_ID = "biz_Q7Svq5Q5prY27w"
API_VERSION_DATE = "2026-12-01"


class WhopAPIError(RuntimeError):
    """A Whop API error with its safe response payload attached."""

    def __init__(self, status_code: int, payload: object):
        self.status_code = status_code
        self.payload = payload
        super().__init__(f"Whop API returned HTTP {status_code}: {payload!r}")


def _credentials() -> tuple[str, str]:
    # Load only the repository's private local env file; never replace process env.
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
    api_key = os.environ.get("WHOP_API_KEY", "").strip()
    account_id = os.environ.get("WHOP_ACCOUNT_ID", "").strip()
    if not api_key:
        raise ValueError("WHOP_API_KEY is missing. Configure it privately in the local environment.")
    if not account_id:
        raise ValueError("WHOP_ACCOUNT_ID is missing. Configure it privately in the local environment.")
    if account_id != ACCOUNT_ID:
        raise ValueError("WHOP_ACCOUNT_ID does not match the configured sW1TE workspace.")
    return api_key, account_id


def _post(path: str, payload: dict, *, idempotency_key: str) -> dict:
    api_key, _ = _credentials()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Api-Version-Date": API_VERSION_DATE,
        "Idempotency-Key": idempotency_key,
    }
    try:
        response = requests.post(f"{API_ROOT}/{path.lstrip('/')}", json=payload,
                                 headers=headers, timeout=(5, 30))
    except requests.RequestException as exc:
        raise RuntimeError(f"Whop request to {path} failed: {type(exc).__name__}") from None
    try:
        result = response.json()
    except ValueError:
        result = {"body": response.text[:2000]}
    if not response.ok:
        raise WhopAPIError(response.status_code, result)
    if not isinstance(result, dict):
        raise RuntimeError(f"Whop {path} response was not a JSON object.")
    return result


def _valid_redirect(value: str | None) -> str | None:
    if value is None:
        return None
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("redirect_url must be a public HTTPS URL.")
    return value


def create_checkout_configuration(variant_id: str, metadata: dict | None = None,
                                 redirect_url: str | None = None,
                                 affiliate_code: str | None = None) -> dict:
    if not isinstance(variant_id, str) or not variant_id.startswith("plan_"):
        raise ValueError("variant_id must be a Whop plan ID.")
    redirect_url = _valid_redirect(redirect_url)
    _, account_id = _credentials()
    payload = {"account_id": account_id, "variant_id": variant_id}
    if metadata is not None:
        if not isinstance(metadata, dict) or len(metadata) > 50:
            raise ValueError("metadata must be an object with at most 50 keys.")
        payload["metadata"] = metadata
    if affiliate_code is not None:
        if not isinstance(affiliate_code,str) or not affiliate_code.strip() or len(affiliate_code)>100 or not all(c.isalnum() or c in "-_" for c in affiliate_code):
            raise ValueError("affiliate_code must be the creator's valid Whop affiliate code.")
        payload["affiliate_code"] = affiliate_code
    if redirect_url:
        payload["redirect_url"] = redirect_url
    checkout = _post("checkout_configurations", payload, idempotency_key=str(uuid.uuid4()))
    checkout_id = checkout.get("id")
    purchase_url = checkout.get("purchase_url")
    if not isinstance(checkout_id, str) or not checkout_id.startswith("ch_"):
        raise RuntimeError("Whop checkout response is missing a valid checkout ID.")
    parsed = urlsplit(purchase_url) if isinstance(purchase_url, str) else None
    if (not parsed or parsed.scheme != "https" or parsed.netloc.lower() not in ("whop.com", "www.whop.com")
            or not parsed.path.startswith("/checkout/")):
        raise RuntimeError(f"Whop created checkout {checkout_id}, but returned no valid hosted purchase URL.")
    return {"checkout_id": checkout_id, "purchase_url": purchase_url}


def create_creator_catalog(title: str, description: str, price_usd: float, creator_handle: str) -> dict:
    """Create one Whop product and one-time USD variant for reuse across orders."""
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise ValueError("title must contain 1-200 characters.")
    if not isinstance(description, str) or len(description) > 5000:
        raise ValueError("description must contain at most 5000 characters.")
    if isinstance(price_usd, bool) or not isinstance(price_usd, (int, float)) or not math.isfinite(price_usd) or price_usd <= 0:
        raise ValueError("price_usd must be a positive finite amount.")
    if not isinstance(creator_handle, str) or not creator_handle.strip() or len(creator_handle) > 200:
        raise ValueError("creator_handle must contain 1-200 characters.")
    _, account_id = _credentials()
    product_payload = {
        "account_id": account_id,
        "title": title.strip(),
        "description": description,
        "collect_shipping_address": False,
        "visibility": "visible",
        "metadata": {"creator_handle": creator_handle.strip(), "split": "60_40"},
        "global_affiliate_percentage": 60,
        "global_affiliate_status": "enabled",
    }
    product = _post("products", product_payload, idempotency_key=str(uuid.uuid4()))
    product_id = product.get("id")
    if not isinstance(product_id, str) or not product_id.startswith("prod_"):
        raise RuntimeError("Whop product response is missing a valid product ID.")

    variant_payload = {
        "account_id": account_id,
        "product_id": product_id,
        "title": title.strip(),
        "description": description,
        "billing_type": "one_time",
        "currency": "usd",
        "initial_price": round(float(price_usd), 2),
        "visibility": "visible",
        "metadata": {"creator_handle": creator_handle.strip(), "split": "60_40"},
    }
    variant = _post("variants", variant_payload, idempotency_key=str(uuid.uuid4()))
    variant_id = variant.get("id")
    if not isinstance(variant_id, str) or not variant_id.startswith("plan_"):
        raise RuntimeError(f"Whop created product {product_id}, but variant response has no valid plan ID.")

    return {"product_id": product_id, "variant_id": variant_id}


def create_creator_checkout(title: str, description: str, price_usd: float,
                            creator_handle: str, redirect_url: str | None = None,
                            affiliate_code: str | None = None,
                            existing_catalog: dict | None = None, *, order_id: str | None = None) -> dict:
    """Create a product, one-time USD variant and hosted checkout URL.

    Affiliate commission attribution is separate from a guaranteed net-revenue
    split: creators must be eligible Whop affiliates and the buyer's checkout
    must be attributed to their affiliate code.
    """
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise ValueError("title must contain 1-200 characters.")
    if not isinstance(description, str) or len(description) > 5000:
        raise ValueError("description must contain at most 5000 characters.")
    if isinstance(price_usd, bool) or not isinstance(price_usd, (int, float)) or not math.isfinite(price_usd) or price_usd <= 0:
        raise ValueError("price_usd must be a positive finite amount.")
    if not isinstance(creator_handle, str) or not creator_handle.strip() or len(creator_handle) > 200:
        raise ValueError("creator_handle must contain 1-200 characters.")
    redirect_url = _valid_redirect(redirect_url)
    catalog = existing_catalog or create_creator_catalog(title, description, price_usd, creator_handle)
    if (not isinstance(catalog, dict)
            or not isinstance(catalog.get("product_id"), str)
            or not catalog["product_id"].startswith("prod_")
            or not isinstance(catalog.get("variant_id"), str)
            or not catalog["variant_id"].startswith("plan_")):
        raise ValueError("existing_catalog must contain valid Whop product_id and variant_id values.")
    metadata = {"creator_handle": creator_handle.strip(), "split": "60_40"}
    if order_id:
        metadata["order_id"] = order_id
    checkout = create_checkout_configuration(catalog["variant_id"], metadata, redirect_url, affiliate_code)
    return {**catalog, **checkout}
