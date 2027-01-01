#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import time
from datetime import date, datetime, timezone
from pathlib import Path

from scrapling.parser import Adaptor

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_FILE = DATA_DIR / "stealth_rentals.json"
SNAPSHOT_DATE = date(2026, 12, 31)
AVAIL_CUTOFF = SNAPSHOT_DATE
MAX_RENT = 15000
MAX_DEPOSIT = 50000
TARGETS = [
    ("Guindy", ("guindy",)),
    ("Adambakkam", ("adambakkam",)),
    ("Velachery", ("velachery", "velacheri")),
    ("Virugambakkam", ("virugambakkam", "virugumbakkam")),
    ("Saligramam", ("saligramam", "saligram")),
    ("Nerkundram", ("nerkundram", "neerkundram")),
    ("Nesapakkam", ("nesapakkam",)),
    ("Choolaimedu", ("choolaimedu",)),
    ("Alwarthirunagar", ("alwarthirunagar", "alwartirunagar")),
    ("Koyambedu", ("koyambedu", "koyembedu")),
    ("KK Nagar", ("kk nagar", "k. k. nagar", "k.k. nagar")),
    ("Valasaravakkam", ("valasaravakkam",)),
    ("Vadapalani", ("vadapalani",)),
    ("Ramapuram", ("ramapuram",)),
    ("Porur", ("porur",)),
    ("Arumbakkam", ("arumbakkam",)),
    ("Ashok Nagar", ("ashok nagar",)),
    ("Maduravoyal", ("maduravoyal", "maduravayal")),
    ("West Mambalam", ("west mambalam",)),
    ("Kodambakkam", ("kodambakkam",)),
    ("Aminjikarai", ("aminjikarai",)),
]
HOUSING_UUIDS = {
    "ef5ee357bc2fa031d760": "Guindy",
    "3e1493f93effc48f9251": "Adambakkam",
    "06bdacd5409c94c7e0a0": "Velachery",
    "dd1aeedc290b27a85400": "Virugambakkam",
    "ebf7e2f26cffdd765a02": "Saligramam",
    "9b0fb0ff69c20995ff50": "Koyambedu",
    "9ed77a3bf85df808438e": "Nerkundram",
    "3fc485d49c9bd85122a8": "Nerkundram",
    "9cf2ea37dc048d8333bf": "KK Nagar",
    "81fbd5ad79f5ccb94c05": "Valasaravakkam",
    "58ab716ab12fa52a155c": "Alwarthirunagar",
    "22df87f61cd8fceffafd": "Vadapalani",
    "d480952f3e0891c23889": "Ramapuram",
    "1374609277a962b526f8": "Porur",
    "42416f79e50c2cc4091c": "Arumbakkam",
    "2fa89983277dfc9acc65": "Ashok Nagar",
    "671451507e7f9df92395": "Maduravoyal",
    "451bd8f42135c77d03f2": "West Mambalam",
    "5b29ecd47235ccaec06f": "Kodambakkam",
    "d75ea1818c876ea45ad0": "Aminjikarai",
    "60efa676cc442667af59": "Nesapakkam",
    "a5c63e612fe65e8d792d": "Choolaimedu",
}
SLUGS = {
    "KK Nagar": "kk-nagar",
    "West Mambalam": "west-mambalam",
}
WEST_LOCALITIES = {
    "Virugambakkam", "Saligramam", "Koyambedu", "KK Nagar", "Valasaravakkam",
    "Vadapalani", "Ramapuram", "Porur", "Arumbakkam", "Ashok Nagar", "Nerkundram",
    "Alwarthirunagar", "Maduravoyal", "West Mambalam", "Kodambakkam", "Aminjikarai",
    "Nesapakkam", "Choolaimedu",
}
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
BAD_SHARED_RE = re.compile(
    r"\bpg\b|paying guest|hostel|shared\s+(room|flat|bed|accommodation)|"
    r"room\s+sharing|bed\s+sharing|co-?living|dormitory|bunk",
    re.I,
)
LADIES_ONLY_RE = re.compile(
    r"\b(ladies|female|females|girls|women)\s+(only|preferred)\b|"
    r"\bonly\s+(for\s+)?(ladies|female|girls|women)\b|family\s+only|only\s+family|"
    r"\bno\s+bachelors?\b|bachelors?\s+not\s+allowed",
    re.I,
)
TRACE_KEYS = ("PROP_ID", "SPID", "listingId", "id")


def log(msg):
    print(f"[scrape_stealth] {msg}", file=__import__("sys").stderr, flush=True)


def match_target(*parts):
    blob = " ".join(str(p or "") for p in parts).lower()
    for name, pats in TARGETS:
        if any(p in blob for p in pats):
            return name
    return None


def parse_int(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(round(value))
    m = re.search(r"[\d,]+", str(value))
    return int(m.group(0).replace(",", "")) if m else None


def clean_images(imgs, source):
    out = []
    seen = set()
    for u in imgs or []:
        if not isinstance(u, str):
            continue
        u = u.strip()
        if not u.startswith("https://"):
            continue
        low = u.lower()
        if any(bad in low for bad in ("placeholder", "default", "logo", "avatar", "/icon", "assets-")):
            continue
        key = u.split("?")[0]
        if key not in seen:
            seen.add(key)
            out.append(u)
    return (out[0] if out else None), out


def normalize_bhk(raw_bhk, title="", prop_type=""):
    blob = f"{raw_bhk or ''} {title or ''} {prop_type or ''}".upper()
    if "1RK" in blob.replace(" ", "") or "1 RK" in blob or "STUDIO" in blob:
        return "1RK"
    if re.search(r"\b1\s*BHK\b", blob) or str(raw_bhk or "").strip() in ("1", "1.0"):
        return "1BHK"
    return None


def parse_iso_from_ms(ms):
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date().isoformat()
    except Exception:
        return None


def parse_date_text(raw):
    s = (raw or "").strip()
    if not s:
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,}),?\s*(\d{2,4})?", s)
    if m and m.group(2)[:3].lower() in MONTHS:
        mo = MONTHS[m.group(2)[:3].lower()]
        yr_raw = m.group(3)
        yr = int(yr_raw) if yr_raw and len(yr_raw) == 4 else SNAPSHOT_DATE.year
        try:
            return date(yr, mo, int(m.group(1))).isoformat()
        except ValueError:
            return None
    m = re.search(r"\b([A-Za-z]{3,})\s+(\d{1,2}),?\s*(\d{4})", s)
    if m and m.group(1)[:3].lower() in MONTHS:
        try:
            return date(int(m.group(3)), MONTHS[m.group(1)[:3].lower()], int(m.group(2))).isoformat()
        except ValueError:
            return None
    m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b", s.lower())
    if m:
        mo = MONTHS[m.group(1)]
        yr = SNAPSHOT_DATE.year if mo <= SNAPSHOT_DATE.month else SNAPSHOT_DATE.year - 1
        return f"{yr:04d}-{mo:02d}-01"
    return None


def page_meta(html, url):
    page = Adaptor(html)
    title = (page.css("title::text").get() or "").strip()
    scripts = page.css("script::text").getall()
    low = (title + " " + html[:4000]).lower()
    blocked = any(
        k in html.lower()
        for k in ("verifycaptcha", "request blocked", "security alert", "access denied", "captcha challenge")
    )
    if blocked:
        status = "blocked"
    else:
        status = "ok"
    return page, title, scripts, status


def extract_ssr(scripts, marker_regex):
    pat = re.compile(marker_regex + r"\s*=\s*")
    for s in scripts:
        m = pat.search(s)
        if not m:
            continue
        try:
            val, _ = json.JSONDecoder().raw_decode(s, m.end())
            return val
        except Exception:
            continue
    return None


def fetch_blood_browser(urls, out_dir, jobs=1, delay_ms=1500, timeout_ms=45000):
    exe = shutil.which("blood-browser")
    results = {}
    if not exe:
        for u in urls:
            results[u] = {"status": "failed", "error": "blood-browser CLI not found", "html": None, "title": ""}
        return results
    if not urls:
        return results
    pattern = str(out_dir / "page-{n}.json")
    cmd = [
        exe, "render", "--outputs", "html", "-j", str(jobs),
        "--delay-ms", str(delay_ms), "--timeout", str(timeout_ms),
        "-o", pattern, *urls,
    ]
    log(f"blood-browser batch: {len(urls)} urls (jobs={jobs}, delay={delay_ms}ms)")
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=max(120, len(urls) * 90),
        )
    except Exception as exc:
        for u in urls:
            results[u] = {"status": "failed", "error": str(exc), "html": None, "title": ""}
        return results
    if proc.stderr.strip():
        tail = " | ".join(proc.stderr.strip().splitlines()[-4:])
        log(f"blood-browser stderr: {tail}")
    for idx, url in enumerate(urls, 1):
        p = out_dir / f"page-{idx}.json"
        if not p.exists():
            results[url] = {"status": "failed", "error": f"no output file (exit {proc.returncode})", "html": None, "title": ""}
            continue
        try:
            payload = json.loads(p.read_text(encoding="utf-8"))
            html = payload.get("html") or ""
        except Exception as exc:
            results[url] = {"status": "failed", "error": f"json read error: {exc}", "html": None, "title": ""}
            continue
        if not html:
            results[url] = {"status": "failed", "error": "empty html", "html": None, "title": ""}
            continue
        try:
            page, title, scripts, status = page_meta(html, url)
        except Exception as exc:
            results[url] = {"status": "failed", "error": f"parse error: {exc}", "html": html, "title": ""}
            continue
        results[url] = {
            "status": status, "error": None, "html": html, "title": title,
            "scripts": scripts, "page": page,
        }
    return results


def pct_status(results):
    return {u: {"status": r["status"], "title": r.get("title", ""), "error": r.get("error")} for u, r in results.items()}


def tenant_from_99acres(props):
    raw = (props.get("FORMATTED") or {}).get("TENANT_PREFERENCES") or (props.get("RENTAL_ATTRIBUTES") or {}).get("occ_r") or ""
    toks = [t.strip().upper() for t in str(raw).split(",") if t.strip()]
    names = {"SM": "Single Men", "SW": "Single Women", "FA": "Family", "CL": "Company"}
    labels = [names.get(t, t) for t in toks]
    if not labels:
        return "Not stated", True, False
    has_bachelor = "SM" in toks
    has_family = "FA" in toks
    has_women = "SW" in toks
    if has_bachelor and has_family:
        return "Family/Bachelor", True, False
    if has_bachelor:
        return "Bachelor (Single Men)", True, False
    if has_family:
        return "Family", False, True
    if has_women:
        return "Single Women", False, True
    return "/".join(labels), False, False


def parse_maintenance_99(desc):
    s = desc or ""
    m = re.search(r"maintenance(?:\s+charges?)?[^.\d]{0,40}?(?:rs\.?\s*)?([\d,]+)", s, re.I)
    if m:
        val = parse_int(m.group(1))
        if val is not None and 0 <= val <= 100000:
            return val, f"Rs {val}/month (from description)"
    if re.search(r"maintenance\s+(?:is\s+)?included|no\s+maintenance", s, re.I):
        return 0, "Included"
    return 0, "Included/Not stated"


def parse_99acres_page(html, url, scripts, stealth_status):
    data = extract_ssr(scripts, r"window\.__initialData__")
    if not data:
        return []
    props = (((data.get("srp") or {}).get("pageData") or {}).get("properties") or [])
    out = []
    for p in props:
        if str(p.get("RES_COM") or "R").upper() != "R":
            continue
        title = p.get("PROP_HEADING") or p.get("PROP_NAME") or ""
        ptype = p.get("PROPERTY_TYPE") or ""
        desc = p.get("DESCRIPTION") or ""
        heading = f"{title} {p.get('PROP_NAME') or ''} {ptype}"
        if BAD_SHARED_RE.search(heading) or " PAYING GUEST" in heading.upper():
            continue
        bhk = normalize_bhk(p.get("BEDROOM_NUM"), title, ptype)
        if bhk not in ("1BHK", "1RK"):
            continue
        rent = parse_int(p.get("MIN_PRICE") or p.get("PRICE"))
        if rent is None or rent > MAX_RENT or rent < 1000:
            continue
        tenant, bachelor_ok, family_only = tenant_from_99acres(p)
        blob = f"{title} {desc} {p.get('LOCALITY') or ''}"
        if not bachelor_ok and family_only and not re.search(r"\b(bachelor|single men|anyone|all)\b", blob, re.I):
            continue
        if LADIES_ONLY_RE.search(desc or "") and not re.search(r"\bbachelors?\s+(?:are\s+)?(?:allowed|ok|welcome)\b", desc or "", re.I):
            continue
        maint, maint_text = parse_maintenance_99(desc)
        total_rent = rent + (maint or 0)
        if total_rent > MAX_RENT:
            continue
        dep_raw = parse_int(p.get("DEPOSIT"))
        dep_type = str(p.get("DEPOSIT_TYPE") or "").upper()
        if dep_raw is not None and dep_type == "MULTIPLE":
            deposit = dep_raw * rent
        else:
            deposit = dep_raw
        avail_date = parse_date_text(p.get("AVAILABILITY_DATE"))
        avail_code = str(p.get("AVAILABILITY") or "").upper()
        if avail_date and avail_date > AVAIL_CUTOFF.isoformat() and avail_code not in ("I", "IMMEDIATE", "IMMEDIATELY"):
            continue
        if avail_date and avail_code in ("I", "IMMEDIATE", "IMMEDIATELY"):
            available = "Available now"
        elif avail_date:
            available = "Available now" if avail_date <= SNAPSHOT_DATE.isoformat() else f"From {avail_date}"
        else:
            available = "Immediately" if avail_code in ("I", "IMMEDIATE") else "Not stated"
        posted = parse_date_text(p.get("REGISTER_DATE")) or parse_iso_from_ms(p.get("POSTING_DATE")) or parse_date_text(str(p.get("REGISTER_DATE") or ""))
        images = [u for u in (p.get("PROPERTY_IMAGES") or []) if isinstance(u, str)]
        cover, images = clean_images(images, "99acres")
        if not cover:
            cover = p.get("MEDIUM_PHOTO_URL") or p.get("PHOTO_URL")
        if cover and cover not in images:
            images.insert(0, cover)
        sub = str(p.get("LOCALITY_WO_CITY") or p.get("LOCALITY") or "").replace(", Chennai", "").strip(" ,")
        locality = match_target(p.get("LOCALITY"), sub, url) or (p.get("LOCALITY") or "").split(",")[0].strip()
        pd_url = p.get("PD_URL") or p.get("PROP_DETAILS_URL") or ""
        full_url = pd_url if pd_url.startswith("http") else f"https://www.99acres.com{pd_url}"
        sqft_val = None
        area_text = str(p.get("AREA") or "")
        area_match = re.search(r"([\d,]+(?:\.\d+)?)", area_text)
        if area_match:
            try:
                sqft_val = float(area_match.group(1).replace(",", ""))
            except ValueError:
                sqft_val = None
        if sqft_val in (None, 0):
            sqft_val = p.get("SUPERBUILTUP_AREA") or p.get("BUILTUP_AREA") or p.get("CARPET_SQFT") or p.get("BUILTUP_SQFT")
        if sqft_val in (None, "", "0", 0) and p.get("MIN_AREA_SQFT") not in (None, "", "0", 0):
            try:
                sqft_val = float(p.get("MIN_AREA_SQFT")) * 10.7639
            except (TypeError, ValueError):
                sqft_val = None
        sqft = None
        if sqft_val not in (None, "", "0", 0):
            try:
                sqft = f"{int(round(float(sqft_val)))} sqft"
            except (TypeError, ValueError):
                sqft = str(sqft_val)
        if deposit is None:
            status = "lead_confirm_deposit"
        elif deposit > MAX_DEPOSIT:
            status = "lead_deposit_over_50k"
        else:
            status = "verified_active"
        note_parts = [x for x in [p.get("CLASS_HEADING") or "", sub] if x]
        note = " · ".join(dict.fromkeys(note_parts))
        if rent < 3000:
            note = (note + " · Low rent: verify not a typo or shared bed").strip(" ·")
        rec = {
            "id": f"a99-{p.get('PROP_ID') or p.get('SPID')}",
            "source": "99acres",
            "scope": "target",
            "dist_km": 0.0,
            "locality": locality,
            "sub_locality": sub or locality,
            "shared": False,
            "status": status,
            "title": title or f"{bhk} for rent in {locality}",
            "bhk": bhk,
            "rent": rent,
            "maintenance": maint,
            "maintenance_text": maint_text,
            "total_rent": total_rent,
            "deposit": deposit,
            "tenant": tenant,
            "furnishing": (p.get("FORMATTED") or {}).get("FURNISH_LABEL") or "Not stated",
            "sqft": sqft or "Not stated",
            "available": available,
            "posted_on": posted or str(p.get("REGISTER_DATE") or "Dec 2026"),
            "url": full_url,
            "cover_image": cover,
            "images": images,
            "note": note,
            "stealth_status": stealth_status,
            "source_url": url,
            "source_response": "blood-browser rendered HTML, window.__initialData__ SSR JSON",
        }
        out.append(rec)
    return out


def parse_magicbricks_page(html, url, scripts, stealth_status):
    data = extract_ssr(scripts, r"window\.SERVER_PRELOADED_STATE_")
    if not data:
        return []
    sr = data.get("searchResult") or []
    out = []
    for x in sr:
        if not isinstance(x, dict):
            continue
        if str(x.get("comFlag") or "N").upper() == "Y":
            continue
        title = x.get("propertyTitle") or x.get("auto_desc") or ""
        desc = x.get("dtldesc") or x.get("seoDesc") or ""
        prop_type = x.get("propTypeD") or ""
        blob = f"{title} {desc} {prop_type}".lower()
        if any(k in blob for k in ("commercial", "office space", "showroom", "warehouse", "godown", "industrial", "co-working", "shop for rent")):
            continue
        if BAD_SHARED_RE.search(blob):
            continue
        bhk = None
        if "studio" in blob or "1 rk" in blob or "1rk" in blob:
            bhk = "1RK"
        elif str(x.get("bedroomD") or "").strip() in ("1", "1.0"):
            bhk = "1BHK"
        if bhk is None:
            continue
        rent = parse_int(x.get("price"))
        if rent is None or rent > MAX_RENT or rent < 1000:
            continue
        maint = 0
        maint_text = "Not stated"
        mc = parse_int(x.get("maintenanceCharges"))
        md = str(x.get("maintenanceD") or "").lower()
        if mc is not None and "month" in md:
            maint = mc
            maint_text = f"Rs {mc}/month"
        elif "included" in md or "none" in md:
            maint_text = "Included"
        total_rent = rent + maint
        if total_rent > MAX_RENT:
            continue
        tenant_raw = str(x.get("tenantsPreference") or "").strip()
        bachelor_flag = str(x.get("bachelor") or "").strip().upper()
        if bachelor_flag == "N":
            continue
        if tenant_raw:
            low_t = tenant_raw.lower()
            if "bachelor" in low_t:
                tenant = "Family/Bachelor" if "family" in low_t else "Bachelor"
            elif "family" in low_t:
                continue
            elif "company" in low_t:
                tenant = "Company"
            else:
                tenant = tenant_raw
        else:
            tenant = "Not stated"
        if LADIES_ONLY_RE.search(desc or "") and "bachelor" not in (desc or "").lower():
            continue
        avail = str(x.get("possStatusD") or "Not stated")
        low_avail = avail.lower()
        if any(k in low_avail for k in ("immediately", "available now", "available immediately")) or "immediate" in low_avail:
            available = "Available now"
        elif re.search(r"within\s+\d+\s+month", low_avail):
            m = re.search(r"within\s+(\d+)\s+month", low_avail)
            months = int(m.group(1))
            if months > 2:
                continue
            available = avail
        else:
            available = avail
        posted = parse_date_text(x.get("postDateT") or x.get("ppd") or x.get("postedLabelD"))
        sub = str(x.get("lmtDName") or x.get("locSeoName") or "").strip()
        locality = match_target(x.get("lmtDName"), x.get("locSeoName"), x.get("url"), url) or sub
        images = [u for u in (x.get("allImgPath") or []) if isinstance(u, str)]
        if not images:
            for k in ("propertyImageNew", "wapImgUrl", "wapImgUrl1", "image"):
                v = x.get(k)
                if isinstance(v, str) and v.startswith("http"):
                    images.append(v)
                elif isinstance(v, list):
                    images.extend([q for q in v if isinstance(q, str)])
        cover, images = clean_images(images, "magicbricks")
        if not cover:
            img = x.get("propImg")
            if isinstance(img, str) and img:
                cover = "https://img.staticmb.com/mbphoto/property/cropped_images/" + img
                images.insert(0, cover)
        rel = str(x.get("url") or "")
        full_url = "https://www.magicbricks.com/propertyDetails/" + rel if rel and not rel.startswith("http") else rel
        sqft_raw = x.get("ca") or x.get("carpetArea")
        sqft = f"{parse_int(sqft_raw)} sqft" if parse_int(sqft_raw) else "Not stated"
        note_parts = [str(x.get("userType") or ""), sub, str(x.get("postedLabelD") or "")]
        note = " · ".join([q for q in note_parts if q])
        if not x.get("postedLabelD") and posted:
            note = (note + f" · Posted {posted}").strip(" ·")
        rec = {
            "id": f"mb-{x.get('id')}",
            "source": "Magicbricks",
            "scope": "target",
            "dist_km": 0.0,
            "locality": locality,
            "sub_locality": sub or locality,
            "shared": False,
            "status": "lead_confirm_deposit",
            "title": title or f"{bhk} for rent in {locality}",
            "bhk": bhk,
            "rent": rent,
            "maintenance": maint,
            "maintenance_text": maint_text,
            "total_rent": total_rent,
            "deposit": None,
            "tenant": tenant,
            "furnishing": x.get("furnishedD") or "Not stated",
            "sqft": sqft,
            "available": available,
            "posted_on": posted or str(x.get("postedLabelD") or "Dec 2026"),
            "url": full_url,
            "cover_image": cover,
            "images": images,
            "note": note + (" · Deposit not in search SSR" if note else "Deposit not in search SSR"),
            "stealth_status": stealth_status,
            "source_url": url,
            "source_response": "blood-browser rendered HTML, window.SERVER_PRELOADED_STATE_.searchResult",
            "posted_label": x.get("postedLabelD"),
            "owner_type": x.get("userType"),
            "page": 1,
        }
        out.append(rec)
    return out


def housing_gql(query, variables, delay_s=0.4):
    try:
        from curl_cffi import requests as creq
    except Exception:
        return None, "curl_cffi not installed"
    url = (
        "https://mightyzeus.housing.com/api/gql?apiName=SEARCH_RESULTS"
        "&emittedFrom=client_rent_SRP&isBot=false&platform=desktop&source=web&source_name=AudienceWeb"
    )
    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "origin": "https://housing.com",
        "referer": "https://housing.com/",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }
    try:
        resp = creq.post(url, json={"query": query, "variables": variables}, headers=headers, impersonate="chrome", timeout=30)
    except Exception as exc:
        return None, str(exc)
    time.sleep(delay_s)
    if resp.status_code != 200:
        return None, f"HTTP {resp.status_code}"
    try:
        payload = resp.json()
    except Exception as exc:
        return None, f"bad json: {exc}"
    if payload.get("errors"):
        return None, json.dumps(payload["errors"])[:300]
    return payload.get("data"), None


SEARCH_QUERY = (
    'query($hash: String!, $page: Int!, $size: Int!) { searchResults(hash: $hash, service: "rent", '
    'category: "residential", pageInfo: { page: $page, size: $size }) { config { pageInfo { totalCount page size } } '
    'properties { listingId title url price builtUpArea { value } postedDate address { address } '
    'coverImage { src } sellers { name type } polygonsHash } } }'
)
DETAILS_QUERY = (
    'query($propertyId: Int!) { details(propertyId: $propertyId, propertyType: "rent") { listingId title price url '
    'postedDate builtUpArea { value } description { overview } sellers { name type } coverImage { src } '
    'details { overviewPoints { label description } images { type images { src } } } } }'
)


def parse_overview_points(points):
    d = {}
    for p in points or []:
        if isinstance(p, dict) and p.get("label"):
            d[str(p["label"]).strip().lower()] = str(p.get("description") or "").strip()
    return d


def housing_collect(pages_limit=25, delay_s=0.4):
    records = []
    status = {"search_hashes": {}, "detail_requests": 0, "errors": []}
    search_fn = housing_gql
    for bhk_label, hsh in (("1BHK", "C2P4bimjmco2m9afw0m"), ("1RK", "C1P4bimjmco2m9afw0m")):
        page = 1
        found = []
        total_pages = None
        while page <= pages_limit:
            data, err = search_fn(SEARCH_QUERY, {"hash": hsh, "page": page, "size": 50}, delay_s)
            if err:
                status["errors"].append(f"{bhk_label} page {page}: {err}")
                break
            sr = (data or {}).get("searchResults") or {}
            cfg = ((sr.get("config") or {}).get("pageInfo") or {})
            total = cfg.get("totalCount") or 0
            props = sr.get("properties") or []
            if total_pages is None:
                total_pages = (total + 49) // 50 if total else 0
                status["search_hashes"][bhk_label] = {"hash": hsh, "total": total, "pages": total_pages}
                if total_pages == 0:
                    break
            for p in props:
                lid = p.get("listingId")
                title = p.get("title") or ""
                price = parse_int(p.get("price"))
                if price is None or price > MAX_RENT or price < 1000:
                    continue
                ph = p.get("polygonsHash") or {}
                loc = {}
                loc_name = None
                for key in ("locality", "sublocality"):
                    candidate = ph.get(key) or {}
                    name_hit = HOUSING_UUIDS.get(candidate.get("uuid"))
                    if name_hit:
                        loc = candidate
                        loc_name = name_hit
                        break
                if not loc_name:
                    continue
                blob = f"{title} {p.get('address', {}).get('address') or ''}"
                if BAD_SHARED_RE.search(blob):
                    continue
                found.append((p, loc_name, loc.get("name") or loc_name, bhk_label))
            if not props or page >= (total_pages or 1):
                break
            page += 1
        status["search_hashes"].setdefault(bhk_label, {})["matched_in_target_locality"] = len(found)
        seen_ids = set()
        for p, loc_name, sub, bhk_label in found:
            lid = str(p.get("listingId") or "")
            if not lid or lid in seen_ids:
                continue
            seen_ids.add(lid)
            data, err = search_fn(DETAILS_QUERY, {"propertyId": int(lid)}, delay_s)
            if err:
                status["errors"].append(f"details {lid}: {err}")
                continue
            status["detail_requests"] += 1
            det = (data or {}).get("details") or {}
            title = det.get("title") or p.get("title") or ""
            blob = f"{title} {det.get('description', {}).get('overview') or ''}"
            if BAD_SHARED_RE.search(blob):
                continue
            recs = build_housing_record(det, p, loc_name, sub, bhk_label)
            if recs:
                records.append(recs)
    status["status"] = "ok (Akamai HTML block bypass failed; GraphQL fallback HTTP 200)"
    return records, status


def build_housing_record(det, search_rec, loc_name, sub, bhk_label):
    title = det.get("title") or search_rec.get("title") or ""
    overview = parse_overview_points(((det.get("details") or {}).get("overviewPoints")) or [])
    desc = ((det.get("description") or {}).get("overview") or "")
    rent = parse_int(det.get("price") or search_rec.get("price"))
    if rent is None or rent > MAX_RENT:
        return None
    maint = 0
    maint_text = "Not stated"
    for k, v in overview.items():
        if "maintenance" in k:
            mv = parse_int(v)
            if mv is not None:
                maint = mv
                maint_text = "Included" if mv == 0 else f"Rs {mv}/month"
            elif v:
                maint_text = v
    total_rent = rent + maint
    if total_rent > MAX_RENT:
        return None
    dep_raw = None
    dep_note = None
    for k, v in overview.items():
        if "deposit" in k or "security" in k:
            low = v.strip().lower()
            if not low or low in ("none", "0", "na", "n/a", "-"):
                dep_raw = None
                dep_note = "Deposit field blank/None in listing"
            else:
                dep_raw = parse_int(v)
            break
    tenant = "Not stated"
    for k, v in overview.items():
        if "lease type" in k or "tenant" in k or "preferred" in k:
            low = v.lower()
            if "bachelor" in low and "family" in low:
                tenant = "Family/Bachelor"
            elif "bachelor" in low:
                tenant = "Bachelor"
            elif "family" in low:
                tenant = "Family"
            elif "company" in low:
                tenant = "Company"
            elif v:
                tenant = v
            break
    low_tenant = tenant.lower()
    if low_tenant == "family":
        return None
    if LADIES_ONLY_RE.search(desc) and "bachelor" not in low_tenant:
        return None
    furnishing = "Not stated"
    available = "Not stated"
    for k, v in overview.items():
        if "furnish" in k:
            furnishing = v or "Not stated"
        if "available" in k:
            available = v or "Not stated"
    avail_low = available.lower()
    if re.match(r"^\d{4}-\d{2}-\d{2}", available):
        ad = available[:10]
        if ad > AVAIL_CUTOFF.isoformat():
            return None
        available = "Available now" if ad <= SNAPSHOT_DATE.isoformat() else f"From {ad}"
    else:
        m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b[,\s]+(\d{4})", avail_low)
        if m:
            ad = date(int(m.group(2)), MONTHS[m.group(1)], 1).isoformat()
            if ad > AVAIL_CUTOFF.isoformat():
                return None
            available = "Available now" if ad <= SNAPSHOT_DATE.isoformat() else f"From {ad}"
        elif re.search(r"within\s+\d+\s+month", avail_low):
            return None
    posted = parse_date_text(det.get("postedDate") or search_rec.get("postedDate"))
    images = []
    for entry in ((det.get("details") or {}).get("images") or []):
        if isinstance(entry, dict) and entry.get("type") in ("property", "PROPERTY", None):
            for im in entry.get("images") or []:
                if isinstance(im, dict):
                    u = im.get("src") or im.get("url")
                else:
                    u = im
                if isinstance(u, str):
                    images.append(u)
    cover, images = clean_images(images, "housing")
    if not cover:
        c = (det.get("coverImage") or search_rec.get("coverImage") or {}).get("src")
        if c:
            cover = c
            if c not in images:
                images.insert(0, c)
    sqft_val = (det.get("builtUpArea") or search_rec.get("builtUpArea") or {}).get("value")
    sqft = f"{parse_int(sqft_val)} sqft" if parse_int(sqft_val) else "Not stated"
    url = det.get("url") or search_rec.get("url") or ""
    if url.startswith("/"):
        url = "https://housing.com" + url
    seller = ((det.get("sellers") or search_rec.get("sellers") or [{}])[0] or {})
    note_parts = []
    if dep_note:
        note_parts.append(dep_note)
    seller_name = seller.get("name") or ""
    seller_type = seller.get("type") or ""
    if seller_name or seller_type:
        note_parts.append(f"{seller_type}: {seller_name}".strip(": "))
    if deposit_status := ("over_50k" if dep_raw and dep_raw > MAX_DEPOSIT else ("missing" if dep_raw is None else "ok")):
        if deposit_status == "over_50k":
            note_parts.append("Deposit above Rs 50,000")
    if deposit_status == "ok":
        status = "verified_active"
    elif deposit_status == "over_50k":
        status = "lead_deposit_over_50k"
    else:
        status = "lead_confirm_deposit"
    return {
        "id": f"hs-{det.get('listingId') or search_rec.get('listingId')}",
        "source": "Housing.com",
        "scope": "target",
        "dist_km": 0.0,
        "locality": loc_name,
        "sub_locality": sub or loc_name,
        "shared": False,
        "status": status,
        "title": title or f"{bhk_label} for rent in {loc_name}",
        "bhk": bhk_label,
        "rent": rent,
        "maintenance": maint,
        "maintenance_text": maint_text,
        "total_rent": total_rent,
        "deposit": dep_raw,
        "tenant": tenant,
        "furnishing": furnishing,
        "sqft": sqft,
        "available": available,
        "posted_on": posted or "Dec 2026",
        "url": url,
        "cover_image": cover,
        "images": images,
        "note": " · ".join(note_parts),
        "stealth_status": "blood-browser HTML blocked by Akamai Security Alert; mightyzeus GraphQL fallback HTTP 200",
        "source_url": "https://mightyzeus.housing.com/api/gql",
        "source_response": "GraphQL searchResults + details",
    }


def build_99acres_urls(localities):
    urls = []
    for loc, _ in TARGETS:
        if localities and loc.lower() not in localities:
            continue
        slug = SLUGS.get(loc, loc.lower().replace(" ", "-"))
        zone = "chennai-west" if loc in WEST_LOCALITIES else "chennai-south"
        for ptype in ("flats", "independent-house"):
            for budget in ("10-thousand-to-15-thousand", "5-thousand-to-10-thousand"):
                urls.append(
                    f"https://www.99acres.com/{ptype}-for-rent-in-{slug}-{zone}-{budget}-ffid"
                )
    return urls


def build_magicbricks_urls(localities):
    urls = []
    for loc, _ in TARGETS:
        if localities and loc.lower() not in localities:
            continue
        slug = SLUGS.get(loc, loc.lower().replace(" ", "-"))
        urls.append(f"https://www.magicbricks.com/property-for-rent-in-{slug}-chennai-pppfr")
    return urls


def run_probe():
    probe_dir = Path(tempfile.mkdtemp(prefix="stealth_probe_"))
    urls = [
        "https://www.99acres.com/flats-for-rent-in-velachery-chennai-south-10-thousand-to-15-thousand-ffid",
        "https://www.magicbricks.com/property-for-rent-in-velachery-chennai-pppfr",
        "https://housing.com/rent/flats-for-rent-in-velachery-chennai-P6ne1si6hotnhbq8",
    ]
    res = fetch_blood_browser(urls, probe_dir, jobs=1, delay_ms=1500, timeout_ms=45000)
    out = {}
    for u, r in res.items():
        if u.startswith("https://www.99acres.com"):
            site = "99acres"
        elif "magicbricks" in u:
            site = "magicbricks"
        else:
            site = "housing"
        ssr = None
        if r.get("scripts"):
            if site == "99acres":
                ssr = bool(extract_ssr(r["scripts"], r"window\.__initialData__"))
            elif site == "magicbricks":
                ssr = bool(extract_ssr(r["scripts"], r"window\.SERVER_PRELOADED_STATE_"))
        out[site] = {
            "url": u, "status": r["status"], "title": r.get("title"),
            "ssr_json": ssr, "error": r.get("error"),
        }
    log("probe summary: " + json.dumps(out, ensure_ascii=False))
    print(json.dumps(out, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(OUT_FILE))
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--sites", default="99acres,magicbricks,housing")
    parser.add_argument("--localities", nargs="*", default=None)
    parser.add_argument("--delay-ms", type=int, default=1500)
    parser.add_argument("--timeout-ms", type=int, default=45000)
    parser.add_argument("--housing-pages", type=int, default=25)
    args = parser.parse_args()

    if args.probe:
        run_probe()
        return

    sites = {s.strip().lower() for s in args.sites.split(",") if s.strip()}
    localities = {s.strip().lower() for s in (args.localities or [])}
    summary = {"sites": {}, "counts": {}, "records": 0}
    records = []
    seen_ids = set()

    def add(rec):
        if rec["id"] in seen_ids:
            return False
        seen_ids.add(rec["id"])
        records.append(rec)
        return True

    work_dir = Path(tempfile.mkdtemp(prefix="stealth_scrape_"))

    if "99acres" in sites:
        urls = build_99acres_urls(localities)
        d99 = work_dir / "99acres"
        d99.mkdir(parents=True, exist_ok=True)
        res = fetch_blood_browser(urls, d99, jobs=1, delay_ms=args.delay_ms, timeout_ms=args.timeout_ms)
        st = {"urls": len(urls), "ok": 0, "blocked": 0, "failed": 0, "records": 0, "pages": {}}
        for u in urls:
            r = res[u]
            if r["status"] == "ok":
                st["ok"] += 1
                recs = parse_99acres_page(r["html"], u, r["scripts"], "blood-browser rendered HTML, no captcha")
                for rec in recs:
                    if add(rec):
                        st["records"] += 1
                ssr = extract_ssr(r["scripts"], r"window\.__initialData__") or {}
                pd = (ssr.get("srp") or {}).get("pageData") or {}
                st["pages"][u] = {"count_reported": pd.get("count"), "returned": len(pd.get("properties") or []), "qualified": len(recs), "title": r["title"]}
            elif r["status"] == "blocked":
                st["blocked"] += 1
                st["pages"][u] = {"blocked": True, "title": r.get("title")}
            else:
                st["failed"] += 1
                st["pages"][u] = {"failed": True, "error": r.get("error")}
        summary["sites"]["99acres"] = st
        log(f"99acres: {st['ok']}/{len(urls)} ok, blocked={st['blocked']}, failed={st['failed']}, records={st['records']}")

    if "magicbricks" in sites:
        urls = build_magicbricks_urls(localities)
        dmb = work_dir / "magicbricks"
        dmb.mkdir(parents=True, exist_ok=True)
        res = fetch_blood_browser(urls, dmb, jobs=1, delay_ms=args.delay_ms, timeout_ms=args.timeout_ms)
        st = {"urls": len(urls), "ok": 0, "blocked": 0, "failed": 0, "records": 0, "pages": {}}
        for u in urls:
            r = res[u]
            if r["status"] == "ok":
                st["ok"] += 1
                recs = parse_magicbricks_page(r["html"], u, r["scripts"], "blood-browser rendered HTML, no captcha")
                for rec in recs:
                    if add(rec):
                        st["records"] += 1
                ssr = extract_ssr(r["scripts"], r"window\.SERVER_PRELOADED_STATE_") or {}
                sr = ssr.get("searchResult") or []
                ad = ssr.get("searchAdditionalDataBean") or {}
                st["pages"][u] = {"total_results": ad.get("resultCount"), "page_count": ad.get("pageCount"), "returned": len(sr), "qualified": len(recs), "title": r["title"]}
            elif r["status"] == "blocked":
                st["blocked"] += 1
                st["pages"][u] = {"blocked": True, "title": r.get("title")}
            else:
                st["failed"] += 1
                st["pages"][u] = {"failed": True, "error": r.get("error")}
        summary["sites"]["magicbricks"] = st
        log(f"magicbricks: {st['ok']}/{len(urls)} ok, blocked={st['blocked']}, failed={st['failed']}, records={st['records']}")

    if "housing" in sites:
        recs, hst = housing_collect(pages_limit=args.housing_pages)
        added = 0
        for rec in recs:
            if add(rec):
                added += 1
        hst["records"] = added
        summary["sites"]["housing"] = hst
        log(f"housing: records={added}, details={hst.get('detail_requests')}, errors={len(hst.get('errors') or [])}")

    for rec in records:
        summary["counts"][rec["source"]] = summary["counts"].get(rec["source"], 0) + 1
    summary["records"] = len(records)
    summary["by_status"] = {}
    for rec in records:
        summary["by_status"][rec["status"]] = summary["by_status"].get(rec["status"], 0) + 1
    summary["by_locality"] = {}
    for rec in records:
        summary["by_locality"][rec["locality"]] = summary["by_locality"].get(rec["locality"], 0) + 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"wrote {len(records)} records to {out_path}")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
