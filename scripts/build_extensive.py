import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWARM = os.path.join(ROOT, "archive", "swarm-2026-12-30")
API_DOCS = os.path.join(ROOT, "docs", "api")
DATA_DIR = os.path.join(ROOT, "data")

TARGETS = [
    ("Saligramam", ("saligramam", "saligram")),
    ("Virugambakkam", ("virugambakkam", "virugumbakkam")),
    ("Velachery", ("velachery", "velacheri")),
    ("Adambakkam", ("adambakkam",)),
    ("Guindy", ("guindy",)),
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
TARGET_NAMES = {n for n, _ in TARGETS}
BORDERS = (
    "ekkatuthangal", "saidapet", "alandur", "st thomas mount", "st. thomas mount",
    "ramapuram", "madipakkam", "nanganallur", "vadapalani", "valasaravakkam",
    "alwarthirunagar", "alwartirunagar", "chinmaya nagar", "jafferkhanpet", "jaffarkhanpet",
    "ashok nagar", "kk nagar", "k.k. nagar", "kodambakkam", "taramani",
    "adyar", "perungudi", "pallikaranai", "west mambalam", "porur",
    "kotturpuram", "little mount", "puzhuthivakkam", "koyambedu", "koyembedu",
    "nerkundram", "neerkundram", "nesapakkam", "choolaimedu", "maduravoyal",
    "maduravayal", "aminjikarai", "arumbakkam", "mmda colony", "mgr nagar",
    "padi kuppam", "dasarathapuram", "shanthi nagar", "virugambakkam",
    "saligramam", "koyambedu", "kk nagar", "ashok nagar", "valasaravakkam",
)
BAD_REASONS = {"POSTEDBYBROKER", "NC_BROKER_ABUSE", "SOLD_OUT_CLOSED", "OTHER_CITIES", "OTHER_LISTING_TYPE"}
BAD_OLX_RE = re.compile(
    r"car parking|bike parking|parking space|\bwanted\b|looking for|commercial|office space|"
    r"shop for rent|godown|warehouse|ladies\s+pg|womens\s+hostel|women'?s\s+hostel|"
    r"pg\s+for\s+(ladies|girls|women)|girls\s+hostel|female\s+pg",
    re.I,
)


def is_ladies_only(text):
    t = (text or "").lower()
    pats = [
        r"\bonly\s+(for\s+)?(ladies|female|females|girls|women|woman)\b",
        r"\b(ladies|female|females|girls|women)\s+only\b",
        r"\b(ladies|female|girls)\s+preferred\b",
        r"\bfor\s+(ladies|female|girls)\s+only\b",
        r"\bbachelor[_\s]*female\b",
        r"\bfemale[_\s]*bachelor\b",
        r"\bshared\s+room\s+for\s+(female|females|girls|ladies|women)\b",
        r"\broom\s+for\s+(female|females|girls|ladies|women)\b",
        r"\bfor\s+(female|females|girls|ladies|women)\s+in\b",
        r"\bbachelor\s+girls\b",
    ]
    return any(re.search(p, t) for p in pats)


def is_family_only(tenant, text=""):
    t = (tenant or "").strip().lower()
    if t in ("family", "fa", "family only"):
        return True
    if t and not any(k in t for k in ("bachelor", "anyone", "all", "male", "single men", "sm", "both")):
        if "family" in t:
            return True
    blob = (text or "").lower()
    if re.search(r"\b(family\s+only|only\s+family|only\s+for\s+family|strictly\s+family|no\s+bachelors?|bachelors?\s+not\s+allowed|not\s+for\s+bachelors?)\b", blob):
        return True
    return False


def match_target_loc(blob):
    b = (blob or "").lower()
    for name, pats in TARGETS:
        if any(p in b for p in pats):
            return name
    return None


def norm_loc(raw_loc, blob=""):
    hit = match_target_loc(raw_loc) or match_target_loc(blob)
    if hit:
        return hit
    return (raw_loc or "Chennai").title()


def clean_images(imgs, source):
    out = []
    seen = set()
    for u in (imgs or []):
        if not isinstance(u, str) or not u.startswith("https://"):
            continue
        low = u.lower()
        if any(bad in low for bad in ("assets.nobroker.in/static/", "fbshare", "alias-", "panamera", "placeholder", "default", "logo", "avatar", "/icon")):
            continue
        if source == "NoBroker":
            if "images.nobroker.in/images/" not in u:
                continue
            key = re.sub(r"_(medium|large|small|thumbnail)(\.\w+)$", r"\2", u.split("?")[0])
        elif source == "OLX":
            if "apollo.olx.in/v1/files/" not in u:
                continue
            m = re.search(r"/files/([^/]+)/", u)
            key = m.group(1) if m else u.split("?")[0]
        else:
            key = u.split("?")[0]
        if key not in seen:
            seen.add(key)
            out.append(u)
    return (out[0] if out else None), out


def norm_bhk(raw_bhk, title=""):
    s = f"{raw_bhk or ''}".upper().replace(" ", "").replace("-", "")
    if "1RK" in s or "RK1" in s or "STUDIO" in s:
        return "1RK"
    m = re.search(r"([1-5])BHK", s)
    if m:
        return f"{m.group(1)}BHK" if int(m.group(1)) <= 2 else "3BHK+"
    m2 = re.search(r"\b([1-5])\s*BHK\b|\b1\s*RK\b", title or "", re.I)
    if m2:
        val = m2.group(0).upper().replace(" ", "")
        if val in ("1RK", "1BHK", "2BHK"):
            return val
        return "3BHK+"
    if s in ("1", "2", "3", "4"):
        return f"{s}BHK" if int(s) <= 2 else "3BHK+"
    if "ROOM" in s or "SMALLROOM" in s:
        return "1RK"
    return s or "1BHK"


def norm_tenant(raw_t):
    s = (raw_t or "").strip()
    m = {
        "ANYONE": "Anyone",
        "BACHELOR": "Bachelor",
        "BACHELOR_MALE": "Male",
        "ALL": "Anyone",
        "FAMILY_AND_BACHELOR": "Family/Bachelor",
        "BACHELORS_AND_FAMILY": "Family/Bachelor",
    }
    return m.get(s.upper(), s or "Not stated")


def parse_money(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(round(v))
    m = re.search(r"[\d,]+", str(v))
    return int(m.group(0).replace(",", "")) if m else None


def main():
    merged = {}
    counts = {}

    def add_record(rec):
        key = rec["id"]
        if key in merged:
            return False
        cover, imgs = clean_images(rec.get("images") or ([rec["cover_image"]] if rec.get("cover_image") else []), rec["source"])
        rec["cover_image"] = cover
        rec["images"] = imgs
        rec["bhk"] = norm_bhk(rec.get("bhk"), rec.get("title"))
        rec["tenant"] = norm_tenant(rec.get("tenant"))
        if re.fullmatch(r"\d+", str(rec.get("sqft") or "").strip()):
            rec["sqft"] = f"{rec['sqft']} sqft"
        if rec.get("rent") is not None and rec["rent"] < 3000 and "verify" not in (rec.get("note") or "").lower():
            rec["note"] = ((rec.get("note") or "") + " · Low rent: verify not a typo or shared bed").strip(" ·")
        merged[key] = rec
        counts[rec["source"]] = counts.get(rec["source"], 0) + 1
        return True

    def raw_path(name):
        fresh = os.path.join(DATA_DIR, name)
        return fresh if os.path.exists(fresh) else os.path.join(SWARM, name)

    # 1. NoBroker massive API sweep
    nb_raw = json.load(open(raw_path("nobroker_raw.json"), encoding="utf-8"))
    for x in nb_raw:
        if not x.get("active") or x.get("for_lease"):
            continue
        ir = str(x.get("inactive_reason") or "")
        if ir in BAD_REASONS:
            continue
        tr = x.get("total_rent")
        dep = x.get("deposit")
        if tr is None or tr < 1500 or tr > 15000:
            continue
        if dep is None or dep < 0 or dep > 50000:
            continue
        lt = (x.get("lease_type") or "").upper()
        blob = f"{x.get('title','')} {x.get('locality_raw','')} {x.get('street','')} {x.get('description','')}"
        if lt in ("FAMILY", "BACHELOR_FEMALE", "COMPANY") or is_ladies_only(lt) or is_ladies_only(blob) or is_family_only(lt, blob):
            continue
        hit = match_target_loc(f"{x.get('locality_raw','')} {x.get('title','')}")
        d = x.get("dist_km")
        if hit:
            scope = "target"
            loc = hit
        elif d is not None and d <= 2.5:
            scope = "nearby"
            loc = x.get("nearest_target") or "Chennai"
        elif d is not None and d <= 4.5:
            scope = "extended"
            loc = x.get("nearest_target") or "Chennai"
        else:
            continue
        area_label = x.get("locality_raw") or ""
        note_parts = []
        if x.get("shared"):
            note_parts.append("Shared room/flat")
        if scope != "target" and area_label:
            note_parts.append(f"{area_label} ({d} km from {loc})")
        elif dep == 0:
            note_parts.append("Deposit listed as ₹0 - confirm")
        add_record({
            "id": f"nb-{x['id']}",
            "source": "NoBroker",
            "scope": scope,
            "dist_km": d,
            "locality": loc,
            "sub_locality": area_label,
            "shared": bool(x.get("shared")),
            "status": "verified_active",
            "title": x.get("title") or f"{x.get('bhk','')} in {area_label or loc}",
            "bhk": x.get("bhk"),
            "rent": x.get("rent"),
            "maintenance": x.get("maintenance") or 0,
            "maintenance_text": x.get("maintenance_text") or "Included",
            "total_rent": tr,
            "deposit": dep,
            "tenant": lt,
            "furnishing": x.get("furnishing") or "Not stated",
            "sqft": x.get("sqft") or "Not stated",
            "available": x.get("available") or "Not stated",
            "posted_on": x.get("posted_on") or "Dec 2026",
            "url": x.get("url"),
            "cover_image": x.get("cover_image"),
            "images": x.get("images") or [],
            "note": " · ".join(note_parts),
        })

    # 2. Original 30 Dec verified NoBroker (in case any ID missed)
    orig_nb = r"C:\Users\rjaya\AppData\Local\Temp\opencode\chennai-rentals-20261230\blood-summary.json"
    if os.path.exists(orig_nb):
        for row in json.load(open(orig_nb, encoding="utf-8")):
            if row.get("inactive") or row.get("rentedOut"):
                continue
            m = re.search(r"/([0-9a-f]{24,36})/detail", row.get("url") or "", re.I)
            pid = m.group(1).lower() if m else row["slug"]
            rent = parse_money(row.get("rentLine"))
            dep = parse_money(row.get("depositLine"))
            loc = norm_loc(row.get("title", ""), row.get("url", ""))
            add_record({
                "id": f"nb-{pid}",
                "source": "NoBroker",
                "scope": "target",
                "dist_km": 0.0,
                "locality": loc,
                "sub_locality": loc,
                "shared": False,
                "status": "verified_active",
                "title": re.sub(r"\s*Rent - WITHOUT BROKERAGE.*$", "", row.get("title") or "").strip(),
                "bhk": "1RK" if "1rk" in row["slug"] else "1BHK",
                "rent": rent,
                "maintenance": 0,
                "maintenance_text": "Included",
                "total_rent": rent,
                "deposit": dep,
                "tenant": row.get("preferredTenant") or "Anyone",
                "furnishing": "Check ad",
                "sqft": "Check ad",
                "available": row.get("possession") or "Immediately",
                "posted_on": row.get("postedOn") or "Dec 2026",
                "url": row.get("url"),
                "cover_image": row.get("og"),
                "images": row.get("imgs") or [],
                "note": "Live-verified 30 Dec",
            })

    # 3. Housing.com (api-housing.json)
    h_path = os.path.join(API_DOCS, "api-housing.json")
    if os.path.exists(h_path):
        hd = json.load(open(h_path, encoding="utf-8"))
        for bucket, st in (("verified_active", "verified_active"), ("leads_missing_deposit", "lead_confirm_deposit")):
            for x in hd.get(bucket) or []:
                note = f"{x.get('seller_type','')}: {x.get('seller_name','')}".strip(": ")
                if x.get("deposit_note"):
                    note = f"{x['deposit_note']} · {note}".strip(" ·")
                add_record({
                    "id": f"hs-{x.get('listing_id')}",
                    "source": "Housing.com",
                    "scope": "target",
                    "dist_km": 0.0,
                    "locality": norm_loc(x.get("locality"), x.get("address", "")),
                    "sub_locality": x.get("address") or x.get("locality") or "",
                    "shared": False,
                    "status": st,
                    "title": x.get("title") or "",
                    "bhk": x.get("bhk"),
                    "rent": parse_money(x.get("rent")),
                    "maintenance": parse_money(x.get("maintenance")) or 0,
                    "maintenance_text": x.get("maintenance_text") or "Included",
                    "total_rent": parse_money(x.get("total_rent")) or parse_money(x.get("rent")),
                    "deposit": parse_money(x.get("deposit")),
                    "tenant": x.get("tenant") or "Anyone",
                    "furnishing": x.get("furnishing") or "Not stated",
                    "sqft": x.get("sqft") or "Not stated",
                    "available": x.get("available") or "Not stated",
                    "posted_on": str(x.get("posted_on") or "Dec 2026")[:10],
                    "url": x.get("url"),
                    "cover_image": x.get("cover_image"),
                    "images": x.get("images") or [],
                    "note": note,
                })

    # 4. Magicbricks (api-magicbricks.json)
    mb_path = os.path.join(API_DOCS, "api-magicbricks.json")
    if os.path.exists(mb_path):
        md = json.load(open(mb_path, encoding="utf-8"))
        for bucket, st in (("verified_active", "verified_active"), ("leads_missing_deposit", "lead_confirm_deposit")):
            for x in md.get(bucket) or []:
                note = x.get("owner_type") or ""
                if x.get("sub_locality"):
                    note = f"{x['sub_locality']} · {note}".strip(" ·")
                add_record({
                    "id": f"mb-{x.get('id')}",
                    "source": "Magicbricks",
                    "scope": "target",
                    "dist_km": 0.0,
                    "locality": norm_loc(x.get("locality"), x.get("sub_locality", "")),
                    "sub_locality": x.get("sub_locality") or "",
                    "shared": False,
                    "status": st,
                    "title": x.get("title") or "",
                    "bhk": x.get("bhk"),
                    "rent": parse_money(x.get("rent")),
                    "maintenance": parse_money(x.get("maintenance")) or 0,
                    "maintenance_text": x.get("maintenance_text") or "Check ad",
                    "total_rent": parse_money(x.get("total_rent")) or parse_money(x.get("rent")),
                    "deposit": parse_money(x.get("deposit")),
                    "tenant": x.get("tenant") or "Check ad",
                    "furnishing": x.get("furnishing") or "Not stated",
                    "sqft": x.get("sqft") or "Not stated",
                    "available": x.get("available") or "Not stated",
                    "posted_on": str(x.get("posted_label") or x.get("posted_on") or "Dec 2026")[:12],
                    "url": x.get("url"),
                    "cover_image": x.get("cover_image"),
                    "images": x.get("images") or [],
                    "note": note,
                })

    # 5. 99acres (api-99acres.json)
    a99_path = os.path.join(API_DOCS, "api-99acres.json")
    if os.path.exists(a99_path):
        ad = json.load(open(a99_path, encoding="utf-8"))
        for bucket, st in (("verified_active", "verified_active"), ("leads_missing_deposit", "lead_confirm_deposit")):
            for x in ad.get(bucket) or []:
                add_record({
                    "id": f"a99-{x.get('prop_id')}",
                    "source": "99acres",
                    "scope": "target",
                    "dist_km": 0.0,
                    "locality": norm_loc(x.get("locality"), x.get("sub_locality", "")),
                    "sub_locality": x.get("sub_locality") or "",
                    "shared": False,
                    "status": st,
                    "title": x.get("title") or "",
                    "bhk": x.get("bhk"),
                    "rent": parse_money(x.get("rent")),
                    "maintenance": parse_money(x.get("maintenance")) or 0,
                    "maintenance_text": x.get("maintenance_text") or "Check ad",
                    "total_rent": parse_money(x.get("total_rent")) or parse_money(x.get("rent")),
                    "deposit": parse_money(x.get("deposit")),
                    "tenant": x.get("tenant") or "Bachelor OK",
                    "furnishing": x.get("furnishing") or "Not stated",
                    "sqft": x.get("sqft") or "Not stated",
                    "available": x.get("available") or "Not stated",
                    "posted_on": str(x.get("posted_on") or "Dec 2026")[:12],
                    "url": x.get("url"),
                    "cover_image": x.get("cover_image"),
                    "images": x.get("images") or [],
                    "note": f"{x.get('posted_by','')} · {x.get('sub_locality','')}".strip(" ·"),
                })

    # 6. FindGhosla (api-niche.json)
    n_path = os.path.join(API_DOCS, "api-niche.json")
    if os.path.exists(n_path):
        nd = json.load(open(n_path, encoding="utf-8"))
        for bucket, st in (("verified_active", "verified_active"), ("leads_missing_deposit", "lead_confirm_deposit")):
            for x in nd.get(bucket) or []:
                add_record({
                    "id": f"fg-{x.get('source_id')}",
                    "source": x.get("source") or "FindGhosla",
                    "scope": "nearby" if (x.get("distance_km") or 0) > 1.0 else "target",
                    "dist_km": x.get("distance_km"),
                    "locality": norm_loc(x.get("locality"), x.get("actual_area", "")),
                    "sub_locality": x.get("actual_area") or "",
                    "shared": False,
                    "status": st,
                    "title": x.get("title") or "",
                    "bhk": x.get("bhk"),
                    "rent": parse_money(x.get("rent")),
                    "maintenance": parse_money(x.get("maintenance")) or 0,
                    "maintenance_text": x.get("maintenance_text") or "Check ad",
                    "total_rent": parse_money(x.get("total_rent")) or parse_money(x.get("rent")),
                    "deposit": parse_money(x.get("deposit")),
                    "tenant": x.get("tenant") or "Anyone",
                    "furnishing": x.get("furnishing") or "Not stated",
                    "sqft": x.get("sqft") or "Not stated",
                    "available": x.get("available") or "Not stated",
                    "posted_on": str(x.get("posted_on") or "Dec 2026")[:12],
                    "url": x.get("url"),
                    "cover_image": x.get("cover_image"),
                    "images": x.get("images") or [],
                    "note": x.get("notes") or x.get("actual_area") or "",
                })

    # 7. OLX massive fresh API sweep (olx_raw.json)
    olx_raw = json.load(open(raw_path("olx_raw.json"), encoding="utf-8"))
    for x in olx_raw:
        blob = f"{x.get('locality','')} {x.get('title','')} {x.get('description','')}"
        if BAD_OLX_RE.search(blob) or is_ladies_only(blob) or is_family_only("", blob):
            continue
        bach_ok = x.get("bachelors", "").lower() in ("yes", "bachelors", "anyone", "all") or (
            "bachelor" in blob.lower() and "no bachelor" not in blob.lower() and "not for bachelor" not in blob.lower()
        )
        if not bach_ok:
            continue
        hit = match_target_loc(blob)
        if hit:
            scope = "target"
            loc = hit
        elif any(b in blob.lower() for b in BORDERS):
            scope = "nearby"
            loc = norm_loc(x.get("locality"), blob)
            if loc not in TARGET_NAMES:
                # map closest border to a sensible target bucket for chip filtering
                bl = blob.lower()
                if any(k in bl for k in ("ekkatuthangal", "saidapet", "alandur", "st thomas", "little mount", "jaffer", "jaffar", "kotturpuram", "ramapuram")):
                    loc = "Guindy"
                elif any(k in bl for k in ("nanganallur", "puzhuthivakkam")):
                    loc = "Adambakkam"
                elif any(k in bl for k in ("madipakkam", "taramani", "perungudi", "pallikaranai", "adyar")):
                    loc = "Velachery"
                elif any(k in bl for k in ("alwarthirunagar", "chinmaya", "valasaravakkam", "porur")):
                    loc = "Virugambakkam"
                else:
                    loc = "Saligramam"
        else:
            continue
        dep = x.get("deposit")
        if dep is not None and dep > 50000:
            continue
        st = "verified_active" if (dep is not None and 1000 <= dep <= 50000) else "lead_confirm_deposit"
        total_rent = (x["rent"] + (x.get("maintenance") or 0))
        if total_rent > 15000:
            continue
        note = x.get("locality") or ""
        if st != "verified_active":
            note = f"Confirm deposit · {note}".strip(" ·")
        if scope == "nearby":
            note = f"Border ({x.get('locality','')}) · {note}".strip(" ·")
        add_record({
            "id": f"olx-{x['id']}",
            "source": "OLX",
            "scope": scope,
            "dist_km": None,
            "locality": loc,
            "sub_locality": x.get("locality") or "",
            "shared": "sharing" in blob.lower() or "vacancy" in blob.lower() or "roommate" in blob.lower(),
            "status": st,
            "title": x.get("title") or "",
            "bhk": x.get("bhk") or "1BHK",
            "rent": x["rent"],
            "maintenance": x.get("maintenance") or 0,
            "maintenance_text": x.get("maintenance_text") or "Check ad",
            "total_rent": total_rent,
            "deposit": dep,
            "tenant": "Bachelor OK",
            "furnishing": x.get("furnishing") or "Check ad",
            "sqft": f"{x['area_sqft']} sqft" if x.get("area_sqft") else "Check ad",
            "available": "Check ad",
            "posted_on": str(x.get("created_at") or "Dec 2026")[:10],
            "url": x.get("url"),
            "cover_image": x.get("cover_image"),
            "images": x.get("images") or [],
            "note": note,
        })

    # 8. Stealth portal scrape (99acres, Magicbricks, Housing.com)
    stealth_path = os.path.join(DATA_DIR, "stealth_rentals.json")
    if os.path.exists(stealth_path):
        for x in json.load(open(stealth_path, encoding="utf-8")):
            loc = norm_loc(x.get("locality"), x.get("sub_locality", ""))
            scope = "target" if loc in TARGET_NAMES else "nearby"
            add_record({
                "id": x["id"],
                "source": x.get("source") or "Portal",
                "scope": scope,
                "dist_km": x.get("dist_km") or 0.0,
                "locality": loc,
                "sub_locality": x.get("sub_locality") or "",
                "shared": bool(x.get("shared")),
                "status": x.get("status") or "lead_confirm_deposit",
                "title": x.get("title") or "",
                "bhk": x.get("bhk"),
                "rent": x.get("rent"),
                "maintenance": x.get("maintenance") or 0,
                "maintenance_text": x.get("maintenance_text") or "Check ad",
                "total_rent": x.get("total_rent") or x.get("rent"),
                "deposit": x.get("deposit"),
                "tenant": x.get("tenant") or "Not stated",
                "furnishing": x.get("furnishing") or "Not stated",
                "sqft": x.get("sqft") or "Not stated",
                "available": x.get("available") or "Not stated",
                "posted_on": str(x.get("posted_on") or "Dec 2026")[:12],
                "url": x.get("url"),
                "cover_image": x.get("cover_image"),
                "images": x.get("images") or [],
                "note": x.get("note") or "",
            })

    listings = list(merged.values())
    listings.sort(key=lambda r: (
        0 if r["scope"] == "target" else (1 if r["scope"] == "nearby" else 2),
        0 if r["status"] == "verified_active" else 1,
        r["total_rent"] or 99999,
    ))

    out_json = os.path.join(DATA_DIR, "verified_rentals.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(listings, f, ensure_ascii=False)

    t_cnt = sum(1 for x in listings if x["scope"] == "target")
    n_cnt = sum(1 for x in listings if x["scope"] == "nearby")
    e_cnt = sum(1 for x in listings if x["scope"] == "extended")
    v_cnt = sum(1 for x in listings if x["status"] == "verified_active")
    l_cnt = len(listings) - v_cnt
    p_cnt = sum(1 for x in listings if x["images"])
    tot_imgs = sum(len(x["images"]) for x in listings)
    t_loc = {}
    for x in listings:
        if x["scope"] == "target" and x["status"] == "verified_active":
            t_loc[x["locality"]] = t_loc.get(x["locality"], 0) + 1

    print(f"MERGED TOTAL: {len(listings)} listings ({tot_imgs} unique photo URLs, {p_cnt} listings with photos)")
    print(f"  By source: {counts}")
    print(f"  By scope:  target={t_cnt} | nearby(<=2.5km)={n_cnt} | extended(<=4.5km)={e_cnt}")
    print(f"  By status: verified_active={v_cnt} | lead_confirm_deposit={l_cnt}")
    print(f"  Target 5 verified_active by locality: {t_loc}")

    data_js = json.dumps(listings, ensure_ascii=False).replace("</", "<\\/")
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Veedu - Chennai bachelor rentals ({len(listings)} listings)</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='7' fill='%23a94a16'/><path d='M8 16 16 9l8 7v8a1 1 0 0 1-1 1h-5v-6h-4v6H9a1 1 0 0 1-1-1z' fill='%23f4efe3'/></svg>">
<style>
  :root {{
    --bg: #f4efe3; --surface: #fbf8f1; --ink: #26221c; --muted: #6c6457;
    --line: #ddd3c0; --accent: #a94a16; --ok-bg: #e6f0e4; --ok-ink: #245222;
    --lead-bg: #f7ecd8; --lead-ink: #7a4c0b;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #15120e; --surface: #1f1b15; --ink: #f1e9db; --muted: #b0a593;
      --line: #342d24; --accent: #e07b42; --ok-bg: #1c311b; --ok-ink: #9bd697;
      --lead-bg: #362813; --lead-ink: #f0c075;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  header {{ max-width: 1320px; margin: 0 auto; padding: 18px 16px 10px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 10px; border-bottom: 1px solid var(--line); }}
  h1 {{ margin: 0; font-family: Georgia, serif; font-size: 1.45rem; }}
  .meta {{ color: var(--muted); font-size: 0.88rem; }}
  .nav-link {{ color: var(--accent); text-decoration: none; font-weight: 600; font-size: 0.9rem; }}
  .nav-link:hover {{ text-decoration: underline; }}
  .controls {{ max-width: 1320px; margin: 0 auto; padding: 10px 16px; display: flex; flex-wrap: wrap; gap: 8px 10px; align-items: center; position: sticky; top: 0; background: var(--bg); z-index: 10; border-bottom: 1px solid var(--line); }}
  .group {{ display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }}
  .divider {{ width: 1px; height: 22px; background: var(--line); margin: 0 2px; }}
  button.chip {{ border: 1px solid var(--line); background: var(--surface); color: var(--ink); border-radius: 999px; padding: 5px 11px; font-size: 0.82rem; cursor: pointer; }}
  button.chip.active {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
  select, input[type=search] {{ background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; padding: 5px 9px; font-size: 0.82rem; }}
  input[type=search] {{ min-width: 165px; }}
  .count {{ margin-left: auto; color: var(--muted); font-size: 0.83rem; font-weight: 600; }}
  main {{ max-width: 1320px; margin: 0 auto; padding: 16px 16px 24px; display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 15px; }}
  .card {{ background: var(--surface); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; display: flex; flex-direction: column; }}
  .photo-wrap {{ position: relative; aspect-ratio: 16 / 10; background: var(--line); cursor: pointer; overflow: hidden; }}
  .photo-wrap img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .no-photo {{ width: 100%; height: 100%; display: grid; place-items: center; color: var(--muted); font-size: 0.86rem; }}
  .photo-badge {{ position: absolute; right: 8px; bottom: 8px; background: rgba(0,0,0,0.72); color: #fff; font-size: 0.72rem; padding: 2px 8px; border-radius: 999px; }}
  .status-pill {{ position: absolute; left: 8px; top: 8px; font-size: 0.7rem; font-weight: 700; padding: 2px 8px; border-radius: 999px; text-transform: uppercase; letter-spacing: 0.03em; }}
  .status-ok {{ background: var(--ok-bg); color: var(--ok-ink); }}
  .status-lead {{ background: var(--lead-bg); color: var(--lead-ink); }}
  .src-pill {{ position: absolute; right: 8px; top: 8px; background: rgba(20,16,12,0.72); color: #fff; font-size: 0.7rem; padding: 2px 7px; border-radius: 6px; }}
  .thumbs {{ display: flex; gap: 4px; padding: 6px 10px 0; overflow-x: auto; }}
  .thumbs img {{ width: 50px; height: 34px; object-fit: cover; border-radius: 4px; cursor: pointer; border: 1px solid var(--line); flex-shrink: 0; }}
  .body {{ padding: 11px 13px 13px; display: flex; flex-direction: column; gap: 7px; flex: 1; }}
  .price-row {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
  .price {{ font-size: 1.15rem; font-weight: 700; }}
  .maint {{ font-size: 0.78rem; color: var(--muted); font-weight: 400; }}
  .bhk {{ font-size: 0.8rem; font-weight: 600; color: var(--accent); text-align: right; }}
  .title {{ margin: 0; font-size: 0.92rem; font-weight: 600; line-height: 1.28; }}
  .facts {{ display: grid; grid-template-columns: 1fr 1fr; gap: 3px 8px; font-size: 0.8rem; color: var(--muted); }}
  .facts b {{ color: var(--ink); font-weight: 600; }}
  .note {{ font-size: 0.78rem; color: var(--accent); }}
  .footer-row {{ margin-top: auto; padding-top: 7px; border-top: 1px solid var(--line); display: flex; justify-content: space-between; align-items: center; font-size: 0.8rem; color: var(--muted); }}
  .footer-row a {{ color: var(--accent); text-decoration: none; font-weight: 600; }}
  .footer-row a:hover {{ text-decoration: underline; }}
  .more-wrap {{ max-width: 1320px; margin: 0 auto 48px; text-align: center; padding: 0 16px; }}
  .more-btn {{ background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 999px; padding: 10px 24px; font-size: 0.9rem; font-weight: 600; cursor: pointer; }}
  .more-btn:hover {{ border-color: var(--accent); color: var(--accent); }}
  .modal {{ position: fixed; inset: 0; background: rgba(0,0,0,0.88); display: none; flex-direction: column; align-items: center; justify-content: center; z-index: 100; padding: 16px; }}
  .modal.open {{ display: flex; }}
  .modal img {{ max-width: min(96vw, 1100px); max-height: 78vh; border-radius: 8px; object-fit: contain; }}
  .modal-bar {{ margin-top: 12px; display: flex; gap: 12px; align-items: center; color: #fff; }}
  .modal-bar button {{ background: #fff; color: #111; border: 0; border-radius: 8px; padding: 8px 14px; cursor: pointer; font-weight: 600; }}
  .empty {{ grid-column: 1 / -1; text-align: center; padding: 40px 16px; color: var(--muted); }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Chennai bachelor rentals &amp; photos</h1>
    <div class="meta">30 Dec 2026 &middot; {len(listings)} listings ({v_cnt} verified &le; &#8377;50k deposit, {l_cnt} confirm-deposit leads) &middot; {tot_imgs} photos across 6 sources</div>
  </div>
  <a class="nav-link" href="chennai_rent_map.html">&larr; Open full OLX map</a>
</header>

<section class="controls" aria-label="Filters">
  <div class="group" id="scope-chips"></div>
  <span class="divider" aria-hidden="true"></span>
  <div class="group" id="loc-chips"></div>
  <select id="source-filter" aria-label="Source">
    <option value="all">All sources</option>
    <option value="NoBroker">NoBroker ({counts.get('NoBroker',0)})</option>
    <option value="OLX">OLX ({counts.get('OLX',0)})</option>
    <option value="Housing.com">Housing.com ({counts.get('Housing.com',0)})</option>
    <option value="Magicbricks">Magicbricks ({counts.get('Magicbricks',0)})</option>
    <option value="99acres">99acres ({counts.get('99acres',0)})</option>
    <option value="FindGhosla">FindGhosla ({counts.get('FindGhosla',0)})</option>
  </select>
  <select id="status-filter" aria-label="Status">
    <option value="all">All status</option>
    <option value="verified_active">Verified &le; &#8377;50k dep</option>
    <option value="lead_confirm_deposit">Confirm deposit</option>
  </select>
  <select id="type-filter" aria-label="Type">
    <option value="all">Any type</option>
    <option value="full">Full home only</option>
    <option value="shared">Shared room only</option>
    <option value="1RK">1RK</option>
    <option value="1BHK">1BHK</option>
    <option value="2BHK">2BHK</option>
    <option value="3BHK+">3BHK+</option>
  </select>
  <select id="rent-filter" aria-label="Max rent">
    <option value="15000">&le; &#8377;15k</option>
    <option value="12000">&le; &#8377;12k</option>
    <option value="10000">&le; &#8377;10k</option>
    <option value="8000">&le; &#8377;8k</option>
  </select>
  <select id="sort-by" aria-label="Sort">
    <option value="photos_rent">Sort: Photos + lowest rent</option>
    <option value="rent">Sort: Lowest rent</option>
    <option value="photos">Sort: Most photos</option>
    <option value="dist">Sort: Closest</option>
  </select>
  <input type="search" id="q" placeholder="Search area / title...">
  <label style="font-size:0.82rem;display:flex;align-items:center;gap:4px;"><input type="checkbox" id="photo-only"> Photos only</label>
  <div class="count" id="count"></div>
</section>

<main id="grid"></main>
<div class="more-wrap"><button type="button" class="more-btn" id="more-btn" style="display:none">Show more</button></div>

<div class="modal" id="modal" role="dialog" aria-modal="true" aria-label="Photo gallery">
  <img id="modal-img" alt="Property photo" referrerpolicy="no-referrer">
  <div class="modal-bar">
    <button type="button" id="prev-btn">Prev</button>
    <span id="modal-caption"></span>
    <button type="button" id="next-btn">Next</button>
    <button type="button" id="close-btn">Close</button>
  </div>
</div>

<script>
const LISTINGS = {data_js};
const SCOPES = [["target", "Target 5 ({t_cnt})"], ["nearby", "Nearby <=2.5km ({n_cnt})"], ["extended", "Extended <=4.5km ({e_cnt})"], ["all", "All ({len(listings)})"]];
const LOCS = ["All", "Guindy", "Adambakkam", "Velachery", "Virugambakkam", "Saligramam"];
let activeScope = "target";
let activeLoc = "All";
let showLimit = 48;
let galleryImgs = [], galleryIdx = 0;

const scopeWrap = document.getElementById("scope-chips");
SCOPES.forEach(([val, label]) => {{
  const b = document.createElement("button");
  b.type = "button";
  b.className = "chip" + (val === activeScope ? " active" : "");
  b.textContent = label;
  b.onclick = () => {{ activeScope = val; showLimit = 48; scopeWrap.querySelectorAll(".chip").forEach((c, i) => c.classList.toggle("active", SCOPES[i][0] === val)); render(); }};
  scopeWrap.appendChild(b);
}});

const locWrap = document.getElementById("loc-chips");
LOCS.forEach(loc => {{
  const b = document.createElement("button");
  b.type = "button";
  b.className = "chip" + (loc === activeLoc ? " active" : "");
  b.textContent = loc;
  b.onclick = () => {{ activeLoc = loc; showLimit = 48; locWrap.querySelectorAll(".chip").forEach(c => c.classList.toggle("active", c.textContent === loc)); render(); }};
  locWrap.appendChild(b);
}});

["source-filter", "status-filter", "type-filter", "rent-filter", "sort-by", "photo-only"].forEach(id => {{
  document.getElementById(id).addEventListener("change", () => {{ showLimit = 48; render(); }});
}});
document.getElementById("q").addEventListener("input", () => {{ showLimit = 48; render(); }});
document.getElementById("more-btn").onclick = () => {{ showLimit += 48; render(); }};

function fmt(n) {{ return n == null ? "Check ad" : "\\u20b9" + Number(n).toLocaleString("en-IN"); }}

function openModal(imgs, startIdx, title) {{
  if (!imgs.length) return;
  galleryImgs = imgs; galleryIdx = startIdx;
  updateModal(title);
  document.getElementById("modal").classList.add("open");
}}
function updateModal(title) {{
  document.getElementById("modal-img").src = galleryImgs[galleryIdx];
  document.getElementById("modal-caption").textContent = (galleryIdx + 1) + " / " + galleryImgs.length + (title ? " - " + title : "");
}}
document.getElementById("prev-btn").onclick = () => {{ galleryIdx = (galleryIdx - 1 + galleryImgs.length) % galleryImgs.length; updateModal(""); }};
document.getElementById("next-btn").onclick = () => {{ galleryIdx = (galleryIdx + 1) % galleryImgs.length; updateModal(""); }};
document.getElementById("close-btn").onclick = () => document.getElementById("modal").classList.remove("open");
document.getElementById("modal").onclick = e => {{ if (e.target.id === "modal") e.target.classList.remove("open"); }};
document.addEventListener("keydown", e => {{
  if (!document.getElementById("modal").classList.contains("open")) return;
  if (e.key === "Escape") document.getElementById("modal").classList.remove("open");
  if (e.key === "ArrowLeft") document.getElementById("prev-btn").click();
  if (e.key === "ArrowRight") document.getElementById("next-btn").click();
}});

function render() {{
  const src = document.getElementById("source-filter").value;
  const st = document.getElementById("status-filter").value;
  const tp = document.getElementById("type-filter").value;
  const maxRent = Number(document.getElementById("rent-filter").value);
  const sortBy = document.getElementById("sort-by").value;
  const photoOnly = document.getElementById("photo-only").checked;
  const q = document.getElementById("q").value.trim().toLowerCase();

  let items = LISTINGS.filter(x => {{
    if (activeScope !== "all" && x.scope !== activeScope) return false;
    if (activeLoc !== "All" && x.locality !== activeLoc) return false;
    if (src !== "all" && x.source !== src) return false;
    if (st !== "all" && x.status !== st) return false;
    if (tp === "full" && x.shared) return false;
    if (tp === "shared" && !x.shared) return false;
    if (["1RK", "1BHK", "2BHK", "3BHK+"].includes(tp) && x.bhk !== tp) return false;
    if ((x.total_rent || x.rent || 0) > maxRent) return false;
    if (photoOnly && !x.images.length) return false;
    if (q && !(x.title + " " + x.locality + " " + (x.sub_locality || "") + " " + (x.note || "")).toLowerCase().includes(q)) return false;
    return true;
  }});

  if (sortBy === "photos_rent") items.sort((a, b) => (b.images.length > 0 ? 1 : 0) - (a.images.length > 0 ? 1 : 0) || (a.total_rent || 99999) - (b.total_rent || 99999));
  else if (sortBy === "rent") items.sort((a, b) => (a.total_rent || 99999) - (b.total_rent || 99999));
  else if (sortBy === "photos") items.sort((a, b) => b.images.length - a.images.length || (a.total_rent || 99999) - (b.total_rent || 99999));
  else if (sortBy === "dist") items.sort((a, b) => (a.dist_km ?? 9) - (b.dist_km ?? 9) || (a.total_rent || 99999) - (b.total_rent || 99999));

  document.getElementById("count").textContent = items.length + " matching";
  const grid = document.getElementById("grid");
  grid.innerHTML = "";
  const slice = items.slice(0, showLimit);
  if (!slice.length) {{
    grid.innerHTML = '<div class="empty">No listings match these filters.</div>';
    document.getElementById("more-btn").style.display = "none";
    return;
  }}

  slice.forEach(x => {{
    const card = document.createElement("article");
    card.className = "card";
    const wrap = document.createElement("div");
    wrap.className = "photo-wrap";
    if (x.cover_image) {{
      const img = document.createElement("img");
      img.src = x.cover_image;
      img.referrerPolicy = "no-referrer";
      img.decoding = "async";
      img.alt = x.title;
      img.onerror = () => {{ img.remove(); wrap.insertAdjacentHTML("beforeend", '<div class="no-photo">Photo unavailable</div>'); }};
      wrap.appendChild(img);
      wrap.onclick = () => openModal(x.images, 0, x.title);
    }} else {{
      wrap.innerHTML = '<div class="no-photo">No photo on listing</div>';
    }}
    const pill = document.createElement("span");
    pill.className = "status-pill " + (x.status === "verified_active" ? "status-ok" : "status-lead");
    pill.textContent = x.status === "verified_active" ? "Verified" : "Confirm dep";
    wrap.appendChild(pill);
    const sp = document.createElement("span");
    sp.className = "src-pill";
    sp.textContent = x.source;
    wrap.appendChild(sp);
    if (x.images.length) {{
      const pb = document.createElement("span");
      pb.className = "photo-badge";
      pb.textContent = x.images.length + (x.images.length === 1 ? " photo" : " photos");
      wrap.appendChild(pb);
    }}
    card.appendChild(wrap);

    if (x.images.length > 1) {{
      const strip = document.createElement("div");
      strip.className = "thumbs";
      x.images.slice(0, 8).forEach((u, idx) => {{
        const ti = document.createElement("img");
        ti.src = u;
        ti.referrerPolicy = "no-referrer";
        ti.decoding = "async";
        ti.alt = "Photo " + (idx + 1);
        ti.onclick = e => {{ e.stopPropagation(); openModal(x.images, idx, x.title); }};
        strip.appendChild(ti);
      }});
      card.appendChild(strip);
    }}

    const body = document.createElement("div");
    body.className = "body";
    body.innerHTML = `
      <div class="price-row">
        <div class="price">${{fmt(x.rent)}} <span class="maint">${{x.maintenance_text}}</span></div>
        <div class="bhk">${{x.bhk}} &middot; ${{(x.sub_locality && x.sub_locality.length <= 28 ? x.sub_locality : x.locality)}}</div>
      </div>
      <h2 class="title"></h2>
      <div class="facts">
        <div>Deposit: <b>${{fmt(x.deposit)}}</b></div>
        <div>Tenant: <b>${{x.tenant}}</b></div>
        <div>Size: <b>${{x.sqft}}</b></div>
        <div>Furnishing: <b>${{x.furnishing}}</b></div>
        <div>Available: <b>${{x.available}}</b></div>
        <div>Posted: <b>${{x.posted_on}}</b></div>
      </div>
      ${{x.note ? `<div class="note"></div>` : ""}}
      <div class="footer-row">
        <span>${{x.scope === "target" ? "Target 5" : (x.dist_km != null ? x.dist_km + " km from " + x.locality : "Nearby " + x.locality)}}</span>
        <a href="${{x.url}}" target="_blank" rel="noopener noreferrer">Open listing &rarr;</a>
      </div>
    `;
    body.querySelector(".title").textContent = x.title;
    if (x.note) body.querySelector(".note").textContent = x.note;
    card.appendChild(body);
    grid.appendChild(card);
  }});

  const moreBtn = document.getElementById("more-btn");
  if (items.length > showLimit) {{
    moreBtn.style.display = "inline-block";
    moreBtn.textContent = "Show more (" + (items.length - showLimit) + " remaining)";
  }} else {{
    moreBtn.style.display = "none";
  }}
}}
render();
</script>
</body>
</html>
"""
    out_html = os.path.join(ROOT, "verified_rentals.html")
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"SAVED {out_html}")


if __name__ == "__main__":
    main()
