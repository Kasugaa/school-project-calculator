"""Sales Attribution Ledger: Creative IDs, UTM URLs, DM Tracking & Verified Purchase Ingestion."""

from __future__ import annotations

import csv
import json
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
LEDGER_PATH = BASE_DIR / "attribution_ledger.json"


def load_ledger(path: Path = LEDGER_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": 1, "creatives": {}, "sales_events": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("creatives", {})
            data.setdefault("sales_events", [])
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"schema_version": 1, "creatives": {}, "sales_events": []}


def save_ledger(ledger: dict[str, Any], path: Path = LEDGER_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")


def build_tracked_destination_url(
    base_url: str,
    account_id: str,
    campaign_id: str,
    creative_id: str,
    product_id: str,
) -> str:
    """Attach clean UTM attribution tags to the itch.io / Taplink product URL."""
    parsed = urllib.parse.urlparse(base_url)
    params = urllib.parse.parse_qs(parsed.query)
    params["utm_source"] = ["instagram"]
    params["utm_medium"] = ["dm_bot"]
    params["utm_campaign"] = [campaign_id]
    params["utm_content"] = [creative_id]
    params["utm_term"] = [f"{account_id}:{product_id}"]
    new_query = urllib.parse.urlencode(params, doseq=True)
    return urllib.parse.urlunparse(parsed._replace(query=new_query))


def register_creative_campaign(
    ledger: dict[str, Any],
    creative_id: str,
    campaign_id: str,
    account_id: str,
    product_id: str,
    cta_keyword: str,
    base_url: str,
    published_at: str = "",
    media_id: str = "",
) -> dict[str, Any]:
    """Register every Reel creative before/after publish with tracked UTM link."""
    tracked_url = build_tracked_destination_url(base_url, account_id, campaign_id, creative_id, product_id)
    entry = {
        "creative_id": creative_id,
        "campaign_id": campaign_id,
        "account_id": account_id,
        "product_id": product_id,
        "cta_keyword": cta_keyword,
        "tracked_url": tracked_url,
        "media_id": media_id,
        "published_at": published_at or datetime.now(timezone.utc).isoformat(),
        "dms_sent": 0,
        "link_clicks": 0,
        "direct_purchases": 0,
        "direct_revenue": 0.0,
        "assisted_purchases": 0,
        "assisted_revenue": 0.0,
    }
    ledger.setdefault("creatives", {})[creative_id] = entry
    return entry


def record_dm_or_click(ledger: dict[str, Any], creative_id: str, dms: int = 0, clicks: int = 0) -> None:
    rec = (ledger.get("creatives") or {}).get(creative_id)
    if not rec:
        return
    rec["dms_sent"] = int(rec.get("dms_sent") or 0) + int(dms)
    rec["link_clicks"] = int(rec.get("link_clicks") or 0) + int(clicks)


def ingest_store_sales(
    ledger: dict[str, Any],
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Attribute real sales rows (itch.io/Stripe export) as direct, assisted, or untracked."""
    summary = {"direct_sales": 0, "direct_revenue": 0.0, "assisted_sales": 0, "assisted_revenue": 0.0, "untracked_sales": 0, "untracked_revenue": 0.0}
    creatives = ledger.setdefault("creatives", {})
    events = ledger.setdefault("sales_events", [])

    for row in records:
        cid = str(row.get("utm_content") or row.get("creative_id") or "").strip()
        acct = str(row.get("account_id") or "").strip()
        rev = float(row.get("revenue") or 0.0)
        qty = int(row.get("purchases") or 1)
        if cid and cid in creatives:
            creatives[cid]["direct_purchases"] = int(creatives[cid].get("direct_purchases") or 0) + qty
            creatives[cid]["direct_revenue"] = round(float(creatives[cid].get("direct_revenue") or 0.0) + rev, 2)
            attr_type = "direct"
            summary["direct_sales"] += qty
            summary["direct_revenue"] = round(summary["direct_revenue"] + rev, 2)
        elif acct:
            matching = [c for c in creatives.values() if c.get("account_id") == acct]
            if matching:
                latest = matching[-1]
                latest["assisted_purchases"] = int(latest.get("assisted_purchases") or 0) + qty
                latest["assisted_revenue"] = round(float(latest.get("assisted_revenue") or 0.0) + rev, 2)
                attr_type = "assisted"
                summary["assisted_sales"] += qty
                summary["assisted_revenue"] = round(summary["assisted_revenue"] + rev, 2)
            else:
                attr_type = "untracked"
                summary["untracked_sales"] += qty
                summary["untracked_revenue"] = round(summary["untracked_revenue"] + rev, 2)
        else:
            attr_type = "untracked"
            summary["untracked_sales"] += qty
            summary["untracked_revenue"] = round(summary["untracked_revenue"] + rev, 2)

        events.append({
            "creative_id": cid,
            "account_id": acct,
            "attribution_type": attr_type,
            "purchases": qty,
            "revenue": rev,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        })
    ledger["sales_events"] = events[-500:]
    return summary


def ingest_store_sales_csv(ledger: dict[str, Any], csv_path: Path) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            rows.append(dict(row))
    return ingest_store_sales(ledger, rows)
