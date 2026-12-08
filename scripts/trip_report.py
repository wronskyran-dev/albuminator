#!/usr/bin/env python3
"""End-of-trip report and per-location video lists.

Usage: python3 trip_report.py <trip folder>

Writes into "<trip folder>/Albuminator report/":
  report.md                  photos and videos per place and day, set-aside
                             shots, straightened / cleaned-up photos
  videos - <NN - Place>.txt  one list per place of its videos (for a QR code
                             page per location in the printed album)
Prints the summary as well. Changes nothing else.
"""
import os, sys
from collections import defaultdict

IMAGE = {'.heic', '.heif', '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp', '.dng'}
VIDEO = {'.mov', '.mp4', '.m4v', '.avi', '.mts', '.3gp'}
ASIDE = 'Unsorted or Almost Identical'
ORIG = 'Originals before modifications'


def kind(f):
    e = os.path.splitext(f)[1].lower()
    return 'photo' if e in IMAGE else 'video' if e in VIDEO else None


def main():
    trip = sys.argv[1]
    out = os.path.join(trip, 'Albuminator report')
    os.makedirs(out, exist_ok=True)
    places = defaultdict(lambda: defaultdict(lambda: {'photo': 0, 'video': 0}))
    videos = defaultdict(list)
    aside = edited = 0
    for root, dirs, files in os.walk(trip):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d != 'Albuminator report']
        rel = os.path.relpath(root, trip)
        top = rel.split(os.sep)[0]
        for f in files:
            k = kind(f)
            if not k:
                continue
            if top == ASIDE:
                aside += 1
            elif top == ORIG:
                edited += 1
            elif top[:2].isdigit() or top[:4].isdigit():
                day = rel.split(os.sep)[-1]
                places[top][day][k] += 1
                if k == 'video':
                    videos[top].append(os.path.join(rel, f))
    lines = ['# Trip report', '']
    tp = tv = 0
    for pl in sorted(places):
        p = sum(v['photo'] for v in places[pl].values()); v = sum(v['video'] for v in places[pl].values())
        tp += p; tv += v
        lines.append(f'## {pl}: {p} photos, {v} videos')
        for day in sorted(places[pl]):
            c = places[pl][day]
            if day == 'Videos':
                continue
            lines.append(f'- {day}: {c["photo"]} photos' + (f', {c["video"]} videos' if c['video'] else ''))
        lines.append('')
    lines[1:1] = [f'**{tp} photos and {tv} videos kept** in {len(places)} places. '
                  f'{aside} shots set aside in "{ASIDE}". {edited} photos edited '
                  f'(originals kept in "{ORIG}").', '']
    open(os.path.join(out, 'report.md'), 'w').write('\n'.join(lines))
    for pl, vs in videos.items():
        open(os.path.join(out, f'videos - {pl}.txt'), 'w').write('\n'.join(sorted(vs)) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
