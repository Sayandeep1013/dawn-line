# Dawn Line

**A hand-drawn storybook world you ride by scrolling.**

**Live:** https://dawnline-rein.vercel.app

![Dawn Line: the train leaves the tunnel at dawn](docs/dawn.jpg)

## About

A little steam train, No. 7, rides through one whole day as you scroll. Pip the fox waits at the station with an
empty lantern, catches the sunlight in the sunflower fields, races a deer through the pine forest, crosses the
river at golden hour, and at night gives all the stored light to a dark lighthouse so a lost boat can find its
way home. Then the train enters the tunnel and comes out at dawn on the next day. The ride never ends; a day
counter keeps track.

Everything you see is a drawing: ink outlines, flat watercolour glazes, wobbly hand-drawn lines that gently
"boil". The drawings are flat cut-outs standing in a 3D scene, so the world has real depth and parallax while
still looking like a picture book. Signs along the track carry greetings, little notes and fun facts.

| | |
|---|---|
| ![Pip waits at the station](docs/station.jpg) | ![The sunflower fields](docs/fields.jpg) |
| ![A deer races the train through the pine forest](docs/forest.jpg) | ![The bridge over the river at golden hour](docs/river.jpg) |

![Night at Lantern Lake: the lighthouse is lit](docs/lighthouse.jpg)

## Tech

- **three.js** (WebGL): renders the scene. Every drawing is an unlit, alpha-cut-out quad. A camera path drawn
  in Blender is followed by scroll progress. Three copies of the world leapfrog each other, so the loop is endless.
- **Custom shaders**: wind sway for plants, a tunnel shader that darkens anything passing under the arches, and
  a day-and-night tint over the whole world.
- **Procedural art in Python** (Pillow + NumPy): a small brush engine paints every piece in layers: ink lines
  with pressure and wobble, flat glazes with wet edges, marks placed where an artist would put them. Each piece
  is painted twice with slightly different lines for the hand-drawn "boil".
- **Blender** (headless, Python API): lays out the world, builds the cut-out meshes, draws the camera path, and
  exports glTF (`.glb`).
- **KTX2 / Basis Universal**: GPU-compressed texture atlases, so the whole world loads in about 9 MB.
- **SVG lettering**: captions and headings are drawn as SVG (doodled double-outline letters and handwriting),
  with a turbulence filter for the wobble.
- **Plain HTML, CSS and JavaScript**: no framework and no build step; the site is fully static and hosted on Vercel.
- **Font**: Patrick Hand (SIL Open Font License).
