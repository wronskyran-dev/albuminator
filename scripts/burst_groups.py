#!/usr/bin/env python3
"""Find bursts (near-identical shots) in day folders and build the data for the
side-by-side review page (review/index.html).

Usage:
  python3 burst_groups.py <trip folder> <out dir> [<day folder> ...]
      No day folders given = every day folder in the trip.

Writes into <out dir>:
  data.json      one entry per burst: photos, a suggested keeper ("k": true),
                 the measurements and a "why" line for Claude to rewrite after
                 looking at the shots
  s/gNNN.jpg     a strip of the burst's thumbnails (300 px wide each)
  b/gNNN_ID.jpg  a large copy of each shot for side-by-side viewing

A burst = shots taken within "burst_seconds" (default 15) of each other that
look alike (dHash distance <= 26), or that only differ in orientation.
The suggested keeper is a first guess only: Claude must look at the shots and
apply the user's preferences (eyes open, looking at the camera, smiling, best
light), then fix "k" and "why" in data.json before publishing the page.
Nothing is moved here.
"""
import json, os, sys
from datetime import datetime
import numpy as np, cv2
from PIL import Image, ImageOps
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

IMAGE = {'.heic', '.heif', '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp'}
SKIP = ('Unsorted', 'Duplicates', 'Needs location', 'Originals before', 'Tilt review',
        'Near-identical', 'Videos', '_to_delete')
FACE_MODEL = os.path.expanduser('~/models/yunet.onnx')


def settings(folder):
    try:
        return json.load(open(os.path.join(folder, '.albuminator_settings.json')))
    except Exception:
        return {}


def day_folders(trip):
    out = []
    for root, dirs, files in os.walk(trip):
        dirs[:] = [d for d in dirs if not d.startswith('.') and not d.startswith(SKIP)]
        if any(os.path.splitext(f)[1].lower() in IMAGE for f in files):
            out.append(root)
    return sorted(out)


def info(path):
    im = Image.open(path)
    ts = im.getexif().get_ifd(0x8769).get(36867)
    im = ImageOps.exif_transpose(im).convert('RGB')
    im.thumbnail((1600, 1600))
    g = np.array(im.convert('L').resize((9, 8)))
    h = 0
    for v in (g[:, 1:] > g[:, :-1]).flatten():
        h = h << 1 | int(v)
    a = np.array(im)
    gray = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    t = None
    try:
        t = datetime.strptime(ts, '%Y:%m:%d %H:%M:%S')
    except Exception:
        pass
    return {'im': im, 'hash': h, 'time': t,
            'sh': float(cv2.Laplacian(gray, cv2.CV_64F).var()),
            'br': int(gray.mean()),
            'cl': float((gray < 8).mean() * 100 + (gray > 247).mean() * 100),
            'land': im.width > im.height}


_det = None


def faces(im):
    global _det
    if not os.path.exists(FACE_MODEL):
        return 0, 0.0
    a = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    if _det is None:
        _det = cv2.FaceDetectorYN.create(FACE_MODEL, '', (a.shape[1], a.shape[0]), 0.7)
    _det.setInputSize((a.shape[1], a.shape[0]))
    _, f = _det.detect(a)
    if f is None:
        return 0, 0.0
    big = [x for x in f if x[2] * x[3] > a.shape[0] * a.shape[1] * 0.002]
    return len(big), float(sum(x[2] * x[3] for x in big) / (a.shape[0] * a.shape[1]) * 1000)


def bursts(items, secs):
    items = sorted(items, key=lambda x: (x['time'] or datetime.min, x['f']))
    groups, cur = [], []
    for it in items:
        if cur:
            p = cur[-1]
            dist = bin(it['hash'] ^ p['hash']).count('1')
            close = it['time'] and p['time'] and abs((it['time'] - p['time']).total_seconds()) <= secs
            if close and (dist <= 26 or it['land'] != p['land']):
                cur.append(it)
                continue
        if len(cur) > 1:
            groups.append(cur)
        cur = [it]
    if len(cur) > 1:
        groups.append(cur)
    return groups


def main():
    trip, out = sys.argv[1], sys.argv[2]
    days = [os.path.abspath(d) for d in sys.argv[3:]] or day_folders(trip)
    secs = float(settings(trip).get('burst_seconds', 15))
    os.makedirs(os.path.join(out, 's'), exist_ok=True)
    os.makedirs(os.path.join(out, 'b'), exist_ok=True)
    data, g = [], 0
    for d in days:
        items = []
        for f in sorted(os.listdir(d)):
            if os.path.splitext(f)[1].lower() not in IMAGE:
                continue
            try:
                it = info(os.path.join(d, f))
            except Exception:
                continue
            it['f'] = f
            items.append(it)
        for grp in bursts(items, secs):
            g += 1
            for it in grp:
                it['n'], it['fs'] = faces(it['im'])
            # first guess: faces, then sharpness, then exposure near mid-grey
            best = max(grp, key=lambda x: (x['n'], x['fs'], x['sh'] - abs(x['br'] - 120) * 5))
            thumbs = []
            for it in grp:
                t = it['im'].copy(); t.thumbnail((300, 300)); thumbs.append(t)
            H = max(t.height for t in thumbs)
            strip = Image.new('RGB', (300 * len(thumbs), H), 'white')
            photos = []
            for i, (it, t) in enumerate(zip(grp, thumbs)):
                strip.paste(t, (i * 300 + (300 - t.width) // 2, (H - t.height) // 2))
                pid = os.path.splitext(it['f'])[0]
                it['im'].save(os.path.join(out, 'b', f'g{g:03d}_{pid}.jpg'), quality=82)
                photos.append({'f': it['f'], 'id': pid, 'k': it is best, 'x': i * 300, 'w': 300,
                               't': it['time'].strftime('%H:%M:%S') if it['time'] else '',
                               'n': it['n'], 'fs': round(it['fs'], 1), 'fb': 0,
                               'sh': round(it['sh'], 1), 'br': it['br'], 'cl': round(it['cl'], 1)})
            strip.save(os.path.join(out, 's', f'g{g:03d}.jpg'), quality=80)
            rel = os.path.relpath(d, trip)
            data.append({'g': g, 'where': rel, 'd': os.path.basename(d), 'p': photos,
                         'why': 'First guess from the measurements - check by eye.', 'look': '', 'flag': True})
    json.dump(data, open(os.path.join(out, 'data.json'), 'w'))
    print(f'{len(data)} burst(s) found in {len(days)} day folder(s). Review data in {out}')


if __name__ == '__main__':
    main()
