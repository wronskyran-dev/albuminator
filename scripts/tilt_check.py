#!/usr/bin/env python3
"""Suggest straightening for newly sorted photos (never changes the photos).

Usage:
  python3 tilt_check.py <trip folder> <photo> [<photo> ...]
      Called by the sorter for new photos. Photos that have a near-identical
      shot in the same day folder are NOT tilt-checked yet: they are listed in
      "Near-identical - to pick/pending.txt" until the keeper is chosen.
  python3 tilt_check.py <trip folder> --keepers <photo> [...]
      Tilt-check photos already chosen as keepers (skips the similarity step).

Settings live in "<trip folder>/.albuminator_settings.json":
  tilt_min_percent  - suggest a fix only above this slope (default 8 % = about 4.6 degrees)
  horizon_min_percent - same, for sea horizons, which show tilt much more (default 3 %)
  confirmed_min_percent - same, when upright lines and level lines agree (default 5 % = about 3 degrees)
  tilt_max_percent  - ignore anything steeper, usually deliberate (default 27 % = about 15 degrees)
For each photo with a tilt in range it writes a before/after preview into
"<trip folder>/Tilt review/" and a line to suggestions.txt.
"""
import json, math, os, sys
import numpy as np, cv2
from PIL import Image, ImageOps, ImageDraw, ImageFont
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

DEFAULTS = {'tilt_min_percent': 8.0, 'horizon_min_percent': 3.0, 'confirmed_min_percent': 5.0, 'tilt_max_percent': 27.0, 'burst_seconds': 15}
IMAGE = {'.heic', '.heif', '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp', '.dng'}


def settings(folder):
    p = os.path.join(folder, '.albuminator_settings.json')
    cfg = dict(DEFAULTS)
    if os.path.exists(p):
        try:
            cfg.update(json.load(open(p)))
        except Exception:
            pass
    return cfg


def pct_to_deg(p):
    return math.degrees(math.atan(p / 100.0))


def sea_horizon(path):
    """Angle of a sea/sky horizon, or None. Needs blue, saturated sky or sea above the line."""
    rgb = np.array(ImageOps.exif_transpose(Image.open(path)).convert('RGB'))
    s = 1000 / max(rgb.shape[:2]); rgb = cv2.resize(rgb, None, fx=s, fy=s); H, W = rgb.shape[:2]
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 2)
    gy = np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=5)); gx = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=5))
    y0, y1 = int(H * 0.05), int(H * 0.75)
    pts = []
    for x in range(int(W * 0.03), int(W * 0.97), max(1, W // 80)):
        col = gy[y0:y1, x] - 0.5 * gx[y0:y1, x]
        pts.append((x, int(np.argmax(col)) + y0))
    pts = np.array(pts, float); rng = np.random.default_rng(0); best = None
    for _ in range(400):
        i, j = rng.choice(len(pts), 2, replace=False)
        if pts[i, 0] == pts[j, 0]: continue
        m = (pts[j, 1] - pts[i, 1]) / (pts[j, 0] - pts[i, 0])
        if abs(m) > 0.4: continue
        b = pts[i, 1] - m * pts[i, 0]; inl = np.abs(pts[:, 1] - (m * pts[:, 0] + b)) < H * 0.012
        if best is None or inl.sum() > best.sum(): best = inl
    if best is None or best.sum() < len(pts) * 0.35: return None
    P = pts[best]; m, b = np.polyfit(P[:, 0], P[:, 1], 1)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV); xm = W // 2; ym = int(m * xm + b)
    above = hsv[max(0, ym - 60):max(1, ym - 8), int(W * 0.1):int(W * 0.9)]
    below = hsv[ym + 8:ym + 60, int(W * 0.1):int(W * 0.9)]
    if above.size == 0 or below.size == 0: return None
    if not (80 <= np.median(below[..., 0]) <= 135 and np.median(below[..., 1]) > 30): return None
    # a real horizon has sky above it, not plants or a garden (pool edges fooled it)
    if 25 <= np.median(above[..., 0]) <= 80 and np.median(above[..., 1]) > 50: return None
    # ...and the sky is bright: dark windows or clothes above a blue cloth are not sky
    if np.median(above[..., 2]) < 110: return None
    # ...and smooth: sky has few edges, a table full of things does not
    band = g[max(0, ym - int(H * 0.15)):max(1, ym - 8), int(W * 0.1):int(W * 0.9)]
    if band.size and (gy[max(0, ym - int(H * 0.15)):max(1, ym - 8), int(W * 0.1):int(W * 0.9)] > 40).mean() > 0.78:
        return None
    return float(np.degrees(np.arctan(m)))


def lines(path):
    a = np.array(ImageOps.exif_transpose(Image.open(path)).convert('L'))
    s = 1200 / max(a.shape)
    a = cv2.resize(a, None, fx=s, fy=s)
    H, W = a.shape
    e = cv2.Canny(cv2.GaussianBlur(a, (3, 3), 0), 40, 120)
    L = cv2.HoughLinesP(e, 1, np.pi / 720, 50, minLineLength=min(H, W) * 0.12, maxLineGap=6)
    return (L[:, 0] if L is not None else []), W, H


def wmed(v):
    v = sorted(v); tot = sum(l for _, l in v); c = 0
    for a_, l in v:
        c += l
        if c >= tot / 2:
            return a_


def estimate(path, explain=False):
    """Camera roll in degrees (rotate the photo by this to level it), or None.

    Order of trust:
      1. a sea horizon (sea_horizon)
      2. the floor: long, nearly level lines in the lower part of the photo
         (tile seams, steps, table and pool edges). Level lines are not bent by
         tilting the phone up or down, so they show the true roll.
      3. vertical lines (poles, door frames) - only when they lean the same way
         on both sides of the photo. When the left ones lean one way and the
         right ones the other way, that is perspective from pointing the phone
         up or down (a tall tree, a building), not a crooked photo: the two
         sides are averaged, which cancels the perspective.
    When the floor and the verticals disagree by more than 2 degrees, the floor wins.
    """
    try:
        h = sea_horizon(path)
        if h is not None:
            return ('horizon', h) if explain else h
    except Exception:
        pass
    L, W, H = lines(path)
    floor, vl, vr, hz_all, hz_full, far_level = [], [], [], [], [], []
    for x1, y1, x2, y2 in L:
        ang = (np.degrees(np.arctan2(y2 - y1, x2 - x1)) + 90) % 180 - 90
        ln = float(np.hypot(x2 - x1, y2 - y1))
        if abs(ang) < 10:
            hz_all.append((ang, ln))
            hz_full.append((ang, ln))
            if abs(ang) < 1.0 and max(y1, y2) < H * 0.6 and ln > W * 0.15:
                far_level.append((ang, ln))
        if abs(ang) < 10 and min(y1, y2) > H * 0.55 and ln > W * 0.15:
            floor.append((ang, ln))
        elif abs(abs(ang) - 90) < 10:
            v = ang - 90 if ang > 0 else ang + 90
            (vl if (x1 + x2) / 2 < W / 2 else vr).append((v, ln))
    # the most prominent level edge wins: when the longest near-level line in the
    # photo (a pool edge, the sea, a long rail) is already level, the photo is
    # straight, even if the floor or the walls slope (the user's rule)
    longest = max(hz_full, key=lambda x: x[1], default=None)
    if longest and longest[1] > W * 0.35 and abs(longest[0]) < 1.0:
        r = ('level edge', 0.0)
        return r if explain else r[1]
    fl = None
    if len(floor) >= 3:
        # floor lines must agree with each other (tile seams do; plate and table
        # edges seen up close point every which way)
        fs = sorted(a for a, _ in floor)
        if fs[3 * len(fs) // 4] - fs[len(fs) // 4] < 1.5:
            fl = wmed(floor)
    # long level lines anywhere (balcony rails, roof edges, table edges, ceilings)
    lev = [(a, l) for a, l in hz_all if l > W * 0.15]
    hl = wmed(lev) if lev else None
    ve = None
    if len(vl) >= 5 and len(vr) >= 5:
        a, b = wmed(vl), wmed(vr)
        ve = (a + b) / 2 if abs(a - b) > 3 else wmed(vl + vr)
    elif len(vl) + len(vr) >= 8:
        # lines mostly on one side: trust them when they agree closely, or when a
        # level line elsewhere in the photo confirms them (a real crooked photo);
        # a wide spread with nothing confirming it means perspective
        big = vl if len(vl) >= len(vr) else vr
        vs = sorted(v for v, _ in big)
        q1, q3 = vs[len(vs) // 4], vs[3 * len(vs) // 4]
        a = wmed(big)
        if q3 - q1 < 1.5 or (hl is not None and abs(hl - a) < 1.5):
            ve = a
    if fl is not None and far_level and (ve is None or abs(ve) < 1.5 or abs(fl - ve) > 2):
        # the far edge (pool end, water line, a distant rail) is level and only
        # the floor slopes: perspective of the near floor, leave the photo as is
        r = ('level edge', 0.0)
    elif fl is not None and (ve is None or abs(fl - ve) > 2):
        r = ('floor', fl)
    elif ve is not None:
        r = ('verticals', ve)
        if hl is not None and abs(hl - ve) < 1.5:
            # two independent references agree: confident, use their average
            r = ('verticals+level lines', (ve + hl) / 2)
    elif fl is not None:
        r = ('floor', fl)
    else:
        r = (None, None)
    return r if explain else r[1]


BURST_SECONDS = 15


def orient(path):
    w, h = ImageOps.exif_transpose(Image.open(path)).size
    return w > h


def fingerprint(path):
    im = Image.open(path)
    ts = im.getexif().get_ifd(0x8769).get(36867)
    im.draft('L', (64, 64))
    px = list(ImageOps.exif_transpose(im).convert('L').resize((9, 8)).getdata())
    h = 0
    for r in range(8):
        for c in range(8):
            h = h << 1 | (px[r * 9 + c] > px[r * 9 + c + 1])
    return h, ts


def has_near_identical(path):
    """True if another photo in the same day folder looks almost the same."""
    d = os.path.dirname(path)
    try:
        h, ts = fingerprint(path)
    except Exception:
        return False
    for f in os.listdir(d):
        q = os.path.join(d, f)
        if q == path or os.path.splitext(f)[1].lower() not in IMAGE:
            continue
        try:
            h2, ts2 = fingerprint(q)
        except Exception:
            continue
        dist = bin(h ^ h2).count('1')
        if dist <= 3:
            return True
        # Burst: taken within a few seconds of each other (even if the
        # framing or orientation changed slightly)
        if ts and ts2:
            try:
                from datetime import datetime
                gap = abs((datetime.strptime(ts, '%Y:%m:%d %H:%M:%S') -
                           datetime.strptime(ts2, '%Y:%m:%d %H:%M:%S')).total_seconds())
            except Exception:
                gap = None
            if gap is not None and gap <= BURST_SECONDS and (dist <= 26 or orient(path) != orient(q)):
                return True
    return False


def straighten(im, a):
    w, h = im.size
    r = im.rotate(a, resample=Image.BICUBIC)
    t = math.radians(abs(a))
    s = min(w, h) / (min(w, h) * math.cos(t) + max(w, h) * math.sin(t))
    nw, nh = w * s, h * s
    return r.crop((int((w - nw) / 2), int((h - nh) / 2), int((w + nw) / 2), int((h + nh) / 2)))


def grid(im):
    im = im.copy(); d = ImageDraw.Draw(im); w, h = im.size
    for i in range(1, 6):
        d.line([(0, h * i / 6), (w, h * i / 6)], fill=(255, 255, 0), width=2)
        d.line([(w * i / 6, 0), (w * i / 6, h)], fill=(255, 255, 0), width=2)
    return im


def main():
    folder = sys.argv[1]
    keepers = '--keepers' in sys.argv
    photos = [p for p in sys.argv[2:] if p != '--keepers']
    cfg = settings(folder)
    global BURST_SECONDS
    BURST_SECONDS = float(cfg.get('burst_seconds', 15))
    lo, hi = pct_to_deg(cfg['tilt_min_percent']), pct_to_deg(cfg['tilt_max_percent'])

    pending = []
    if not keepers:
        to_check = []
        for p in photos:
            (pending if has_near_identical(p) else to_check).append(p)
        photos = to_check
        if pending:
            pd = os.path.join(folder, 'Near-identical - to pick')
            os.makedirs(pd, exist_ok=True)
            with open(os.path.join(pd, 'pending.txt'), 'a') as f:
                for p in pending:
                    f.write(os.path.relpath(p, folder) + '\n')

    out = os.path.join(folder, 'Tilt review')
    found = 0
    for p in photos:
        try:
            how, a = estimate(p, explain=True)
        except Exception:
            continue
        if how == 'horizon':
            low = pct_to_deg(cfg.get('horizon_min_percent', 3.0))
        elif how == 'verticals+level lines':
            low = pct_to_deg(cfg.get('confirmed_min_percent', 5.0))
        else:
            low = lo
        if a is None or not (low <= abs(a) <= hi):
            continue
        os.makedirs(out, exist_ok=True)
        im = ImageOps.exif_transpose(Image.open(p)).convert('RGB'); im.thumbnail((1000, 1000))
        b, s = grid(im), grid(straighten(im, a).resize(im.size))
        for x in (b, s):
            x.thumbnail((700, 700))
        t = Image.new('RGB', (b.width + s.width + 30, b.height + 60), 'white')
        t.paste(b, (10, 50)); t.paste(s, (b.width + 20, 50))
        slope = math.tan(math.radians(abs(a))) * 100
        ImageDraw.Draw(t).text((10, 10), f"{os.path.basename(p)}  tilt {slope:.0f}% ({abs(a):.1f} deg, from {how})   before | after",
                               fill='black', font=ImageFont.load_default(size=28))
        name = os.path.splitext(os.path.basename(p))[0]
        t.save(os.path.join(out, f'{name} - before-after.jpg'), quality=82)
        with open(os.path.join(out, 'suggestions.txt'), 'a') as f:
            f.write(f'{os.path.relpath(p, folder)}\t{a:.1f}\t{how}\n')
        found += 1

    msg = []
    if found:
        msg.append(f'Tilt check: {found} photo(s) may need straightening')
    if pending:
        msg.append(f'{len(pending)} photo(s) have near-identical shots - pick keepers first, then tilt is checked')
    print('\n'.join(msg) if msg else 'Tilt check: all straight')


if __name__ == '__main__':
    main()
