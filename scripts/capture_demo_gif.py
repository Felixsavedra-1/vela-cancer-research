"""
Film the README GIF: choose a cancer, open its top gene, click the hotspot, read its score.
Usage: python scripts/capture_demo_gif.py [--draft SHEET.png]
Output: docs/demo.gif, or with --draft a quick contact sheet for checking the framing

The page clock advances exactly one frame at a time, so motion stays smooth however long a frame
takes to draw. The camera is a moving crop of a high-resolution page, so close-ups stay sharp.
Requires Playwright, Pillow, gifski and an internet connection.
"""

import argparse
import io
import subprocess
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "docs" / "demo.gif"
VIEW_W, VIEW_H = 1440, 700
OUT_W, OUT_H = 1200, 546
GIF_W = 1000
ASPECT = OUT_W / OUT_H
FPS = 14
QUALITY, MOTION_QUALITY = 75, 40   # keeps the file under 8 MB
CSS_PLAYBACK_RATE = 0.35   # CSS transitions run on wall time; slow them to match capture speed
FADE_FRAMES = 10           # crossfade from the last frame back to the first
DRAFT_STEP = 9

CURSOR = """() => {
  const add = (html, css) => {
    const e = document.createElement('div'); e.innerHTML = html;
    Object.assign(e.style, {position: 'fixed', left: 0, top: 0, pointerEvents: 'none', zIndex: 99999}, css);
    document.body.append(e); return e;
  };
  const ring = add('', {width: '28px', height: '28px', borderRadius: '50%', border: '1.5px solid #d0563c', opacity: 0});
  const arrow = add('<svg width="20" height="20" viewBox="0 0 22 22"><path d="M3 2 L3 17 L7 13.2 L9.8 19.5 L12.3 18.4 '
    + 'L9.6 12.3 L15 12.3 Z" fill="#e8e3d6" stroke="#0a0a0a" stroke-width="1.3" stroke-linejoin="round"/></svg>', {});
  window._cursor = (x, y) => { arrow.style.transform = `translate(${x - 3}px,${y - 2}px)`; };
  window._ripple = (x, y, p) => {
    ring.style.transform = `translate(${x - 14}px,${y - 14}px) scale(${0.4 + 1.2 * p})`;
    ring.style.opacity = p >= 1 ? 0 : 0.9 * (1 - p);
  };
  document.documentElement.style.scrollBehavior = 'auto';
  Element.prototype.scrollIntoView = () => {};   // the film scrolls the page itself
}"""


def ease(t: float) -> float:
    return t * t * t * (t * (6 * t - 15) + 10)


class Film:
    def __init__(self, page, draft: bool) -> None:
        self.page, self.draft = page, draft
        self.frames: list[Image.Image] = []
        self.count = 0
        self.ripple = 1.0
        self.mouse = (VIEW_W * 0.62, VIEW_H * 0.9)
        self.camera = (VIEW_W / 2, VIEW_W / ASPECT / 2, float(VIEW_W))   # centre x, centre y, width

    def frame(self) -> None:
        self.page.clock.run_for(round(1000 / FPS))
        if self.ripple < 1:
            self.ripple = min(1, self.ripple + 1 / (0.45 * FPS))
            self.page.evaluate("([x, y, p]) => _ripple(x, y, p)", [*self.mouse, self.ripple])
        self.count += 1
        if self.draft and self.count % DRAFT_STEP != 1:
            return
        x, y, w = self.camera
        h = w / ASPECT
        x, y = min(max(x - w / 2, 0), VIEW_W - w), min(max(y - h / 2, 0), VIEW_H - h)
        left, top = int(x), int(y)
        clip = {"x": left, "y": top, "width": min(int(w) + 2, VIEW_W - left), "height": min(int(h) + 2, VIEW_H - top)}
        shot = Image.open(io.BytesIO(self.page.screenshot(type="jpeg", quality=95, clip=clip)))
        s = shot.width / clip["width"]
        box = ((x - left) * s, (y - top) * s, min((x - left + w) * s, shot.width), min((y - top + h) * s, shot.height))
        self.frames.append(shot.convert("RGB").resize((OUT_W, OUT_H), Image.LANCZOS, box=box))

    def point(self, x: float, y: float) -> None:
        self.mouse = (x, y)
        self.page.mouse.move(x, y)
        self.page.evaluate("([x, y]) => _cursor(x, y)", [x, y])

    def move(self, seconds: float, camera=None, mouse=None, scroll=None, spin: float = 0, dolly: float = 1) -> None:
        """Ease everything to its target together. spin (degrees) and dolly (zoom) drive the 3D viewer."""
        n = max(1, round(seconds * FPS))
        cam0, mouse0, scroll0 = self.camera, self.mouse, self.page.evaluate("scrollY")
        for i in range(1, n + 1):
            k = ease(i / n)
            if scroll is not None:
                self.page.evaluate("y => scrollTo(0, y)", scroll0 + (scroll - scroll0) * k)
            if camera:
                self.camera = tuple(a + (b - a) * k for a, b in zip(cam0, camera))
            if mouse:
                self.point(*(a + (b - a) * k for a, b in zip(mouse0, mouse)))
            if spin or dolly != 1:
                self.page.evaluate("([a, z]) => { viewer.rotate(a, 'vy'); viewer.zoom(z); positionFoldTags(); }",
                                   [spin * (k - ease((i - 1) / n)), dolly ** (k - ease((i - 1) / n))])
            self.frame()

    def click(self) -> None:
        self.page.mouse.click(*self.mouse)
        self.ripple = 0.0

    def box(self, selector: str) -> dict:
        return self.page.locator(selector).first.bounding_box()

    def centre(self, selector: str) -> tuple[float, float]:
        b = self.box(selector)
        return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2

    def drift(self, scale: float = 0.97) -> tuple[float, float, float]:
        x, y, w = self.camera
        return x, y, w * scale


def shoot(film: Film) -> None:
    page = film.page
    wide = film.camera

    # 1. Open on the dashboard, protein turning
    film.move(2.6, camera=(wide[0] - 40, wide[1] + 20, VIEW_W * 0.94), spin=34)

    # 2. Choose a cancer
    film.move(1.3, camera=(400, 244, 800), mouse=film.centre("#regionSel"))
    film.ripple = 0.0
    page.select_option("#regionSel", "digestive")
    film.move(1.0)
    film.move(0.7, mouse=film.centre("#typeSel"))
    film.ripple = 0.0
    page.select_option("#typeSel", "pancreas")
    film.move(1.5, camera=(400, 326, 780))
    film.move(0.9, mouse=film.centre('.cp-gene[data-gene="KRAS"]'))

    # 3. Its protein fills the frame
    film.click()
    for _ in range(80):   # wait off camera for the structure to load
        if page.evaluate("loadedGene === 'KRAS'"):
            break
        page.wait_for_timeout(100)
        page.clock.run_for(1)
    card = page.evaluate("document.querySelector('.viewer-card').getBoundingClientRect().top + scrollY")
    bar = film.box(".navbar")
    b = film.box("#viewerShell")
    top = card - bar["y"] - bar["height"] - 12
    lift = top - page.evaluate("scrollY")
    x, y = b["x"] + b["width"] / 2, b["y"] - lift + b["height"] / 2
    film.move(1.6, camera=(x, y, 1000), scroll=top, mouse=(x + 260, y + 120))
    film.move(2.6, camera=(x, y, 860), spin=360, dolly=1.12)

    # 4. Push in to the hotspot, click it, light up the priority colours
    gx, gy = page.evaluate("""() => {
      const a = viewer.selectedAtoms({resi: 12, atom: 'CA'})[0], s = viewer.modelToScreen(a);
      return [s.x - scrollX, s.y - scrollY];
    }""")
    film.move(1.2, camera=(gx + 60, gy, 620), mouse=(gx, gy))
    film.move(0.7, camera=film.drift())
    film.click()
    film.move(0.7)
    film.move(0.35, mouse=(gx + 330, gy + 110))   # off the protein, so its tooltip closes
    page.evaluate("document.querySelector('#modeSeg [data-mode=\"priority\"]').click()")
    film.move(1.5, camera=(x, y, 800), spin=20)

    # 5. How the score is built
    b, y0 = film.box("#scoreBreak"), page.evaluate("scrollY")
    head = film.box("#resCard")
    target = y0 + head["y"] - bar["y"] - bar["height"] - 20
    target = min(target, page.evaluate("document.documentElement.scrollHeight - innerHeight"))
    w, floor = 860, b["y"] + b["height"] + 8 - (target - y0)   # frame ends just under the score
    shot = (head["x"] - 16 + w / 2, floor - w / ASPECT / 2, w)
    film.move(1.5, camera=shot, scroll=target, mouse=(shot[0] + 330, floor - 40))
    film.move(2.3)

    # 6. Pull back to the whole dashboard
    film.move(1.5, camera=wide, scroll=top, spin=12)
    film.move(1.0, spin=6)


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--draft", metavar="SHEET.png")
    draft = args.parse_args().draft

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(REPO)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=angle", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": VIEW_W, "height": VIEW_H}, device_scale_factor=2)
        page.clock.install()
        page.goto(f"http://127.0.0.1:{server.server_port}/cancer-explorer.html?tour=0")
        page.wait_for_function("typeof loadedGene !== 'undefined' && loadedGene === 'TP53'", polling=100)
        page.clock.pause_at(page.evaluate("Date.now() + 100"))
        cdp = page.context.new_cdp_session(page)
        cdp.send("Animation.enable")
        cdp.send("Animation.setPlaybackRate", {"playbackRate": CSS_PLAYBACK_RATE})
        page.evaluate(CURSOR)
        for _ in range(60):   # let the entrance animations finish
            page.clock.run_for(70)
        page.wait_for_timeout(2500)
        film = Film(page, bool(draft))
        film.point(*film.mouse)
        shoot(film)
        browser.close()
    server.shutdown()
    print(f"{film.count} frames, {film.count / FPS:.1f}s")

    if draft:
        cols, w, h = 4, OUT_W // 2, OUT_H // 2
        sheet = Image.new("RGB", (cols * w, -(-len(film.frames) // cols) * h))
        for i, f in enumerate(film.frames):
            sheet.paste(f.resize((w, h)), (i % cols * w, i // cols * h))
        sheet.save(draft)
        return
    first, last = film.frames[0], film.frames[-1]
    frames = film.frames + [Image.blend(last, first, ease(i / (FADE_FRAMES + 1))) for i in range(1, FADE_FRAMES + 1)]
    with tempfile.TemporaryDirectory(prefix="demogif_") as tmp:
        paths = []
        for i, f in enumerate(frames):
            paths.append(f"{tmp}/f{i:04d}.png")
            f.save(paths[-1], compress_level=1)
        subprocess.run(["gifski", "--fps", str(FPS), "--width", str(GIF_W), "--quality", str(QUALITY),
                        "--motion-quality", str(MOTION_QUALITY), "-o", str(OUT), *paths], check=True, capture_output=True)
    print(f"{OUT}  ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
