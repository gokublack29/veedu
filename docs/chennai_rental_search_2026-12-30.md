# Chennai rental search, 30 Dec 2026

This file records one rental search run from website discovery to live-page verification.
It covers the sites found, the requirements used for filtering, the scrape method, and the listings that were still active when the pages were scraped.
Treat the results as a snapshot of 30 Dec 2026.
Listings on these portals go inactive within days, so a listing marked active here may already be gone.

## Requirements

- Localities: Guindy, Adambakkam, Velachery, Virugambakkam, and Saligramam.
- The spellings "virugumbakkam" and "saligram" were normalised to Virugambakkam and Saligramam, which are the names used on the listing sites.
- Rent: ₹15,000 per month maximum.
- Advance: security deposit of ₹50,000 maximum, using the deposit figure stated on the listing page.
- Tenant type: bachelor.
- Listings marked Family only were excluded even when the rent and deposit passed.
- Preferred tenant values accepted during filtering were Bachelor, Bachelor Male, Male, Anyone, All, Family/Bachelor, and Bachelors/Family.
- BHK was not specified in the requirements.
- The search concentrated on 1BHK and 1RK listings because 2BHK results at this rent usually had no stated deposit to check against the advance limit.
- Maintenance was checked where the listing stated it.
- A listing passed on rent only when the rent plus any stated maintenance was ₹15,000 or less, or when the listing said maintenance was included.

## Method

### Find the rental websites first

The first step was a broad web search for Chennai rental listing websites.
That search ran through agent-reach on its web channel.
The web channel returned a `RATE_LIMITED` error because the Exa free limit had been reached.
The error hint said to use the built-in web search instead, so the remaining discovery used built-in web search.
The OLX dataset already in this repo (`data/chennai_rent.csv`, captured 14 Dec 2026) was not used in this run.

Sites found in the discovery round, grouped by type:

- Large portals: Magicbricks, 99acres, Housing.com, Commonfloor, PropTiger, Square Yards, RealEstateIndia, PropertyWala, and Makaan.
- Owner and classifieds sites: NoBroker, OLX India, QuikrHomes, and Sulekha Properties.
- Chennai-focused smaller sites: ChennaiRents (`chennairents.in`), NestRiqo (`nestriqo.com`), HexaHome (`hexahome.in`), MyRentIt (`myrentitapp.com`), and Gmore (`gmore.app`).

### Search by locality and filter

Agent-reach was tried again for the locality search and was still paused.
Its hint at that point said to wait 2,674 seconds before retrying the channel.
The channel was not retried in a loop.
Built-in web search was used for the locality round instead.

Searches ran per locality, for example "Velachery Chennai 1BHK flat rent 15000 bachelor no brokerage".
Site-restricted searches also ran against `nobroker.in` and `olx.in`.
Each result was checked against the requirements using three figures from the listing page itself: rent, stated deposit, and preferred tenant.
Search snippets were treated as leads only, because they lag the live page.

One ambiguous listing was excluded at this stage.
A Velachery flat at ₹14,000 with a ₹25,000 deposit had Bachelor in its preferred tenant field.
Its description text said "ladies preferred 3 persons preferred", so it was left out rather than assumed bachelor-friendly.

The filter produced a shortlist of 10 NoBroker listings.
Five were the best match per locality at search time.
Five more were backups that also passed all three filters on their listing pages.

| Slug | Locality | Rent at search time | Deposit at search time |
| --- | --- | --- | --- |
| 01-guindy | Guindy | ₹13,000 + ₹1,000 maintenance | ₹45,000 |
| 02-adambakkam | Adambakkam | ₹15,000 | ₹45,000 |
| 03-velachery-amudha | Velachery | ₹10,000 | ₹50,000 |
| 04-saligramam-mathiazhagan | Saligramam | ₹10,000 | ₹50,000 |
| 05-virugambakkam-vasantham | Virugambakkam | ₹13,000 + ₹500 maintenance | ₹50,000 |
| 06-velachery-indira | Velachery | ₹8,500 | ₹30,000 |
| 07-saligramam-sankara | Saligramam | ₹15,000 | ₹50,000 |
| 08-virugambakkam-8500 | Virugambakkam | ₹8,500 | ₹25,500 |
| 09-velachery-ags-1rk | Velachery | ₹13,000 | ₹39,000 |
| 10-saligramam-sooriya | Saligramam | ₹10,000 | ₹10,000 stated |

### Verify live pages with two scrapers

Search results alone were not trusted for availability.
All 10 shortlisted pages were then scraped live with blood-browser and with ego-browser.
The two passes were compared on active status and photo count.

The blood-browser pass ran one `eval` command per listing.
The script in the page returned the document title, the URL, an inactive flag, property image URLs, the og:image value, and the first 1,800 characters of page text.
Images were filtered to `images.nobroker.in/images/` so logos, icons, and map tiles were dropped.

```bash
blood-browser eval --script 'JSON.stringify({title:document.title,url:location.href,inactive:/inactive/i.test(document.title)||/Property Inactive|has been\s+Inactive/i.test(document.body.innerText),imgs:[...document.images].map(i=>i.currentSrc||i.src).filter(s=>s.includes("images.nobroker.in/images/")),og:(document.querySelector("meta[property=\"og:image\"]")||{}).content||"",head:document.body.innerText.slice(0,1800)})' "https://www.nobroker.in/property/<listing>/detail" --timeout 90000
```

Blood-browser wrote the 10 results back to back with no newline between records.
A small Python parser read the file as a stream of JSON values with `json.JSONDecoder().raw_decode` and handled the extra string encoding from `JSON.stringify`.
Rent, deposit, preferred tenant, possession, and posted date were read from the page text, noting that NoBroker puts each value before its label line in `innerText` order.
A rented-out marker was added to the inactive check because one listing said "Property rented out" without the word inactive.

The ego-browser pass opened the same 10 URLs in one task space on a single page, one after another.
Per listing it waited for document images to load, evaluated the same fields in the page, and saved a viewport screenshot to `ego/<slug>.png`.
The task space was closed with `task.finish({ keep: [] })` after the last page.

Property photos were downloaded from the executed image URLs with a Python standard-library script using `urllib`.
Each listing folder under `images/<slug>/` holds the listed photos as `photo-01.jpg` and so on.
A `cover-large.jpg` was also saved where the og:image pointed at a NoBroker property image.

No login was done in either pass.
No owner details were requested and no message was sent to any seller.

Scrape outputs were written to `C:/Users/rjaya/AppData/Local/Temp/opencode/chennai-rentals-20261230/` at run time.
That folder holds `blood-summary.md` and `blood-summary.json` from the blood-browser pass, `ego-summary.json` from the ego-browser pass, one combined `index.md`, 10 screenshots under `ego/`, and 29 downloaded images under `images/`.

## Findings

Blood-browser and ego-browser agreed on all 10 listings.
Both tools gave the same active or inactive status and the same photo count on every page.

Six listings were still active at scrape time.
Four were inactive or rented out.

### Still active on 30 Dec 2026

| Slug | Area | Rent | Deposit | Size and furnishing | Tenant and possession | Posted | Photos |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 02-adambakkam | Parthasarathy Nagar, near Sarathy Nursing Home | ₹15,000, maintenance included | ₹45,000 | 400 sqft, unfurnished | Anyone, immediately | 21 Dec 2026 | 3 |
| 04-saligramam-mathiazhagan | Mathiazhagan Nagar, near CSI Church of The Holy Spirit | ₹10,000, included | ₹50,000 | 550 sqft, unfurnished | Male, immediately | 16 Dec 2026 | 3 |
| 07-saligramam-sankara | Near Sankara Narayanan Temple | ₹15,000, included | ₹50,000 | 500 sqft, semi-furnished | Anyone, immediately | 10 Dec 2026 | 1 |
| 08-virugambakkam-8500 | Gandhi Nagar, near Sri Muthumariamman Temple | ₹8,500, included | ₹25,500 | 400 sqft, semi-furnished | Male, possession 19 Jan 2027 | 24 Dec 2026 | 3 |
| 09-velachery-ags-1rk | AGS Colony | ₹13,000, included | ₹39,000 | 180 sqft 1RK, fully furnished | Bachelor, immediately | 22 Dec 2026 | 3 |
| 10-saligramam-sooriya | Near Sooriya Hospital | ₹10,000, included | ₹10,000 stated | 420 sqft, unfurnished | Family/Bachelor, immediately | 21 Dec 2026 | 1 |

### Inactive or rented out on 30 Dec 2026

| Slug | Area | Rent | Deposit | Size and furnishing | Tenant and possession | Posted | Photos | Live status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01-guindy | Narasingapuram 1st Street, Guindy | ₹13,000 + ₹1,000 maintenance | ₹45,000 | 450 sqft, unfurnished | Anyone, immediately | 20 Dec 2026 | 3 | Inactive |
| 03-velachery-amudha | Amudha Enclave, Velachery | ₹10,000, included | ₹50,000 | 600 sqft, semi-furnished | Bachelor, immediately | 26 Dec 2026 | 1 | Inactive |
| 05-virugambakkam-vasantham | Vasantham Apartment, Virugambakkam | ₹13,000 + ₹500 maintenance | ₹50,000 | 400 sqft, unfurnished | Anyone, immediately | 28 Dec 2026 | 2 | Inactive |
| 06-velachery-indira | Indira Gandhi Nagar, Velachery | ₹8,500, included | ₹30,000 | 350 sqft, unfurnished | Anyone, immediately | 27 Dec 2026 | 0 | Rented out |

### Coverage by locality after verification

- Guindy has no active listing left from the shortlist.
- Adambakkam has one active listing, at the top of the rent limit.
- Velachery has one active listing, a 180 sqft 1RK, because both shortlisted 1BHK options were inactive or rented out.
- Virugambakkam has one active listing, with possession only from 19 Jan 2027.
- Saligramam has three active listings, including the two cheapest ₹10,000 rents in the set.

## Caveats

Search snippets lag the live pages by days.
The Velachery Amudha Enclave listing was posted on 26 Dec 2026 and was already inactive by 30 Dec.
The Virugambakkam Vasantham Apartment listing was posted on 28 Dec 2026 and was also inactive by 30 Dec.
Availability from search results should therefore be rechecked on the listing page before planning a visit.

Photo counts in this file are the property images loaded in the page DOM at scrape time.
Gallery counters on some pages, such as "+4" on the Saligramam Mathiazhagan listing, suggest those galleries may hold more photos than were loaded.
The Velachery Indira Gandhi Nagar listing had no property photos loaded and showed a request-photos prompt instead.

The ₹10,000 deposit on 10-saligramam-sooriya equals one month of rent, while the other active listings ask between ₹25,500 and ₹50,000.
That figure needs confirming with the owner before it is relied on.

Rent and deposit figures are the asking figures displayed on the listing pages at scrape time.
Brokerage, final deposit, and move-in date still need confirming with the owner.
No advance should be paid before a visit and a written agreement.
