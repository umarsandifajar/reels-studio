"""Inti pemrosesan video (dipakai oleh app.py dan make_reels.py)."""
import json
import re
import subprocess
from pathlib import Path

RATIOS = {"9:16": (1080, 1920, "9x16"), "4:5": (1080, 1350, "4x5")}
# arah posisi "tersembunyi" untuk animasi geser (x, y)
SLIDE = {"slide_bottom": (0, 1), "slide_top": (0, -1), "slide_left": (-1, 0), "slide_right": (1, 0)}
ANIMS = ["none", "fade", "zoom"] + list(SLIDE)
TEXT_ANIMS = ["none", "fade", "up", "down", "left", "right"]
# arah gerak teks: masuk = posisi awal (offset), keluar = posisi akhir (offset); satuan = fraksi jarak
TEXT_IN_V = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}
TEXT_OUT_V = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
TEXT_DX, TEXT_DY, TEXT_STAGGER = 0.07, 0.04, 0.15   # jarak geser (fraksi lebar/tinggi) dan jeda berurutan (detik)

DEFAULT_SETTINGS = {
    "v": 3,                   # versi pengaturan (untuk migrasi default lama)
    "ratio": "9:16",          # "9:16" | "4:5" | "both"
    "fit": "cover",           # clip utama: cover (isi frame) | contain (utuh)
    "thumb_fit": "auto",      # auto | cover | contain
    "thumb_seconds": 3,
    "cta_seconds": 3,
    "anim_in": "none",
    "anim_out": "none",
    "anim_seconds": 0.5,
    "music_on": False,
    "music_volume": 0.15,
    "music_start": 0,         # detik awal bagian lagu yang dipakai
    "music_end": 0,           # detik akhir (0 = sampai lagu habis)
    "fps": 30,
    "crf": 18,
    "text_in": "none",        # animasi teks thumbnail (judul + source)
    "text_out": "none",
    "text_seconds": 0.5,
    "text_stagger": True,     # source dulu, lalu judul (keluar: judul dulu)
    "vtext_in": "none",       # animasi teks di video: mulai SETELAH thumbnail selesai
    "vtext_out": "none",      # selesai tepat sebelum slide CTA
    "vtext_seconds": 0.5,
    "vtext_stagger": True,
    "card_order": "below",    # kartu judul video: "below" (di bawah template) | "above"
}

CARD_FONTS = ["oswald", "bebas", "anton", "barlow", "montserrat", "poppins", "playfair", "user"]
CARD_LOGOS = ["dash", "youtube", "tiktok", "instagram", "none"]
_CARD_BASE = {"on": True, "font": "oswald", "size": 84, "grad_h": 50, "x": 0, "y": 0,
              "align": "left", "logo": "dash", "upper": True, "grad": "#0a0a12", "grad_o": 100,
              "accent": "#f0a81c", "src_color": "#f0a81c", "src_default": ""}
DEFAULT_CARDS = {
    "video": {**_CARD_BASE, "grad_h": 46, "grad": "#121a29", "logo": "youtube", "src_color": "#ffffff"},
    "thumb": {**_CARD_BASE, "grad_h": 55, "grad": "#05060a"},
}

_PROGRESS_KEYS = {"frame", "fps", "bitrate", "total_size", "out_time_us", "out_time_ms",
                  "out_time", "dup_frames", "drop_frames", "speed", "progress"}


def clean_settings(raw):
    raw = raw or {}
    s = dict(DEFAULT_SETTINGS)

    def num(k, lo, hi, cast=float):
        try:
            v = cast(raw.get(k, s[k]))
        except (TypeError, ValueError):
            v = s[k]
        s[k] = min(max(v, lo), hi)

    num("thumb_seconds", 0.5, 15)
    num("cta_seconds", 0.5, 15)
    num("anim_seconds", 0.1, 2)
    num("music_volume", 0.0, 1.0)
    num("text_seconds", 0.1, 2.0)
    num("vtext_seconds", 0.1, 2.0)
    num("music_start", 0.0, 36000.0)
    num("music_end", 0.0, 36000.0)
    num("fps", 24, 60, int)
    num("crf", 14, 30, int)
    if raw.get("ratio") in ("9:16", "4:5", "both"):
        s["ratio"] = raw["ratio"]
    if raw.get("fit") in ("cover", "contain"):
        s["fit"] = raw["fit"]
    if raw.get("thumb_fit") in ("auto", "cover", "contain"):
        s["thumb_fit"] = raw["thumb_fit"]
    for k in ("anim_in", "anim_out"):
        if raw.get(k) in ANIMS:
            s[k] = raw[k]
    s["music_on"] = bool(raw.get("music_on"))
    try:
        rv = float(raw.get("v", 1))
    except (TypeError, ValueError):
        rv = 1.0
    for k in ("text_in", "text_out", "vtext_in", "vtext_out"):
        if rv < 3:                      # pengaturan lama: default animasi teks jadi "Tanpa"
            continue
        if raw.get(k) in TEXT_ANIMS:
            s[k] = raw[k]
    for k in ("text_stagger", "vtext_stagger"):
        if k in raw:
            s[k] = bool(raw[k])
    if raw.get("card_order") in ("below", "above"):
        s["card_order"] = raw["card_order"]
    s["card_video"] = _clean_card(raw.get("card_video"), DEFAULT_CARDS["video"])
    s["card_thumb"] = _clean_card(raw.get("card_thumb"), DEFAULT_CARDS["thumb"])
    return s


def _clean_card(raw, d):
    raw = raw if isinstance(raw, dict) else {}
    c = dict(d)
    for k in ("on", "upper"):
        c[k] = bool(raw.get(k, d[k]))
    for k, lo, hi in (("size", 30, 220), ("grad_h", 0, 95), ("grad_o", 0, 100), ("x", -50, 50), ("y", -50, 50)):
        try:
            v = float(raw.get(k, d[k]))
        except (TypeError, ValueError):
            v = d[k]
        c[k] = min(max(v, lo), hi)
    if raw.get("font") in CARD_FONTS:
        c["font"] = raw["font"]
    if raw.get("align") in ("left", "center", "right"):
        c["align"] = raw["align"]
    if raw.get("logo") in CARD_LOGOS:
        c["logo"] = raw["logo"]
    for k in ("grad", "accent", "src_color"):
        v = raw.get(k)
        if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            c[k] = v
    sd = raw.get("src_default")
    if isinstance(sd, str):
        c["src_default"] = sd[:80]
    return c


def find_asset(assets_dir, key):
    for p in sorted(Path(assets_dir).glob(key + ".*")):
        if p.is_file():
            return p
    return None


def assets_for(assets_dir, ratio):
    """Template & CTA untuk rasio tertentu (pakai versi 4:5 kalau ada, kalau tidak pakai yang utama)."""
    tpl = cta = None
    if ratio == "4:5":
        tpl = find_asset(assets_dir, "template_45")
        cta = find_asset(assets_dir, "cta_45")
    return tpl or find_asset(assets_dir, "template"), cta or find_asset(assets_dir, "cta")


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe_video(path):
    p = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
              "-of", "json", str(path)])
    if p.returncode != 0:
        return None
    d = json.loads(p.stdout)
    try:
        dur = float(d["format"]["duration"])
    except (KeyError, ValueError):
        return None
    return dur, any(s.get("codec_type") == "audio" for s in d.get("streams", []))


def probe_audio_duration(path):
    p = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)])
    try:
        return float(json.loads(p.stdout)["format"]["duration"])
    except Exception:
        return 0.0


def probe_size(path):
    p = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
              "stream=width,height", "-of", "json", str(path)])
    try:
        st = json.loads(p.stdout)["streams"][0]
        return int(st["width"]), int(st["height"])
    except Exception:
        return 1080, 1920


def cover(w, h):
    return f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"


def contain_pad(w, h):
    return (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black")


def _thumb_graph(s, W, H, thumb_size, tsec):
    """Filter + posisi overlay untuk gambar thumbnail beserta animasi masuk/keluarnya."""
    ad = max(0.1, min(float(s["anim_seconds"]), tsec / 2))
    a_in, a_out = s["anim_in"], s["anim_out"]
    tw, th = thumb_size
    fit = s["thumb_fit"]
    if fit == "auto":
        fit = "cover" if abs((tw / th) / (W / H) - 1) < 0.04 else "contain"
    first = cover(W, H) if fit == "cover" else f"scale={W}:{H}:force_original_aspect_ratio=decrease"

    # layer thumbnail selalu dijadikan kanvas penuh W x H (transparan di sisa area)
    pre = [first, "setsar=1", "format=rgba", f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x00000000"]
    chain = []
    if a_in in ("fade", "zoom"):
        chain.append(f"fade=t=in:st=0:d={ad:.3f}:alpha=1")
    if a_out in ("fade", "zoom"):
        chain.append(f"fade=t=out:st={tsec - ad:.3f}:d={ad:.3f}:alpha=1")

    p_in = f"clip(t/{ad:.3f},0,1)"
    p_out = f"clip((t-{tsec - ad:.3f})/{ad:.3f},0,1)"
    zt = []
    if a_in == "zoom":
        zt.append(f"(1-0.15*pow(1-{p_in},3))")      # 0.85 -> 1
    if a_out == "zoom":
        zt.append(f"(1+0.12*pow({p_out},3))")        # 1 -> 1.12
    if zt:
        z = "*".join(zt)
        chain.append(f"scale=w='iw*{z}':h='ih*{z}':eval=frame")

    s_in = f"pow(1-{p_in},3)"
    s_out = f"pow({p_out},3)"
    dxi, dyi = SLIDE.get(a_in, (0, 0))
    dxo, dyo = SLIDE.get(a_out, (0, 0))

    def off(dim, di, do):
        terms = []
        if di:
            terms.append(f"({di})*{s_in}")
        if do:
            terms.append(f"({do})*{s_out}")
        return f"+{dim}*(" + "+".join(terms) + ")" if terms else ""

    x = f"(main_w-overlay_w)/2{off('main_w', dxi, dxo)}"
    y = f"(main_h-overlay_h)/2{off('main_h', dyi, dyo)}"
    return pre, chain, x, y


def _tcfg(s, kind):
    """Pengaturan animasi teks: kind = 'thumb' atau 'video'."""
    p = "text_" if kind == "thumb" else "vtext_"
    return {"in": s[p + "in"], "out": s[p + "out"], "seconds": s[p + "seconds"], "stagger": s[p + "stagger"]}


def _text_windows(cfg, t0, t1):
    """Durasi animasi (ad) dan jeda berurutan (st) untuk jendela waktu [t0, t1]."""
    st = TEXT_STAGGER if cfg["stagger"] else 0.0
    ad = max(0.05, min(float(cfg["seconds"]), max(t1 - t0, 0.2) / 2 - st))
    return ad, st


def _text_layer(cfg, W, H, t0, t1, part):
    """Filter + posisi overlay untuk layer teks ('title' / 'src').
    Animasi masuk mulai di t0, animasi keluar selesai di t1."""
    a_in, a_out = cfg["in"], cfg["out"]
    ad, st = _text_windows(cfg, t0, t1)
    in_d = st if (part == "title" and a_in != "none") else 0.0      # judul menyusul setelah source
    out_d = st if (part == "title" and a_out != "none") else 0.0    # judul pergi lebih dulu
    in_st, out_st = t0 + in_d, t1 - ad - out_d
    chain = [f"scale={W}:{H}", "setsar=1", "format=rgba"]
    if a_in != "none":
        chain.append(f"fade=t=in:st={in_st:.3f}:d={ad:.3f}:alpha=1")
    if a_out != "none":
        chain.append(f"fade=t=out:st={out_st:.3f}:d={ad:.3f}:alpha=1")
    rem_in = f"pow(1-clip((t-{in_st:.3f})/{ad:.3f},0,1),3)"
    rem_out = f"pow(clip((t-{out_st:.3f})/{ad:.3f},0,1),3)"
    vi = TEXT_IN_V.get(a_in, (0, 0))
    vo = TEXT_OUT_V.get(a_out, (0, 0))

    def off(dim, frac, ci, co):
        terms = []
        if ci:
            terms.append(f"({ci})*{rem_in}")
        if co:
            terms.append(f"({co})*{rem_out}")
        return f"{dim}*{frac}*(" + "+".join(terms) + ")" if terms else "0"

    return ",".join(chain), off("main_w", TEXT_DX, vi[0], vo[0]), off("main_h", TEXT_DY, vi[1], vo[1])


def build_cmd(clip, thumb, tpl, cta, music, s, ratio, dur, has_audio, thumb_size, out, draft=False,
              vlayers=None, tlayers=None):
    W, H, _ = RATIOS[ratio]
    if draft:
        W, H = int(W * 0.4), int(H * 0.4)
    fps, cta_s = s["fps"], s["cta_seconds"]
    tsec = min(float(s["thumb_seconds"]), dur)
    total = dur + cta_s
    fit = contain_pad if s["fit"] == "contain" else cover

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1",
           "-i", str(clip),
           "-i", str(tpl),
           "-loop", "1", "-framerate", str(fps), "-t", f"{tsec:.3f}", "-i", str(thumb),
           "-loop", "1", "-framerate", str(fps), "-t", f"{cta_s}", "-i", str(cta)]
    idx = 4
    vg_i = vt_i = vs_i = tg_i = tt_i = ts_i = m_i = None
    if vlayers:   # kartu judul di video: {"grad", "title", "src"}
        cmd += ["-i", str(vlayers["grad"])]
        vg_i, idx = idx, idx + 1
        for key in ("title", "src"):
            cmd += ["-loop", "1", "-framerate", str(fps), "-t", f"{dur:.3f}", "-i", str(vlayers[key])]
            if key == "title":
                vt_i = idx
            else:
                vs_i = idx
            idx += 1
    if tlayers:   # kartu judul di thumbnail: {"grad", "title", "src"}
        cmd += ["-i", str(tlayers["grad"])]
        tg_i, idx = idx, idx + 1
        for key in ("title", "src"):
            cmd += ["-loop", "1", "-framerate", str(fps), "-t", f"{tsec:.3f}", "-i", str(tlayers[key])]
            if key == "title":
                tt_i = idx
            else:
                ts_i = idx
            idx += 1
    use_music = bool(music)
    if use_music:
        cmd += ["-i", str(music)]
        m_i = idx

    pre, anim, ox, oy = _thumb_graph(s, W, H, thumb_size, tsec)
    f = [
        f"[0:v]{fit(W, H)},setsar=1,fps={fps},setpts=PTS-STARTPTS,format=rgba[base]",
        f"[1:v]{cover(W, H)},setsar=1,format=rgba[tpl]",
        f"[2:v]{','.join(pre)}[th0]",
    ]
    # thumbnail: gambar polos + gradient (satu layer, dianimasikan bersama). Teks punya animasi sendiri.
    th_src = "th0"
    if tg_i is not None:
        f.append(f"[{tg_i}:v]scale={W}:{H},format=rgba[tgrad]")
        f.append("[th0][tgrad]overlay=0:0:format=auto,format=rgba[th1]")
        th_src = "th1"
    f.append(f"[{th_src}]{','.join(anim) if anim else 'null'}[thb]")

    n = [0]

    def over(cur, layer, x="0", y="0", eof=False):
        n[0] += 1
        new = f"o{n[0]}"
        f.append(f"[{cur}][{layer}]overlay=x='{x}':y='{y}'{':eof_action=pass' if eof else ''}[{new}]")
        return new

    # kartu judul video: gradient (statis) + judul + source. Animasi teks mulai SETELAH thumbnail selesai
    # (tsec) dan selesai tepat sebelum slide CTA (dur).
    layers = []
    if vg_i is not None:
        vcfg = _tcfg(s, "video")
        f.append(f"[{vg_i}:v]scale={W}:{H},format=rgba[vgrad]")
        layers.append(("vgrad", "0", "0", False))
        for part, ti in (("title", vt_i), ("src", vs_i)):
            chain, tx, ty = _text_layer(vcfg, W, H, tsec, dur, part)
            f.append(f"[{ti}:v]{chain}[vx_{part}]")
            layers.append((f"vx_{part}", tx, ty, True))
    # urutan: clip -> kartu -> template -> thumbnail (atau template -> kartu) -> teks thumbnail
    cur = "base"
    if s["card_order"] == "above":
        cur = over(cur, "tpl")
    for label, x, y, eof in layers:
        cur = over(cur, label, x, y, eof)
    if s["card_order"] != "above":
        cur = over(cur, "tpl")
    cur = over(cur, "thb", ox, oy, True)
    tcfg = _tcfg(s, "thumb")
    for part, ti in (("title", tt_i), ("src", ts_i)):     # source paling atas
        if ti is None:
            continue
        chain, tx, ty = _text_layer(tcfg, W, H, 0.0, tsec, part)
        f.append(f"[{ti}:v]{chain}[tx_{part}]")
        cur = over(cur, f"tx_{part}", tx, ty, True)
    f += [
        f"[{cur}]format=yuv420p[vm]",
        f"[3:v]{cover(W, H)},setsar=1,fps={fps},format=yuv420p[cta]",
    ]
    if has_audio:
        f.append("[0:a]aresample=44100,aformat=channel_layouts=stereo,asetpts=N/SR/TB[a0]")
    else:
        f.append(f"anullsrc=r=44100:cl=stereo,atrim=duration={dur:.3f},asetpts=N/SR/TB[a0]")
    f.append(f"anullsrc=r=44100:cl=stereo,atrim=duration={cta_s},asetpts=N/SR/TB[a1]")
    f.append("[vm][a0][cta][a1]concat=n=2:v=1:a=1[vout][ac]")

    if use_music:
        mdur = probe_audio_duration(music)
        ms = max(0.0, float(s.get("music_start", 0)))
        me = float(s.get("music_end", 0))
        if mdur > 0:
            ms = min(ms, max(mdur - 1.0, 0.0))
            me = mdur if (me <= 0 or me > mdur) else me
        else:
            me = me if me > ms else ms + total
        if me - ms < 1.0:
            me = ms + 1.0
        seg = me - ms
        fade_start = max(total - 1.5, 0)
        chain = (f"[{m_i}:a]aresample=44100,aformat=channel_layouts=stereo,"
                 f"atrim=start={ms:.3f}:end={me:.3f},asetpts=N/SR/TB")
        if seg < total:   # bagian terpilih lebih pendek dari video -> diulang
            chain += f",aloop=loop=-1:size={int(seg * 44100)}:start=0"
        chain += (f",atrim=duration={total:.3f},asetpts=N/SR/TB,volume={s['music_volume']},"
                  f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_start:.3f}:d=1.5[m]")
        f.append(chain)
        f.append("[ac][m]amix=inputs=2:duration=first:dropout_transition=0,volume=2,"
                 "alimiter=limit=0.95[aout]")
        amap = "[aout]"
    else:
        amap = "[ac]"

    cmd += ["-filter_complex", ";".join(f), "-map", "[vout]", "-map", amap]
    if draft:
        cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "30"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(s["crf"])]
    cmd += ["-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            "-movflags", "+faststart"]
    if use_music:
        cmd += ["-t", f"{total:.3f}"]
    cmd.append(str(out))
    return cmd, total


def run_with_progress(cmd, total, on_progress=None, holder=None):
    """Jalankan ffmpeg, panggil on_progress(0..1). Return (ok, log_error_terakhir)."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace")
    if holder is not None:
        holder["proc"] = p
    tail = []
    for line in p.stdout:
        line = line.strip()
        key = line.split("=", 1)[0]
        if key in _PROGRESS_KEYS or key.startswith("stream_"):
            if key in ("out_time_us", "out_time_ms") and on_progress:
                try:
                    us = int(line.split("=", 1)[1])
                except ValueError:
                    continue
                if us >= 0:
                    on_progress(min(us / 1e6 / total, 1.0))
        elif line:
            tail.append(line)
    p.wait()
    if holder is not None:
        holder["proc"] = None
    return p.returncode == 0, "\n".join(tail[-8:])


def contact_sheet(video, dur, s, sheet_path):
    """7 frame -> 1 gambar: thumbnail masuk | thumbnail penuh | thumbnail keluar |
    judul video masuk | isi video | judul video keluar | CTA."""
    tsec = min(float(s["thumb_seconds"]), dur)
    ad_i = max(0.1, min(float(s["anim_seconds"]), tsec / 2))
    ad_t, _ = _text_windows(_tcfg(s, "thumb"), 0.0, tsec)
    ad_v, _ = _text_windows(_tcfg(s, "video"), tsec, dur)
    tcard, vcard = bool(s["card_thumb"]["on"]), bool(s["card_video"]["on"])
    last = max(dur - 0.05, 0)
    if tcard and s["text_in"] != "none":
        t1 = ad_t * 0.5
    elif s["anim_in"] != "none":
        t1 = ad_i * 0.5
    else:
        t1 = min(0.2, tsec / 2)
    t2 = tsec * 0.5
    if tcard and s["text_out"] != "none":
        t3 = tsec - ad_t * 0.5
    elif s["anim_out"] != "none":
        t3 = tsec - ad_i * 0.5
    else:
        t3 = max(tsec - 0.1, 0)
    t4 = tsec + (ad_v * 0.5 if (vcard and s["vtext_in"] != "none") else 0.2)
    t5 = last if dur <= tsec + 0.5 else tsec + (dur - tsec) / 2
    t6 = dur - (ad_v * 0.5 if (vcard and s["vtext_out"] != "none") else 0.1)
    t7 = dur + s["cta_seconds"] / 2
    times = [min(t, last) for t in (t1, t2, t3, t4, t5, t6)] + [t7]
    tmp = []
    for i, t in enumerate(times):
        png = Path(sheet_path).with_name(f"_tmp{i}.png")
        _run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
              "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(png)])
        tmp.append(png)
    if not all(p.exists() for p in tmp):
        return False
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for p in tmp:
        cmd += ["-i", str(p)]
    cmd += ["-filter_complex", f"hstack=inputs={len(tmp)}", str(sheet_path)]
    ok = _run(cmd).returncode == 0
    for p in tmp:
        p.unlink(missing_ok=True)
    return ok
