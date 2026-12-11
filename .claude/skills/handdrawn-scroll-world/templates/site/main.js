/*
  Dawn Line: a scroll-driven, hand-drawn storybook that loops forever.

  The story (see CLAUDE.md, "story bible"): every morning No. 7 leaves the hill. Pip the fox waits on
  the platform with an empty lantern. All day the lantern gathers light (sunflowers, sunbeams, the
  golden river). At night the lighthouse on Lantern Lake is dark and a boat is lost, so Pip gives the
  whole day away: a spark flies to the lighthouse, it wakes, the boat comes home. Then the tunnel, and
  the next day begins.

  How it fits together:
  1. wheel / touch / keys  -> target progress (1.0 = one lap = one full day; it never goes below 0)
  2. progress eases toward target every frame (the "weighty" smooth scroll)
  3. lap = floor(progress) = which day, f = progress - lap = where we are in the day (0..1)
  4. camera rides a path drawn in Blender (camera_path.json); tilt comes from keyframes on f
  5. three copies of the world leapfrog, so the track never ends; the seam hides in a tunnel
  6. the TIMELINE below decides everything else from f
*/
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const $ = s => document.querySelector(s);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp01 = x => Math.min(1, Math.max(0, x));
const smooth = x => x * x * (3 - 2 * x);
const win = (f, a, b) => clamp01((f - a) / (b - a));            // 0 before a, 1 after b

/* ============================== LETTERING ============================== */
// Words are drawn on the page, never boxed. Two hands, as in a hand-made scrapbook:
//  'bubble': headings. Each letter is fattened into a coloured body and outlined twice (ink, a paper gap, ink),
//            tilts and bobs a little, and neighbours' outlines run together. Same brush as the sign headings (paint.bubble).
//  'hand':   sentences. Plain handwriting in ink, with a thin paper edge so it reads over sky and grass alike.
// Both wobble through one shared SVG filter (#wob), whose noise seed boils with the drawings.
const INK = '#2c2521', PAPER = '#fbf3df';
const BUBBLE = ['#f2b632', '#e86f5c', '#6fa8d6', '#7fb55e', '#f28fa8', '#a98bd6'];
const mctx = document.createElement('canvas').getContext('2d');
const esc = c => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;' }[c] || c);
function rng(str) { let h = 2166136261; for (const c of str) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) ^ Math.imul(h ^ (h >>> 13), 3266489909)) >>> 0) / 4294967296; }
function letter(text, { size = 40, maxW = 900, style = 'hand', per = 'word', lh = 1.22 } = {}) {
  const r = rng(text), bubble = style === 'bubble';
  const sp = bubble ? size * .13 : size * .02;
  mctx.font = `${size}px Hand`;
  const w = t => mctx.measureText(t).width + sp * t.length;
  const lines = []; let cur = '';
  for (const wd of text.split(' ')) { const t = cur ? cur + ' ' + wd : wd; if (cur && w(t) > maxW) { lines.push(cur); cur = wd; } else cur = t; }
  lines.push(cur);
  const bR = size * .07, lR = Math.max(1.3, size * .035), gR = size * .05;
  const pad = bubble ? bR + lR + gR + lR + 6 : size * .12 + 4;
  const W = Math.ceil(Math.max(...lines.map(w)) + pad * 2), H = Math.ceil(lines.length * size * lh + pad * 2 + size * .1);
  let plain = '', colored = '', ci = Math.floor(r() * BUBBLE.length), k = 0;
  lines.forEach((ln, li) => {
    const y = (pad + size * .82 + li * size * lh).toFixed(1), x0 = ((W - w(ln)) / 2).toFixed(1);
    const tilt = ((r() - .5) * (bubble ? 2.4 : 1.4)).toFixed(2);
    let a = '', b = '', prev = 0;
    for (const ch of ln) {
      if (ch === ' ') ci++;
      const col = BUBBLE[(per === 'letter' ? k++ : ci) % BUBBLE.length];
      const o = (r() - .5) * size * (bubble ? .11 : .05), dy = (o - prev).toFixed(1), rot = ((r() - .5) * (bubble ? 13 : 5)).toFixed(1); prev = o;
      a += `<tspan dy="${dy}" rotate="${rot}">${esc(ch)}</tspan>`;
      b += `<tspan dy="${dy}" rotate="${rot}" fill="${col}" stroke="${col}">${esc(ch)}</tspan>`;
    }
    const open = `<text x="${x0}" y="${y}" transform="rotate(${tilt} ${W / 2} ${y})">`;
    plain += open + a + '</text>'; colored += open + b + '</text>'; ci++;
  });
  const g = (attrs, body) => `<g ${attrs} stroke-linejoin="round" stroke-linecap="round">${body}</g>`;
  const layers = bubble
    ? g(`fill="${INK}" stroke="${INK}" stroke-width="${2 * (bR + lR + gR + lR)}"`, plain) + g(`fill="${PAPER}" stroke="${PAPER}" stroke-width="${2 * (bR + lR + gR)}"`, plain)
      + g(`fill="${INK}" stroke="${INK}" stroke-width="${2 * (bR + lR)}"`, plain) + g(`stroke-width="${2 * bR}"`, colored)
    : g(`fill="${PAPER}" stroke="${PAPER}" stroke-width="${size * .21}" opacity=".93"`, plain) + g(`fill="${INK}"`, plain);
  return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${text.replace(/"/g, '&quot;')}"><g filter="url(#wob)" font-family="Hand, cursive" font-size="${size}" letter-spacing="${sp}" style="white-space:pre">${layers}</g></svg>`;
}
const small = () => innerWidth < 640;
await document.fonts.load('40px Hand').catch(() => {});
$('#load-title').innerHTML = letter('Dawn Line', { style: 'bubble', size: small() ? 56 : 76, per: 'letter' });

/* ============================== TIMELINE ============================== */
// the stops (sign posts on the minimap) and the sign each one shows
const STATIONS = [
  { f: .13, label: 'Good morning' },
  { f: .27, label: 'Fun facts' },
  { f: .48, label: 'The forest' },
  { f: .73, label: 'The river' },
  { f: .9125, label: 'Good night' },
];
const PLACES = [[0, 'Dawn Village'], [.2, 'Sunflower Fields'], [.4, 'Pine Forest'], [.6, 'River Valley'], [.78, 'Lantern Lake'], [.945, 'The Tunnel']];
// the storybook lines. {day} becomes the day number. The first one is the title card.
const CAPTIONS = [
  [.0, .052, 'title'],
  [.05, .09, 'Every morning, No. 7 rolls out of the hill before the town wakes.'],
  [.093, .136, 'Pip has waited all night on the platform, holding an empty lantern.'],
  [.14, .192, 'Today she has one job: catch the light.'],
  [.2, .262, 'In the sunflower fields, the lantern drinks the morning sun.'],
  [.3, .37, 'Everything here grew because someone tended it, a little every day.'],
  [.41, .455, 'The pine forest keeps its sunbeams in tall golden columns.'],
  [.462, .54, '...and today, someone wants to race the train.'],
  [.62, .685, 'By the river, the light turns gold and slow.'],
  [.7, .772, 'Sunset. The lantern is full, and warm in her paws.'],
  [.785, .846, 'But on Lantern Lake the lighthouse is dark, and a little boat cannot find its way home.'],
  [.848, .871, 'So Pip lifts the lantern...'],
  [.874, .936, '...and gives the whole day away.'],
  [.95, .998, 'That was day {day}. The train runs again at dawn.'],
];
// the sky over one day. top = sky colour, hor = horizon glow, tint = multiplies every drawing, dark = how much lamps glow
const SKY = [
  { f: 0.00, top: '#f0b9ae', hor: '#ffe1b3', tint: [1.0, .92, .9], dark: .35, hour: 5.5 },
  { f: 0.10, top: '#a8d2ef', hor: '#fff0d4', tint: [1, 1, 1], dark: 0, hour: 7.5 },
  { f: 0.40, top: '#86c1ea', hor: '#e9f6ff', tint: [1, 1, 1], dark: 0, hour: 12.5 },
  { f: 0.62, top: '#9dbfe0', hor: '#ffe2a6', tint: [1, .97, .9], dark: 0, hour: 16.5 },
  { f: 0.74, top: '#ee9f7e', hor: '#ffc78a', tint: [1, .86, .74], dark: .15, hour: 18.7 },
  { f: 0.80, top: '#5e5694', hor: '#ef9c7c', tint: [.74, .68, .84], dark: .6, hour: 19.8 },
  { f: 0.86, top: '#1b2350', hor: '#3a4886', tint: [.46, .5, .76], dark: 1, hour: 21.6 },
  { f: 0.95, top: '#182046', hor: '#323f7a', tint: [.42, .47, .72], dark: 1, hour: 25.4 },
  { f: 1.00, top: '#f0b9ae', hor: '#ffe1b3', tint: [1.0, .92, .9], dark: .35, hour: 29.5 },
];
// camera tilt keyframes: [f, pitch, yaw] (radians). first and last match so the loop is seamless
const TILT = [[0, -.13, .05], [.13, -.12, 0], [.27, -.07, -.02], [.4, -.1, .02], [.48, -.06, 0], [.55, -.15, -.04], [.667, -.21, 0], [.73, -.15, .03],
  [.8, -.15, 0], [.865, -.12, 0], [.912, -.13, -.03], [.95, -.13, .05], [1, -.13, .05]];
// what the wagons carry through the day (the same trick as Mr. Panda's outfit swaps)
const CARGO = [[0, 'crates'], [.2, 'sunflowers'], [.41, 'logs'], [.61, 'fish'], [.8, 'lanterns']];
// scroll-scrubbed set pieces: they only move while you scroll through their window
const STOP = { x: 20.6, w: 4.5, late: 3.2 };                   // the train runs late into town (so you see Pip waiting), stops, pulls out
const BOARD = { from: .118, to: .138, hop: .9 };                // Pip hops from the bench onto the wagon while it stands
const DEER = { from: .44, to: .56, x0: 54, x1: 67.5, bounds: 3 };
const FISH = { from: .635, to: .7, x0: 81.6, x1: 84.4, height: 2.1 };
const FILL = [[0, 0], [.2, 0], [.34, .34], [.43, .34], [.56, .67], [.63, .67], [.75, 1], [.848, 1], [.858, 0], [1, 0]];   // lantern light
const SPARK = { from: .848, to: .872 };                         // the spark flies to the lighthouse
const LIT = { from: .866, to: .875 };                           // ...and the lighthouse wakes
const BOAT = { from: .876, to: .935, x0: 115.5, z0: -10.5, x1: 104.6, z1: -4.6 };
// what each sign opens
const CARDS = {                // what each sign says when you tap it: greetings, small notes and fun facts
  sign_hello: ['Good morning!', '<p>Welcome aboard No. 7. This is a little experiment: a hand-drawn world you ride by scrolling.</p><p>Every drawing is painted by code, laid out in Blender, and the day goes by as you scroll. Sit back; the train knows the way.</p>'],
  sign_p1: ['Fun fact', '<p>Young sunflowers turn to follow the sun across the sky, then swing back east overnight.</p><p>Grown-up sunflowers settle down and face east for good, to catch the morning warmth.</p>'],
  sign_p2: ['Did you know?', '<p>A sunflower is not one flower. Its head is a crowd of up to 2,000 tiny flowers, packed in spirals.</p>'],
  sign_p3: ['A little note', '<p>Most good things grow slowly.</p><p>Water them anyway, a little every day.</p>'],
  sign_skills: ['Fun fact', '<p>A bristlecone pine in California is almost 5,000 years old. It was already growing when the Great Pyramid of Giza was built.</p>'],
  sign_journey: ['Did you know?', '<p>In 1804, Richard Trevithick\'s engine pulled ten tons of iron along a tramway in Wales: the first steam locomotive to run on rails.</p><p>No. 7 is a little younger.</p>'],
  sign_contact: ['Good night!', '<p>Thanks for riding the Dawn Line.</p><p>One last fact: a firefly\'s glow is "cold light". Almost all of its energy becomes light, hardly any becomes heat. Pip would approve.</p>'],
};

function keyAt(list, f) {
  for (let i = 0; i < list.length - 1; i++) if (f >= list[i].f && f <= list[i + 1].f) return [list[i], list[i + 1], (f - list[i].f) / (list[i + 1].f - list[i].f)];
  return [list[0], list[0], 0];
}
const c1 = new THREE.Color(), c2 = new THREE.Color();
function skyAt(f) {
  const [a, b, u] = keyAt(SKY, f);
  return {
    top: c1.set(a.top).lerp(c2.set(b.top), u).clone(), hor: c1.set(a.hor).lerp(c2.set(b.hor), u).clone(),
    tint: a.tint.map((v, i) => v + (b.tint[i] - v) * u), dark: a.dark + (b.dark - a.dark) * u, hour: a.hour + (b.hour - a.hour) * u,
  };
}
const qa = new THREE.Quaternion(), qb = new THREE.Quaternion(), eul = new THREE.Euler(0, 0, 0, 'YXZ');
function tiltAt(f) {
  for (let i = 0; i < TILT.length - 1; i++) {
    const [fa, pa, ya] = TILT[i], [fb, pb, yb] = TILT[i + 1];
    if (f >= fa && f <= fb) {
      qa.setFromEuler(eul.set(pa, ya, 0)); qb.setFromEuler(eul.set(pb, yb, 0));
      return qa.clone().slerp(qb, smooth((f - fa) / (fb - fa)));
    }
  }
  return qa.setFromEuler(eul.set(TILT[0][1], TILT[0][2], 0)).clone();
}
function fillAt(f) {
  for (let i = 0; i < FILL.length - 1; i++) {
    const [fa, va] = FILL[i], [fb, vb] = FILL[i + 1];
    if (f >= fa && f <= fb) return va + (vb - va) * smooth((f - fa) / (fb - fa));
  }
  return 0;
}
const cargoAt = f => CARGO.reduce((c, [k, v]) => (f >= k ? v : c), CARGO[0][1]);
const placeAt = f => PLACES.reduce((c, [k, v]) => (f >= k ? v : c), PLACES[0][1]);

/* ============================== RENDERER ============================== */
let renderer;
try { renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' }); }
catch (e) { $('#err').style.display = 'grid'; $('#loader').remove(); throw e; }
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
$('#stage').appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0xffffff, 18, 105);
const camera = new THREE.PerspectiveCamera(35, innerWidth / innerHeight, .1, 240);
const rig = new THREE.Group(); rig.add(camera); scene.add(rig);
function fitCamera() {
  const a = innerWidth / innerHeight;
  camera.aspect = a; camera.fov = a < .8 ? 58 : a < 1.25 ? 44 : 35; camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
}
fitCamera(); addEventListener('resize', fitCamera);

/* ============================== LOADING ============================== */
const manager = new THREE.LoadingManager();
manager.onProgress = (_, done, total) => { $('#load-bar').style.width = Math.round(done / total * 100) + '%'; };
const ktx2 = new KTX2Loader(manager).setTranscoderPath('vendor/three/addons/libs/basis/').detectSupport(renderer);
const gltfLoader = new GLTFLoader(manager);
const loadTex = url => new Promise((res, rej) => ktx2.load(url, res, undefined, rej));
const loadGLB = url => new Promise((res, rej) => gltfLoader.load(url, res, undefined, rej));
const getJSON = url => fetch(url).then(r => { if (!r.ok) throw new Error(url); return r.json(); });

let atlases, path, worldGltf, actorsGltf; const T = {};
try {
  [atlases, path] = await Promise.all([getJSON('assets/atlases.json'), getJSON('assets/camera_path.json')]);
  const jobs = [];
  for (const [name, info] of Object.entries(atlases.atlases))
    for (const v of info.boil ? ['a', 'b'] : ['a']) jobs.push(loadTex(`assets/tex/atlas_${name}_${v}.ktx2`).then(t => { T[`${name}_${v}`] = t; }));
  jobs.push(loadTex('assets/tex/ground.ktx2').then(t => { T.ground = t; }), loadTex('assets/tex/rails.ktx2').then(t => { T.rails = t; }));
  [worldGltf, actorsGltf] = await Promise.all([loadGLB('assets/world.glb'), loadGLB('assets/actors.glb'), ...jobs]);
} catch (e) {
  $('#load-msg').textContent = 'Could not load the world. Open this folder through a local server (double-click start-demo.bat).';
  throw e;
}
const L = path.L;

/* ============================== MATERIALS ============================== */
// Every drawing is unlit (MeshBasicMaterial) with an alpha cut-out, like the original.
const MAT = {}, boil = [], tinted = [];
const U = { time: { value: 0 } };
for (const [name, info] of Object.entries(atlases.atlases)) {
  if (name === 'glow' || name === 'shade') continue;
  MAT[name] = new THREE.MeshBasicMaterial({ name, map: T[name + '_a'], alphaTest: .5, alphaToCoverage: true, side: THREE.DoubleSide });   // smooth cut-out edges (MSAA)
  tinted.push(MAT[name]); if (info.boil) boil.push({ m: MAT[name], a: T[name + '_a'], b: T[name + '_b'] });
}
const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
for (const k in T) T[k].anisotropy = aniso;                       // stays sharp at grazing angles
for (const k of ['ground', 'rails']) { T[k].wrapS = T[k].wrapT = THREE.RepeatWrapping; T[k].anisotropy = aniso; }
MAT.ground = new THREE.MeshBasicMaterial({ name: 'ground', map: T.ground, polygonOffset: true, polygonOffsetFactor: 3, polygonOffsetUnits: 3 });
MAT.rails = new THREE.MeshBasicMaterial({ name: 'rails', map: T.rails, alphaTest: .5, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
tinted.push(MAT.ground, MAT.rails);
// THE TUNNEL: the hill sits in front of the track, the arches are its mouths. Whatever passes under an arch
// (train, Pip, rails, ground) fades from lit at the mouth to near-black inside, so you see it drive INTO the dark.
// The hill is centred on every multiple of L; its mouths span 3.1..5.4 units either side of the centre.
const TUNNEL = { inner: 4.1, outer: 5.9 };          // dark from mid-arch inward; already dimming in the hill's shadow at the mouth
function tunnelShade(mat, ground) {
  const prev = mat.onBeforeCompile;
  mat.onBeforeCompile = sh => {
    prev && prev(sh);
    sh.uniforms.uLap = { value: L };
    sh.vertexShader = 'varying vec3 vWP;\n' + sh.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\n  vWP = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = 'varying vec3 vWP;\nuniform float uLap;\n' + sh.fragmentShader.replace('#include <opaque_fragment>',
      `{ float d = abs(vWP.x - floor(vWP.x / uLap + .5) * uLap);
         float k = smoothstep(${TUNNEL.outer.toFixed(2)}, ${TUNNEL.inner.toFixed(2)}, d)${ground ? ' * (1. - smoothstep(.42, .55, abs(vWP.z)))' : ''};
         outgoingLight *= mix(vec3(1.), vec3(.08, .07, .11), k); }
      #include <opaque_fragment>`);
  };
  mat.customProgramCacheKey = () => 'tunnel' + (ground ? 'g' : 't');
}
tunnelShade(MAT.train); tunnelShade(MAT.rails, true); tunnelShade(MAT.ground, true);
const inTunnel = x => Math.abs(x - Math.round(x / L) * L) < TUNNEL.outer - .4;
// soft contact shadows (pass 2 in the world): transparent, drawn over the ground
MAT.shade = new THREE.MeshBasicMaterial({ name: 'shade', map: T.shade_a, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
// lights: additive, each group fades on its own cue
const glowMat = name => new THREE.MeshBasicMaterial({ name, map: T.glow_a, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0, fog: false });
MAT.glow = glowMat('glow');          // windows, lamps, fireflies, the headlamp: on with the dark
MAT.lh = glowMat('lh');              // the lighthouse: on only after Pip's spark
MAT.rays = glowMat('rays');          // forest sunbeams: by day
MAT.lantern = glowMat('lantern');    // Pip's lantern: as full as the day so far
const skyMat = map => new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false, fog: false });
// plants sway in the vertex shader, so thousands of them still cost one draw call per atlas
const SWAY = {};
function swayMat(base) {
  if (SWAY[base.name]) return SWAY[base.name];
  const m = base.clone(); m.name = base.name + '_sway';
  m.onBeforeCompile = sh => {
    sh.uniforms.uTime = U.time;
    sh.vertexShader = 'attribute vec2 sway;\nuniform float uTime;\n' + sh.vertexShader.replace('#include <begin_vertex>',
      '#include <begin_vertex>\n  transformed.x += sin(uTime * 0.9 + sway.y) * sway.x * 0.045;');
  };
  tinted.push(m); const b = boil.find(x => x.m === base); if (b) boil.push({ m, a: b.a, b: b.b });
  return SWAY[base.name] = m;
}
function matFor(o) {
  const n = o.name;
  if (n === 'beam' || n.startsWith('lh_')) return MAT.lh;
  if (n.startsWith('ray_')) return MAT.rays;
  if (n === 'pip_glow') return MAT.lantern;
  return MAT[o.material.name] || o.material;
}
function applyMats(root) {
  root.traverse(o => { if (o.isMesh) { o.material = matFor(o); if (o.material.blending === THREE.AdditiveBlending) o.renderOrder = 2; if (o.material === MAT.shade) o.renderOrder = 1; } });
}

/* ============================== WORLD: bake, then three leapfrogging copies ============================== */
// Everything that never moves is merged into one mesh per material: ~15 draw calls for a whole lap.
const DYNAMIC = /^(windmill_blades|deer|fish|splash|rowboat|sailboat|beam|lh_glow|firefly_|sign_|pip_bench)/;
const SWAYS = /^(sunflower|reeds|fern|tuft|flowers)/;
function bake(root) {
  root.updateMatrixWorld(true);
  const groups = new Map(), kill = [];
  root.traverse(o => {
    if (!o.isMesh) return;
    for (let a = o; a && a !== root; a = a.parent) if (DYNAMIC.test(a.name)) return;
    const sway = SWAYS.test(o.name), mat = sway ? swayMat(o.material) : o.material;
    const g = o.geometry.clone().applyMatrix4(o.matrixWorld);
    if (sway) {   // per vertex: height above the plant's foot, and a phase from where it stands
      const pos = g.attributes.position, w = new Float32Array(pos.count * 2), e = o.matrixWorld.elements;
      for (let i = 0; i < pos.count; i++) { w[i * 2] = Math.max(0, pos.getY(i) - e[13]); w[i * 2 + 1] = e[12] * 1.7; }
      g.setAttribute('sway', new THREE.BufferAttribute(w, 2));
    }
    if (!groups.has(mat)) groups.set(mat, []);
    groups.get(mat).push(g); kill.push(o);
  });
  kill.forEach(o => o.removeFromParent());
  for (const [mat, geos] of groups) {
    const m = new THREE.Mesh(mergeGeometries(geos, false), mat); m.name = 'baked_' + mat.name;
    m.renderOrder = mat.blending === THREE.AdditiveBlending ? 2 : mat === MAT.shade ? 1 : 0;
    root.add(m);
  }
}
applyMats(worldGltf.scene); bake(worldGltf.scene);
const SIGN_NAMES = path.signs;
function collect(root) {
  const g = n => root.getObjectByName(n);
  const r = {
    root, blades: g('windmill_blades'), deer: g('deer'), body: g('deer_body'), deerShadow: g('deer_shadow'),
    legs: { nf: g('deer_leg_nf'), nb: g('deer_leg_nb'), ff: g('deer_leg_ff'), fb: g('deer_leg_fb') },
    fish: g('fish'), splash: g('splash'), boat: g('rowboat'), sail: g('sailboat'), beam: g('beam'), lhGlow: g('lh_glow'),
    bench: g('pip_bench'), flies: [], signs: [],
  };
  root.traverse(o => {
    if (o.name.startsWith('firefly_')) r.flies.push({ o, base: o.position.clone(), ph: Math.random() * 6 });
    if (SIGN_NAMES.includes(o.name)) { o.userData.baseY = o.position.y; r.signs.push(o); }
  });
  if (r.boat) r.boatY = r.boat.position.y;
  if (r.sail) r.sail.scale.x = -1;                 // it sails toward the dock, to the left
  return r;
}
const copies = [0, 1, 2].map(() => { const w = worldGltf.scene.clone(true); scene.add(w); return collect(w); });
const allSigns = copies.flatMap(c => c.signs);
const signBox = new THREE.Box3();
const LAMP = copies[0].beam.position.clone();     // the lighthouse lamp, relative to its world copy

/* ============================== ACTORS ============================== */
const A = actorsGltf.scene; applyMats(A);
const prop = n => A.getObjectByName(n);
const train = prop('train'); scene.add(train);
const part = n => train.getObjectByName(n);
const wheelsBig = [part('wheel_b1'), part('wheel_b2')];
const wheelsSmall = [part('wheel_s1'), part('wheel_s2'), part('wagon1_w1'), part('wagon1_w2'), part('wagon2_w1'), part('wagon2_w2')];
const rod = part('rod'), rodBase = rod.position.clone(), arm = part('arm'), conductor = part('conductor'), engine = part('engine');
const seat = part('pip_seat');
const cargo = [1, 2].map(k => Object.fromEntries(CARGO.map(([, c]) => [c, part(`wagon${k}_${c}`)])));
// soft ground shadow under the train (a canvas gradient; the train is the one thing that always moves)
const shadowTex = (() => {
  const c = document.createElement('canvas'); c.width = 256; c.height = 64; const x = c.getContext('2d');
  const g = x.createRadialGradient(128, 32, 4, 128, 32, 124); g.addColorStop(0, 'rgba(46,37,64,.4)'); g.addColorStop(1, 'rgba(46,37,64,0)');
  x.fillStyle = g; x.fillRect(0, 0, 256, 64); return new THREE.CanvasTexture(c);
})();
const tshadow = new THREE.Mesh(new THREE.PlaneGeometry(10.5, 1.5), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false }));
tshadow.rotation.x = -Math.PI / 2; tshadow.position.set(-2.4, .03, -.1); tshadow.renderOrder = 1; train.add(tshadow);

// Pip and her lantern
const pip = prop('pip'); scene.add(pip);
const pipTail = pip.getObjectByName('pip_tail'), pipHand = pip.getObjectByName('pip_hand'), pipGlow = pip.getObjectByName('pip_glow');
const pipLantern = pip.getObjectByName('pip_lantern');

// smoke puffs: a small pool, spawned by distance travelled (and slowly when idle)
const puffGeo = prop('puff').geometry;
const puffs = Array.from({ length: 18 }, () => {
  const m = new THREE.Mesh(puffGeo, new THREE.MeshBasicMaterial({ map: T.sky_a, transparent: true, depthWrite: false }));
  m.visible = false; scene.add(m); boil.push({ m: m.material, a: T.sky_a, b: T.sky_b }); tinted.push(m.material);
  return { m, age: 9, life: 2.6 };
});
let puffNext = 0;
function spawnPuff(x, y, z) {
  const p = puffs[puffNext++ % puffs.length]; p.age = 0; p.life = 1.7 + Math.random() * .6;
  p.m.position.set(x, y, z); p.m.visible = true; p.vx = -.25 - Math.random() * .2; p.spin = (Math.random() - .5) * .6;
}
// light motes (gathered into the lantern) and the spark (given to the lighthouse)
const moteGeo = prop('mote').geometry;
const lightMesh = () => { const m = new THREE.Mesh(moteGeo, glowMat('mote')); m.renderOrder = 3; m.visible = false; scene.add(m); return m; };
const motes = Array.from({ length: 28 }, () => ({ m: lightMesh(), age: 9, life: 1, from: new THREE.Vector3() }));
let moteNext = 0, moteAcc = 0, lastFill = 0;
const spark = Array.from({ length: 7 }, (_, i) => { const m = lightMesh(); m.scale.setScalar(i ? 1.6 - i * .18 : 2.6); return m; });

// sky things ride with the camera so they always sit in the sky
const sun = new THREE.Mesh(prop('sun').geometry, skyMat(T.sky_a)); sun.scale.setScalar(5.5); rig.add(sun);
const moon = new THREE.Mesh(prop('moon').geometry, skyMat(T.sky_a)); moon.scale.setScalar(5); rig.add(moon);
const stars = new THREE.Mesh(prop('stars').geometry, skyMat(T.sky_a)); stars.scale.setScalar(5.2); stars.position.set(0, 14, -95); rig.add(stars);
const horizon = new THREE.Mesh(prop('horizon').geometry, skyMat(T.glow_a)); horizon.scale.set(11, 8, 1); horizon.position.set(0, -26, -100); rig.add(horizon);
[horizon, stars, sun, moon].forEach((m, i) => { m.renderOrder = -10 + i; });
const clouds = Array.from({ length: 9 }, (_, i) => {
  const m = new THREE.Mesh(prop(i % 2 ? 'cloud_b' : 'cloud_a').geometry, MAT.sky); scene.add(m);
  m.scale.setScalar(1.5 + (i % 3) * .35); return { m, base: i * 9.5 - 40, y: 8 + (i % 3) * 1.5, z: -26 - (i % 2) * 7 };
});
const birds = Array.from({ length: 5 }, (_, i) => {
  const g = new THREE.Group(); const up = new THREE.Mesh(prop('bird_up').geometry, MAT.sky), dn = new THREE.Mesh(prop('bird_down').geometry, MAT.sky);
  g.add(up, dn); g.scale.setScalar(1.2); scene.add(g); return { g, up, dn, i };
});

/* ============================== CAMERA PATH (from Blender) ============================== */
const curve = new THREE.CatmullRomCurve3(path.points.map(p => new THREE.Vector3(...p)), false, 'centripetal');

/* ============================== HUD ============================== */
// The minimap (top-left): a painted map of the whole loop (pipeline: d_minimap), the track a ring, f = 0 at the top,
// running clockwise. The stops are the little sign posts on it; the engine rides around the ring.
const MINIMAP = { ring: 1.25 / 2, flag: 1.47 / 2 };      // radii as a share of the map's radius (pipeline MAP)
const mapEl = $('#map'), mapImg = $('#map-img'), mapTrain = $('#map-train');
const mapR = () => parseFloat(getComputedStyle(mapEl).getPropertyValue('--r'));
const onMap = (f, k) => { const R = mapR(), a = f * Math.PI * 2; return [R + Math.sin(a) * R * k, R - Math.cos(a) * R * k, a]; };
const stopBtns = STATIONS.map(s => {
  const b = document.createElement('button'); b.innerHTML = `<span>${s.label}</span>`;
  b.setAttribute('aria-label', 'Ride to ' + s.label); b.onclick = () => goTo(s.f); mapEl.appendChild(b); return b;
});
const placeStops = () => STATIONS.forEach((s, i) => { const [x, y] = onMap(s.f, MINIMAP.flag + .05); stopBtns[i].style.left = x + 'px'; stopBtns[i].style.top = y + 'px'; });
placeStops(); addEventListener('resize', placeStops);
const hint = $('#hint'), clockEl = $('#clock'), whereEl = $('#where'), dayEl = $('#day'), dbg = $('#dbg'), cap = $('#caption'), wobT = $('#wob-t');
hint.innerHTML = letter('scroll, swipe or press \u2192 to ride', { size: small() ? 22 : 28, maxW: innerWidth * .9 });
let lastWhere = '', lastCap = '', lastDay = -1;

/* ============================== INPUT ============================== */
let target = 0, prog = 0, speedMul = 1, cardOpen = false, lastTouch = null, touchedOnce = false;
const SPEED = .0046;                      // one wheel notch = 0.46% of the day
const nudge = d => { if (cardOpen) return; target = Math.max(0, target + d * speedMul); if (!touchedOnce && d) { touchedOnce = true; hint.style.opacity = 0; } };
function goTo(f) { const lap = Math.floor(prog); let t = lap + f; if (t - prog > .5) t -= 1; if (prog - t > .5) t += 1; if (t < 0) t += 1; target = t; nudge(0); }
addEventListener('wheel', e => {
  e.preventDefault();
  let d = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? innerHeight : 1);
  if (Math.abs(e.deltaX) > Math.abs(d)) d = e.deltaX;
  nudge(Math.sign(d) * SPEED * Math.min(Math.abs(d) / 100, 1));
}, { passive: false });
addEventListener('touchstart', e => { lastTouch = [e.touches[0].clientX, e.touches[0].clientY]; }, { passive: true });
addEventListener('touchmove', e => {
  if (cardOpen || !lastTouch) return; e.preventDefault();
  const x = e.touches[0].clientX, y = e.touches[0].clientY, dx = lastTouch[0] - x, dy = lastTouch[1] - y;
  nudge((Math.abs(dx) > Math.abs(dy) ? dx : dy) * .00012); lastTouch = [x, y];
}, { passive: false });
addEventListener('keydown', e => {
  if (e.key === 'Escape') closeCard();
  if (cardOpen) return;
  if (['ArrowRight', 'ArrowDown', 'PageDown', ' '].includes(e.key)) { e.preventDefault(); nudge(.025); }
  if (['ArrowLeft', 'ArrowUp', 'PageUp'].includes(e.key)) { e.preventDefault(); nudge(-.025); }
  if (e.key === 'd' || e.key === 'D') dbg.style.display = dbg.style.display === 'block' ? 'none' : 'block';
});
const mouse = new THREE.Vector2(), ndc = new THREE.Vector2(-9, -9), ray = new THREE.Raycaster();
addEventListener('pointermove', e => { mouse.set(e.clientX / innerWidth * 2 - 1, e.clientY / innerHeight * 2 - 1); ndc.set(mouse.x, -mouse.y); });
let hovered = null;
renderer.domElement.addEventListener('click', () => { if (hovered) openCard(hovered.name); });
function openCard(name) {
  const c = CARDS[name]; if (!c) return; $('#card-title').innerHTML = letter(c[0], { style: 'bubble', size: 40, maxW: 360, per: c[0].length < 12 ? 'letter' : 'word' }); $('#card-body').innerHTML = c[1];
  $('#card').classList.add('open'); cardOpen = true; $('#card-x').focus();
}
function closeCard() { $('#card').classList.remove('open'); cardOpen = false; }
$('#card-x').onclick = closeCard; $('#card').addEventListener('click', e => { if (e.target.id === 'card') closeCard(); });

/* ============================== FRAME LOOP ============================== */
const clock = new THREE.Clock();
let t = 0, lastTrainX = null, distAcc = 0, idleAcc = 0, boilT = 0, frameAB = 0, fpsT = 0, fpsN = 0, fps = 0;
const v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), v3 = new THREE.Vector3(), lampW = new THREE.Vector3(), lanternW = new THREE.Vector3();
const bez = (a, c, b, u, out) => out.set(
  (1 - u) * (1 - u) * a.x + 2 * (1 - u) * u * c.x + u * u * b.x,
  (1 - u) * (1 - u) * a.y + 2 * (1 - u) * u * c.y + u * u * b.y,
  (1 - u) * (1 - u) * a.z + 2 * (1 - u) * u * c.z + u * u * b.z);

function animateCopy(c, f) {
  if (c.blades) c.blades.rotation.z = -prog * L * .22 - t * .15;     // windmill: turned by your scrolling
  if (c.deer) {            // the deer races the train inside its window; the middle leap clears the log
    const n = clamp01((f - DEER.from) / (DEER.to - DEER.from));
    const ph = n * DEER.bounds, u = ph - Math.floor(ph), k = Math.min(DEER.bounds - 1, Math.floor(ph));
    const air = n > 0 && n < 1 ? Math.sin(Math.PI * u) : 0, big = k === 1 ? 1.15 : .55;
    c.deer.position.x = DEER.x0 + (DEER.x1 - DEER.x0) * n;
    c.deer.position.y = air * big;
    c.body.rotation.z = n > 0 && n < 1 ? Math.cos(Math.PI * u) * .22 : 0;
    c.deerShadow.position.x = c.deer.position.x + .1; c.deerShadow.scale.set(.8 * (1 - air * big * .35), .45 * (1 - air * big * .35), 1);
    const front = -.45 + 1.35 * air, back = .45 - 1.25 * air;
    const set = (o, v) => { o.rotation.z += (v - o.rotation.z) * .35; };
    set(c.legs.nf, front); set(c.legs.ff, front * .85 + .08); set(c.legs.nb, back); set(c.legs.fb, back * .85 - .08);
    if (n === 0 || n === 1) { const graze = Math.sin(t * 1.3) * .04; set(c.legs.nf, graze); set(c.legs.ff, -graze); set(c.legs.nb, -graze); set(c.legs.fb, graze); }
  }
  if (c.fish) {            // one arc over the river, scrubbed by scroll, with a splash at each end
    const n = (f - FISH.from) / (FISH.to - FISH.from);
    if (n > 0 && n < 1) {
      c.fish.position.set(FISH.x0 + (FISH.x1 - FISH.x0) * n, Math.sin(Math.PI * n) * FISH.height - .15, c.fish.position.z);
      c.fish.rotation.z = Math.atan2(Math.cos(Math.PI * n) * FISH.height * Math.PI, FISH.x1 - FISH.x0);
      const s = n < .5 ? 1 - n / .16 : (n - .84) / .16;
      c.splash.position.set(n < .5 ? FISH.x0 : FISH.x1, 0, c.splash.position.z); c.splash.scale.setScalar(Math.max(0, s) * 1.2);
    } else { c.fish.position.y = -2; c.splash.scale.setScalar(0); }
  }
  if (c.boat) { c.boat.position.y = c.boatY + Math.sin(t * 1.4) * .04; c.boat.rotation.z = Math.sin(t * 1.1) * .03; }
  if (c.sail) {            // lost on the dark lake, then home once the lighthouse is lit
    const n = smooth(win(f, BOAT.from, BOAT.to)), drift = (1 - n) * Math.sin(t * .4) * .5;
    c.sail.position.set(BOAT.x0 + (BOAT.x1 - BOAT.x0) * n + drift, Math.sin(t * 1.3) * .05, BOAT.z0 + (BOAT.z1 - BOAT.z0) * n);
    c.sail.rotation.z = Math.sin(t * 1.1) * .04;
  }
  if (c.beam) c.beam.rotation.y = t * .9;
  if (c.lhGlow) { const b = Math.sin(Math.PI * win(f, LIT.from, LIT.from + .02)); c.lhGlow.scale.setScalar(1.7 * (1 + 2.2 * b)); }
  if (!reduce) for (const ff of c.flies) ff.o.position.set(ff.base.x + Math.sin(t * .7 + ff.ph) * .5, ff.base.y + Math.sin(t * 1.3 + ff.ph * 2) * .3, ff.base.z + Math.cos(t * .5 + ff.ph) * .3);
}

renderer.compile(scene, camera);
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), .05); t += dt; if (!reduce) U.time.value = t;
  const k = 1 - Math.pow(.9, dt * 60);                       // frame-rate independent easing
  prog += (target - prog) * k;
  const lap = Math.floor(prog), f = prog - lap, day = lap + 1;
  speedMul = f > .945 || f < .012 ? 3 : 1;                    // hurry through the tunnel, like his 6x on the transition curve
  const sky = skyAt(f);

  // leapfrog: copies sit at the previous, current and next lap
  copies.forEach((c, i) => { c.root.position.x = (lap + i - 1) * L; animateCopy(c, f); });
  const here = copies[1];

  // camera on the Blender path + tilt keyframes + a little mouse parallax
  rig.position.copy(curve.getPointAt(f)); rig.position.x += lap * L;
  if (camera.aspect < 1) { rig.position.z += 3.2 / camera.aspect - 2; rig.position.y += .6; }   // phones: step back to fit the train
  rig.quaternion.slerp(tiltAt(f), Math.min(1, k * .8));
  camera.position.x += (mouse.x * .3 - camera.position.x) * k * .5;
  camera.position.y += (-mouse.y * .18 - camera.position.y) * k * .5;

  // the train
  // the station stop: near Dawn station the train's x is squeezed toward STOP.x (u -> 3u^3 - 2u^4 keeps it smooth and monotonic)
  let tx = prog * L + 5.5 - STOP.late * smooth(win(f, .03, .095)) * (1 - smooth(win(f, .095, .12)));
  const ds = tx - lap * L - STOP.x, su = Math.abs(ds) / STOP.w;
  if (su < 1) tx = lap * L + STOP.x + Math.sign(ds) * STOP.w * (3 * su ** 3 - 2 * su ** 4);
  train.position.x = tx;
  const dist = lastTrainX === null ? 0 : tx - lastTrainX; lastTrainX = tx;
  wheelsBig.forEach(w => { w.rotation.z -= dist / .43; });
  wheelsSmall.forEach(w => { w.rotation.z -= dist / .28; });
  const th = wheelsBig[0].rotation.z;
  rod.position.set(rodBase.x + Math.cos(th) * .2, rodBase.y + Math.sin(th) * .2, rodBase.z);
  const speed = Math.abs(dist) / Math.max(dt, 1e-3);
  engine.position.y = Math.abs(Math.sin(th * 2)) * Math.min(.02, speed * .004);
  const atStation = STATIONS.some(s => Math.abs(f - s.f) < .03);
  arm.rotation.z += ((atStation ? .75 + Math.sin(t * 9) * .45 : -.3) - arm.rotation.z) * k * .6;
  conductor.rotation.z = Math.sin(t * 2.1) * .03;
  // each wagon swaps its cargo at its own moment, so the lap-end swap happens while it is hidden inside the hill
  const want = cargoAt(f);
  cargo.forEach((w, i) => { const c = cargoAt((f + (i ? 0 : .02)) % 1); Object.entries(w).forEach(([name, o]) => { o.visible = name === c; }); });
  train.updateMatrixWorld(true);

  // Pip: on the bench, the hop, then her seat on the first wagon
  // after f .975 her wagon is deep inside the hill: that is when she goes back to tomorrow's bench (never in view)
  const home = f > .975; (home ? copies[2] : here).bench.getWorldPosition(v1); seat.getWorldPosition(v2);
  const nb = home ? 0 : win(f, BOARD.from, BOARD.to), e = smooth(nb);
  pip.position.lerpVectors(v1, v2, e); pip.position.y += Math.sin(Math.PI * nb) * BOARD.hop;
  pip.rotation.z = nb > 0 && nb < 1 ? Math.sin(Math.PI * 2 * nb) * -.18 : 0;
  pipTail.rotation.z = Math.sin(t * 1.7) * .12 + (nb > 0 && nb < 1 ? .4 : 0);
  pipHand.rotation.z = Math.sin(t * 2.6) * .05 - Math.min(.25, speed * .012);
  // the lantern: fills through the day; motes fly into it as it fills
  const fill = fillAt(f);
  pip.updateMatrixWorld(true); pipLantern.getWorldPosition(lanternW); lanternW.y -= .16;
  MAT.lantern.opacity = fill * (.4 + .6 * sky.dark) * (reduce ? 1 : .95 + .05 * Math.sin(t * 4.2));
  pipGlow.scale.setScalar(.5 + fill * .9);
  if (fill > lastFill && !reduce) moteAcc += (fill - lastFill) * 70;
  lastFill = fill;
  while (moteAcc >= 1) {
    moteAcc -= 1; const m = motes[moteNext++ % motes.length];
    m.age = 0; m.life = .7 + Math.random() * .5;
    m.from.set(lanternW.x + (Math.random() - .3) * 7, lanternW.y + 1 + Math.random() * 3, lanternW.z - .5 - Math.random() * 4);
  }
  for (const m of motes) {
    if (m.age >= m.life) { m.m.visible = false; continue; }
    m.age += dt; const u = clamp01(m.age / m.life);
    v3.set((m.from.x + lanternW.x) / 2, Math.max(m.from.y, lanternW.y) + 1.2, (m.from.z + lanternW.z) / 2);
    bez(m.from, v3, lanternW, u * u, m.m.position); m.m.visible = true;
    m.m.material.opacity = Math.sin(Math.PI * u) * 1.2; m.m.scale.setScalar(1.1 - u * .6);
  }
  // the spark: from the lantern to the lighthouse lamp, scrubbed by scroll
  lampW.copy(LAMP); lampW.x += here.root.position.x;
  const ns = (f - SPARK.from) / (SPARK.to - SPARK.from);
  spark.forEach((m, i) => {
    const u = ns - i * .035; m.visible = u > 0 && u < 1;
    if (!m.visible) return;
    v3.set((lanternW.x + lampW.x) / 2, Math.max(lanternW.y, lampW.y) + 2.5, (lanternW.z + lampW.z) / 2);
    bez(lanternW, v3, lampW, smooth(u), m.position); m.material.opacity = (1 - i / spark.length) * (u > .9 ? (1 - u) * 10 : 1);
  });
  const lit = f > SPARK.from ? smooth(win(f, LIT.from, LIT.to)) : 0;
  MAT.lh.opacity = lit * Math.max(.2, sky.dark);

  // smoke: by distance, and gently while idle
  distAcc += Math.abs(dist); idleAcc += dt;
  if (!reduce && (distAcc > .65 || idleAcc > 1.3)) { distAcc = 0; idleAcc = 0; if (!inTunnel(tx + 1.08)) spawnPuff(tx + 1.08, 2.55, -.05); }
  for (const p of puffs) {
    if (!p.m.visible) continue; p.age += dt; const a = p.age / p.life;
    if (a >= 1) { p.m.visible = false; continue; }
    p.m.position.x += p.vx * dt; p.m.position.y += (1.1 - a * .5) * dt; p.m.rotation.z += p.spin * dt;
    p.m.scale.setScalar(.35 + a * 1.3); p.m.material.opacity = (1 - a) * (1 - a);
  }

  // sky: colours, sun and moon arcs, stars, clouds, birds at dawn; lamps, sunbeams and shadows follow the light
  renderer.setClearColor(sky.top); scene.fog.color.copy(sky.hor);
  horizon.material.color.copy(sky.hor); horizon.material.opacity = .95;
  for (const m of tinted) m.color.setRGB(...sky.tint);
  MAT.glow.opacity = sky.dark;
  MAT.rays.opacity = win(f, .37, .43) * (1 - win(f, .58, .63)) * (1 - sky.dark) * .85;
  MAT.shade.opacity = .9 - sky.dark * .55;
  const sunU = clamp01((f + .02) / .78), sunE = Math.sin(Math.PI * sunU);
  sun.position.set(-34 + 68 * sunU, -12 + sunE * 34, -88); sun.visible = sunE > .02;
  const mf = f < .2 ? f + 1 : f, moonU = clamp01((mf - .77) / .32), moonE = Math.sin(Math.PI * moonU);
  moon.position.set(-28 + 56 * moonU, -12 + moonE * 30, -86); moon.visible = moonE > .02;
  stars.material.opacity = Math.pow(sky.dark, 1.6);
  const camX = rig.position.x;
  for (const c of clouds) {
    const span = 90, w = ((c.base - camX * .45 + t * .3) % span + span) % span - span / 2;
    c.m.position.set(camX + w, c.y, c.z);
  }
  const morning = f < .2 || f > .985;
  for (const b of birds) {
    b.g.visible = morning;
    if (!morning) continue;
    const span = 40, w = ((t * 2.1 + b.i * 1.3) % span) - span / 2;
    b.g.position.set(camX + w - b.i * .9, 6.4 + b.i * .45 + Math.sin(t * 2 + b.i) * .2, -6 - b.i * .7);
    const up = Math.sin(t * 11 + b.i * 1.7) > 0; b.up.visible = up; b.dn.visible = !up;
  }

  // line boil: swap every drawing between its two hand-drawn versions. Gentle when you sit still (2.5/s), livelier while riding (4/s).
  // The two versions share all paint; only the ink drifts, so this reads as a living line, not a flicker.
  boilT += dt;
  const boilRate = Math.abs(target - prog) > .002 ? 4 : 2.5;
  if (!reduce && boilT > 1 / boilRate) { boilT = 0; frameAB ^= 1; for (const b of boil) b.m.map = frameAB ? b.b : b.a; wobT.setAttribute('seed', 1 + frameAB); }

  // hover the signs: they lift a little and the cursor changes
  let hit = null;
  if (!cardOpen && ndc.x > -2) { ray.setFromCamera(ndc, camera); const h = ray.intersectObjects(allSigns, false); hit = h.length ? h[0].object : null; }
  hovered = hit; renderer.domElement.style.cursor = hit ? 'pointer' : '';
  for (const s of allSigns) { const w = s.userData.baseY + (s === hit ? .18 : 0); s.position.y += (w - s.position.y) * k; }
  // the minimap steps back (fades) while a sign passes behind it, so no sign is ever hidden
  { let over = false; const mr = mapEl.getBoundingClientRect();
    for (const sg of allSigns) {
      if (over) break; signBox.setFromObject(sg); if (signBox.isEmpty()) continue;
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, front = true;
      for (let c = 0; c < 8; c++) {
        v1.set(c & 1 ? signBox.max.x : signBox.min.x, c & 2 ? signBox.max.y : signBox.min.y, c & 4 ? signBox.max.z : signBox.min.z).project(camera);
        if (v1.z > 1 || v1.z < -1) front = false;           // a corner behind the camera or past the far plane: skip this sign
        const sx = (v1.x + 1) / 2 * innerWidth, sy = (1 - v1.y) / 2 * innerHeight;
        x0 = Math.min(x0, sx); x1 = Math.max(x1, sx); y0 = Math.min(y0, sy); y1 = Math.max(y1, sy);
      }
      over = front && x1 > mr.left + 16 && x0 < mr.right - 16 && y1 > mr.top + 16 && y0 < mr.bottom - 30;     // a real overlap, not a graze; the posts may pass under it
    }
    mapEl.classList.toggle('behind', over); }

  // HUD + storybook captions
  const hr = ((sky.hour % 24) + 24) % 24;
  clockEl.textContent = `${String(Math.floor(hr)).padStart(2, '0')}:${String(Math.floor((hr % 1) * 60)).padStart(2, '0')}`;
  const where = placeAt(f); if (where !== lastWhere) { whereEl.innerHTML = letter(where, { size: small() ? 17 : 22, maxW: 220 }); lastWhere = where; }
  if (day !== lastDay) { dayEl.textContent = 'Day ' + day; lastDay = day; }
  { const [x, y, a] = onMap(f, MINIMAP.ring), flip = Math.cos(a) < 0 ? -1 : 1;           // wheels on the ring, always upright
    mapTrain.style.transform = `translate(${x}px,${y}px) rotate(${a}rad) scaleY(${flip}) translate(-50%,-92%)`;
    const dim = 1 - .32 * sky.dark; mapImg.style.filter = `drop-shadow(2px 3px 0 rgba(44,37,33,.25)) brightness(${dim.toFixed(2)})`; }
  let capOp = 0, capKey = '';
  for (const [a, b, text] of CAPTIONS) {
    if (f < a || f > b) continue;
    const m = Math.min(.012, (b - a) / 4); capOp = (a === 0 && lap === 0 ? 1 : smooth(clamp01((f - a) / m))) * smooth(clamp01((b - f) / m)); capKey = text; break;   // the title is up from the first frame
  }
  if (capKey !== lastCap) {
    lastCap = capKey;
    cap.classList.toggle('title', capKey === 'title');
    const big = small() ? .62 : 1, mw = Math.min(innerWidth * .9, 1000);
    cap.innerHTML = capKey === 'title'
      ? letter(lap === 0 ? 'Dawn Line' : `Day ${day}`, { style: 'bubble', size: 110 * big, per: 'letter', maxW: mw })
        + letter(lap === 0 ? 'a short story about carrying light' : 'another morning, another empty lantern', { size: 34 * big, maxW: mw })
      : capKey ? letter(capKey.replace('{day}', day), { size: 46 * big, maxW: Math.min(mw, 900) }) : '';
  }
  hint.style.visibility = capOp > .02 && capKey !== 'title' ? 'hidden' : '';
  cap.style.opacity = capOp; cap.style.transform = `translateX(-50%) translateY(${(1 - capOp) * 10}px) scale(${(.97 + .03 * capOp).toFixed(3)})`;
  fpsT += dt; fpsN++; if (fpsT > .5) { fps = Math.round(fpsN / fpsT); fpsT = 0; fpsN = 0; }
  if (dbg.style.display === 'block') dbg.textContent = `progress ${prog.toFixed(3)}\nday ${day}  f ${f.toFixed(3)}\ncargo ${want}  fill ${fill.toFixed(2)}\ndark ${sky.dark.toFixed(2)}  lit ${lit.toFixed(2)}\nfps ${fps}  draws ${renderer.info.render.calls}`;

  renderer.render(scene, camera);
});

const loader = $('#loader'); loader.style.opacity = 0; setTimeout(() => loader.remove(), 950);
window.__dawn = { mats: MAT, renderer, signs: allSigns, camera, get prog() { return prog; }, set target(v) { target = v; }, get target() { return target; } };
