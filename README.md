# Dawn Line: a hand-drawn scroll world

A little steam train rides through one full day as you scroll: dawn village, sunflower fields,
pine forest, river valley, night lake, then a tunnel back to dawn. It loops forever.
It uses the same techniques as Andrew Woan's "Mr. Panda's Psychologically Safe Portfolio"
(Blender layout, unlit cut-out drawings, KTX2 atlases, a camera path drawn in Blender, scroll-driven
progress, leapfrogging world copies), rebuilt from scratch with its own art, story and timeline.

## Open it

**Double-click `start-demo.bat`.** It starts a tiny local server and opens http://localhost:8000 in your browser.
Close the black window to stop it.

Double-clicking `site/index.html` does NOT work: browsers block a page opened as a local file from loading its
3D models and textures, so it gets stuck on the loading screen. Any local server works; the manual way is:

```
cd site
python -m http.server 8000
```

Scroll, swipe or use the arrow keys. Press **D** for a debug readout. Click the signs for a fun fact. The round map
top-left shows where the train is; click its little sign posts to ride there. No internet needed: three.js is in `site/vendor`.

## Edit the content

- Text on the cards: `CARDS` in `site/main.js`
- Text painted on the signs: the `piece('sign_...` lines in `pipeline/draw_assets.py` (then rebuild)
- Story timing (sky, clock, cargo, deer and fish windows, camera tilt): the TIMELINE block at the top of `site/main.js`
- Where things stand in the world: `pipeline/spec.py` (then rebuild)

## Rebuild the assets

```
powershell -ExecutionPolicy Bypass -File pipeline\build_all.ps1
```

It runs three steps, one at a time, at below-normal priority with at most 2 threads (about 10 minutes, under 1 GB RAM):

1. `draw_assets.py`: draws every piece (ink + watercolour, two versions each for line boil), packs atlases, writes `manifest.json`
2. `blender_build.py` (Blender 4.5 headless): builds cut-out quads, sets pivots, places everything from `spec.py`,
   draws the camera path as a Bezier curve, exports `world.glb`, `actors.glb`, `camera_path.json`, saves `pipeline/out/world.blend`
3. `compress.py` (basisu): PNG atlases to KTX2

Add `-Render` to also get Blender preview renders in `pipeline/out`. Nothing is written to C:. Temp files go to G:\CDriveOffload\tmp and Blender runs in portable mode.

## Put it online

The site is fully static: `site/` is plain HTML, JavaScript, models and textures, with no server code.
Any static host works. Serve the `site` folder as the web root:

- **GitHub Pages:** Settings > Pages > deploy from a branch, or a small Actions workflow that publishes `site/`.
- **Vercel / Netlify / Cloudflare Pages:** import the repo, no build command, output directory `site`.

`pipeline/out/` is not in git: run the build to regenerate it.

## Use your own drawings

Draw each piece in Krita as a transparent PNG (same proportions as its size in `draw_assets.py`), ideally twice
with small differences. Change that piece's draw function to paste your PNG instead, and rebuild. Or open
`pipeline/out/world.blend` in Blender, move things around by hand, and export again.

## Files

```
site/                 the website (index.html, main.js, assets/, vendor/three, fonts/)
pipeline/             the asset pipeline (art -> Blender -> KTX2)
pipeline/out/         atlases (PNG), manifest.json, world.blend (build output, not in git)
```

Tools: Blender 4.5.17 LTS (portable, G:\CDriveOffload\tools), basisu 1.16.3, three.js 0.182, Python 3.12 + Pillow + numpy,
Patrick Hand font (SIL OFL, see site/fonts/OFL.txt).
