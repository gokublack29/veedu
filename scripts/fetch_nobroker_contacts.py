import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://www.nobroker.in/api/v3/property/{property_id}"
DEFAULT_DELAY = 0.25


def property_id_from(record):
    match = re.search(r"/([0-9a-f]{32})/detail", record.get("url") or "")
    if match:
        return match.group(1)
    return str(record.get("id", "")).removeprefix("nb-")


def load_listings(path):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return [row for row in rows if str(row.get("source", "")).lower() == "nobroker"]


def fetch_detail(property_id, url, timeout, retries=2):
    request = urllib.request.Request(
        API_URL.format(property_id=property_id),
        headers={
            "accept": "application/json",
            "accept-language": "en-GB,en;q=0.9",
            "referer": url or "https://www.nobroker.in/",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36",
        },
    )
    last_error = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, dict) or payload.get("statusCode") not in (200, "200"):
                raise ValueError("unexpected detail API response")
            return payload.get("data") or {}
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise last_error


def build_record(record, detail):
    owner_phone = detail.get("owner_phone") or detail.get("ownerPhone")
    phones = [owner_phone] if owner_phone else []
    return {
        "id": record.get("id"),
        "title": record.get("title"),
        "url": record.get("url"),
        "phone": phones[0] if phones else None,
        "phones": phones,
        "ownerName": detail.get("ownerName") or detail.get("owner_name"),
        "ownerId": detail.get("ownerId"),
        "ownerDes": detail.get("ownerDes"),
        "ownerDescription": detail.get("ownerDescription"),
        "propertyCode": detail.get("propertyCode"),
        "shortUrl": detail.get("shortUrl"),
        "status": "ok",
        "source": record.get("source"),
        "error": None,
    }


def failed_record(record, error):
    return {
        "id": record.get("id"),
        "title": record.get("title"),
        "url": record.get("url"),
        "phone": None,
        "phones": [],
        "ownerName": None,
        "ownerId": None,
        "ownerDes": None,
        "ownerDescription": None,
        "propertyCode": None,
        "shortUrl": None,
        "status": "error",
        "source": record.get("source"),
        "error": str(error),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/verified_rentals.json")
    parser.add_argument("--output", default="data/nobroker_contacts.json")
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()

    listings = load_listings(args.input)
    if args.limit:
        listings = listings[: args.limit]

    output_path = Path(args.output)
    existing = {}
    if output_path.exists() and not args.fresh:
        try:
            for row in json.loads(output_path.read_text(encoding="utf-8")):
                if row.get("status") == "ok":
                    existing[row.get("id")] = row
        except (ValueError, OSError):
            existing = {}

    records = []
    ok_count = 0
    for position, listing in enumerate(listings, 1):
        listing_id = listing.get("id")
        if listing_id in existing:
            records.append(existing[listing_id])
            ok_count += 1
            continue
        property_id = property_id_from(listing)
        try:
            detail = fetch_detail(property_id, listing.get("url"), args.timeout)
            row = build_record(listing, detail)
            ok_count += 1
        except Exception as exc:
            row = failed_record(listing, exc)
        records.append(row)
        if position % 25 == 0 or position == len(listings):
            print(f"{position}/{len(listings)} ok={ok_count}", file=sys.stderr, flush=True)
            output_path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.delay:
            time.sleep(args.delay)

    output_path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with_phone = sum(1 for row in records if row.get("phones"))
    errors = sum(1 for row in records if row.get("status") != "ok")
    print(json.dumps({"records": len(records), "ok": ok_count, "errors": errors, "with_phone": with_phone}))


if __name__ == "__main__":
    main()
