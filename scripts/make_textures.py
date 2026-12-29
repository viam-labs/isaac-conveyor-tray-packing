"""Writes the cell's surface textures (our own, generated): scripts/make_textures.py OUT_DIR. Albedo is sRGB; roughness and normal maps are linear.
Belt maps repeat along the belt (x); everything else repeats both ways."""
import sys
from pathlib import Path
import cv2, numpy as np

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); rng = np.random.default_rng(11)
W = cv2.BORDER_WRAP


def blur(a, sx, sy=None):
    """Gaussian blur that wraps round the edges, so the result tiles."""
    sy = sy or sx; px, py = min(a.shape[1], int(3 * sx) + 2), min(a.shape[0], int(3 * sy) + 2); b = cv2.GaussianBlur(cv2.copyMakeBorder(a, py, py, px, px, cv2.BORDER_WRAP), (0, 0), sx, sigmaY=sy); return b[py:-py, px:-px]


def noise(h, w, sx, sy=None):
    """Smooth repeating noise in -1..1 with features about (sx, sy) pixels across."""
    n = blur(rng.standard_normal((h, w)).astype(np.float32), sx, sy); return n / (np.abs(n).max() + 1e-9)


def normal(height, strength):
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 4 * strength; gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 4 * strength
    n = np.dstack([-gx, gy, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=2, keepdims=True); return ((n * .5 + .5) * 255).astype(np.uint8)[..., ::-1]  # BGR for imwrite


def save(name, albedo, rough, height, strength=1.):
    cv2.imwrite(str(out / f"{name}_albedo.png"), (np.clip(albedo, 0, 1)[..., ::-1] * 255).astype(np.uint8)); cv2.imwrite(str(out / f"{name}_rough.png"), (np.clip(rough, 0, 1) * 255).astype(np.uint8)); cv2.imwrite(str(out / f"{name}_normal.png"), normal(height.astype(np.float32), strength))


def belt(name, base, length_m, width_m, mm=.4, seed_scuffs=60):
    h, w = int(width_m * 1e3 / mm), int(length_m * 1e3 / mm); y = np.linspace(-1, 1, h)[:, None]
    lane = np.exp(-(y / .55) ** 4)  # where parts and trays ride: polished and a little lighter
    mott = noise(h, w, 60) * .10 + noise(h, w, 8) * .05; streak = noise(h, w, 400, 1.2) * .10; grain = rng.standard_normal((h, w)).astype(np.float32) * .03
    v = 1 + mott + streak + grain + lane * .10; rough = .58 - lane * .16 + noise(h, w, 30) * .06 + streak * .3; height = noise(h, w, 1.2) * .5
    weave = (np.sin(np.arange(w)[None, :] * 2 * np.pi / 4.) * np.sin(np.arange(h)[:, None] * 2 * np.pi / 4.)).astype(np.float32); height += weave * .03
    scuff = np.zeros((h, w), np.float32)
    for _ in range(seed_scuffs):  # scuffs run mostly along the belt
        x0, y0 = rng.integers(0, w), rng.integers(0, h); l = rng.integers(30, 400); a = rng.normal(0, .12); cv2.line(scuff, (int(x0), int(y0)), (int(x0 + l * np.cos(a)), int(y0 + l * np.sin(a))), float(rng.uniform(.3, 1.)), int(rng.integers(1, 4)))
    scuff = cv2.GaussianBlur(scuff, (0, 0), .8); v += scuff * .22; rough += scuff * .2
    dust = (rng.random((h, w)) > .9993).astype(np.float32); dust = cv2.GaussianBlur(dust, (0, 0), .7) * 3.; v += dust * .5
    stain = np.clip(noise(h, w, 90) - .55, 0, 1) * 2.; v -= stain * .18; rough -= stain * .15  # oily patches
    xs = np.arange(w)[None, :] - (w * .31 + (np.arange(h)[:, None] - h / 2) * .35); splice = np.exp(-(xs / 3.) ** 2); v -= splice * .3; v += np.exp(-((xs - 9) / 4.) ** 2) * .08; height -= splice * 2.
    save(name, np.asarray(base, np.float32)[None, None, :] * v[..., None], rough, height, .35)


def plain(name, base, size, mott_s, mott_a, rough0, rough_a, bump_s, bump, tint=0.):
    h = w = size; m = noise(h, w, mott_s) * mott_a + rng.standard_normal((h, w)).astype(np.float32) * mott_a * .25; col = np.asarray(base, np.float32)[None, None, :] * (1 + m[..., None])
    if tint:
        col = col * (1 + np.dstack([noise(h, w, mott_s * 2) for _ in range(3)]) * tint)
    save(name, col, rough0 + noise(h, w, mott_s / 2) * rough_a, noise(h, w, bump_s), bump)


belt("belt_green", (.06, .175, .11), 1.9, .28); belt("belt_grey", (.085, .095, .125), 1.6, .20, seed_scuffs=25)
plain("concrete", (.42, .42, .41), 1024, 40, .10, .75, .10, 3., .35, .03)
plain("abs", (.80, .81, .79), 512, 30, .015, .42, .05, 1., .6)
plain("tray", (.035, .035, .04), 512, 50, .08, .30, .06, 30., .10)
# brushed aluminium: fine lines along x
h = w = 512; br = noise(h, w, 60, .6); save("alu", np.full((h, w, 3), .80, np.float32) * (1 + br[..., None] * .015), .34 + br * .03, br, .04)
# label: white stock with a border, three lines of "text" and a 2D code; one part in six has a scuffed label (the variant)
for k in range(2):
    lab = np.full((200, 300, 3), .93, np.float32); cv2.rectangle(lab, (6, 6), (293, 193), (.1, .1, .1), 2)
    for i, (y0, wd) in enumerate(((30, 150), (62, 110), (94, 130))):
        for x in range(20, 20 + wd, 14):
            cv2.rectangle(lab, (x, y0), (x + int(rng.integers(5, 11)), y0 + 18), (.08, .08, .08), -1)
    code = (rng.random((10, 10)) > .5).astype(np.float32); code[0, :] = code[:, 0] = 0; code[-1, ::2] = 0; lab[40:140, 185:285] = np.repeat(np.repeat(1 - code * .9, 10, 0), 10, 1)[..., None] * .93
    if k:
        s = np.zeros((200, 300), np.float32)
        for _ in range(8):
            cv2.line(s, (int(rng.integers(0, 300)), int(rng.integers(0, 200))), (int(rng.integers(0, 300)), int(rng.integers(0, 200))), 1., int(rng.integers(2, 6)))
        lab = lab * (1 - cv2.GaussianBlur(s, (0, 0), 2)[..., None] * .5)
    cv2.imwrite(str(out / f"label{k}_albedo.png"), (np.clip(lab, 0, 1)[..., ::-1] * 255).astype(np.uint8))
print("RESULT textures", sorted(p.name for p in out.glob("*.png")))
