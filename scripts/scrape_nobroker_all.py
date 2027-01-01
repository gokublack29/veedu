import base64
import concurrent.futures
import json
import math
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "nobroker_raw.json"
LEGACY_PATH = ROOT / "archive" / "swarm-2026-12-30" / "nobroker_raw.json"
API_URL = "https://www.nobroker.in/api/v3/multi/property/RENT/filter"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.nobroker.in/",
}

PRIMARY_CENTERS = {
    "Guindy": (13.0066625, 80.2206369, "ChIJfQqkmnBnUjoRUCdR_JWGNMo"),
    "Adambakkam": (12.9880288, 80.2047133, "ChIJ5b_YzPddUjoR1HIFthfp1Lo"),
    "Velachery": (12.9815179, 80.2179755, "ChIJO1oG8p9dUjoRzDhAYBVQQ2Y"),
    "Virugambakkam": (13.0532086, 80.1922278, "ChIJCeP7UcxmUjoRPI0Cbe4324o"),
    "Saligramam": (13.0545488, 80.2011306, "ChIJr4GqV8ZmUjoROXDfrUHNuks"),
}

NEW_CENTERS = {
    "Koyambedu": (13.0694, 80.1948, ""),
    "KK Nagar": (13.0410, 80.1994, ""),
    "Valasaravakkam": (13.0405, 80.1723, ""),
    "Vadapalani": (13.0500, 80.2121, ""),
    "Ramapuram": (13.0317, 80.1817, ""),
    "Porur": (13.0382, 80.1565, ""),
    "Arumbakkam": (13.0628, 80.2124, ""),
    "Ashok Nagar": (13.0373, 80.2123, ""),
    "Nerkundram": (13.0688, 80.1839, ""),
    "Alwarthirunagar": (13.0468, 80.1856, ""),
    "Maduravoyal": (13.0645, 80.1635, ""),
    "West Mambalam": (13.0382, 80.2209, ""),
    "Kodambakkam": (13.0521, 80.2255, ""),
    "Aminjikarai": (13.0730, 80.2200, ""),
    "Nesapakkam": (13.0420, 80.1905, ""),
    "Choolaimedu": (13.0630, 80.2245, ""),
}

TARGET_CENTERS = {**PRIMARY_CENTERS, **NEW_CENTERS}

NEARBY_CENTERS = [
    ("Ekkatuthangal", 13.0218, 80.2055, ""),
    ("Saidapet", 13.0213, 80.2231, ""),
    ("Alandur", 12.9975, 80.2006, ""),
    ("St Thomas Mount", 13.0040, 80.1945, ""),
    ("Madipakkam", 12.9647, 80.1961, ""),
    ("Nanganallur", 12.9807, 80.1882, ""),
    ("Taramani", 12.9863, 80.2432, ""),
    ("Adyar", 13.0012, 80.2565, ""),
    ("Perungudi", 12.9654, 80.2461, ""),
    ("Pallikaranai", 12.9349, 80.2137, ""),
]


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def make_sp(name, lat, lon, pid):
    return base64.b64encode(
        json.dumps([{"lat": lat, "lon": lon, "showMap": False, "placeId": pid, "placeName": name, "city": "chennai"}]).encode()
    ).decode()


def fetch_nb_page(name, lat, lon, pid, radius, shared, page):
    sp = make_sp(name, lat, lon, pid)
    extra = "type=RK1,BHK1,BHK2,BHK3&" if shared == 0 else ""
    url = (
        f"{API_URL}?pageNo={page}&searchParam={sp}&radius={radius}"
        f"&sharedAccomodation={shared}&city=chennai&rent=0,15000&{extra}"
        f"orderBy=lastUpdateDate,desc"
    )
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=20) as r:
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


def sweep_center(name, lat, lon, pid, radius, shared, max_pages=12):
    items = []
    first = fetch_nb_page(name, lat, lon, pid, radius, shared, 1)
    data = first.get("data") or []
    items.extend(data)
    total = int((first.get("otherParams") or {}).get("total_count") or len(data))
    pages_needed = min(max_pages, math.ceil(total / 25)) if data else 1
    for p in range(2, pages_needed + 1):
        res = fetch_nb_page(name, lat, lon, pid, radius, shared, p)
        batch = res.get("data") or []
        if not batch:
            break
        items.extend(batch)
    return name, shared, total, items


def ms_to_date(ms):
    if not ms:
        return "Not stated"
    try:
        dt = datetime.fromtimestamp(int(ms) / 1000.0, tz=timezone.utc)
        return dt.strftime("%b %d, %Y")
    except Exception:
        return "Not stated"


def extract_photos(item):
    pid = item.get("id") or ""
    out = []
    seen = set()
    for p in item.get("photos") or []:
        if not isinstance(p, dict):
            continue
        imap = p.get("imagesMap") or {}
        fn = imap.get("large") or imap.get("medium") or imap.get("original") or imap.get("thumbnail")
        if fn and pid:
            url = f"https://images.nobroker.in/images/{pid}/{fn}"
            if url not in seen:
                seen.add(url)
                out.append(url)
    if not out:
        orig = item.get("originalImageUrl") or ""
        if orig.startswith("//"):
            orig = "https:" + orig
        if orig and "nobroker.in" in orig and "fbShare" not in orig:
            out.append(orig)
    return out


def normalize_item(item, source_query):
    pid = str(item.get("id") or "")
    detail_url = item.get("detailUrl") or ""
    if detail_url and detail_url.startswith("/"):
        detail_url = "https://www.nobroker.in" + detail_url
    lat = item.get("latitude")
    lon = item.get("longitude")
    nearest_target = source_query
    nearest_km = 99.0
    if lat is not None and lon is not None:
        try:
            flat, flon = float(lat), float(lon)
            for tname, (tlat, tlon, _) in TARGET_CENTERS.items():
                d = haversine_km(flat, flon, tlat, tlon)
                if d < nearest_km:
                    nearest_km = d
                    nearest_target = tname
        except Exception:
            pass
    rent = item.get("rent")
    maint = item.get("maintenanceAmount") or 0
    has_maint = bool(item.get("maintenance"))
    if not has_maint:
        maint = 0
    try:
        rent = int(rent) if rent is not None else None
    except Exception:
        rent = None
    try:
        maint = int(maint) if maint else 0
    except Exception:
        maint = 0
    deposit = item.get("deposit")
    try:
        deposit = int(deposit) if deposit is not None else None
    except Exception:
        deposit = None
    furn_map = {
        "FULLY_FURNISHED": "Fully furnished",
        "SEMI_FURNISHED": "Semi-furnished",
        "NOT_FURNISHED": "Unfurnished",
    }
    type_map = {"RK1": "1RK", "BHK1": "1BHK", "BHK2": "2BHK", "BHK3": "3BHK", "BHK4": "4BHK", "BHK4PLUS": "4BHK+"}
    photos = extract_photos(item)
    return {
        "id": pid,
        "source": "NoBroker",
        "query_source": source_query,
        "title": (item.get("title") or item.get("propertyTitle") or "").strip(),
        "locality_raw": (item.get("locality") or "").strip(),
        "street": (item.get("completeStreetName") or item.get("address") or "").strip(),
        "nearest_target": nearest_target,
        "dist_km": round(nearest_km, 2) if nearest_km < 90 else None,
        "bhk": type_map.get(str(item.get("type") or ""), str(item.get("type") or "")),
        "rent": rent,
        "maintenance": maint,
        "maintenance_text": f"+₹{maint:,}" if maint > 0 else "Included",
        "total_rent": (rent + maint) if rent is not None else None,
        "deposit": deposit,
        "lease_type": str(item.get("leaseType") or ""),
        "shared": bool(item.get("sharedAccomodation")),
        "furnishing": furn_map.get(str(item.get("furnishing") or ""), str(item.get("furnishingDesc") or "Not stated")),
        "sqft": f"{item.get('propertySize')} sqft" if item.get("propertySize") else "Not stated",
        "bathrooms": item.get("bathroom"),
        "floor": item.get("floor"),
        "total_floor": item.get("totalFloor"),
        "available": ms_to_date(item.get("availableFrom")),
        "posted_on": ms_to_date(item.get("lastUpdateDate") or item.get("activationDate") or item.get("creationDate")),
        "active": bool(item.get("active", True)),
        "inactive_reason": item.get("inactiveReason"),
        "for_lease": bool(item.get("forLease")),
        "lat": lat,
        "lon": lon,
        "url": detail_url,
        "images": photos,
        "cover_image": photos[0] if photos else None,
        "description": (item.get("ownerDescription") or "").strip(),
    }


def main():
    jobs = []
    for name, (lat, lon, pid) in PRIMARY_CENTERS.items():
        jobs.append((name, lat, lon, pid, 3.5, 0, 15))
    core_new = {"Koyambedu", "KK Nagar", "Valasaravakkam", "Vadapalani"}
    for name, (lat, lon, pid) in NEW_CENTERS.items():
        pages = 30 if name in core_new else 15
        jobs.append((name, lat, lon, pid, 3.0, 0, pages))
    for name, lat, lon, pid in NEARBY_CENTERS:
        jobs.append((name, lat, lon, pid, 3.0, 0, 10))

    print(f"Sweeping {len(jobs)} NoBroker API queries...")
    all_items = {}
    if LEGACY_PATH.exists():
        for item in json.loads(LEGACY_PATH.read_text(encoding="utf-8")):
            item_id = str(item.get("id") or "")
            if item_id:
                all_items[item_id] = item
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(sweep_center, *j) for j in jobs]
        for fut in concurrent.futures.as_completed(futs):
            name, shared, total, items = fut.result()
            added = 0
            for it in items:
                pid = str(it.get("id") or "")
                if not pid or pid in all_items:
                    continue
                all_items[pid] = normalize_item(it, name)
                added += 1
            print(f"  {name:16s} shared={shared} api_total={total:3d} got={len(items):3d} new={added:3d}")

    out = list(all_items.values())
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"NOBROKER DONE: {len(out)} unique listings -> {OUT_PATH}")


if __name__ == "__main__":
    main()
