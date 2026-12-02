"""Check the private Whop settings without editing them or contacting Whop."""
import os
from pathlib import Path

from dotenv import load_dotenv

from .whop_client import ACCOUNT_ID


def status(env_path=None):
    env_path = Path(env_path) if env_path is not None else Path(__file__).resolve().parents[1] / ".env"
    load_dotenv(env_path, override=False)
    key_present = bool(os.environ.get("WHOP_API_KEY", "").strip())
    account_id = os.environ.get("WHOP_ACCOUNT_ID", "").strip()
    return {"api_key": "configured" if key_present else "missing",
            "workspace": "matched" if account_id == ACCOUNT_ID else "missing_or_mismatched",
            "live_payments": os.environ.get("OSA_LIVE_PAYMENTS") == "true",
            "webhook_secret": "configured" if os.environ.get("WHOP_WEBHOOK_SECRET") else "not_configured",
            "env_file": str(Path(env_path).resolve()),
            "env_modified": False}


def main():
    result = status()
    print("Whop setup check (read-only; no keys displayed and no provider request made).")
    print(f"API key: {result['api_key']}")
    print(f"Workspace: {result['workspace']}")
    print(f"Live payments enabled in runtime: {result['live_payments']}")
    print(f"Webhook signing secret: {result['webhook_secret']}")
    if result["api_key"] != "configured" or result["workspace"] != "matched":
        print("Configure WHOP_API_KEY and WHOP_ACCOUNT_ID privately in the ignored root .env file.")


if __name__ == "__main__":
    main()
