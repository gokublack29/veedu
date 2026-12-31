# Copy specification for verified_rentals.html

This file locks the wording for the Veedu 1BHK rental explorer (`verified_rentals.html`).
Later steps copy these strings directly and do not add marketing filler, fake badges, or invented reviews.
Snapshot date for relative labels: 2026-12-31.

## 5-second clarity test

- What it is: A filtered list of 291 non-shared 1BHK houses for rent in Chennai, pulled from six Indian listing sites.
- Who it is for: The owner and friends or family comparing solo 1BHK homes on a phone or desktop before calling landlords.
- Concrete outcome: Reach a shortlist of fresh December 2026 1BHK ads with photos, clear total rent, and direct links to the original posts.
- Single primary action: Turn on "December 2026 only" (on by default) and tap any listing card or recommended pick to inspect photos and open the original ad.

## Document title and metadata

- `<title>`: `Veedu - Chennai 1BHK houses (291 listings)`
- Header h1: `Chennai 1BHK houses`
- Header summary line: `291 non-shared 1BHKs from six sites. 267 posted in December 2026, 115 with photos. Updated Dec 31, 2026.`
- Header navigation link: `Open full OLX map`

## Recommended shortlist section

- Section heading: `Shortlisted picks`
- Section note: `Top non-shared 1BHK listings chosen from December 2026 posts after reading the data and inspecting every cover photo. Trade-offs are listed on each card.`
- Card badge: `Recommended`
- Secondary action button on card: `View photos`
- Primary link on card: `Open ad`
- Data and photo note prefix (when showing trade-offs): `Note:`

## Filter bar labels

- Primary toggle (active by default): `December 2026 only`
- Primary toggle count format: `December 2026 only (267)`
- Scope chips: `All areas`, `Target (94)`, `Nearby (103)`, `Extended (94)`
- Locality chips: `All localities`, `Velachery`, `Virugambakkam`, `Guindy`, `Saligramam`, `Adambakkam`
- Source select label (`aria-label`): `Source site`
  - Default option: `All sources`
  - Options: `NoBroker (179)`, `OLX (80)`, `Housing.com (14)`, `Magicbricks (14)`, `99acres (2)`, `FindGhosla (2)`
- Deposit status select label (`aria-label`): `Deposit status`
  - Default option: `All deposits`
  - Options: `Verified under Rs 50k`, `Confirm deposit on ad`
- Max rent select label (`aria-label`): `Max total rent`
  - Default option: `Up to Rs 15k`
  - Options: `Up to Rs 12k`, `Up to Rs 10k`, `Up to Rs 8k`
- Furnishing select label (`aria-label`): `Furnishing`
  - Default option: `Any furnishing`
  - Options: `Unfurnished`, `Semi-furnished`, `Furnished`, `Check ad`
- Sort select label (`aria-label`): `Sort listings`
  - Default option: `Newest + photos`
  - Options: `Lowest total rent`, `Most photos`, `Closest to target`, `Newest posted`
- Search input placeholder: `Search area or title`
- Search input `aria-label`: `Search by area, street, or title`
- Photos toggle label: `With photos`
- Reset action (shown when filters narrow results): `Reset filters`
- Live result counter format: `Showing {shown} of {total} 1BHKs`
- Zero-result live counter format: `0 matching 1BHKs`

## Relative date labels

Compute from the normalized ISO `posted_on` date against `2026-12-31`.
Always put the exact date in the HTML `title` attribute and `aria-label` so desktop users can hover and screen readers hear it.

- `0 days`: `Today`
- `1 day`: `1d ago`
- `2 to 6 days`: `{n}d ago`
- `7 to 29 days`: `{floor(n/7)}w ago`
- `30 to 364 days`: `{floor(n/30)}mo ago`
- `365+ days`: `{floor(n/365)}y ago`
- Unparseable date: `Date unclear`
- Tooltip (`title`) format: `Posted {MMM D, YYYY}`
- Tooltip when only month is known (e.g. `Posted: Dec `): `Posted Dec 2026 (day not listed)`
- Tooltip when unparseable: `Original date text: {raw_posted_on}`

## Listing card labels

- Type tag (subtle, consistent): `1BHK`
- Total rent format: `Rs {amount}/mo`
- Maintenance included: `Maint. incl.`
- Maintenance extra: `+Rs {amount} maint.`
- Deposit row label: `Deposit`
- Deposit unknown/placeholder (`<= Rs 100` or `0`): `Confirm`
- Area row label: `Area`
- Area missing: `Not listed`
- Furnishing row label: `Furnishing`
- Tenant row label: `Tenant`
- Tenant missing: `Not listed`
- Distance suffix (when `dist_km` exists): `{dist_km} km`
- Photo count badge: `{n} photos` (or `1 photo`)
- No-photo placeholder: `No photo on ad`
- Status pill (`verified_active`): `Deposit verified`
- Status pill (`lead_confirm_deposit`): `Confirm deposit`
- Low-rent warning note (when `total_rent < 4000`): `Low rent: check that this is not a typo or shared bed.`
- Footer external link: `Open ad on {source}`

## Native dialog photo and detail viewer

- Dialog `aria-label`: `Listing photos and details`
- Close button text: `Close`
- Previous photo button text: `Previous`
- Next photo button text: `Next`
- Photo counter format: `Photo {index} of {total}`
- Image fallback message (if a remote photo fails to load): `Photo could not load from {source}. Open the original ad to view it.`
- Detail strip labels: `Total rent`, `Deposit`, `Area`, `Furnishing`, `Tenant`, `Posted`, `Source`
- External action link in dialog: `Open original ad on {source}`

## Pagination and empty states

- Load more button format: `Show {next_batch} more ({remaining} left)`
- Empty state heading (filtered to zero): `No 1BHKs match these filters.`
- Empty state body (when `December 2026 only` is active): `Try turning off December 2026 only, raising the rent limit, or clearing your search.`
- Empty state body (general): `Try raising the rent limit, switching to All areas, or clearing your search.`
- Empty state button: `Reset filters`

## Data caveats and footer

- Caveats heading: `Before you call`
- Caveat 1: `Sharing rooms, PGs, 1RKs, 2BHKs, and 3BHK+ ads are removed from this view.`
- Caveat 2: `Rent and deposit numbers come directly from the source sites; call the owner to confirm availability and final terms.`
- Caveat 3: `Localities and distances are approximate area centres, not exact street addresses.`
- Caveat 4: `Some ads list unusually low rents or Rs 1 deposits as placeholders; check the original post before visiting.`
- Footer line: `Veedu snapshot built Dec 31, 2026 from NoBroker, OLX, Housing.com, Magicbricks, 99acres, and FindGhosla. Not a broker or listing platform.`
