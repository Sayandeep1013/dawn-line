# DawnLine: project memory (read this first)

A hand-drawn, scroll-driven storybook website. A little steam train (No. 7, bear conductor) and a fox
called Pip ride through one day. It loops forever: the tunnel at the end of the night leads back to dawn,
and the day counter goes up. It is an experimental site, NOT a portfolio (the user, 2026-12-11: no personal info).
The signs along the track carry greetings, small notes and fun facts, and open a card when tapped
(Good morning, Fun facts, The forest, The river, Good night). Fun facts must be true.

It started as a test build of the "Mr. Panda" technique (Andrew Woan's MIT portfolio) on 2026-12-11 and was
promoted to a real project.

## Live / repo

- Live at https://dawnline-rein.vercel.app (Vercel project `dawnline`, root directory `site`, no build step).
- Repo: github.com/Sayandeep1013/dawn-line. It is PRIVATE; the user will make it public themselves.
- Every push to `main` redeploys.
- Commits carry NO co-author line (the user's rule).
- The README is only "about + tech" with screenshots in `docs/`; keep it that way.

## Run / build

- **Run:** double-click `start-demo.bat`. It serves `site/` at http://localhost:8000. `index.html` alone does not work: `file://` blocks the 3D assets.
- **Rebuild assets:** `powershell -ExecutionPolicy Bypass -File pipeline\build_all.ps1` (add `-Render` for Blender preview PNGs).
  It runs art, then Blender, then KTX2, one process at a time, throttled. Takes a few minutes, a few hundred MB RAM.
- **Test (Claude):**
  - serve `site` on port 8765 with `python -I -m http.server`
  - drive it with Playwright: `window.__dawn.target = f` jumps to a point in the day; press D for the debug readout
  - after editing main.js, turn the browser cache off (CDP `Network.setCacheDisabled`); otherwise the old module may run
  - `window.__dawn.mats` and `window.__dawn.renderer` exist for debugging shaders (`renderer.info.programs`)
  - save screenshots to `D:\Projects\DawnLine\.shots\` and delete that folder when done
  - stop the server and close the browser at the end

## Hard rules (from the user)

- **Nothing on C:.** All files stay in this folder. Tools are in `G:\CDriveOffload\tools` (Blender 4.5.17 portable, basisu 1.16.3). Temp files go to `G:\CDriveOffload\tmp`.
- **Keep the laptop cool:** one heavy process at a time, below-normal priority, at most 2 threads, memory cap (`pipeline\run_throttled.ps1`). No npm, Vite or React builds.
- **Never publish artifacts or hosted pages** without an explicit yes.
- For big rewrites, show the options first. Small, explicit fixes can go straight in.
- Don't commit or push unless asked. The folder is not a git repo yet; suggest `git init` if history would help.

## Layout

```
start-demo.bat          one-click local server (the user's test button: keep it)
site/                   the website: index.html, main.js (engine + TIMELINE + story), assets/, vendor/three (0.182), fonts/
pipeline/draw_assets.py the "Krita" step: 3-pass ink & watercolour drawings -> atlases (+ a second "boil" version)
pipeline/spec.py        world layout (three.js coords: x = track, y = up, z = toward camera; rails at z = 0) + camera points
pipeline/blender_build.py  Blender headless: quads, pivots, contact shadows, camera Bezier, GLB export, world.blend
pipeline/compress.py    PNG -> KTX2 (basisu)
pipeline/out/           generated atlases, manifest.json, world.blend (rebuildable)
.claude/skills/handdrawn-scroll-world/  the reusable skill (SKILL.md + templates + setup scripts)
```

## Story bible (keep the code in sync: CAPTIONS / STATIONS in site/main.js)

| f (0..1 of a day) | Place | Beat | Portfolio sign |
|---|---|---|---|
| 0.00-0.05 | tunnel, dawn | title card ("Dawn Line" on day 1, "Day N" after); No. 7 comes out of the hill | |
| 0.03-0.14 | Dawn Village + station | the train runs late into town (STOP in main.js), so Pip is seen waiting on the bench; it stops and she hops aboard (BOARD .118-.138) | Good morning .13 |
| 0.20-0.40 | Sunflower fields, windmill, barn | the lantern starts drinking the sun (FILL keyframes, light motes fly into it) | Fun facts .27 |
| 0.40-0.60 | Pine forest, sunbeams | sunbeams; a deer races the train and leaps the log (DEER .44-.56) | The forest .48 |
| 0.60-0.78 | River valley, bridge, golden hour | a fish jumps (FISH .635-.7); sunset, the lantern is full | The river .73 |
| 0.78-0.85 | Lantern Lake, night | the lighthouse is dark, a sailboat is lost | |
| 0.848-0.875 | | Pip lifts the lantern; the spark flies to the lighthouse (SPARK); it wakes (LIT) | |
| 0.876-0.935 | | the beam sweeps, the boat comes home to the dock (BOAT) | Good night .9125 |
| 0.945-1.00 | tunnel | "That was day N. The train runs again at dawn." Day counter +1 | |

## Status log

- 2026-12-11 v1: the full pipeline works. Art generated in Python, layout in Blender, KTX2, infinite loop,
  day/night, deer and fish set pieces, clickable signs, phone layout. 144 fps, about 60-90 draw calls.
- 2026-12-11 v2: done and tested (Playwright, every beat + the loop seam). 110-125 fps, 48-72 draw calls.
  - three-pass art engine in `pipeline/paint.py` (wash -> form -> detail), all pieces redrawn
  - the story: Pip, lantern fill + motes, station stop, spark, lit lighthouse, boat homecoming, captions, Day N
  - statics merged per material (bake() in main.js), plants sway in the vertex shader, contact shadows, sunbeams
  - backdrop panels taper at both ends and overlap (no hard vertical cuts)
- 2026-12-11 v3 (done and tested, 101-144 fps, 51-77 draw calls; build peaks ~0.9 GB RAM, ~10 min): the art pass ("it looks AI") and the tunnel, after user feedback.
  - Brush engine `pipeline/paint.py`, rewritten around the art direction rules below.
  - 13 kinds of repeated plants get 2-3 hand variants each, plus a random lean per copy.
  - Foreground pieces are drawn 1.4x sharper; the far backdrops get less detail.
  - The train, village and sky atlases use UASTC (no ETC1S smear). Textures total about 8.8 MB.
  - Cut-out edges are smoothed with alphaToCoverage (MSAA); every texture gets anisotropic filtering.
  - Idle motion slowed down (the user found it dizzying):
    - line boil runs at 2.5/s when still, 4/s while riding
    - both boil versions share all paint, so only the ink moves
    - plant sway and lantern flicker are slower
  - Tunnel: see "Tunnel design" below.

## Art direction (the user's feedback: "the shapes, angles, grass look AI, not like real art")

Why it looked machine-made, and the rule that fixes each cause (all built into paint.py):

1. **Even, confetti-like marks.**
   - Rule: marks gather on the shadow side, along edges and in clusters; lit areas stay quiet.
   - Code: `Pad._place`, and `tex(..., bias=)`.
2. **Ruler strokes of one width.**
   - Rule: every mark is a tapered, curved stroke (`taper`, `qcurve`); grass comes in fanned tufts.
3. **Airbrush gradients (the clay or 3D-render look).**
   - Rule: 2-3 flat glazes with wandering wet edges and pigment pooling.
   - Round forms get crescent shadows; flat planes get a lighter glaze.
4. **Perfect geometry, with per-vertex jitter on top.**
   - Rule: each drawing gets its own lean and warp (`Pad.P`).
   - Lines drift slowly (`_drift`).
   - Straight-edged shapes are inked edge by edge, overshooting the corners, sometimes with a gap (`_edges`).
5. **Copy-pasted repeats.**
   - Rule: `variants()` in draw_assets.py, plus `VARIED`/`LEAN` in spec.py.
6. **The same detail everywhere.**
   - Rule: `Pad.detail` (backdrops .35).
   - Backdrop panels taper at both ends and overlap.
7. **Display mush.**
   - Rule: HIRES 1.4, UASTC for the hero atlases, alphaToCoverage, anisotropy.

The ground tile is painted the same way: calm wash, flat patches, tufts only in drifts, flowers in small groups.

## Tunnel design (the loop seam; the user flagged it as incoherent)

- **The pieces:**
  - The hill (`hill_tunnel`) stands in front of the track at z +.17 (just past Pip's lantern at .13), with two arch mouths (PORTALS).
  - The train drives in BETWEEN the layers of a mouth (the user, 2026-12-11: "one pillar in front of the train, one behind"):
    each mouth's outer pillar is the far side of the portal. It is cut out of the hill painting (`jamb_cut` in draw_assets.py) into
    `tunnel_jamb_l` / `tunnel_jamb_r`, which stand behind the far rail at z -.24. The inner pillar, the arch and the hill stay in front.
    - The cut runs up the pillar's inner edge, round the arch and out along the joint between arch stones 2 and 3, above the chimney (2.5).
    - Both are painted from the same canvas (same seed, `Pad.cut`), so the paint matches; the jamb reaches .09 under the front piece, so parallax never opens a gap.
  - `tunnel_dark` stands behind the track at z -.3. It shows the tunnel barrel receding: stone rings that step inward and darken to black.
  - Each dark panel is arch-shaped, .45 bigger than its opening and smaller than the stone face (front piece and jamb). So with camera parallax its edge never shows, either through the opening or around the hill. (Before: a 12-wide rectangle whose corners stuck out past the hill, and which slid against the arches.)
  - The layers are kept close in z so parallax between them stays small.
- **The darkening:** whatever passes under a mouth fades to near black inside (`tunnelShade` in main.js). This covers the train, Pip, the rails and the ground.
  - The hill centre is at every multiple of L.
  - Lit at |dx| 5.6, dark at 3.4.
  - Only the headlamp glow shows inside.
- **Nothing changes in view:** state changes happen only while hidden in the solid middle (|dx| < 3.1).
  - Pip goes back to tomorrow's bench at f .975.
  - Wagon 1 swaps its cargo at f .98, wagon 2 at f 0.
  - No smoke puffs are spawned inside the hill.

## Things that must sit ON other things (the user: "elements are there but not attached in the proper places")

- A part that sits on another shape is built from that shape's own points with `exact=True` (no wobble, no off-register fill). Example: snow caps on `d_mountains` are cut from the ridge line, and the ridge ink is drawn last over the joint.
- Pieces with attached parts (glows, wheels, pivots, holes, characters) are in NOWARP. Houses keep their hand lean, so `warped_windows()` moves each window glow through the house's own warp. It was off by up to .05.

## Lettering (the user: "no backgrounds behind the lines; headings like the hand-made 'ABOUT ME' label")

- Nothing is boxed. `letter()` in main.js draws every word on the page as SVG, with two styles:
  - **bubble:** headings and big words: the title card, the loader title, the card titles. The letters are fattened, outlined twice (ink, paper gap, ink), tilted and bobbing, and coloured per letter or per word.
  - **hand:** sentences (story captions, the hint, the place name): ink handwriting with a thin paper edge.
- The sign headings in the world use the same brush: `Pad.bubble` in paint.py.
- The shared SVG filter `#wob` wobbles the lettering. Its seed boils with the drawings.
- Reference: the "about me" page of the inspiration site (rahigupta.vercel.app): handwriting straight on the page, plus a hollow multi-colour "ABOUT ME" label.

## Minimap (top-left, replaced the bottom rail)

- `d_minimap` paints the whole loop as a round storybook map (`assets/minimap.png`), with the track as a ring.
  - f = 0 is at the top and runs clockwise. Every area sits at its own f.
- `mm_train.png` (cut from the engine) rides the ring and flips so it is always upright.
- The stops are invisible buttons over the painted sign posts; hover shows the name.
- The clock and day are in the paper roundel in the middle. The map dims at night.
- Keep `MAP` in draw_assets.py and `MINIMAP` in main.js in sync.
- The map fades (class `behind`) while any sign's screen box passes under it, so it never hides a sign.

## Checks that caught real bugs (run them after art changes)

- **Clipping scan:** draw every piece and list any with opaque pixels on the top, left or right edge of its pad. This found the cargo sunflowers' heads cut off (the pad was 1.0 tall, the heads reach 1.1). Some pieces touch the edge on purpose: hill sides, ground-level bands, couplers.
- **Bridge:** the river is a flat decal at y .015. The bridge has its own deck (flat, y .025), a front beam with piles, and railings front and back. The rails strip sits above both (y .035).

## Ideas not done yet

- sound (wind, chuff, a bell at stations; start muted)
- the user's own hand-drawn art: swap a `d_*` function for a PNG from Krita
- deploy (ask first)
