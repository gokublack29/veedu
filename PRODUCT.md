# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The owner, plus a few friends and family looking for a place to rent in Chennai.
They use it two ways, equally: on a desktop while comparing neighbourhoods and rents, and on a phone while out looking at houses or messaging landlords.
Nobody is a professional agent, so the page has to explain itself without a walkthrough.

## Product Purpose

Show every house and flat listed for rent in Chennai on one map, so the user can pick a neighbourhood, judge the rent, and open the OLX ad to contact the seller.
Success is a shortlist of areas and a handful of ads worth calling about, reached in a couple of minutes.
The data is a snapshot of live OLX inventory, refreshed by running one command.

## Positioning

A single, self-contained map of the whole Chennai rental market, sourced from OLX's own search API, with locality-level pins and prices.
It is not a listing site and runs no ads; it is a viewing layer over someone else's inventory.

## Operating Context

The page is a local HTML file rebuilt by `uv run scripts/olx_rent.py`, then opened from disk or shared as a file.
Tiles and Leaflet load from CDNs, so it needs a network connection.
The data files next to it hold the full records for anyone who wants a spreadsheet.

## Capabilities and Constraints

- Source: OLX India relevance API, Chennai location 4059162, category 1723 (for rent, houses and apartments).
- Fields: title, rent, BHK, bathrooms, area, property type, furnishing, floor, parking, facing, locality, seller, date, photo, description, ad link.
- Coordinates are OLX locality centres, not house addresses; pins are jittered up to about 110 m so they do not stack.
- The map covers 40 km around central Chennai; ads further out stay in the CSV and JSON only.
- Some ads are miscategorised commercial leases or sale prices, so price outliers exist and must not break the UI.

## Evidence on Hand

- `data/chennai_rent.json` and `data/chennai_rent.csv`: 3,041 live ads, captured 14 Dec 2026.
- Sample ad links resolve to the matching OLX pages.
- No exact addresses, no photos beyond OLX's own image URLs, no seller contact details.

## Product Principles

- The map is the interface: every other control exists to narrow what is on it.
- Locality is how people think about Chennai rentals, so area search is a first-class control, not a text filter.
- Be honest that pins are neighbourhoods, not addresses.
- Readable on a phone in one hand, and dense enough to compare on a desktop.
- Never make the user wait on a filter; the data is already in the page.

## Accessibility & Inclusion

Phone use is equal to desktop use, so tap targets, text size and contrast must hold at narrow widths.
The page should stay usable with keyboard alone for the search and filters.
