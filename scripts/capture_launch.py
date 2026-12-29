"""
Capture the README launch button: a DNA hologram with one crimson hotspot, turning.
Usage: python scripts/capture_launch.py
Output: docs/launch.webp (dark pages), docs/launch-light.webp (light pages)

WebP rather than GIF, because the glow needs partly transparent pixels.
Every motion repeats a whole number of times, so the loop has no seam.
Requires Playwright and Pillow.
"""

import base64
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"
FPS = 15
FRAMES = 6 * FPS
WIDTH, HEIGHT = 208, 344
SIZE = (166, 275)  # shown at half this, so sharp on high-density screens

# On dark pages light adds up and brightness becomes opacity; on light pages it is drawn as ink.
THEMES = {
    "launch.webp": {"dark": True, "bone": [232, 227, 214], "grey": [140, 140, 150],
                    "crimson": [196, 34, 40], "core": [255, 214, 196]},
    "launch-light.webp": {"dark": False, "bone": [88, 82, 74], "grey": [128, 128, 138],
                          "crimson": [178, 48, 50], "core": [120, 16, 22]},
}

SETUP = """([C, W, H]) => {
  const TAU = 2 * Math.PI, K = 3, DARK = C.dark;
  const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  const sharp = canvas(W * K, H * K), s = sharp.getContext('2d');
  const hot = canvas(W * K, H * K), hs = hot.getContext('2d');
  const out = canvas(W, H), o = out.getContext('2d', {willReadFrequently: true});
  const LENGTH = 4.1, TURNS = 1.2, RUNGS = 13, HOTSPOT = 5, LIFT = 0.28, BASE = -2.42;
  const TILT = 0.17, DIST = 13, SCALE = H * K * 0.172;
  const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${Math.max(0, Math.min(1, a))})`;
  const clamp = v => Math.max(0, Math.min(1, v));

  // Camera: a slight look down, with perspective. near runs from 0 (far side) to 1 (close).
  const project = (x, y, z) => {
    const c = Math.cos(TILT), n = Math.sin(TILT), v = y * c - z * n, d = y * n + z * c, p = DIST / (DIST - d);
    return {x: W * K / 2 + x * p * SCALE, y: H * K * 0.482 - v * p * SCALE, near: clamp((z + 1) / 2), p};
  };
  const line = (ctx, a, b, width, colour, alpha, cap = 'butt') => {
    ctx.strokeStyle = rgba(colour, alpha); ctx.lineWidth = width * K; ctx.lineCap = cap;
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
  };
  const dot = (ctx, a, r, colour, alpha) => {
    ctx.fillStyle = rgba(colour, alpha); ctx.beginPath(); ctx.arc(a.x, a.y, r * K, 0, TAU); ctx.fill();
  };
  const motes = Array.from({length: 9}, (_, i) => ({a: i * 2.399, r: 0.35 + 0.75 * ((i * 0.618) % 1), u: (i * 0.377) % 1}));

  window._pose = t => {
    const spin = TAU * t + 0.4, breath = 0.5 + 0.5 * Math.sin(2 * TAU * t);
    const sweep = -0.25 + 1.5 * t;                           // starts below the helix and ends above it
    const lit = u => Math.exp(-((((1 - u) - sweep) / 0.09) ** 2));
    const at = (u, phase, dy = 0, r = 1) => {
      const a = u * TURNS * TAU + phase + spin;
      return project(r * Math.sin(a), LENGTH * (0.5 - u) + LIFT + dy, r * Math.cos(a));
    };
    for (const c of [s, hs]) { c.globalCompositeOperation = DARK ? 'lighter' : 'source-over'; c.clearRect(0, 0, W * K, H * K); }

    const parts = [];   // drawn back to front
    [[0, C.bone, 1], [Math.PI, C.grey, 0.95]].forEach(([phase, colour, power]) => {
      const N = 150;
      for (let i = 0; i < N; i++) {
        const u = i / N, end = clamp(Math.min(u, 1 - u) * 14 + 0.25), a = at(u, phase), b = at((i + 1) / N, phase);
        const depth = 0.3 + 0.7 * a.near ** 1.5, glow = lit(u);
        parts.push([a.near, () => {
          line(s, a, b, 1.6 + 2.2 * a.near, colour, power * end * (depth + 0.5 * glow));
          for (const dy of [-0.085, 0.085])   // fine outer filaments
            line(s, at(u, phase, dy), at((i + 1) / N, phase, dy), 0.45 + 0.35 * a.near, colour, 0.5 * end * (depth + 0.6 * glow));
        }]);
      }
    });
    for (let i = 0; i < RUNGS; i++) {
      const u = (i + 0.5) / RUNGS, a = at(u, 0), b = at(u, Math.PI), glow = lit(u);
      if (i === HOTSPOT) {
        parts.push([0.55, () => {
          const power = 0.8 + 0.2 * breath;
          line(hs, a, b, 4.6, C.crimson, power, 'round'); line(hs, a, b, 1.1, C.core, 0.6);
          [a, b].forEach(p => { const r = 4.2 + 2.2 * p.near; dot(hs, p, r, C.crimson, power); dot(hs, p, r * 0.42, C.core, 0.85); });
        }]);
        continue;
      }
      const M = 12;
      for (let j = 0; j < M; j++) {
        const mix = q => ({x: a.x + (b.x - a.x) * q, y: a.y + (b.y - a.y) * q, near: a.near + (b.near - a.near) * q});
        const p = mix(j / M), q = mix((j + 0.62) / M);   // a dashed beam
        parts.push([p.near, () => line(s, p, q, 0.7 + 0.7 * p.near, j < M / 2 ? C.bone : C.grey, 0.14 + 0.5 * p.near + 0.5 * glow)]);
      }
      [[a, C.bone], [b, C.grey]].forEach(([p, colour]) => parts.push([p.near + 0.01, () =>
        dot(s, p, 1.4 + 2 * p.near, colour, 0.2 + 0.8 * p.near + 0.4 * glow)]));
    }
    parts.sort((a, b) => a[0] - b[0]).forEach(p => p[1]());

    // Projector: two rings, ticks and rising motes
    const ring = (r, width, colour, alpha, y = BASE) => {
      for (let i = 0; i < 90; i++) {
        const f = k => project(r * Math.sin(TAU * k / 90), y, r * Math.cos(TAU * k / 90)), a = f(i);
        line(s, a, f(i + 1), width, colour, alpha * (0.3 + 0.7 * a.near));
      }
    };
    ring(1.12, 2, C.crimson, 1); ring(0.8, 0.7, C.grey, 0.6);
    for (let i = 0; i < 24; i++) {
      const a = TAU * (i / 24 - t / 4), f = r => project(r * Math.sin(a), BASE, r * Math.cos(a)), p = f(0.9);
      line(s, p, f(i % 6 ? 0.97 : 1.05), 0.9, i % 6 ? C.grey : C.bone, 0.25 + 0.6 * p.near);
    }
    motes.forEach(m => {
      const u = (m.u + t) % 1, a = m.a + spin;
      dot(s, project(m.r * Math.sin(a), BASE + 4.6 * u, m.r * Math.cos(a)), 0.8, C.bone, 0.65 * Math.sin(Math.PI * u));
    });

    // Compose: a faint cone of light, wide to tight glows, then the sharp lines
    o.globalCompositeOperation = 'source-over'; o.globalAlpha = 1; o.filter = 'none'; o.clearRect(0, 0, W, H);
    if (DARK) { o.fillStyle = '#000'; o.fillRect(0, 0, W, H); o.globalCompositeOperation = 'lighter'; }
    o.imageSmoothingQuality = 'high';
    const base = project(0, BASE, 0), y0 = base.y / K, half = 1.12 * SCALE / K;
    const g = o.createRadialGradient(0, 0, 0, 0, 0, 1);
    g.addColorStop(0, rgba(C.crimson, DARK ? 0.72 : 0.42)); g.addColorStop(0.45, rgba(C.crimson, DARK ? 0.27 : 0.17));
    g.addColorStop(1, rgba(C.crimson, 0));
    [[-1, 0.55], [0, 0.1]].forEach(([top, height]) => {   // tall above the ring, short below it
      o.save(); o.translate(W / 2, y0); o.scale(half * 1.25, H * height);
      o.fillStyle = g; o.fillRect(-1, top, 2, 1); o.restore();
    });
    const layer = (source, blur, alpha) => {
      o.filter = blur ? `blur(${blur}px)` : 'none'; o.globalAlpha = alpha; o.drawImage(source, 0, 0, W, H);
    };
    (DARK ? [[14, 0.6], [7, 0.62], [2.6, 0.55], [1, 0.3]] : [[8, 0.6], [3, 0.5]]).forEach(([b, a]) => layer(sharp, b, a));
    const pulse = 0.75 + 0.25 * breath;
    (DARK ? [[22, 1], [12, 1], [12, 0.8], [5, 1], [2, 0.6]] : [[16, 1], [9, 1], [4, 0.8], [2, 0.5]]).forEach(([b, a]) => layer(hot, b, a * pulse));
    layer(sharp, 0, 1); layer(hot, 0, 1);

    const image = o.getImageData(0, 0, W, H), px = image.data;
    for (let i = 0; i < px.length; i += 4) {
      const n = i / 4, x = n % W, y = (n - x) / W;
      const edge = clamp(Math.min(x, W - 1 - x, y, H - 1 - y) / 14);   // the glow never meets the frame
      if (DARK) {
        const m = Math.max(px[i], px[i + 1], px[i + 2]);
        if (m) for (let c = 0; c < 3; c++) px[i + c] = px[i + c] * 255 / m;
        px[i + 3] = m * edge;
      } else px[i + 3] *= edge;
    }
    o.filter = 'none'; o.globalAlpha = 1; o.putImageData(image, 0, 0);
    return out.toDataURL('image/png').split(',')[1];
  };
}"""


def capture(name: str) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.evaluate(SETUP, [THEMES[name], WIDTH, HEIGHT])
        frames = [Image.open(io.BytesIO(base64.b64decode(page.evaluate("t => _pose(t)", i / FRAMES)))).resize(SIZE, Image.LANCZOS)
                  for i in range(FRAMES)]
        browser.close()
    if not all(frame.getbbox() for frame in frames):
        raise RuntimeError(f"{name}: blank frames captured, nothing written. Run the script again.")
    out = DOCS / name
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=round(1000 / FPS), loop=0,
                   quality=45, alpha_quality=76, method=6)
    print(f"{out}  ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    with ThreadPoolExecutor() as pool:
        list(pool.map(capture, THEMES))
