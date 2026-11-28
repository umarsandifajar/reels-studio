#!/usr/bin/env python3
"""
Versi terminal (batch folder). Memakai aset di folder assets/ dan pengaturan yang
disimpan dari web app (settings.json), jadi hasilnya sama persis.

  python make_reels.py --check            draft cepat + contact sheet
  python make_reels.py                    render final semua clip di input/
  python make_reels.py --music --ratio both --only clip-01 clip-02

Pasangan thumbnail: clip-01.mp4 + clip-01.jpg (nama sama) di folder input/.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import reels_core as core

BASE = Path(__file__).resolve().parent
VID = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
IMG = [".jpg", ".jpeg", ".png", ".webp"]


def die(msg):
    print(f"\n[ERROR] {msg}")
    sys.exit(1)


def find_thumb(clip):
    for ext in IMG:
        for e in (ext, ext.upper()):
            if clip.with_suffix(e).exists():
                return clip.with_suffix(e)
    return None


def main():
    ap = argparse.ArgumentParser(description="Batch reels maker")
    ap.add_argument("--check", action="store_true", help="draft cepat + contact sheet")
    ap.add_argument("--music", action="store_true")
    ap.add_argument("--ratio", choices=["9:16", "4:5", "both"])
    ap.add_argument("--only", nargs="+", metavar="NAMA")
    args = ap.parse_args()

    try:
        raw = json.loads((BASE / "settings.json").read_text(encoding="utf-8"))
    except Exception:
        raw = {}
    s = core.clean_settings(raw)
    if args.ratio:
        s["ratio"] = args.ratio
    if args.music:
        s["music_on"] = True
    ratios = ["9:16", "4:5"] if s["ratio"] == "both" else [s["ratio"]]

    assets = {}
    for r in ratios:
        tpl, cta = core.assets_for(BASE / "assets", r)
        if not tpl or not cta:
            die(f"Template / CTA untuk {r} belum ada di folder assets/ (template.png, cta.png).")
        assets[r] = (tpl, cta)
    music = core.find_asset(BASE / "assets", "music") if s["music_on"] else None
    if s["music_on"] and not music:
        die("Musik aktif tapi assets/music.* tidak ada.")

    in_dir, out_root = BASE / "input", BASE / "output"
    clips = sorted(p for p in in_dir.glob("*") if p.suffix.lower() in VID)
    if args.only:
        clips = [c for c in clips if c.stem in set(args.only)]
    if not clips:
        die("Tidak ada clip di folder input/")
    jobs = [(c, find_thumb(c)) for c in clips]
    for c, t in jobs:
        if not t:
            print(f"  [SKIP] {c.name} -> thumbnail {c.stem}.jpg/.png tidak ada")
    jobs = [(c, t) for c, t in jobs if t]
    if not jobs:
        die("Tidak ada clip yang siap.")

    out_dir = out_root / ("_check" if args.check else time.strftime("%Y-%m-%d_%H%M%S"))
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\nMode: {'CHECK' if args.check else 'FINAL'} | {', '.join(ratios)} | "
          f"masuk={s['anim_in']} keluar={s['anim_out']} | musik={'ya' if music else 'tidak'}\n")
    n, total_jobs, ok_n = 0, len(jobs) * len(ratios), 0
    for clip, thumb in jobs:
        info = core.probe_video(clip)
        if not info:
            print(f"  [GAGAL] {clip.name} tidak bisa dibaca")
            continue
        dur, has_audio = info
        tsize = core.probe_size(thumb)
        for r in ratios:
            n += 1
            tag = core.RATIOS[r][2]
            out = out_dir / f"{clip.stem}_{tag}{'_draft' if args.check else ''}.mp4"
            print(f"[{n}/{total_jobs}] {clip.name} -> {r} ...", end=" ", flush=True)
            t0 = time.time()
            cmd, total = core.build_cmd(clip, thumb, assets[r][0], assets[r][1], music, s, r,
                                        dur, has_audio, tsize, out, draft=args.check)
            ok, err = core.run_with_progress(cmd, total)
            if not ok:
                print("GAGAL\n    " + err.replace("\n", "\n    "))
                continue
            extra = ""
            if args.check:
                sheet = out_dir / f"{clip.stem}_{tag}_check.png"
                if core.contact_sheet(out, dur, s, sheet):
                    extra = f" | cek: {sheet.name}"
            ok_n += 1
            print(f"OK ({time.time() - t0:.1f}s){extra}")
    print(f"\nSelesai: {ok_n}/{total_jobs}. Hasil: {out_dir}")


if __name__ == "__main__":
    main()
