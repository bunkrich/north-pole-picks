# Sweater Weather (design prototype source)

A design exploration for North Pole Picks from Dec 11, 2026: the site as a box of Christmas fabrics with 3D clay toys on top. **This is not the live site and nothing here is used by the build.** `npp/`, `site/` and Netlify do not read this folder.

Status: exploration only. Brent liked the direction; no decision has been made to build it for real.

## What is here

| File | What it is |
| --- | --- |
| `style.css` | The whole design system: colors, three "sweaters" (evergreen, cranberry, cream), embroidered headings, sewn labels, score patches, buttons, cloth motion. |
| `app.js` | The prototype's pages (home, browse with search and filters, movie, lists, new, Wrapped preview, design system page). |
| `shell.html` | Page shell: header, dock, footer with the TMDB / JustWatch / Wikidata credits, the SVG ripple filter. |
| `fabrics.js` → `fabrics.json` | Draws the 14 fabrics in code as tiny repeating SVG or gradient tiles (knit, cable, Fair Isle, tartans, buffalo plaid, gingham, quilting, corduroy, velvet, burlap, herringbone, sherpa, felt). No photos. |
| `knittest.js` → `knit-variants.json` | The knit stitch tile experiments. Variant B is the one in use. |
| `render/models.js`, `render/index.html`, `render.js` | The 21 toys as three.js models built from simple shapes, and the script that renders them to transparent pictures in headless Chromium. |
| `obj/*.webp`, `obj/meta.json` | The rendered toys (about 338 KB for all 21). Original work, made for this project. |
| `build.py` | Puts everything into one self-contained `dist/index.html`. |
| `flow.js`, `sw.js`, `rm.js`, `breeze.js` | Checks: click-through walkthrough, screenshots at phone / iPad / desktop sizes, reduced-motion check, ripple check. |
| `snapshot/` | The two scripts that built the prototype's data from saved copies of public northpolepicks.com pages. Kept for reference; they expect saved pages that are not in this repo. |

## What is deliberately not here

`data.json`, the snapshot of 90 real movies the prototype shows. It is licensed catalog data (TMDB / JustWatch), so it stays out of this public repo like the files in `data/`. It is gitignored. Without it `build.py` stops.

## Rebuild

```bash
npm install            # three.js, only needed to re-render toys
node render.js         # optional: re-render all toys (or: node render.js santa gift)
node fabrics.js        # optional: regenerate the fabric tiles
python3 build.py       # needs data.json in this folder
node flow.js           # walkthrough, should print errors: []
node rm.js             # reduced motion, should report 0 running animations
```

`data.json` has the shape `{movies, order, cat}`. The quickest way to get one is to copy the contents of `<script id="data">` out of a published copy of the prototype.

## Known gaps

- Never tested on a real iPhone. The hero ripple (an animated SVG filter) is the part most likely to be heavy there.
- Never tested with real posters; the prototype falls back to fabric title plates.
- Color contrast, screen readers and Lighthouse are not measured.
- The prototype puts the Picks Score on cards. The live site shows the TMDB star rating on cards (decided Dec 7, 2026). That is an open question, not a decision.
