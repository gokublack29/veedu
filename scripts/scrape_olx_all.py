import concurrent.futures
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_URL = "https://api.olx.in/relevance/v4/search"
ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "olx_raw.json"
LEGACY_PATH = ROOT / "archive" / "swarm-2026-12-30" / "olx_raw.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-IN,en;q=0.9",
    "Referer": "https://www.olx.in/chennai_g4059162/rent-apartments_c1723",
    "Origin": "https://www.olx.in",
    "sec-ch-ua": '"Chromium";v="131", "Not_A Brand";v="24", "Google Chrome";v="131"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site",
}

def fetch_page(page):
    query = {
        "category": "1723",
        "facet_limit": "1000",
        "location": "4059162",
        "location_facet_limit": "40",
        "platform": "web-desktop",
        "sorting": "desc-creation",
        "clientId": "pwa",
        "clientVersion": "11.72.0",
        "lang": "en-IN",
        "pttEnabled": "true",
        "size": "40",
        "page": str(page),
    }
    url = f"{API_URL}?{urllib.parse.urlencode(query)}"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            return {"data": [], "error": f"HTTP {e.code}"}
        except Exception as e:
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            return {"data": [], "error": str(e)}

def param(ad, key):
    for item in ad.get("parameters") or []:
        if item.get("key") == key:
            return item.get("formatted_value") or item.get("value_name") or item.get("value")
    return None

def parse_money_amount(val):
    if val is None:
        return None
    s = str(val).lower().replace(",", "").strip()
    m = re.search(r"(\d+(?:\.\d+)?)\s*(k|thousand|l|lac|lakh|lakhs)?", s)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2) or ""
    if unit in ("k", "thousand"):
        num *= 1000
    elif unit in ("l", "lac", "lakh", "lakhs"):
        num *= 100000
    return int(round(num))

def extract_deposit_hint(desc):
    text = desc or ""
    patterns = [
        r"(?:advance|deposit|sec(?:urity)?\s*dep(?:osit)?)\s*[:\-–=]?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*(?:\.\d+)?\s*(?:k|thousand|l|lac|lakh|lakhs)?)",
        r"(?:rs\.?|inr|₹)\s*(\d[\d,]*(?:\.\d+)?\s*(?:k|thousand|l|lac|lakh|lakhs)?)\s*(?:advance|deposit|adv)",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text, re.I):
            amt = parse_money_amount(m.group(1))
            if amt and 1000 <= amt <= 500000:
                return amt
    return None

def extract_maint_hint(desc):
    text = desc or ""
    if re.search(r"no\s+maintenance|maintenance\s+(?:is\s+)?(?:included|free|nil|zero)|incl(?:uding|\.)?\s+maintenance", text, re.I):
        return 0, "Included"
    m = re.search(r"maintenance\s*[:\-–=]?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)", text, re.I)
    if m:
        amt = parse_money_amount(m.group(1))
        if amt and 0 < amt <= 10000:
            return amt, f"+₹{amt:,}"
    return 0, "Check ad"

def normalize_ad(ad):
    aid = str(ad.get("id") or "")
    price_val = (ad.get("price") or {}).get("value") or {}
    raw_price = price_val.get("raw")
    try:
        rent = int(float(raw_price))
    except Exception:
        rent = None
    loc_res = ad.get("locations_resolved") or {}
    locality = loc_res.get("SUBLOCALITY_LEVEL_1_name") or loc_res.get("ADMIN_LEVEL_3_name") or ""
    city = loc_res.get("ADMIN_LEVEL_3_name") or ""
    imgs = []
    for im in ad.get("images") or []:
        u = None
        if isinstance(im, dict):
            big = im.get("big") or {}
            med = im.get("medium") or {}
            u = big.get("url") or med.get("url") or im.get("url")
        if u and "apollo.olx.in" in u and "alias-" not in u and "PANAMERA" not in u:
            if u not in imgs:
                imgs.append(u)
    desc = ad.get("description") or ""
    dep = extract_deposit_hint(desc)
    maint, maint_text = extract_maint_hint(desc)
    locs = ad.get("locations") or [{}]
    lat = locs[0].get("lat") if locs else None
    lon = locs[0].get("lon") if locs else None
    title = (ad.get("title") or "").strip()
    return {
        "id": aid,
        "source": "OLX",
        "title": title,
        "rent": rent,
        "maintenance": maint,
        "maintenance_text": maint_text,
        "deposit": dep,
        "bhk": str(param(ad, "rooms") or ""),
        "bathrooms": str(param(ad, "bathrooms") or ""),
        "area_sqft": param(ad, "ft"),
        "property_type": str(param(ad, "type") or ""),
        "furnishing": str(param(ad, "furnished") or ""),
        "listed_by": str(param(ad, "listed_by") or ""),
        "bachelors": str(param(ad, "bachelors") or ""),
        "floor": str(param(ad, "floor") or ""),
        "parking": str(param(ad, "car_parking") or ""),
        "locality": locality,
        "city": city,
        "lat": lat,
        "lon": lon,
        "created_at": ad.get("created_at") or "",
        "status": (ad.get("status") or {}).get("status") or "",
        "url": f"https://www.olx.in/item/{aid}",
        "images": imgs,
        "cover_image": imgs[0] if imgs else None,
        "description": desc,
    }

def main():
    p0 = fetch_page(0)
    total_ads = (p0.get("metadata") or {}).get("total_ads") or 0
    max_pages = min(90, (total_ads // 40) + 2) if total_ads else 80
    print(f"OLX Chennai total_ads={total_ads}, fetching pages 0..{max_pages - 1}...")
    all_ads = {str(a.get("id")): normalize_ad(a) for a in (p0.get("data") or []) if a.get("id")}

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_page, p): p for p in range(1, max_pages)}
        done = 0
        empty_pages = 0
        for fut in concurrent.futures.as_completed(futs):
            d = fut.result()
            ads = d.get("data") or []
            if not ads:
                empty_pages += 1
            for a in ads:
                aid = str(a.get("id") or "")
                if aid and aid not in all_ads:
                    all_ads[aid] = normalize_ad(a)
            done += 1
            if done % 15 == 0:
                print(f"  fetched {done}/{max_pages - 1} pages, unique ads={len(all_ads)}")

    fresh_under_15k = {a["id"]: a for a in all_ads.values() if a["rent"] is not None and 2000 <= a["rent"] <= 15000}
    if LEGACY_PATH.exists():
        for ad in json.loads(LEGACY_PATH.read_text(encoding="utf-8")):
            ad_id = str(ad.get("id") or "")
            if ad_id and ad_id not in fresh_under_15k:
                fresh_under_15k[ad_id] = ad
    under_15k = list(fresh_under_15k.values())
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(under_15k, f, ensure_ascii=False, indent=2)
    print(f"OLX DONE: total unique ads={len(all_ads)}, rent 2k..15k={len(under_15k)} -> {OUT_PATH}")

if __name__ == "__main__":
    main()
