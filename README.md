# Chennai house hunt

Every house and flat listed for rent in Chennai on OLX, on one map.

About 3,000 live ads across 800+ localities, captured on 14 Dec 2026.

Open `chennai_rent_map.html` in a browser to use the map.
It works offline from the file system; the tiles and Leaflet come from CDNs, so it needs a network connection.

## What is here

| File | What it is |
| --- | --- |
| `olx_rent.py` | Scraper and map builder, one file, standard library only |
| `chennai_rent_map.html` | Leaflet map with price band colours, BHK and rent filters, clustered pins |
| `chennai_rent.json` | Full ad records with metadata |
| `chennai_rent.csv` | Same records, one row per ad, for Excel or Sheets |

## Run it

```powershell
uv run olx_rent.py
```

It takes about a minute and rewrites all three output files.

Useful flags:

```powershell
uv run olx_rent.py --max-pages 2          # quick smoke test
uv run olx_rent.py --out-dir data         # write elsewhere
```

## How it gets the data

OLX renders its listing pages on the server, but the list itself is fetched from `https://api.olx.in/relevance/v4/search`.
This script calls that endpoint directly with the Chennai location id (`4059162`) and the "For Rent: Houses & Apartments" category (`1723`), 40 ads per page, newest first.
It pages until the API returns an empty page and deduplicates by ad id.

The endpoint accepts plain HTTP requests but the edge stalls requests that look like a stock Python client.
The script sends Chrome's `sec-ch-ua` and `sec-fetch-*` headers, which is what unblocks it.

I found the endpoint with ego-browser watching the site's own network traffic, then saved the working request as an api-anything op:

```powershell
api-anything call olx search_rentals page=1
```

That op returns `id`, `title`, `rent`, `rent_display`, `lat`, `lon`, `locality`, `city`, `created` and `utype`.
The Python script asks for more fields (BHK, bathrooms, area, furnishing, floor, parking, facing, seller, description, photos) because it reads the raw payload.

## Output fields

`id`, `title`, `rent`, `rent_display`, `bhk`, `bathrooms`, `area_sqft`, `property_type`, `furnishing`, `listed_by`, `bachelors`, `parking`, `floor`, `total_floors`, `facing`, `locality`, `city`, `state`, `lat`, `lon`, `created_at`, `seller`, `seller_type`, `status`, `url`, `image`, `description`.

Listing links use `https://www.olx.in/item/{id}`, which redirects to the canonical ad URL.

## What to know before trusting the pins

**Locations are approximate.**
OLX gives a latitude and longitude per locality, not per house, so pins sit on the locality centre.
To keep stacked ads readable the map shifts each pin by up to about 110 m, seeded by the ad id, so the same ad lands in the same spot every run.
That shift is cosmetic. The pin tells you the neighbourhood, and the ad link gives you the address.

**The map covers 40 km around central Chennai.**
OLX's Chennai location also contains ads from Puducherry, Nellore, Tirupati, Vellore and other towns 100 km away.
759 of those stayed in the CSV and JSON and are left off the map so the city stays readable.
The panel shows how many were left out.

Some ads are miscategorised, mostly commercial leases and a few listings with sale prices, so the top price band reaches into crores.
Filter by rent to skip them.

## Stack

Leaflet 1.9 and Leaflet.markercluster from unpkg, Esri World Street Map tiles, plain HTML and CSS for the panel.
Esri stops serving Chennai street tiles at zoom 17, so the map upscales those and offers an Esri satellite layer (good to zoom 19) from the layer button in the bottom left.
Everything else is Python standard library: `urllib`, `json`, `csv`, `math`, `random`.
