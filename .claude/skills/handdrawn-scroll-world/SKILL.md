---
name: handdrawn-scroll-world
description: Build a hand-drawn, scroll-driven 3D world website that loops forever (the "Mr. Panda" / papercraft portfolio style) - drawings as cut-outs in three.js, laid out in Blender, KTX2 textures, a camera path, a story timeline, scroll-scrubbed puppet animations (walking camel, leaping deer), day/night cycle and an infinite loop. Use when the user says "hand-drawn scroll animation", "scroll world", "papercraft portfolio", "like Mr. Panda / Rahi's bio scene", "/handdrawn-scroll-world", or wants a storybook scroll site.
---

# Hand-drawn scroll world

A working reference build lives at `D:\Projects\DawnLine` (see its CLAUDE.md; the v2 brush engine is `pipeline/paint.py`) ("Dawn Line": a train
riding through one day). `templates/` here is a copy of its pipeline and site code. **Start from the templates;
change the art, layout and timeline; don't rewrite the engine.**

## Machine rules (this laptop: ~15 GB RAM, Defender, overheats)

- Tools live on **G:\CDriveOffload\tools**, never C:.
- Run every heavy step through `run_throttled.ps1`: one process at a time, below-normal priority, numpy threads = 1,
  Blender `-t 2`, basisu `-max_threads 2`, memory cap with auto-kill. The reference build peaks under 200 MB and takes ~80 s.
- No npm / Vite / React build. Plain ES modules + an import map; three.js is vendored.
- Test with `python -m http.server` + Playwright. `file://` is blocked. Stop the server and close the browser at the end.
- **Never save anything on C:.** New projects go in `<the folder Claude was opened in>\claude-workspace\<project>`. Never publish artifacts.
- Blender is made portable (a `portable` folder next to blender.exe), so its config stays on G:. Preview renders (`-Render`) may create an empty shader-cache folder in `%LOCALAPPDATA%\Blender Foundation`; `build_all.ps1` deletes it afterwards.

## Tools

| Tool | Where | Used for |
|---|---|---|
| Blender 4.5.17 LTS (portable) | `G:\CDriveOffload\tools\blender-4.5.17-windows-x64\blender.exe` | headless layout: quads, UVs, pivots, parenting, camera Bezier curve, GLB export, `.blend` for hand edits, preview renders (EEVEE) |
| basisu 1.16.3 | `G:\CDriveOffload\tools\basisu\basisu.exe` | PNG to KTX2 (ETC1S, `-mipmap -q 255 -comp_level 2`) |
| Python 3.12 + Pillow + numpy | `D:\python\python.exe` | the art step (ink + watercolour drawing engine), atlas packing, tiles, compress driver |
| three.js 0.182 (vendored) | `site/vendor/three` | WebGLRenderer, GLTFLoader, KTX2Loader + Basis transcoder |
| Patrick Hand font (OFL) | `site/fonts` | sign lettering + HUD |
| Playwright MCP | - | screenshots at chosen progress values, real wheel tests, hover/click, mobile viewport |
| Krita (optional, not installed) | - | real hand drawings: swap any `d_*` function for a pasted PNG |

One-time setup: `bash scripts/setup_tools.sh`. Per project: `bash scripts/fetch_vendor.sh <project>/site`.

## Workflow

1. **Story first.** Write the beats as positions in one lap (`f` = 0..1), e.g. `0.13 hello, 0.27 projects, 0.48 skills, 0.73 journey, 0.88 contact`.
   Pick a reason the world loops (Dawn Line: one day, with a tunnel hiding the seam). Pick 2-3 scroll-scrubbed set pieces.
2. **Copy templates** into `<opened folder>/claude-workspace/<project>/{pipeline,site}` and run `fetch_vendor.sh`.
3. **Art** (`pipeline/draw_assets.py`): one `piece(name, atlas, w, h, ppu, draw_fn, pivot, flat)` per drawing.
   - Units are metres in the world.
   - Moving parts are separate pieces (body, each leg, blades, wheels).
   - Pivot = where it rotates: `(.5, 1)` for a leg hanging from a hip, `(.5, .5)` for wheels and blades.
   - The drawing API: `shape / blob / line / hatch / text / erase / radial`.
   - Atlases group pieces by scene section. `boil` atlases get two versions.
4. **Layout** (`pipeline/spec.py`): `put(piece, x, y, z, s, flip, name, parent)` in three.js coords.
   - Rails / path at z = 0. Backdrops at z -11..-18. Signs at z -1.3 with tall posts so boards show above the train. Low foreground at z 1.5..4.6.
   - `group()` empties make puppets.
   - `CAM` = 11 camera points, last = first + L.
5. **Build**: `powershell -ExecutionPolicy Bypass -File pipeline\build_all.ps1 [-Render]` (no preview renders unless `-Render`).
   - Look at the atlases composited on a plain colour. The raw atlas looks messy because of the colour bleed.
   - Look at the Blender previews.
6. **Engine** (`site/main.js`): edit only the TIMELINE block (STATIONS, PLACES, SKY, TILT, CARGO, set-piece windows, CARDS) and `animateCopy()`.
7. **Verify** with Playwright:
   - set `window.__dawn.target = f` and screenshot each beat
   - real `mouse.wheel` across the seam, forwards and back
   - press D for the debug readout (fps, draw calls)
   - hover and click a sign
   - a 390x844 viewport
8. **Clean up**: stop the server, close the browser, delete scratch screenshots, `__pycache__`, logs and `.blend1`. Put screenshots in the project folder (not the C: scratchpad) and delete them at the end.

## Animation recipes (all in `main.js`)

- **Smooth scroll:** wheel adds to `target`, and `prog += (target - prog) * (1 - 0.9^(dt*60))` each frame. This is frame-rate independent.
- **Infinite loop:**
  - `lap = floor(prog)`, `f = prog - lap`.
  - Three world clones at `(lap-1, lap, lap+1) * L`.
  - Camera at `curve.getPointAt(f) + lap*L`.
  - Hide the seam inside something (tunnel, cloud, page turn) and multiply scroll speed there (Mr. Panda uses ×6 on his transition curve).
- **Scroll-scrubbed puppet** (the camel, the deer):
  - `n = clamp((f - from) / (to - from))`, then `x = x0 + (x1 - x0) * n`.
  - Legs: `sin(n * 2π * strides) * maxAngle`, with opposite pairs in opposite phase.
  - Ease toward the target with `+= (want - cur) * .35`.
  - Driven by scroll, not time, so it freezes when you stop.
- **Arc jump** (fish): `y = sin(πn) * h`, `rotation = atan2(dy/dn, dx/dn)`, and a splash scaled near n = 0 and n = 1.
- **Timeline swaps** (outfits / cargo): pick the variant by f thresholds and toggle visibility. Same UV layout, so it's an instant swap.
- **Day/night:** keyframes of clear colour, horizon colour, tint (multiplied into every material colour) and `dark` (additive glow opacity for windows, lamps, beam, fireflies).
  - Sun and moon arcs are children of the camera rig.
  - Fog colour = horizon colour, for depth.
- **Line boil:** two drawn versions per atlas, with `material.map` swapped about 7 times a second. No recompile.
- **Ambient life:** sines with uneven speeds and phases (sway, bob, fireflies). Puffs spawn by distance travelled and fade with a transparent material.
- **Wheels:** `rotation -= distance / radius`. The coupling rod is translated around the crank by `(cos θ, sin θ) * r`.
- **Respect `prefers-reduced-motion`:** no boil, sway or smoke.

## Gotchas (all hit once already)

- PowerShell variables ignore case (`$p` overwrites `$P`), and `$Args` is reserved. Use `$proc` and `$ArgList`.
- `Start-Process -RedirectStandardOutput` leaves `ExitCode` empty. Check the log text instead.
- Watercolour noise: use float `'F'` images for upscaling. Large soft blooms plus a fine layer, or it reads as blocky squares.
- Bleed colour into transparent pixels (`finish()`), or mipmaps and alpha edges go dark.
- Clouds: ink every bump first, then fill slightly smaller bumps on top, so only the outer silhouette keeps its line.
- Glow pieces need their own material (additive, `depthWrite:false`). Sky objects need `fog:false`, or fog eats them at distance 90.
- GLB export: `export_image_format='NONE'`. Material names = atlas names, and the page swaps in KTX2. UVs are made in Blender with bottom-left origin; the exporter flips v, which matches KTX2 `flipY=false`.
- Blender Z-up to three Y-up: `three = (bx, bz, -by)`. Standing quads go in Blender's XZ plane (normal -Y = toward the three.js camera).
- Glow and transparent pieces can't fade with `alphaTest`. Use `transparent:true` + opacity.
- A tunnel needs a transparent hole in the hill face plus a dark arch shape behind the rails, not a full dark rectangle (it pokes out).
- Tall front-row props (z > 3) block the hero. Keep them at section edges.
- Phones: widen the fov and step the camera back by about `3.2/aspect - 2`. Extend the ground toward the camera (z up to +30).

## Licensing

- Mr. Panda's code is MIT (Andrew Woan): fine to learn from or reuse with the notice.
- His art isn't free to reuse: it includes a paid Superhive paper texture and traced copyrighted characters.
- Draw your own art.
- Free extras:
  - ambientCG / Poly Haven (CC0 paper and textures)
  - Kenney / Quaternius (CC0 blockouts)
  - Google Fonts (OFL handwriting fonts)
  - Freesound CC0 (sound)

## Make it read as drawn by a hand, not a program (learned on Dawn Line, 2026-12-11)

The user's verdict on the first version was "the shapes, angles, grass look AI". The causes, and the fixes built into `templates/pipeline/paint.py`:

- **Confetti marks.** Use intent-placed marks: shadow side, edges, clusters (`_place`).
- **Ruler strokes.** Use tapered, curved strokes (`taper`, `qcurve`), with grass in fanned tufts.
- **Airbrush gradients.** Use 2-3 flat glazes with wet edges; round forms get crescent shadows.
- **Perfect geometry with per-vertex jitter.** Give each drawing a lean and warp (`Pad.P`), slow line drift (`_drift`), and per-edge ink that overshoots corners (`_edges`).
- **Copy-paste repeats.** Make variants plus a random lean per copy.
- **The same detail everywhere.** Use `Pad.detail` for backdrops, and taper the ends of backdrop panels.
- **Display mush.** Draw at higher ppu, use UASTC for hero atlases, alphaToCoverage and anisotropy.
- **Boil.** Both versions share all paint and only the ink moves. Run it at about 2.5/s when idle; faster boil made the user dizzy.

**A loop seam through a tunnel:**
- Darken whatever passes under the arch: a world-x shader on the train, rails and ground. Without it you see a lit train on a black card.
- Draw the interior as a receding barrel.
- Change state (characters, cargo) only while things are hidden in the solid part of the hill.
