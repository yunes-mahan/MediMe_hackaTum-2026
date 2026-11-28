---
name: bento-component-board
description: Build or restyle an animated bento grid of interactive UI components (toggles, counters, players, palettes, pricing, uploads…) in any visual style, keeping buttons, spacing and motion cohesive while each card keeps an on-brand mini identity. Use when asked for a component showcase, bento board, UI collage for social video, or a new "board"/style variant of one.
---

# Bento component board

A board is a fixed-size artboard (e.g. 1600×1200) holding 6–9 independent component cards. Each card is a tiny product with its own mini-brand, but all cards share one *system* so the board reads as one family.

## 1. Pick the style direction first (write it down in 3 lines)
- **Surface language**: e.g. tactile (inner glow, raised keys, deep soft shadows) vs modern (1px hairline + one soft drop, flat fills) vs glass, brutalist, editorial.
- **Shape scale**: one card radius (22–30px), one control radius family (pill or 12–18px), one hairline weight.
- **Type**: one display + one sans + one mono for eyebrows/numbers. Never Inter/Poppins by default.

## 2. Shared system (identical on every card)
Define once as tokens in the global CSS and reuse:
- Card shadow token (`--shadow-tile` or a `hair` constant) — every card uses the same one.
- Eyebrow label: mono, uppercase, 11–13px, tracked, accent-colored, top-left at the same inset (24–32px).
- Primary button: same height (44–58px), same radius, same press response (scale/translate from `bump(since)`).
- Focus ring utility on every interactive element; real roles (`switch`, `radio`, `spinbutton`, `listbox`).
- Tabular numerals for anything that counts.

## 3. Per-card mini-brand (what varies)
- One surface color + one accent + one ink, defined as tokens (`--m-forest`, `--m-mint`…). Max 1 accent per card.
- The palette must fit what the component *is*: fitness ring → green/mint, 2FA → night/signal lime, pricing → warm sand/clay, uploads → teal, music → album-derived glow.
- Alternate dark and light cards in a checkerboard-ish rhythm; never two dark cards adjacent in a row.
- Copy is short and in-character (brand name/eyebrow + one human line).

## 4. Layout rules
- Fixed grid with explicit x/y/w/h. Margins equal left/right (≈96px). Gap constant (28px).
- Every card in a row shares the same top AND bottom edge. Header above row 1, footer below the last row, nothing overlaps the footer.
- Content anchors: eyebrow at top, primary action pinned to bottom (`mt-auto`) so bottoms align visually.

## 5. Motion (deterministic, loopable)
- All animation is a function of shared time `t` — scripted events + spring sampling (`useControl(events, init)`, `c.n(map, SPR.x)`, `bump(c.since)`). No free-running CSS/Framer animations.
- Each card tells a micro story of real state changes (type → select → confirm; fill → celebrate → reset), staggered so 2–3 cards move at once.
- The last event must return state to `init` before the loop length so the loop is seamless.
- User interaction takes over from the demo (`c.set`); keyboard works too.
- Support `?capture=1` (chrome hidden, uniform fit), `?t=seconds` (paused frame), reduced motion starts paused.

## 6. Adding a new board variant
- New widgets file per board; reuse `Tile`, clock and tokens. Same artboard size, header and footer.
- Add a board switch outside the artboard plus a `?board=<name>` query param so capture/export works.
- Restart the loop when switching.

## 7. Verify
Screenshot `?capture=1&board=<name>&t=` at 3+ times; check row tops/bottoms align, no overlaps with header/footer, every card visibly changed state between frames, and no console errors.
