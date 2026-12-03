#!/usr/bin/env python3
"""Reels Studio - web app lokal. Jalankan: python app.py  (browser terbuka otomatis)."""
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import reels_core as core

BASE = Path(__file__).resolve().parent
ASSETS, OUTPUT, WORK, UI = BASE / "assets", BASE / "output", BASE / "workspace", BASE / "ui"
SETTINGS_FILE = BASE / "settings.json"

IMG = {".jpg", ".jpeg", ".png", ".webp"}
AUD = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}
VID = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
FONT = {".ttf", ".otf", ".woff", ".woff2"}
ASSET_RULES = {"template": IMG, "template_45": IMG, "cta": IMG, "cta_45": IMG, "music": AUD, "font": FONT}

JOBS = {}
LOCK = threading.Lock()


# ---------- util ----------
def safe_name(name):
    name = re.sub(r"[^\w\-. ]", "_", name, flags=re.UNICODE).strip(" .")
    return name or "clip"


def load_settings():
    try:
        raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return core.clean_settings({})
    if raw.get("v", 1) < 2:           # default animasi lama (fade) diganti "Tanpa"
        raw["anim_in"] = raw["anim_out"] = "none"
        raw["v"] = 2
        try:
            SETTINGS_FILE.write_text(json.dumps(core.clean_settings(raw), indent=2), encoding="utf-8")
        except OSError:
            pass
    return core.clean_settings(raw)


def save_settings(s):
    SETTINGS_FILE.write_text(json.dumps(s, indent=2), encoding="utf-8")


def tools_ok():
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def get_state():
    assets = {}
    for k in ASSET_RULES:
        p = core.find_asset(ASSETS, k)
        assets[k] = ({"url": f"/assets/{p.name}?v={int(p.stat().st_mtime)}", "size": p.stat().st_size}
                     if p else None)
    return {"ffmpeg": tools_ok(), "assets": assets, "settings": load_settings(),
            "output_dir": str(OUTPUT)}


def cleanup_workspace():
    WORK.mkdir(exist_ok=True)
    now = time.time()
    for d in WORK.iterdir():
        try:
            if d.is_dir() and now - d.stat().st_mtime > 86400:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def open_folder(path):
    path = str(path)
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


# ---------- render ----------
def render_worker(job, mode, items, s, ratios, music):
    P, priv = job["progress"], job["priv"]
    check = mode == "check"
    outdir = (OUTPUT / "_check" / job["id"]) if check else (OUTPUT / job["id"])
    if check and outdir.exists():
        shutil.rmtree(outdir, ignore_errors=True)
    outdir.mkdir(parents=True, exist_ok=True)
    rel = outdir.relative_to(OUTPUT).as_posix()
    job["outdir"] = outdir

    for t, pv in zip(P["tasks"], priv):
        if job["cancel"]:
            t["state"] = "cancel"
            continue
        t["state"] = "run"
        try:
            info = core.probe_video(pv["clip"])
            if not info:
                raise RuntimeError("File video tidak bisa dibaca.")
            dur, has_audio = info
            tsize = core.probe_size(pv["thumb"])
            tag = core.RATIOS[pv["ratio"]][2]
            suffix = f"_{tag}" if len(ratios) > 1 else ""
            out = outdir / (f"{pv['name']}{suffix}_draft.mp4" if check else f"{pv['name']}{suffix}.mp4")
            cmd, total = core.build_cmd(pv["clip"], pv["thumb"], pv["tpl"], pv["cta"], music, s,
                                        pv["ratio"], dur, has_audio, tsize, out, draft=check,
                                        vlayers=pv.get("vlayers"), tlayers=pv.get("tlayers"))

            def on_p(x, t=t):
                t["pct"] = round(x * (0.92 if check else 1.0), 3)

            ok, err = core.run_with_progress(cmd, total, on_p, job["holder"])
            if job["cancel"]:
                t["state"] = "cancel"
                out.unlink(missing_ok=True)
                continue
            if not ok:
                t["state"], t["msg"] = "fail", err or "ffmpeg gagal."
                continue
            files = {"video": f"/files/{rel}/{quote(out.name)}", "name": out.name}
            if check:
                sheet = outdir / f"{pv['name']}_{tag}_check.png"
                if core.contact_sheet(out, dur, s, sheet):
                    files["sheet"] = f"/files/{rel}/{quote(sheet.name)}"
            t["files"], t["pct"], t["state"] = files, 1.0, "ok"
        except Exception as e:  # noqa
            t["state"], t["msg"] = "fail", str(e)
    P["state"] = "cancelled" if job["cancel"] else "done"
    P["outdir"] = str(outdir)


def start_render(data):
    job = JOBS.get(data.get("job"))
    if not job:
        return 400, {"error": "Sesi tidak ditemukan. Muat ulang halaman."}
    if job["progress"].get("state") == "running" or any(
            j["progress"].get("state") == "running" for j in JOBS.values()):
        return 400, {"error": "Masih ada proses yang berjalan."}
    if not tools_ok():
        return 400, {"error": "FFmpeg belum terinstall."}
    mode = "check" if data.get("mode") == "check" else "final"
    s = core.clean_settings(data.get("settings"))
    save_settings(s)
    ratios = ["9:16", "4:5"] if s["ratio"] == "both" else [s["ratio"]]
    assets = {}
    for r in ratios:
        tpl, cta = core.assets_for(ASSETS, r)
        if not tpl:
            return 400, {"error": f"Template untuk {r} belum diupload."}
        if not cta:
            return 400, {"error": f"Gambar CTA untuk {r} belum diupload."}
        assets[r] = (tpl, cta)
    music = None
    if s["music_on"]:
        music = core.find_asset(ASSETS, "music")
        if not music:
            return 400, {"error": "Musik diaktifkan tapi file musik belum diupload."}

    tasks, priv, used = [], [], set()
    for it in data.get("items", []):
        rid = int(it["rid"])
        clip = next(iter(sorted(job["dir"].glob(f"r{rid}_clip.*"))), None)
        thumb = next(iter(sorted(job["dir"].glob(f"r{rid}_thumb.*"))), None)
        if not clip or not thumb:
            return 400, {"error": f"File untuk '{it.get('name')}' belum lengkap (clip/thumbnail)."}
        name = safe_name(str(it.get("name", f"clip{rid}")))
        if name in used:
            name = f"{name}_{rid}"
        used.add(name)
        for r in ratios:
            tag = core.RATIOS[r][2]
            vl = tl = None
            if s["card_video"]["on"]:
                vl = {k: job["dir"] / f"r{rid}_v{k}_{tag}.png" for k in ("grad", "title", "src")}
                if not all(v.exists() for v in vl.values()):
                    return 400, {"error": f"Layer judul video untuk '{it.get('name')}' ({r}) belum terkirim."}
            if s["card_thumb"]["on"]:
                tl = {k: job["dir"] / f"r{rid}_t{k}_{tag}.png" for k in ("grad", "title", "src")}
                if not all(v.exists() for v in tl.values()):
                    return 400, {"error": f"Layer judul thumbnail untuk '{it.get('name')}' ({r}) belum terkirim."}
            tasks.append({"label": f"{name}", "ratio": r, "state": "wait", "pct": 0, "msg": "", "files": None})
            priv.append({"clip": clip, "thumb": thumb, "name": name, "ratio": r,
                         "tpl": assets[r][0], "cta": assets[r][1], "vlayers": vl, "tlayers": tl})
    if not tasks:
        return 400, {"error": "Belum ada clip."}
    job["cancel"] = False
    job["progress"] = {"state": "running", "mode": mode, "tasks": tasks}
    job["priv"] = priv
    threading.Thread(target=render_worker, args=(job, mode, data["items"], s, ratios, music),
                     daemon=True).start()
    return 200, {"ok": True, "tasks": len(tasks)}


# ---------- http ----------
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # helpers
    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _body_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def _body_to(self, dest):
        remaining = int(self.headers.get("Content-Length") or 0)
        with open(dest, "wb") as f:
            while remaining > 0:
                chunk = self.rfile.read(min(1 << 20, remaining))
                if not chunk:
                    break
                f.write(chunk)
                remaining -= len(chunk)

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("localhost", "127.0.0.1", "[::1]")

    def _send_file(self, path, download=False):
        path = Path(path)
        if not path.is_file():
            return self._json({"error": "not found"}, 404)
        size = path.stat().st_size
        start, end, code = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            try:
                start = int(a) if a else 0
                end = int(b) if b else size - 1
                code = 206
            except ValueError:
                start, end, code = 0, size - 1, 200
        end = min(end, size - 1)
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if code == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            if download:
                self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
            self.end_headers()
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _under(self, root, rel):
        p = (root / unquote(rel)).resolve()
        return p if root.resolve() in p.parents else None

    # routes
    def do_GET(self):
        if not self._host_ok():
            return self._json({"error": "forbidden"}, 403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path in ("/", "/index.html"):
            return self._send_file(UI / "index.html")
        if u.path == "/api/state":
            return self._json(get_state())
        if u.path == "/api/progress":
            job = JOBS.get(q.get("job"))
            return self._json(job["progress"] if job else {"state": "none", "tasks": []})
        if u.path.startswith("/assets/"):
            p = self._under(ASSETS, u.path[8:])
            return self._send_file(p) if p else self._json({"error": "forbidden"}, 403)
        if u.path.startswith("/files/"):
            p = self._under(OUTPUT, u.path[7:])
            return self._send_file(p, download="dl" in q) if p else self._json({"error": "forbidden"}, 403)
        if u.path == "/api/zip":
            job = JOBS.get(q.get("job"))
            outdir = job and job.get("outdir")
            if not outdir or not outdir.exists():
                return self._json({"error": "Belum ada hasil."}, 404)
            tmp = Path(tempfile.mkstemp(suffix=".zip")[1])
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
                for f in sorted(outdir.glob("*.mp4")):
                    z.write(f, f.name)
            self._send_file(tmp, download=True)
            tmp.unlink(missing_ok=True)
            return
        return self._json({"error": "not found"}, 404)

    def _guard(self):
        if not self._host_ok() or self.headers.get("X-Reels") != "1":
            self._json({"error": "forbidden"}, 403)
            return False
        return True

    def do_POST(self):
        if not self._guard():
            return
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/api/asset":
            key, ext = q.get("key"), "." + re.sub(r"\W", "", q.get("ext", "")).lower()
            if key not in ASSET_RULES or ext not in ASSET_RULES[key]:
                return self._json({"error": "Format file tidak didukung."}, 400)
            ASSETS.mkdir(exist_ok=True)
            for old in ASSETS.glob(key + ".*"):
                old.unlink(missing_ok=True)
            self._body_to(ASSETS / f"{key}{ext}")
            return self._json(get_state())
        if u.path == "/api/settings":
            s = core.clean_settings(self._body_json())
            save_settings(s)
            return self._json({"ok": True, "settings": s})
        if u.path == "/api/job":
            jid = time.strftime("%Y-%m-%d_%H%M%S")
            d = WORK / jid
            d.mkdir(parents=True, exist_ok=True)
            JOBS[jid] = {"id": jid, "dir": d, "cancel": False, "holder": {}, "priv": [],
                         "progress": {"state": "idle", "tasks": []}}
            return self._json({"job": jid})
        if u.path == "/api/upload":
            job = JOBS.get(q.get("job"))
            kind = q.get("kind")
            rid = str(q.get("rid", ""))
            ext = "." + re.sub(r"\W", "", q.get("ext", "")).lower()
            if not job or not rid.isdigit():
                return self._json({"error": "Upload ditolak."}, 400)
            if kind in ("vgrad", "vtitle", "vsrc", "tgrad", "ttitle", "tsrc"):
                tag = q.get("tag")
                if tag not in ("9x16", "4x5") or ext != ".png":
                    return self._json({"error": "Upload kartu ditolak."}, 400)
                self._body_to(job["dir"] / f"r{rid}_{kind}_{tag}.png")
                return self._json({"ok": True})
            ok_ext = VID if kind == "clip" else IMG
            if kind not in ("clip", "thumb") or ext not in ok_ext:
                return self._json({"error": "Upload ditolak (format tidak didukung)."}, 400)
            for old in job["dir"].glob(f"r{rid}_{kind}.*"):
                old.unlink(missing_ok=True)
            self._body_to(job["dir"] / f"r{rid}_{kind}{ext}")
            return self._json({"ok": True})
        if u.path == "/api/render":
            code, obj = start_render(self._body_json())
            return self._json(obj, code)
        if u.path == "/api/cancel":
            job = JOBS.get(self._body_json().get("job"))
            if job:
                job["cancel"] = True
                proc = job["holder"].get("proc")
                if proc:
                    proc.terminate()
            return self._json({"ok": True})
        if u.path == "/api/open":
            job = JOBS.get(self._body_json().get("job"))
            target = (job and job.get("outdir")) or OUTPUT
            try:
                open_folder(target)
            except Exception as e:  # noqa
                return self._json({"error": str(e)}, 500)
            return self._json({"ok": True})
        if u.path == "/api/rename-hashtags":
            data = self._body_json()
            job = JOBS.get(data.get("job"))
            hashtags = re.sub(r'[\\/:*?"<>|]+', "", str(data.get("hashtags") or "")).strip()
            if not hashtags:
                return self._json({"error": "Hashtag masih kosong."}, 400)
            target = (job and job.get("outdir")) or OUTPUT
            if not target.exists():
                return self._json({"error": "Folder output tidak ditemukan."}, 404)
            mp4s = sorted(target.glob("*.mp4"))
            if not mp4s and target == OUTPUT:
                subs = sorted([d for d in OUTPUT.iterdir() if d.is_dir()], key=lambda d: d.stat().st_mtime, reverse=True)
                if subs:
                    target = subs[0]
                    mp4s = sorted(target.glob("*.mp4"))
            if not mp4s:
                return self._json({"error": "Tidak ada file .mp4 di folder output."}, 404)
            renamed = 0
            rename_map = {}
            for f in mp4s:
                stem = f.stem
                if stem.endswith(hashtags) or stem.endswith(f" {hashtags}"):
                    continue
                new_name = f"{stem} {hashtags}{f.suffix}"
                new_path = f.with_name(new_name)
                if new_path.exists():
                    continue
                f.rename(new_path)
                rename_map[f.name] = new_name
                renamed += 1
            if job and rename_map:
                rel = target.relative_to(OUTPUT).as_posix() if target != OUTPUT else ""
                for t in job.get("progress", {}).get("tasks", []):
                    files = t.get("files")
                    if files and files.get("name") in rename_map:
                        nn = rename_map[files["name"]]
                        files["name"] = nn
                        prefix = f"/files/{rel}/" if rel else "/files/"
                        files["video"] = f"{prefix}{quote(nn)}"
            return self._json({"ok": True, "renamed": renamed, "map": rename_map})
        return self._json({"error": "not found"}, 404)

    def do_DELETE(self):
        if not self._guard():
            return
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/api/asset" and q.get("key") in ASSET_RULES:
            for old in ASSETS.glob(q["key"] + ".*"):
                old.unlink(missing_ok=True)
            return self._json(get_state())
        return self._json({"error": "not found"}, 404)


def main():
    for d in (ASSETS, OUTPUT, WORK):
        d.mkdir(exist_ok=True)
    cleanup_workspace()
    port = int(os.environ.get("PORT", 8765))
    srv = None
    for p in range(port, port + 15):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if not srv:
        print("Tidak ada port yang kosong.")
        sys.exit(1)
    url = f"http://localhost:{port}"
    print(f"\n  Reels Studio jalan di {url}\n  (tutup jendela ini / tekan Ctrl+C untuk berhenti)\n")
    if not tools_ok():
        print("  [!] FFmpeg belum terdeteksi. Install dulu, lihat README.txt\n")
    if not os.environ.get("NO_BROWSER"):
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nSampai jumpa.")


if __name__ == "__main__":
    main()
