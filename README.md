# Veedu - Chennai house hunt

Every house and flat listed for rent in Chennai on OLX, plus a focused 1BHK explorer across six listing sites.

Open `verified_rentals.html` for non-shared 1BHK houses (with relative dates, December 2026 filter, and photo-vetted picks).
Open `chennai_rent_map.html` for the full OLX map (about 3,000 ads across 800+ localities, captured 14 Dec 2026).

Both pages work directly from the file system.
Map tiles, Leaflet, and web fonts load from CDNs when online.

## Repository layout

| Path | What it is |
| --- | --- |
| `index.html` | Landing redirect to the map |
| `verified_rentals.html` | Redesigned non-shared 1BHK explorer (relative dates, Dec 2026 filter, shortlisted picks) |
| `chennai_rent_map.html` | Leaflet map of Chennai OLX rentals with price bands and filters |
| `scripts/build_1bhk.py` | Builds `verified_rentals.html` from `data/verified_rentals.json` and `data/recommended_1bhk.json` |
| `scripts/olx_rent.py` | OLX scraper and map builder (standard library only) |
| `scripts/build_extensive.py` | Multi-site verified dataset builder |
| `scripts/scrape_nobroker_all.py` | NoBroker bulk scraper |
| `scripts/scrape_olx_all.py` | OLX targeted scraper |
| `data/verified_rentals.json` | Full multi-site rental snapshot (714 records) |
| `data/recommended_1bhk.json` | Curated 1BHK shortlist with photo inspection notes |
| `data/chennai_rent.json` | Full OLX ad records with metadata |
| `data/chennai_rent.csv` | OLX records for Excel or Sheets |
| `docs/chennai_rental_search_2026-12-30.md` | Search notes and locality findings |
| `docs/api/` | API notes and sample payloads for 99acres, Housing.com, Magicbricks, and niche sites |
| `COPY.md` | Locked UI copy specification for `verified_rentals.html` |
| `DESIGN.md` | Locked visual system and motion specification for `verified_rentals.html` |
| `PRODUCT.md` | Product context and constraints |

## Rebuild commands

Rebuild the 1BHK explorer:

```powershell
uv run python scripts/build_1bhk.py
```

Rebuild the OLX map and data files:

```powershell
uv run scripts/olx_rent.py
```

Useful flags for `scripts/olx_rent.py`:

```powershell
uv run scripts/olx_rent.py --max-pages 2          # quick smoke test
uv run scripts/olx_rent.py --out-dir out          # write HTML, JSON, CSV elsewhere
uv run scripts/olx_rent.py --data-dir data        # override JSON and CSV directory
```

## What to know before trusting the data

**Locations are approximate.**
Source sites give a locality pin rather than a street address, so map pins are jittered up to about 110 m.
Use the original ad link to confirm the exact street and availability.

**Check unusual rents and deposits.**
Some ads enter placeholder numbers like Rs 1 deposits or very low rents.
Call the owner to confirm total rent, maintenance, and deposit before visiting.

**40 km map window.**
OLX's Chennai location includes towns 100 km away such as Puducherry, Nellore, Tirupati, and Vellore.
Those stay in `data/chennai_rent.csv` and `data/chennai_rent.json` and are left off the map so the city stays readable.
