# Design system specification for verified_rentals.html

This file locks the visual tokens, typography, layout structure, motion rules, and component specs for `verified_rentals.html`.
It extends Veedu's existing warm stone and terracotta heritage into a calm, scannable utility layout built for desktop comparison and one-handed phone use.

## Design principles

- Left-aligned editorial utility layout: no centered hero banner, no generic 3-column marketing grid, no floating glassmorphism cards, no neon glows, no decorative emojis.
- Single accent discipline: terracotta is the only brand accent across interactive chips, active toggles, primary links, and recommendation markers.
- Data first: rent, relative posting date, photo quality, and deposit status read faster than source chrome.
- Mobile parity: every filter and card works cleanly at 360px wide without horizontal scroll or cramped tap targets.

## Color tokens

Base surfaces use warm stone neutrals.
No pure `#000000` is used anywhere in the interface.
Accent saturation stays strictly below 80% in both modes (`#a94a16` is 77.0%, `#e07b42` is 71.8%).

### Light mode (default)

```css
:root {
  --bg: #f4efe3;
  --surface: #fbf8f1;
  --surface-alt: #ece5d6;
  --ink: #26221c;
  --muted: #5c5448;
  --line: #d8ceba;
  --accent: #a94a16;
  --accent-hover: #8e3d11;
  --accent-soft: #f5e6dc;
  --accent-ink: #ffffff;
  --ok-bg: #e6f0e4;
  --ok-ink: #214d1f;
  --warn-bg: #f7ecd8;
  --warn-ink: #734608;
  --scrim: rgba(21, 18, 14, 0.78);
}
```

### Dark mode (`prefers-color-scheme: dark`)

```css
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #15120e;
    --surface: #1f1b15;
    --surface-alt: #2a241c;
    --ink: #f1e9db;
    --muted: #b5aa98;
    --line: #3a3228;
    --accent: #e07b42;
    --accent-hover: #ea925f;
    --accent-soft: #342218;
    --accent-ink: #15120e;
    --ok-bg: #1c311b;
    --ok-ink: #9bd697;
    --warn-bg: #362813;
    --warn-ink: #f0c075;
    --scrim: rgba(21, 18, 14, 0.88);
  }
}
```

### Verified WCAG AA contrast ratios

| Pair | Light mode | Dark mode | Requirement |
| --- | --- | --- | --- |
| `--ink` on `--bg` | 13.78:1 | 15.49:1 | 4.5:1 |
| `--ink` on `--surface` | 14.91:1 | 14.21:1 | 4.5:1 |
| `--muted` on `--bg` | 6.50:1 | 8.15:1 | 4.5:1 |
| `--muted` on `--surface` | 7.03:1 | 7.48:1 | 4.5:1 |
| `--accent` on `--bg` | 4.98:1 | 6.30:1 | 4.5:1 |
| `--accent` on `--surface` | 5.38:1 | 5.78:1 | 4.5:1 |
| `--accent` on `--accent-soft` | 4.69:1 | 5.10:1 | 4.5:1 |
| `--accent-ink` on `--accent` | 5.71:1 | 6.30:1 | 4.5:1 |
| `--ok-ink` on `--ok-bg` | 8.36:1 | 8.28:1 | 4.5:1 |
| `--warn-ink` on `--warn-bg` | 6.88:1 | 8.51:1 | 4.5:1 |

## Typography

Do not use `Inter` or generic system defaults for display text.
Load `Fraunces` (optical serif) and `Instrument Sans` (grotesk utility sans) plus `JetBrains Mono` (tabular metadata) from Google Fonts with `display=swap`, and keep graceful system fallbacks so the standalone file remains readable offline.

```css
--font-display: "Fraunces", "Iowan Old Style", Georgia, serif;
--font-sans: "Instrument Sans", "Segoe UI", system-ui, sans-serif;
--font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;
```

### Type scale

- Page title (`h1`): `clamp(1.65rem, 2.6vw, 2.15rem)`, weight `600`, line-height `1.12`, tracking `-0.02em`, `--font-display`.
- Section heading (`h2`): `1.2rem`, weight `600`, line-height `1.25`, tracking `-0.01em`, `--font-display`.
- Card rent figure: `1.25rem`, weight `700`, line-height `1.15`, `font-variant-numeric: tabular-nums`, `--font-display`.
- Card title (`h3`): `0.95rem`, weight `600`, line-height `1.3`, `--font-sans`.
- Body and control labels: `0.875rem` (14px), line-height `1.45`, `--font-sans`.
- Inputs and `<select>` on mobile (`max-width: 767px`): minimum `1rem` (16px) to prevent iOS auto-zoom.
- Relative date, sqft, distance, source tag: `0.75rem` (12px), weight `500`, `font-variant-numeric: tabular-nums`, `--font-mono`.

## Spacing, radius, and borders

Use a 4px base rhythm and crisp 1px borders instead of heavy drop shadows.

- Spacing tokens: `--space-1: 4px`, `--space-2: 8px`, `--space-3: 12px`, `--space-4: 16px`, `--space-5: 24px`, `--space-6: 32px`, `--space-7: 48px`.
- Container max-width: `1320px`, horizontal padding `16px` on mobile and `24px` on desktop (`>= 768px`).
- Border radius: cards `10px`, inputs/selects `8px`, pills/chips `999px`, thumbnails `6px`, dialog `12px`.
- Elevation: flat surfaces separated by `1px solid var(--line)`; use a subtle border shift on hover instead of shadows.
- Minimum tap target: `44px` height on mobile controls (or expand visually compact chips with `position: relative` and a `::after` hit area).

## Layout structure

1. Compact left-aligned header (`padding: 20px 0 14px`, bottom border `1px solid var(--line)`).
   Left block holds `h1` and the single-line summary count; right side holds the `Open full OLX map` text link.
   Stacks cleanly on narrow viewports.
2. Curated recommended shortlist strip (`Shortlisted picks`), rendered directly above the filter bar when active or right below the header.
   On desktop, use an asymmetric editorial strip: one lead recommended card spans wider or uses a horizontal photo-left split on the first row, followed by a scrollable or 2-to-4 compact card row (`grid-auto-flow: column` horizontal snap rail on mobile with `scroll-snap-type: x mandatory`, `grid-template-columns: repeat(auto-fit, minmax(260px, 1fr))` on desktop).
   Do not use a centered 3-column equal card marketing grid.
3. Sticky filter bar (`position: sticky; top: 0; background: var(--bg); z-index: 20; border-bottom: 1px solid var(--line)`).
   Row 1: primary `December 2026 only` toggle button (highlighted in `--accent` when active), scope chips, locality chips, and live result count right-aligned on desktop.
   Row 2: compact native `<select>` dropdowns (source, deposit status, max rent, furnishing, sort), search input, `With photos` toggle, and `Reset filters` button (visible only when a filter differs from default).
   On mobile (`< 768px`), chip groups scroll horizontally on a single line (`overflow-x: auto; scrollbar-width: none`) instead of wrapping into 5 tall rows.
4. Main listing grid (`main#grid`).
   Single column on mobile (`grid-template-columns: 1fr`), responsive fluid columns on tablet/desktop (`grid-template-columns: repeat(auto-fill, minmax(300px, 1fr))`), gap `16px`.
   First visible listing image uses `fetchpriority="high"` and `loading="eager"`; remaining cards use `loading="lazy"` and `decoding="async"`.
5. Caveats and footer band.
   Left-aligned 2-column reading list (`max-width: 72ch`) separated by a top hairline border.

## Component specifications

### 1. Compact header
- Displays title, exact 1BHK summary count, snapshot date, and single link back to `chennai_rent_map.html`.
- No hero illustration, no CTA button stack, no background gradient.

### 2. Filter bar
- `December 2026 only` is styled as a primary pill toggle (`aria-pressed="true"` by default), using `--accent` fill and `--accent-ink` text when active.
- Secondary chips use `--surface` fill with `1px solid var(--line)`, switching to `--accent-soft` fill and `--accent` border/text when active (keeping visual hierarchy below the December toggle).
- Normalize inconsistent furnishing values in UI filtering (`Semi-furnished`, `Semi-Furnished`, `Semi Furnished` map to `Semi-furnished`; `Furnished`, `Fully furnished`, `Fully Furnished` map to `Furnished`; `Unfurnished`, `Un Furnished` map to `Unfurnished`).
- Result counter uses `aria-live="polite"`.

### 3. Recommended shortlist strip
- Bounded by a subtle `1px solid var(--line)` top and bottom rule and a slight surface shift (`--surface-alt` tinted softly behind the strip or crisp bordered cards on `--bg`).
- Each pick shows: cover photo (`aspect-ratio: 16 / 10`), `Recommended` pill (`--accent` fill, `--accent-ink` text), relative date pill, total rent, locality + distance, concise honest note (strengths and trade-offs from photo inspection), `View photos` button, and `Open ad` link.
- Clicking `View photos` opens the same native `<dialog>` viewer used by main listing cards.

### 4. 1BHK listing card
- Surface: `--surface`, border `1px solid var(--line)`, radius `10px`, vertical flex column (`height: 100%` so footer links align across rows).
- Photo container: fixed `aspect-ratio: 16 / 10` to prevent CLS, background `--surface-alt`, `object-fit: cover`.
  - Top-left: deposit status pill (`Deposit verified` in `--ok-bg`/`--ok-ink` or `Confirm deposit` in `--warn-bg`/`--warn-ink`).
  - Top-right: relative date pill (`Today`, `1d ago`, `3d ago`, `2w ago`) with high-contrast scrim (`background: var(--scrim); color: #f1e9db`) and exact date in `title`.
  - Bottom-right: photo count badge (when `images.length > 0`) in `--font-mono`.
  - Empty photo state: clean warm-stone block displaying `No photo on ad` in `--muted`.
- Optional thumbnail strip: up to 5 tiny `48px x 32px` thumbs below the cover photo on cards with multiple images; clicking swaps the cover preview or opens the dialog at that index.
- Content hierarchy inside `.card-body` (`padding: 12px 14px 14px`, `gap: 8px`):
  1. Price row: total rent (`Rs 9,500/mo`) in `--font-display` bold on the left, maintenance note (`Maint. incl.` or `+Rs 500 maint.`) right below or inline muted, and compact `1BHK` label on the right.
  2. Title (`h3`): max 2 lines (`-webkit-line-clamp: 2`).
  3. Compact 2x2 fact grid: `Deposit`, `Area`, `Furnishing`, `Tenant`.
  4. Optional caveat note (for low-rent warnings) in `--warn-ink` on `--warn-bg`, `padding: 6px 8px`, radius `6px`.
  5. Footer row separated by `1px solid var(--line)`: locality + distance on the left (`Velachery - 0.8 km`), `Open ad on {source}` link on the right.

### 5. Native `<dialog>` photo and detail viewer
- Use native HTML `<dialog>` opened with `.showModal()`, closed with `Escape`, backdrop click, or the `Close` button.
- No external modal libraries.
- Max width `min(96vw, 1040px)`, max height `92dvh`, surface `--surface`, border `1px solid var(--line)`, backdrop `rgba(21, 18, 14, 0.82)`.
- Layout: large photo stage (`max-height: 62dvh`, `object-fit: contain`, `--surface-alt` background) with `Previous` / photo counter / `Next` controls below, followed by a clean detail strip (title, total rent, deposit, area, furnishing, tenant, exact posted date, source link).
- Set `overscroll-behavior: contain` on the dialog and support left/right arrow keys for stepping through photos.
- Provide a clear fallback message if a remote photo URL fails to load (`onerror`).

## Motion and mobile-native baseline

Keep motion purposeful, restrained, and under 300ms.
Do not animate filtering swaps on high-frequency data lists, and do not add decorative scroll fade-ins.

```css
:root {
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
}

html {
  -webkit-tap-highlight-color: transparent;
}

button, a, [role="button"] {
  touch-action: manipulation;
}

button, [role="button"] {
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
}

button,
.chip,
.card-link {
  transition: transform 150ms var(--ease-out),
              color 160ms var(--ease-out),
              background-color 160ms var(--ease-out),
              border-color 160ms var(--ease-out);
}

button:active,
.chip:active {
  transform: scale(0.97);
}

@media (hover: hover) and (pointer: fine) {
  .card:hover {
    border-color: var(--accent);
  }
  .chip:hover:not(.active) {
    border-color: var(--muted);
  }
  .nav-link:hover,
  .card-footer a:hover {
    color: var(--accent-hover);
    text-decoration: underline;
  }
}

dialog[open] {
  animation: dialog-in 200ms var(--ease-out);
}

@keyframes dialog-in {
  from {
    opacity: 0;
    transform: scale(0.96);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

@media (prefers-reduced-motion: reduce) {
  html {
    scroll-behavior: auto !important;
  }
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-property: color, background-color, border-color, opacity, fill, stroke !important;
    transition-duration: 150ms !important;
  }
}
```
