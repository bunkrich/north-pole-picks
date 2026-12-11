import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

/* ---------- palette ---------- */
const C = {
  red: '#C40F2C', redDeep: '#8E0B20', white: '#FFF8EC', cream: '#F6E7C8', green: '#0E7A3B', greenDeep: '#0A5A2B',
  gold: '#F0A91B', goldDeep: '#C98510', brown: '#8A4B2A', cocoa: '#5B2E17', ginger: '#C9853F', coal: '#2A2A33',
  skin: '#E89B72', orange: '#F08A24', cyan: '#27B6C9', pink: '#F26D7D', night: '#1B2A4A', pop: '#FFF1C4', butter: '#FBD767',
};

/* ---------- helpers ---------- */
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647, (seed - 1) / 2147483646);
const clay = (color, o = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: o.rough ?? 0.48, metalness: o.metal ?? 0, clearcoat: o.coat ?? 0.35, clearcoatRoughness: 0.45, envMapIntensity: o.env ?? 0.75, map: o.map || null, side: o.side || THREE.FrontSide, emissive: o.emissive || '#000', emissiveIntensity: o.ei ?? 0 });
const gold = () => clay(C.gold, { rough: 0.3, metal: 0.55, coat: 0.5, env: 1.1 });
const M = (geo, mat, p = [0, 0, 0], r = [0, 0, 0], s = [1, 1, 1]) => { const m = new THREE.Mesh(geo, mat); m.position.set(...p); m.rotation.set(...r); m.scale.set(...(Array.isArray(s) ? s : [s, s, s])); m.castShadow = m.receiveShadow = true; return m; };
const G = (...kids) => { const g = new THREE.Group(); kids.flat().forEach(k => g.add(k)); return g; };
const sph = (r, mat, p, s) => M(new THREE.SphereGeometry(r, 48, 32), mat, p, [0, 0, 0], s || [1, 1, 1]);
const cyl = (rt, rb, h, mat, p, r) => M(new THREE.CylinderGeometry(rt, rb, h, 48, 1), mat, p, r);
const rbox = (w, h, d, rad, mat, p, r) => M(new RoundedBoxGeometry(w, h, d, 8, rad), mat, p, r);
const torus = (R, r, mat, p, rot, arc) => M(new THREE.TorusGeometry(R, r, 28, 64, arc ?? Math.PI * 2), mat, p, rot);
const capsule = (r, len, mat, p, rot, s) => M(new THREE.CapsuleGeometry(r, len, 12, 32), mat, p, rot, s || [1, 1, 1]);
const lathe = (pts, mat, p, r) => M(new THREE.LatheGeometry((pts[0][1] > pts[pts.length - 1][1] ? pts.slice().reverse() : pts).map(([x, y]) => new THREE.Vector2(x, y)), 64), mat, p, r);

function tex(draw, size = 512, repeat = [1, 1]) {
  const c = document.createElement('canvas'); c.width = c.height = size; const x = c.getContext('2d'); draw(x, size);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); t.anisotropy = 8; return t;
}
const stripes = (a, b, n = 4, repeat = [1, 1], diag = true) => tex((x, s) => {
  x.fillStyle = a; x.fillRect(0, 0, s, s); x.fillStyle = b; const p = s / n;
  if (diag) for (let k = -n; k < n * 2; k++) { x.beginPath(); x.moveTo(k * p, 0); x.lineTo(k * p + p / 2, 0); x.lineTo(k * p + p / 2 - s, s); x.lineTo(k * p - s, s); x.fill(); }
  else for (let k = 0; k < n; k++) x.fillRect(k * p, 0, p / 2, s);
}, 512, repeat);
const dots = (a, b, repeat = [1, 1]) => tex((x, s) => { x.fillStyle = a; x.fillRect(0, 0, s, s); x.fillStyle = b; const n = 4, p = s / n; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { x.beginPath(); x.arc(i * p + p / 2 + (j % 2 ? p / 2 : 0), j * p + p / 2, p * 0.2, 0, 7); x.fill(); x.beginPath(); x.arc(i * p + p / 2 + (j % 2 ? p / 2 : 0) - s, j * p + p / 2, p * 0.2, 0, 7); x.fill(); } }, 512, repeat);

function taperTube(points, radiusFn, tubular = 120, radial = 36, uvRepeat = 1) {
  const curve = new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p)));
  const fr = curve.computeFrenetFrames(tubular, false); const pos = [], uv = [], idx = [];
  for (let i = 0; i <= tubular; i++) { const u = i / tubular, P = curve.getPointAt(u), N = fr.normals[i], B = fr.binormals[i], r = radiusFn(u);
    for (let j = 0; j <= radial; j++) { const a = j / radial * Math.PI * 2, cx = Math.cos(a) * r, cy = Math.sin(a) * r; pos.push(P.x + cx * N.x + cy * B.x, P.y + cx * N.y + cy * B.y, P.z + cx * N.z + cy * B.z); uv.push(u * uvRepeat, j / radial); } }
  for (let i = 0; i < tubular; i++) for (let j = 0; j < radial; j++) { const a = i * (radial + 1) + j, b = a + radial + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
  return { geo: g, curve };
}
function puffy(shape, depth, bevel, mat, p, r, s) {
  const g = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 10, curveSegments: 32, steps: 1 }); g.center();
  return M(g, mat, p, r, s);
}
function starShape(R = 1, r = 0.5, n = 5) { const s = new THREE.Shape(); for (let i = 0; i < n * 2; i++) { const a = i / (n * 2) * Math.PI * 2 + Math.PI / 2, d = i % 2 ? r : R; const x = Math.cos(a) * d, y = Math.sin(a) * d; i ? s.lineTo(x, y) : s.moveTo(x, y); } s.closePath(); return s; }
function bow(mat, scale = 1) {
  const loop = side => { const t = torus(0.27, 0.085, mat, [side * 0.34, 0.12, 0], [-0.5, side * 0.35, side * 0.5]); t.scale.set(1.25, 0.8, 2.6); return t; };
  const tail = side => capsule(0.09, 0.36, mat, [side * 0.26, -0.22, 0.1], [0.3, 0, side * 0.75], [1, 1, 0.55]);
  const g = G(loop(1), loop(-1), tail(1), tail(-1), sph(0.16, mat, [0, 0.04, 0.02], [1, 0.9, 0.9])); g.scale.setScalar(scale); return g;
}

/* ---------- models ---------- */
const models = {
  ornament() {
    const ball = sph(1, clay('#fff', { map: stripes(C.white, C.red, 5, [2, 1]), rough: 0.32, coat: 0.7 }));
    ball.rotation.set(0.25, 0.4, 0.2);
    const cap = cyl(0.2, 0.24, 0.22, gold(), [0, 1.04, 0]); const ring = torus(0.15, 0.035, gold(), [0, 1.26, 0], [0, 0.5, 0]);
    const g = G(ball, cap, ring); g.rotation.set(0.05, 0, -0.12); return g;
  },
  ornamentGreen() {
    const ball = sph(1, clay(C.green, { rough: 0.28, coat: 0.8 }));
    const band = torus(1.0, 0.055, gold(), [0, 0, 0], [Math.PI / 2, 0, 0]); const band2 = torus(0.93, 0.04, clay(C.white), [0, 0.36, 0], [Math.PI / 2, 0, 0]); const band3 = torus(0.93, 0.04, clay(C.white), [0, -0.36, 0], [Math.PI / 2, 0, 0]);
    const g = G(ball, band, band2, band3, cyl(0.2, 0.24, 0.22, gold(), [0, 1.04, 0]), torus(0.15, 0.035, gold(), [0, 1.26, 0], [0, 0.5, 0])); g.rotation.set(0.2, 0, 0.14); return g;
  },
  gift() {
    const white = clay(C.white), red = clay(C.red, { rough: 0.4 });
    const g = G(rbox(1.5, 1.15, 1.5, 0.1, white, [0, 0, 0]), rbox(1.64, 0.36, 1.64, 0.09, white, [0, 0.72, 0]),
      rbox(0.3, 1.17, 1.53, 0.04, red, [0, 0, 0]), rbox(1.53, 1.17, 0.3, 0.04, red, [0, 0, 0]), rbox(0.32, 0.38, 1.67, 0.04, red, [0, 0.72, 0]), rbox(1.67, 0.38, 0.32, 0.04, red, [0, 0.72, 0]));
    const b = bow(red, 1.25); b.position.set(0, 1.02, 0); g.add(b); g.rotation.set(0.42, -0.62, 0); return g;
  },
  giftRed() {
    const body = clay('#fff', { map: dots(C.red, C.white, [2, 2]) }), white = clay(C.white);
    const g = G(rbox(1.5, 1.3, 1.5, 0.1, body, [0, 0, 0]), rbox(1.64, 0.34, 1.64, 0.09, clay(C.red), [0, 0.8, 0]),
      rbox(0.26, 1.32, 1.53, 0.04, white, [0, 0, 0]), rbox(1.53, 1.32, 0.26, 0.04, white, [0, 0, 0]), rbox(0.28, 0.36, 1.67, 0.04, white, [0, 0.8, 0]), rbox(1.67, 0.36, 0.28, 0.04, white, [0, 0.8, 0]));
    const b = bow(white, 1.25); b.position.set(0, 1.08, 0); g.add(b); g.rotation.set(0.4, 0.55, 0.06); return g;
  },
  cane() {
    const pts = [[0, -1.5, 0], [0, -0.6, 0], [0, 0.35, 0], [0.08, 0.95, 0], [0.42, 1.38, 0], [0.9, 1.4, 0], [1.22, 1.02, 0], [1.24, 0.6, 0]];
    const { geo, curve } = taperTube(pts, () => 0.23, 160, 40, 9);
    const mat = clay('#fff', { map: stripes(C.white, C.red, 1, [1, 1]), rough: 0.3, coat: 0.8 });
    const a = curve.getPointAt(0), b = curve.getPointAt(1);
    const g = G(M(geo, mat), sph(0.23, clay(C.white), [a.x, a.y, a.z]), sph(0.23, clay(C.white), [b.x, b.y, b.z])); g.rotation.set(0.1, -0.35, 0.3); return g;
  },
  popcorn() {
    const bucket = lathe([[0.02, 0], [0.72, 0], [0.78, 0.06], [1.02, 1.7], [1.08, 1.74], [1.02, 1.78], [0.94, 1.7], [0.9, 1.5]], clay('#fff', { map: stripes(C.white, C.red, 8, [1, 1], false), side: THREE.DoubleSide, rough: 0.42 }));
    const g = G(bucket, torus(1.04, 0.07, clay(C.white), [0, 1.74, 0], [Math.PI / 2, 0, 0])); seed = 11;
    const kernel = (x, y, z, sc) => { const m = clay(rnd() > 0.72 ? C.butter : C.pop, { rough: 0.7, coat: 0.1 }); const k = new THREE.Group(); for (let i = 0; i < 4; i++) k.add(sph(0.15 + rnd() * 0.07, m, [(rnd() - 0.5) * 0.22, (rnd() - 0.5) * 0.2, (rnd() - 0.5) * 0.22])); k.position.set(x, y, z); k.scale.setScalar(sc); g.add(k); };
    for (let ring = 0; ring < 4; ring++) { const n = [11, 8, 5, 1][ring], rr = [0.78, 0.52, 0.26, 0][ring], y = 1.78 + ring * 0.19; for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2 + ring; kernel(Math.cos(a) * rr + (rnd() - 0.5) * 0.08, y + (rnd() - 0.5) * 0.08, Math.sin(a) * rr + (rnd() - 0.5) * 0.08, 1.15); } }
    kernel(1.25, 1.55, 0.5, 0.95); kernel(-1.2, 0.2, 0.9, 0.9); kernel(1.05, 0.12, 1.0, 0.85);
    const badge = puffy(starShape(0.3, 0.14), 0.05, 0.05, gold(), [0, 0.9, 0.93], [-0.12, 0, 0]); g.add(badge);
    g.rotation.set(0.3, -0.3, 0.05); return g;
  },
  clapper() {
    const dark = clay(C.coal, { rough: 0.55 }); const bars = clay('#fff', { map: stripes(C.coal, C.white, 2, [3, 1]) });
    const body = rbox(2.2, 1.5, 0.22, 0.08, dark, [0, 0, 0]);
    const lines = [0.25, -0.1, -0.45].map(y => rbox(1.8, 0.045, 0.24, 0.02, clay(C.white), [0, y, 0]));
    const low = M(new THREE.BoxGeometry(2.2, 0.32, 0.26), bars, [0, 0.93, 0]);
    const top = G(M(new THREE.BoxGeometry(2.2, 0.32, 0.26), bars, [1.1, 0, 0])); top.position.set(-1.1, 1.3, 0); top.rotation.z = 0.36;
    const hinge = cyl(0.13, 0.13, 0.3, gold(), [-1.02, 1.1, 0], [Math.PI / 2, 0, 0]);
    const st = puffy(starShape(0.3, 0.14), 0.06, 0.05, gold(), [0.72, -0.4, 0.16]);
    const g = G(body, lines, low, top, hinge, st); g.rotation.set(0.12, -0.45, -0.1); return g;
  },
  tree() {
    const mat = clay(C.green, { rough: 0.5 }); const g = new THREE.Group();
    const tier = (r, h, y) => lathe([[0, h], [r * 0.2, h * 0.86], [r * 0.82, h * 0.18], [r, 0.07], [r * 0.99, -0.02], [r * 0.9, -0.08], [r * 0.5, -0.02], [0, 0]], mat, [0, y, 0]);
    g.add(tier(1.35, 1.15, 0), tier(1.1, 1.05, 0.68), tier(0.84, 0.95, 1.32), tier(0.56, 0.8, 1.92));
    g.add(cyl(0.2, 0.24, 0.5, clay(C.brown), [0, -0.3, 0]));
    g.add(puffy(starShape(0.36, 0.17), 0.08, 0.07, gold(), [0, 2.95, 0], [0, 0.3, 0]));
    seed = 5; const cols = [C.red, C.gold, C.white, C.red, C.white, C.gold];
    [[1.2, 0.12], [0.98, 0.8], [0.74, 1.43], [0.48, 2.0]].forEach(([r, y], t) => { const n = 7 - t; for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2 + t * 0.7; g.add(sph(0.13, clay(cols[(i + t) % 6], { rough: 0.3 }), [Math.cos(a) * r, y, Math.sin(a) * r])); } });
    g.rotation.set(0.18, 0.3, 0); return g;
  },
  star() { const g = G(puffy(starShape(1, 0.5), 0.22, 0.2, gold())); g.rotation.set(0.1, -0.45, 0.18); return g; },
  hat() {
    const { geo, curve } = taperTube([[0, 0, 0], [0.05, 0.6, 0], [0.3, 1.2, 0], [0.8, 1.55, 0], [1.3, 1.35, 0], [1.5, 0.85, 0]], u => 0.95 * Math.pow(1 - u, 0.75) + 0.06, 120, 48);
    const end = curve.getPointAt(1);
    const g = G(M(geo, clay(C.red, { rough: 0.55 })), torus(0.98, 0.3, clay(C.white, { rough: 0.8, coat: 0.05 }), [0, 0, 0], [Math.PI / 2, 0, 0]), sph(0.33, clay(C.white, { rough: 0.8, coat: 0.05 }), [end.x, end.y - 0.12, end.z]));
    g.rotation.set(-0.02, -0.3, -0.06); return g;
  },
  mug() {
    const red = clay(C.red, { rough: 0.35, side: THREE.DoubleSide });
    const body = lathe([[0, 0], [0.78, 0], [0.86, 0.08], [0.9, 1.5], [0.86, 1.56], [0.8, 1.5], [0.78, 0.3]], red);
    const cocoa = cyl(0.81, 0.81, 0.05, clay(C.cocoa, { rough: 0.25, coat: 0.9 }), [0, 1.36, 0]);
    const handle = torus(0.42, 0.12, red, [0.98, 0.78, 0], [0, 0, -Math.PI / 2], Math.PI);
    const band = torus(0.9, 0.05, clay(C.white), [0, 1.2, 0], [Math.PI / 2, 0, 0]);
    seed = 3; const g = G(body, cocoa, handle, band);
    [[-0.25, 0.15, 0.3], [0.28, -0.1, -0.5], [0.1, 0.42, 0.9], [-0.38, -0.32, 0.2], [0.42, 0.3, 1.4]].forEach(([x, z, r]) => g.add(M(new THREE.CylinderGeometry(0.19, 0.19, 0.26, 32), clay(C.white, { rough: 0.75, coat: 0.05 }), [x, 1.46, z], [0.5 + r * 0.3, r, 0.4])));
    const st = puffy(starShape(0.26, 0.12), 0.04, 0.04, gold(), [0, 0.62, 0.9], [0, 0, 0]); g.add(st);
    g.rotation.set(0.42, -0.5, 0); return g;
  },
  holly() {
    const leaf = () => { const s = new THREE.Shape(); const pts = [[0, 0], [0.22, 0.14], [0.2, 0.42], [0.46, 0.4], [0.42, 0.72], [0.66, 0.72], [0.56, 1.02], [0.74, 1.12], [0.5, 1.3], [0.42, 1.6], [0.2, 1.42], [0, 1.9]];
      s.moveTo(0, 0); for (let i = 1; i < pts.length; i++) { const [x, y] = pts[i], [px, py] = pts[i - 1]; s.quadraticCurveTo((x + px) / 2 - 0.1, (y + py) / 2 + 0.02, x, y); }
      for (let i = pts.length - 2; i >= 0; i--) { const [x, y] = pts[i], [px, py] = pts[i + 1]; s.quadraticCurveTo(-(x + px) / 2 + 0.1, (y + py) / 2 + 0.02, -x, y); } return s; };
    const mat = clay(C.green, { rough: 0.42 }); const g = new THREE.Group();
    [[-1.0, 0.1], [0, 0.25], [1.0, 0.1]].forEach(([rz, lift]) => { const l = puffy(leaf(), 0.1, 0.09, mat); const h = new THREE.Group(); l.position.set(0, 0.98, 0); l.rotation.x = -0.18; h.add(l); h.add(capsule(0.035, 1.3, clay(C.greenDeep), [0, 0.95, 0.19])); h.rotation.z = rz; h.position.z = -lift * 0.3; g.add(h); });
    const berry = clay(C.red, { rough: 0.22, coat: 0.9 }); g.add(sph(0.3, berry, [-0.2, 0.05, 0.36]), sph(0.3, berry, [0.26, 0.0, 0.4]), sph(0.28, berry, [0.02, 0.38, 0.48]));
    g.rotation.set(0.15, 0.2, 0); return g;
  },
  tv() {
    const body = rbox(2.3, 1.7, 1.1, 0.24, clay(C.red, { rough: 0.38 }), [0, 0, 0]);
    const bezel = rbox(1.5, 1.24, 0.2, 0.16, clay(C.cream), [-0.28, 0, 0.5]);
    const scrTex = tex((x, s) => { const g = x.createLinearGradient(0, 0, s, s); g.addColorStop(0, '#2C4A7A'); g.addColorStop(1, '#162544'); x.fillStyle = g; x.fillRect(0, 0, s, s); x.fillStyle = '#fff'; seed = 9; for (let i = 0; i < 26; i++) { x.globalAlpha = 0.5 + rnd() * 0.5; x.beginPath(); x.arc(rnd() * s, rnd() * s, 3 + rnd() * 7, 0, 7); x.fill(); } x.globalAlpha = 1; x.fillStyle = '#F6E7C8'; x.beginPath(); x.ellipse(s / 2, s * 1.1, s * 0.8, s * 0.32, 0, 0, 7); x.fill(); });
    const screen = rbox(1.3, 1.04, 0.2, 0.12, clay('#fff', { map: scrTex, rough: 0.15, coat: 1, emissive: '#35507f', ei: 0.25 }), [-0.28, 0, 0.56]);
    const knob = y => cyl(0.13, 0.13, 0.12, gold(), [0.82, y, 0.58], [Math.PI / 2, 0, 0]);
    const leg = x => cyl(0.07, 0.05, 0.4, clay(C.cream), [x, -1.0, 0], [0, 0, x > 0 ? -0.25 : 0.25]);
    const ant = s => G(cyl(0.03, 0.03, 1.1, clay(C.cream), [s * 0.3, 1.3, 0], [0, 0, -s * 0.5]), sph(0.09, gold(), [s * 0.57, 1.78, 0]));
    const g = G(body, bezel, screen, knob(0.36), knob(0), leg(-0.7), leg(0.7), ant(1), ant(-1), sph(0.16, clay(C.cream), [0, 0.86, 0], [1, 0.5, 1]));
    for (let i = 0; i < 3; i++) g.add(rbox(0.3, 0.035, 0.05, 0.015, clay(C.redDeep), [0.82, -0.36 - i * 0.1, 0.56]));
    g.rotation.set(0.14, -0.42, 0.04); return g;
  },
  ticket() {
    const s = new THREE.Shape(); const w = 1.5, h = 0.8, n = 0.2;
    s.moveTo(-w + 0.1, -h); s.lineTo(w - 0.1, -h); s.quadraticCurveTo(w, -h, w, -h + 0.1); s.lineTo(w, -n); s.absarc(w, 0, n, -Math.PI / 2, Math.PI / 2, true); s.lineTo(w, h - 0.1); s.quadraticCurveTo(w, h, w - 0.1, h); s.lineTo(-w + 0.1, h); s.quadraticCurveTo(-w, h, -w, h - 0.1); s.lineTo(-w, n); s.absarc(-w, 0, n, Math.PI / 2, -Math.PI / 2, true); s.lineTo(-w, -h + 0.1); s.quadraticCurveTo(-w, -h, -w + 0.1, -h);
    const g = G(puffy(s, 0.08, 0.06, gold()), puffy(starShape(0.4, 0.19), 0.05, 0.05, clay(C.red), [-0.2, 0, 0.14]));
    for (let i = 0; i < 6; i++) g.add(sph(0.045, clay(C.goldDeep), [0.78, -0.55 + i * 0.22, 0.12]));
    g.rotation.set(0.25, -0.5, 0.32); return g;
  },
  snowman() {
    const snow = clay(C.white, { rough: 0.6, coat: 0.15 }), coal = clay(C.coal, { rough: 0.4 });
    const g = G(sph(1, snow, [0, 0, 0]), sph(0.72, snow, [0, 1.25, 0]));
    g.add(sph(0.085, coal, [-0.24, 1.42, 0.62]), sph(0.085, coal, [0.24, 1.42, 0.62]));
    g.add(M(new THREE.ConeGeometry(0.11, 0.55, 32), clay(C.orange), [0, 1.24, 0.92], [Math.PI / 2, 0, 0]));
    [-0.3, -0.16, 0, 0.16, 0.3].forEach(x => g.add(sph(0.05, coal, [x, 1.0 + Math.abs(x) * 0.42, 0.66 - Math.abs(x) * 0.2])));
    g.add(torus(0.62, 0.17, clay(C.red, { rough: 0.7, coat: 0.05 }), [0, 0.74, 0], [Math.PI / 2, 0, 0]), capsule(0.15, 0.6, clay(C.red, { rough: 0.7, coat: 0.05 }), [0.42, 0.35, 0.72], [0.35, 0, -0.2], [1, 1, 0.6]));
    g.add(sph(0.1, coal, [0, 0.25, 0.97]), sph(0.1, coal, [0, -0.15, 1.0]));
    // red knit beanie instead of a top hat
    const beanie = M(new THREE.SphereGeometry(0.66, 48, 24, 0, Math.PI * 2, 0, Math.PI / 2), clay('#fff', { map: stripes(C.green, C.greenDeep, 16, [1, 1], false), rough: 0.75, coat: 0.05 }), [0, 1.62, 0], [-0.12, 0, 0]);
    g.add(beanie, torus(0.66, 0.13, clay(C.white, { rough: 0.8, coat: 0.05 }), [0, 1.62, 0], [Math.PI / 2 - 0.12, 0, 0]), sph(0.2, clay(C.white, { rough: 0.8, coat: 0.05 }), [0, 2.34, -0.1]));
    g.add(cyl(0.035, 0.03, 0.9, clay(C.brown), [-1.2, 0.5, 0], [0, 0, 1.0]), cyl(0.035, 0.03, 0.9, clay(C.brown), [1.2, 0.5, 0], [0, 0, -1.0]));
    g.rotation.set(0.12, -0.38, 0); return g;
  },
  ginger() {
    const gb = clay(C.ginger, { rough: 0.62, coat: 0.12 }), ice = clay(C.white, { rough: 0.5 }); const z = 0.42;
    const g = G(sph(0.62, gb, [0, 1.25, 0], [1, 1, z]), capsule(0.5, 0.6, gb, [0, 0.15, 0], [0, 0, 0], [1, 1, z * 0.9]),
      capsule(0.24, 0.62, gb, [-0.72, 0.42, 0], [0, 0, 1.15], [1, 1, z * 1.2]), capsule(0.24, 0.62, gb, [0.72, 0.42, 0], [0, 0, -1.15], [1, 1, z * 1.2]),
      capsule(0.27, 0.6, gb, [-0.36, -0.78, 0], [0, 0, 0.3], [1, 1, z * 1.2]), capsule(0.27, 0.6, gb, [0.36, -0.78, 0], [0, 0, -0.3], [1, 1, z * 1.2]));
    g.add(sph(0.07, clay(C.coal), [-0.2, 1.36, 0.24]), sph(0.07, clay(C.coal), [0.2, 1.36, 0.24]), torus(0.2, 0.035, ice, [0, 1.2, 0.22], [0, 0, Math.PI + 0.5], Math.PI - 1));
    g.add(sph(0.09, clay(C.red, { rough: 0.25 }), [0, 0.42, 0.2]), sph(0.09, clay(C.green, { rough: 0.25 }), [0, 0.12, 0.21]), sph(0.09, clay(C.red, { rough: 0.25 }), [0, -0.18, 0.2]));
    [[-1.02, 0.56, 1.15], [1.02, 0.56, -1.15], [-0.5, -1.12, 0.3], [0.5, -1.12, -0.3]].forEach(([x, y, r]) => g.add(capsule(0.035, 0.34, ice, [x, y, 0.1], [0, 0, r + Math.PI / 2])));
    g.rotation.set(0.1, -0.35, 0.12); return g;
  },
  bell() {
    const g = G(lathe([[0, 1.35], [0.2, 1.32], [0.42, 1.1], [0.52, 0.55], [0.72, 0.18], [1.0, 0.02], [1.05, -0.06], [0.98, -0.12], [0.8, -0.06], [0, -0.02]], gold()), sph(0.2, clay(C.goldDeep, { metal: 0.5, rough: 0.3 }), [0, -0.16, 0]));
    const b = bow(clay(C.red, { rough: 0.4 }), 1.25); b.position.set(0, 1.45, 0.12); g.add(b); g.rotation.set(0.2, -0.3, 0.3); return g;
  },
  stocking() {
    const s = new THREE.Shape(); s.moveTo(-0.5, 1.5); s.lineTo(0.5, 1.5); s.lineTo(0.5, -0.25); s.quadraticCurveTo(0.55, -0.6, 1.0, -0.72); s.quadraticCurveTo(1.6, -0.9, 1.55, -1.35); s.quadraticCurveTo(1.5, -1.8, 0.9, -1.8); s.lineTo(-0.1, -1.8); s.quadraticCurveTo(-0.62, -1.8, -0.58, -1.2); s.lineTo(-0.5, 1.5);
    const g = G(puffy(s, 0.3, 0.22, clay(C.red, { rough: 0.6, coat: 0.1 })), rbox(1.6, 0.62, 0.95, 0.28, clay(C.white, { rough: 0.8, coat: 0.05 }), [-0.5, 1.62, 0]));
    g.add(puffy(starShape(0.26, 0.12), 0.05, 0.05, gold(), [-0.48, 0.35, 0.4]));
    g.rotation.set(0.1, -0.4, 0.18); return g;
  },
  reel() {
    const s = new THREE.Shape(); s.absarc(0, 0, 1.2, 0, Math.PI * 2, false);
    for (let i = 0; i < 5; i++) { const a = i / 5 * Math.PI * 2 + Math.PI / 2, h = new THREE.Path(); h.absarc(Math.cos(a) * 0.68, Math.sin(a) * 0.68, 0.3, 0, Math.PI * 2, true); s.holes.push(h); }
    const disc = z => puffy(s, 0.04, 0.05, clay(C.red, { rough: 0.35 }), [0, 0, z]);
    const g = G(disc(0.3), disc(-0.3), cyl(1.0, 1.0, 0.5, clay(C.coal, { rough: 0.3, coat: 0.8 }), [0, 0, 0], [Math.PI / 2, 0, 0]), cyl(0.18, 0.18, 0.85, gold(), [0, 0, 0], [Math.PI / 2, 0, 0]));
    g.rotation.set(0.25, -0.6, 0.1); return g;
  },
  santa() {
    const fluff = clay(C.white, { rough: 0.8, coat: 0.05 }), skin = clay(C.skin, { rough: 0.55 });
    const g = G(sph(0.95, skin, [0, 0, 0]));
    // beard: a ring of plump lobes
    seed = 21; for (let i = 0; i < 9; i++) { const a = (i / 8 - 0.5) * 2.6; g.add(sph(0.42, fluff, [Math.sin(a) * 0.78, -0.42 - Math.cos(a) * 0.55, 0.52 + Math.cos(a) * 0.12])); }
    for (let i = 0; i < 5; i++) { const a = (i / 4 - 0.5) * 1.5; g.add(sph(0.4, fluff, [Math.sin(a) * 0.5, -1.05 - Math.cos(a) * 0.32, 0.5])); }
    g.add(sph(0.3, fluff, [0, -1.62, 0.44]));
    g.add(sph(0.26, fluff, [-0.24, -0.3, 0.95], [1.5, 0.75, 0.8]), sph(0.26, fluff, [0.24, -0.3, 0.95], [1.5, 0.75, 0.8]));
    g.add(sph(0.16, clay(C.pink, { rough: 0.45 }), [0, -0.1, 1.0]));
    // cinema 3D glasses
    const frame = clay(C.white, { rough: 0.4 });
    g.add(rbox(0.76, 0.56, 0.14, 0.12, frame, [-0.43, 0.2, 0.9], [0, -0.25, 0]), rbox(0.76, 0.56, 0.14, 0.12, frame, [0.43, 0.2, 0.9], [0, 0.25, 0]), rbox(0.2, 0.12, 0.1, 0.04, frame, [0, 0.26, 1.0]));
    g.add(rbox(0.58, 0.38, 0.16, 0.08, clay(C.red, { rough: 0.12, coat: 1 }), [-0.43, 0.2, 0.93], [0, -0.25, 0]), rbox(0.58, 0.38, 0.16, 0.08, clay(C.cyan, { rough: 0.12, coat: 1 }), [0.43, 0.2, 0.93], [0, 0.25, 0]));
    // hat
    const { geo, curve } = taperTube([[0, 0.62, -0.06], [0.05, 1.15, -0.06], [0.35, 1.7, -0.06], [0.9, 1.9, -0.06], [1.38, 1.6, -0.06], [1.5, 1.1, -0.06]], u => 0.9 * Math.pow(1 - u, 0.75) + 0.06, 120, 48);
    const end = curve.getPointAt(1);
    g.add(M(geo, clay(C.red, { rough: 0.55 })), torus(0.9, 0.27, fluff, [0, 0.72, -0.06], [Math.PI / 2 + 0.16, 0, 0]), sph(0.3, fluff, [end.x, end.y - 0.1, end.z]));
    g.rotation.set(0.06, -0.3, 0.05); return g;
  },
  medal() {
    const g = G(cyl(1, 1, 0.22, gold(), [0, 0, 0], [Math.PI / 2, 0, 0]), torus(1, 0.11, gold(), [0, 0, 0]), puffy(starShape(0.56, 0.27), 0.06, 0.06, clay(C.white), [0, 0, 0.16]));
    const rib = x => rbox(0.55, 1.3, 0.1, 0.04, clay(C.red, { rough: 0.5 }), [x * 0.36, 1.45, -0.1], [0, 0, -x * 0.28]);
    g.add(rib(-1), rib(1)); g.rotation.set(0.12, -0.4, 0.06); return g;
  },
};

/* ---------- renderer ---------- */
const OUT = 880, SS = 2;
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setSize(OUT * SS, OUT * SS, false); renderer.setClearColor(0x000000, 0);
renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.0; renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const pmrem = new THREE.PMREMGenerator(renderer); const env = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

function render(name) {
  const scene = new THREE.Scene(); scene.environment = env; scene.environmentIntensity = 0.7;
  const obj = models[name](); scene.add(obj);
  const box = new THREE.Box3().setFromObject(obj), c = box.getCenter(new THREE.Vector3()), sp = box.getBoundingSphere(new THREE.Sphere());
  const cam = new THREE.PerspectiveCamera(24, 1, 0.1, 100); const d = sp.radius / Math.sin(THREE.MathUtils.degToRad(12)) * 1.02;
  cam.position.set(c.x, c.y + d * 0.1, c.z + d); cam.lookAt(c);
  const key = new THREE.DirectionalLight('#fff4e0', 2.6); key.position.set(c.x - sp.radius * 2.2, c.y + sp.radius * 3.4, c.z + sp.radius * 3); key.target.position.copy(c); key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 9; key.shadow.blurSamples = 20; key.shadow.bias = -0.0006; key.shadow.normalBias = 0.03;
  const sc = key.shadow.camera; sc.left = sc.bottom = -sp.radius * 1.3; sc.right = sc.top = sp.radius * 1.3; sc.near = 0.1; sc.far = sp.radius * 12;
  const rim = new THREE.DirectionalLight('#bfe0ff', 0.9); rim.position.set(c.x + sp.radius * 3, c.y + sp.radius, c.z - sp.radius * 2);
  scene.add(key, key.target, rim, new THREE.HemisphereLight('#ffffff', '#5a6b5e', 0.55));
  renderer.render(scene, cam);
  const out = document.createElement('canvas'); out.width = out.height = OUT; const x = out.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(renderer.domElement, 0, 0, OUT, OUT);
  // trim transparent margins
  const px = x.getImageData(0, 0, OUT, OUT).data; let x0 = OUT, y0 = OUT, x1 = 0, y1 = 0;
  for (let yy = 0; yy < OUT; yy++) for (let xx = 0; xx < OUT; xx++) if (px[(yy * OUT + xx) * 4 + 3] > 8) { if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (yy < y0) y0 = yy; if (yy > y1) y1 = yy; }
  const pad = 6; x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(OUT - 1, x1 + pad); y1 = Math.min(OUT - 1, y1 + pad);
  const t = document.createElement('canvas'); t.width = x1 - x0 + 1; t.height = y1 - y0 + 1; t.getContext('2d').drawImage(out, x0, y0, t.width, t.height, 0, 0, t.width, t.height);
  scene.traverse(o => { if (o.geometry) o.geometry.dispose(); });
  return { w: t.width, h: t.height, webp: t.toDataURL("image/webp", 0.86), png: t.toDataURL('image/png') };
}
window.modelNames = Object.keys(models);
window.renderOne = render;
window.ready = true;
