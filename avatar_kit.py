#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Muse Avatar Skill Pack v5.3-RC4.1. See job.demo.json and START_HERE.md."""
import json, math, os, re, subprocess, sys, tempfile, time, urllib.parse, urllib.request, wave
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
MAX_TEXT, MAX_SECONDS, TIMEOUT = 160, 20.0, 180
INTENTS = {"neutral", "greeting", "curious", "sleepy", "happy"}

def die(msg): print(json.dumps({"ok": False, "error": msg})); sys.exit(1)

def load_json_strict(path, max_bytes=65536):
    raw = Path(path).read_bytes()
    if len(raw) > max_bytes: die("json too large")
    def no_dup(pairs):
        d = {}
        for k, v in pairs:
            if k in d: raise ValueError("duplicate key")
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=no_dup,
                      parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))

def validate_character(c):
    allowed = {"schema_version","id","canvas","regions","neck_anchor","mouth_map",
               "expressions","backgrounds","motion","voice_hint","credit","iris"}
    if set(c) - allowed: die("unknown character fields")
    if c.get("schema_version") != 1: die("unsupported schema_version")
    if not ID_RE.match(c.get("id", "")): die("bad character id")
    w, h = c["canvas"]
    if not (0 < w <= 2048 and 0 < h <= 2048): die("bad canvas")
    for name, r in c["regions"].items():
        if len(r) != 4 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in r): die(f"bad region {name}")
        if not (0 <= r[0] < r[2] <= 1 and 0 <= r[1] < r[3] <= 1): die(f"region out of range {name}")
    for lst in ("expressions", "backgrounds"):
        if len(c.get(lst, [])) > 32 or not all(ID_RE.match(x) for x in c.get(lst, [])): die(f"bad {lst}")
    if not all(ID_RE.match(v) for v in c["mouth_map"].values()): die("bad mouth_map")
    m = c.get("motion", {})
    if abs(m.get("tilt_deg", 0)) > 5 or abs(m.get("breath_scale", 0)) > 0.02: die("motion out of range")
    return c

def safe_path(base, *parts):
    p = (base.joinpath(*parts)).resolve()
    if base.resolve() not in p.parents and p != base.resolve(): die("path escapes pack")
    return p

def load_image(path, canvas):
    Image.MAX_IMAGE_PIXELS = 4_500_000
    with Image.open(path) as im:
        if im.format not in ("PNG", "WEBP"): die(f"bad image format {path.name}")
        if getattr(im, "n_frames", 1) != 1: die("animated image rejected")
        im.verify()
    with Image.open(path) as im:
        im.load()
        if im.size != tuple(canvas): die(f"image size mismatch {path.name}")
        return im.convert("RGB")

def feather(w, h, f):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse([f, f, w - f, h - f], fill=255)
    return m.filter(ImageFilter.GaussianBlur(f / 1.5))

def patch(img, box, f=18):
    p = img.crop(box); p.putalpha(feather(p.width, p.height, f)); return p

def paste_rgba(frame, p, xy):
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0)); layer.paste(p, xy)
    return Image.alpha_composite(frame, layer)

def rz(img, size):
    rgb = img.convert("RGB").resize(size, Image.LANCZOS)
    rgb.putalpha(img.split()[3].resize(size, Image.LANCZOS)); return rgb

def cutout_alpha(base, cache_path, base_hash):
    import hashlib
    key = hashlib.sha256((base_hash + "flood42-v1").encode()).hexdigest()
    meta = cache_path.with_suffix(".json")
    if cache_path.exists() and meta.exists() and json.loads(meta.read_text()).get("key") == key:
        return Image.open(cache_path)
    a = np.asarray(base).astype(int); S = a.shape[0]
    bg = np.median(np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]]), axis=0)
    cand = np.abs(a - bg).max(2) < 42
    seen = np.zeros(cand.shape, bool); dq = deque()
    for x in range(S):
        for y in (0, S - 1):
            if cand[y, x] and not seen[y, x]: seen[y, x] = True; dq.append((y, x))
    for y in range(S):
        for x in (0, S - 1):
            if cand[y, x] and not seen[y, x]: seen[y, x] = True; dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
            ny, nx = y+dy, x+dx
            if 0 <= ny < S and 0 <= nx < S and cand[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True; dq.append((ny, nx))
    alpha = Image.fromarray(np.where(seen, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    alpha.save(cache_path); meta.write_text(json.dumps({"key": key}))
    return alpha

class Voicevox:
    def __init__(self, cfg):
        self.cfg = cfg; self.proc = None
        self.base = "http://127.0.0.1:50021"
    def _get(self, path):
        req = urllib.request.Request(self.base + path)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=10) as r: return r.read(1_000_000)
    def alive(self):
        try: self._get("/version"); return True
        except Exception: return False
    def ensure(self):
        if self.alive(): return
        engine = Path(self.cfg["voicevox_engine_dir"])
        self.proc = subprocess.Popen([str(engine / "run"), "--host", "127.0.0.1", "--port", "50021"],
                                     cwd=engine, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            if self.alive(): return
            time.sleep(1)
        die("voicevox engine did not start")
    def synth(self, text, style_id, pre=None, post=None):
        self.ensure()
        q = urllib.parse.urlencode({"text": text, "speaker": style_id})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(f"{self.base}/audio_query?{q}", data=b"", method="POST")
        with opener.open(req, timeout=30) as r: query = json.loads(r.read(1_000_000))
        query.update(self.cfg.get("voice_params", {}))
        if pre is not None: query["prePhonemeLength"] = pre
        if post is not None: query["postPhonemeLength"] = post
        req = urllib.request.Request(f"{self.base}/synthesis?speaker={style_id}",
            data=json.dumps(query).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with opener.open(req, timeout=60) as r: wav = r.read(10_000_000)
        return wav, query
    def close(self):
        if self.proc: self.proc.terminate()

def timeline(query):
    """[(start,end,kind,value)] kind: vowel|closed ; includes pre/post/pause."""
    speed = query.get("speedScale", 1.0)
    t = query.get("prePhonemeLength", 0.1) / speed
    events = []; phrase_starts = []
    for phrase in query["accent_phrases"]:
        phrase_starts.append(t)
        for mora in phrase["moras"]:
            cl = (mora.get("consonant_length") or 0) / speed
            vl = (mora.get("vowel_length") or 0) / speed
            cons = (mora.get("consonant") or "").lower()
            vowel = mora.get("vowel") or ""
            if cons in ("m", "b", "p") and cl > 0:
                events.append((t, t + cl, "closed", ""))
            if vowel.lower() in ("pau", "sil"):
                events.append((t + cl, t + cl + vl, "closed", ""))
            elif vowel:
                amt = 0.55 if vowel.isupper() else 1.0  # devoiced vowel: keep shape, lower opening
                events.append((t + cl, t + cl + vl, "vowel", (vowel.lower(), amt)))
            t += cl + vl
        # VOICEVOX interrogative upspeak: engine appends a 0.15s same-vowel mora
        # (before pause, scaled by speed) when phrase is interrogative and last pitch > 0.
        if phrase.get("is_interrogative") and phrase["moras"] and (phrase["moras"][-1].get("pitch") or 0) > 0:
            v = (phrase["moras"][-1].get("vowel") or "a").lower()
            if v not in ("pau", "sil", "cl"):
                events.append((t, t + 0.15 / speed, "vowel", (v, 0.7)))
                t += 0.15 / speed
        if phrase.get("pause_mora"):
            pl = (phrase["pause_mora"].get("vowel_length") or 0) / speed
            events.append((t, t + pl, "closed", "")); t += pl
    return events, t + query.get("postPhonemeLength", 0.1) / speed, phrase_starts

def extract_iris(base, eyes_box, cfg=None, pack=None):
    """Iris layer + sclera fill. cfg: {mode:auto|mask, color:{channel,diff_min,...}}.
    Per-eye relative validation; either eye failing -> None (both eyes fall back)."""
    cfg = cfg or {}
    a = np.asarray(base).astype(int)
    x1, y1, x2, y2 = eyes_box
    sub = a[y1:y2, x1:x2]
    if cfg.get("mode") == "mask" and pack is not None:
        mp = pack / "layers" / "iris_mask.png"
        if not mp.exists(): return None
        with Image.open(mp) as im:
            if im.size != base.size: return None
            m = np.asarray(im.convert("L"))[y1:y2, x1:x2] > 127
    else:
        col = cfg.get("color", {})
        ch = col.get("channel", "blue")  # dominant channel of iris colour
        diff = col.get("diff_min", 45)
        if ch == "blue":
            m = (sub[:, :, 2] > col.get("min", 110)) & (sub[:, :, 1] < col.get("other_max", 140)) & (sub[:, :, 2] - sub[:, :, 1] > diff)
        elif ch == "red":  # brown/amber/red iris: R dominant over B
            m = (sub[:, :, 0] > col.get("min", 90)) & (sub[:, :, 0] - sub[:, :, 2] > diff) & (sub[:, :, 0] - sub[:, :, 1] > col.get("rg_min", 15))
        elif ch == "green":
            m = (sub[:, :, 1] > col.get("min", 90)) & (sub[:, :, 1] - sub[:, :, 0] > diff)
        else:
            return None
    # cleanup: opening removes isolated pixels, closing fills holes (keeps highlights inside)
    mask_im = Image.fromarray((m * 255).astype(np.uint8))
    mask_im = mask_im.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(5))
    mask_im = mask_im.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(5))
    m = np.asarray(mask_im) > 0
    # per-eye relative validation
    mid = m.shape[1] // 2
    area = m.shape[0] * m.shape[1]
    for half in (m[:, :mid], m[:, mid:]):
        frac = half.sum() / max(1, area / 2)
        if not (0.004 < frac < 0.25): return None
    mask = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
    iris = base.crop(eyes_box).convert("RGBA"); iris.putalpha(mask.filter(ImageFilter.GaussianBlur(1.5)))
    sclera = base.crop(eyes_box).copy()
    arr = np.asarray(sclera).copy(); mm = np.asarray(mask) > 0
    for r in range(arr.shape[0]):
        idx = np.where(mm[r])[0]
        if len(idx) == 0: continue
        lo, hi = idx.min(), idx.max()
        left = arr[r, max(0, lo - 3)].astype(float); right = arr[r, min(arr.shape[1] - 1, hi + 3)].astype(float)
        for c in idx:
            f = (c - lo) / max(1, hi - lo)
            arr[r, c] = (left * (1 - f) + right * f).astype(np.uint8)
    sclera = Image.fromarray(arr).convert("RGBA")
    sclera.putalpha(feather(sclera.width, sclera.height, 14))
    return sclera, iris

_font_cache = {}
def draw_subtitle(img, text):
    from PIL import ImageDraw, ImageFont
    if "f" not in _font_cache:
        fp = Path(__file__).parent / "fonts" / "NotoSansTC-Regular.ttf"
        _font_cache["f"] = ImageFont.truetype(str(fp), 34) if fp.exists() else None
    font = _font_cache["f"]
    if font is None: return img
    d = ImageDraw.Draw(img, "RGBA")
    # wrap by pixel width, max 2 lines
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=font) > 640 and cur:
            lines.append(cur); cur = ch
        else: cur += ch
    if cur: lines.append(cur)
    if len(lines) > 3:
        lines = lines[:3]
    th = 44 * len(lines)
    d.rounded_rectangle([30, 720 - th - 28, 690, 720 - 16], 12, fill=(0, 0, 0, 150))
    for i, ln in enumerate(lines):
        w = d.textlength(ln, font=font)
        d.text(((720 - w) / 2, 720 - th - 22 + i * 44), ln, font=font, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    return img

def write_srt(path, intervals):
    def ts(t):
        ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
    out = []
    for i, (s0, s1, disp) in enumerate(intervals, 1):
        clean = " ".join(disp.replace("\r", " ").split("\n")).strip()
        out.append(f"{i}\n{ts(s0)} --> {ts(s1)}\n{clean}\n")
    Path(path).write_text("\n".join(out), encoding="utf-8")

def doctor():
    import shutil
    checks = {}
    checks["python"] = sys.version.split()[0]
    checks["pillow"] = Image.__version__ if hasattr(Image, "__version__") else "ok"
    checks["numpy"] = np.__version__
    checks["ffmpeg"] = shutil.which("ffmpeg") or "missing"
    checks["ffprobe"] = shutil.which("ffprobe") or "missing"
    cfg = load_json_strict(ROOT / "local.json") if (ROOT / "local.json").exists() else {}
    eng = Path(cfg.get("voicevox_engine_dir", ""))
    _run = eng / "run"
    checks["voicevox_engine"] = "present" if (_run.is_file() and _run.stat().st_size > 0 and os.access(_run, os.X_OK)) else "missing"
    checks["characters"] = sorted(p.name for p in (ROOT / "characters").iterdir() if p.is_dir()) if (ROOT / "characters").exists() else []
    checks["font"] = "present" if (ROOT / "fonts" / "NotoSansTC-Regular.ttf").exists() else "missing (burn subtitles downgrade to SRT)"
    missing = [k for k in ("ffmpeg", "voicevox_engine") if checks[k] == "missing"]
    if not checks["characters"]: missing.append("characters")
    for ch in checks["characters"]:
        pack = ROOT / "characters" / ch
        try:
            c = validate_character(load_json_strict(pack / "character.json"))
            for layer in ("base", "mouth_open", "eyes_closed"):
                load_image(safe_path(pack, "layers", f"{layer}.webp"), tuple(c["canvas"]))
        except SystemExit:
            missing.append(f"{ch}:invalid")
        except Exception:
            missing.append(f"{ch}:invalid")
    ok = not missing
    print(json.dumps({"ok": ok, "missing": missing, "checks": checks}, ensure_ascii=False))
    if not ok: sys.exit(1)

def render(job):
    lines = job.get("lines")
    if lines and job.get("text"): die("lines and text conflict: use one")
    subtitle_mode = job.get("subtitle_mode", "none")
    if subtitle_mode not in ("none","srt","burn","both"): die("bad subtitle_mode")
    line_meta = []
    if lines:
        if not isinstance(lines, list) or not lines or len(lines) > 12: die("bad lines")
        parts = []
        for ln in lines:
            if not isinstance(ln, dict) or not ln.get("speak"): die("each line needs speak")
            parts.append(ln["speak"])
            line_meta.append(ln)
        text = "".join(parts)
    else:
        text = job.get("text", "")
    if not text or len(text) > MAX_TEXT: die("text empty or too long")
    intent = job.get("intent", "neutral")
    if intent not in INTENTS: die("bad intent")
    char_id = job.get("character", "")
    if not ID_RE.match(char_id): die("bad character id")
    pack = safe_path(ROOT / "characters", char_id)
    c = validate_character(load_json_strict(pack / "character.json"))
    bg_name = job.get("background", c["backgrounds"][0] if c["backgrounds"] else None)
    warnings = []
    def optional_expression(name):
        if name is None:
            return None
        if not isinstance(name, str) or not ID_RE.fullmatch(name):
            die("bad expression id")
        if name not in c["expressions"] or not safe_path(pack, "expressions", name + ".webp").is_file():
            msg = f"{char_id}: missing optional expression {name}, using neutral"
            if msg not in warnings:
                warnings.append(msg)
                print(msg, file=sys.stderr)
            return None
        return name
    expr_name = optional_expression(job.get("expression"))
    if bg_name is not None and bg_name not in c["backgrounds"]: die("unknown background")
    cfg = load_json_strict(ROOT / "local.json")
    _o = job["output"]
    if "/" not in _o and "\\" not in _o:
        if not re.fullmatch(r"[A-Za-z0-9._-]+\.mp4", _o) or ".." in _o: die("bad output filename")
        out = Path(cfg.get("output_root", str(ROOT / "out"))) / _o
    else:
        out = Path(_o)
        if out.suffix != ".mp4" or ".." in out.parts: die("bad output path; use a single filename")
        root = Path(cfg.get("output_root", str(ROOT / "out"))).resolve()
        if root not in out.resolve().parents: die("output outside approved root; use a single filename")
    if out.exists() or out.is_symlink(): die("output exists, refusing overwrite")
    _srt = Path(str(out)[:-4] + ".srt")
    if subtitle_mode in ("srt", "both") and (_srt.exists() or _srt.is_symlink()): die("srt exists, refusing overwrite")

    canvas = c["canvas"]; W, H = canvas
    def box(name):
        r = c["regions"][name]
        return (int(r[0]*W), int(r[1]*H), int(r[2]*W), int(r[3]*H))
    mouth_box, eyes_box, face_box = box("mouth"), box("eyes"), box("face")
    base = load_image(safe_path(pack, "layers", "base.webp"), canvas)
    import hashlib
    base_hash = hashlib.sha256((pack / "layers" / "base.webp").read_bytes()).hexdigest()
    # clean rest mouth from base so mouth track owns the mouth region
    skin = base.getpixel((W // 2, int(H * 0.475)))
    overlay = Image.new("RGB", base.size, skin)
    m = Image.new("L", base.size, 0)
    ImageDraw.Draw(m).ellipse([mouth_box[0]+5, mouth_box[1]+10, mouth_box[2]-5, mouth_box[3]-10], fill=255)
    base_clean = Image.composite(overlay, base, m.filter(ImageFilter.GaussianBlur(10)))
    char = base_clean.convert("RGBA")
    if job.get("keep_original_background"):
        pass  # original composition preserved; no cutout, no scene change
    else:
        # preserve source alpha if the base image actually has transparency
        _src = Image.open(pack / "layers" / "base.webp")
        if _src.mode in ("RGBA", "LA") and _src.getchannel("A").getextrema()[0] < 250:
            char.putalpha(_src.getchannel("A").resize(char.size))
        else:
            char.putalpha(cutout_alpha(base_clean, Path(tempfile.gettempdir()) / f"avatar-alpha-{char_id}-{base_hash[:12]}.png", base_hash))
    mouths = {}
    for shape in set(c["mouth_map"].values()):
        mouths[shape] = patch(load_image(safe_path(pack, "layers", f"mouth_{shape}.webp"), canvas), mouth_box, 7)
    mouths["closed"] = patch(base, mouth_box, 7)
    eyes = patch(load_image(safe_path(pack, "layers", "eyes_closed.webp"), canvas), eyes_box)
    gaze_events = job.get("gaze_timeline") or []
    for ev in gaze_events:
        if not isinstance(ev.get("at_phrase"), int) or not (-1 <= ev.get("x", 0) <= 1): die("bad gaze_timeline")
    gaze = extract_iris(base, eyes_box, c.get("iris"), pack) if gaze_events else None
    expr_timeline = job.get("expression_timeline") or []
    for ev in expr_timeline:
        if not isinstance(ev.get("at_phrase"), int) or ev["at_phrase"] < 0: die("bad expression_timeline")
        ev["expression"] = optional_expression(ev.get("expression"))
    def make_expr(name):
        ep = patch(load_image(safe_path(pack, "expressions", f"{name}.webp"), canvas), face_box, 26)
        a = np.asarray(ep.split()[3]).copy()
        a[mouth_box[1]-face_box[1]:mouth_box[3]-face_box[1], mouth_box[0]-face_box[0]:mouth_box[2]-face_box[0]] = 0
        ep.putalpha(Image.fromarray(a).filter(ImageFilter.GaussianBlur(6)))
        return ep
    expr_patches = {None: None}
    expr_patch = None
    if expr_name:
        ep = patch(load_image(safe_path(pack, "expressions", f"{expr_name}.webp"), canvas), face_box, 26)
        # punch mouth hole: expression must not own the mouth
        a = np.asarray(ep.split()[3]).copy()
        a[mouth_box[1]-face_box[1]:mouth_box[3]-face_box[1], mouth_box[0]-face_box[0]:mouth_box[2]-face_box[0]] = 0
        ep.putalpha(Image.fromarray(a).filter(ImageFilter.GaussianBlur(6)))
        expr_patch = ep
    if job.get("keep_original_background"):
        bg = base.resize((720, 720), Image.LANCZOS)
    elif bg_name:
        bg = load_image(safe_path(pack, "backgrounds", f"{bg_name}.webp"), canvas).resize((720, 720), Image.LANCZOS)
    else:
        bg = Image.new("RGB", (720, 720), (245, 238, 228))
    vv = Voicevox(cfg)
    sub_intervals = []  # (start, end, display)
    try:
        if line_meta:
            import io as _io
            pcm, events, phrase_starts, offset, sr0 = b"", [], [], 0.0, None
            prof = job.get("profile") or {}
            for ln in line_meta:
                it = ln.get("intent")
                if prof and it:
                    if "pause_after" not in ln:
                        pa = prof.get("pause", {}).get("after_intent_s", {}).get(it, prof.get("pause", {}).get("base_s"))
                        if pa is not None: ln["pause_after"] = pa
                    if "expression" not in ln and it in prof.get("expression_map", {}):
                        ln["expression"] = prof["expression_map"][it]
                    if "gaze" not in ln and it in prof.get("gaze_map", {}):
                        ln["gaze"] = prof["gaze_map"][it]
            for _i, ln in enumerate(line_meta):
                _pre = 0.03 if _i > 0 and "pause_after" in line_meta[_i-1] else None
                _post = 0.03 if "pause_after" in ln and _i < len(line_meta)-1 else None
                if "intonation_delta" in ln:
                    _vp = dict(cfg.get("voice_params", {}))
                    _vp["intonationScale"] = round(_vp.get("intonationScale", 0.675) + float(ln["intonation_delta"]), 3)
                    vv.cfg = {**cfg, "voice_params": _vp}
                else:
                    vv.cfg = cfg
                wb, q = vv.synth(ln["speak"], c["voice_hint"]["style_id"], pre=_pre, post=_post)
                ev, tl, ps = timeline(q)
                with wave.open(_io.BytesIO(wb)) as w:
                    sr0 = w.getframerate(); frames_b = w.readframes(w.getnframes())
                line_dur = len(frames_b) / (2 * sr0)
                events += [(a + offset, b + offset, k, v) for a, b, k, v in ev]
                phrase_starts += [p + offset for p in ps]
                disp = ln.get("display", ln["speak"])
                if disp: sub_intervals.append((offset, offset + line_dur, disp))
                # per-line performance hints -> timeline events
                base_phrase = len(phrase_starts) - len(ps)
                if "expression" in ln:
                    expr_timeline = expr_timeline + [{"at_phrase": base_phrase, "expression": optional_expression(ln["expression"])}]
                if ln.get("gaze") in ("left", "right", "direct"):
                    gx = {"left": -0.8, "right": 0.8, "direct": 0.0}[ln["gaze"]]
                    gaze_events = gaze_events + [{"at_phrase": base_phrase, "x": gx}]
                pcm += frames_b; offset += line_dur
                if "pause_after" in ln and _i < len(line_meta)-1:
                    _pa = float(ln["pause_after"])
                    if not (0 <= _pa <= 2): die("bad pause_after")
                    _sil = int(max(0.0, _pa - 0.06) * sr0)
                    pcm += b"\x00\x00" * _sil; offset += _sil / sr0
            import io as _io2
            buf = _io2.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr0); w.writeframes(pcm)
            wav_bytes, tl_end = buf.getvalue(), offset
        else:
            wav_bytes, query = vv.synth(text, c["voice_hint"]["style_id"])
            events, tl_end, phrase_starts = timeline(query)
            if job.get("subtitle"):
                sub_intervals.append((0.0, tl_end, job["subtitle"]))
    finally:
        vv.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".avatar-job-", dir=out.parent) as td:
        os.chmod(td, 0o700)
        wav_path = Path(td) / "audio.wav"; wav_path.write_bytes(wav_bytes); os.chmod(wav_path, 0o600)
        with wave.open(str(wav_path)) as w:
            sr, n = w.getframerate(), w.getnframes()
        dur = n / sr
        if dur > MAX_SECONDS: die("audio too long")
        fps = 24
        if subtitle_mode in ("burn", "both") and (any(len(d) > 54 for _, _, d in sub_intervals) or not (ROOT / "fonts" / "NotoSansTC-Regular.ttf").exists()):
            subtitle_mode = "srt"  # downgrade: too long or font missing
        if subtitle_mode in ("burn", "both"):
            expanded = []
            for s0, s1, disp in sub_intervals:
                if len(disp) <= 42:
                    expanded.append((s0, s1, disp)); continue
                import re as _re
                parts = [p for p in _re.split(r"(?<=[，。！？、])", disp) if p]
                if len(parts) < 2:
                    expanded.append((s0, s1, disp)); continue
                total_chars = sum(len(p) for p in parts); cur = s0
                for p in parts:
                    seg = (s1 - s0) * len(p) / total_chars
                    expanded.append((cur, cur + seg, p)); cur += seg
            sub_intervals = expanded
        if gaze_events and not gaze:
            gaze = extract_iris(base, eyes_box, c.get("iris"), pack)
        n_frames = (n * fps + sr - 1) // sr + int(0.5 * fps)  # ceil + 0.5s rest tail, no -shortest
        WS = int(job.get("work_size", 720)); K = WS / W
        if not 128 <= WS <= 2048: die("work_size out of range")
        char_s = char.resize((WS, int(WS * H / W)), Image.LANCZOS)
        mb = tuple(int(v * K) for v in mouth_box); eb = tuple(int(v * K) for v in eyes_box)
        fb = tuple(int(v * K) for v in face_box)
        mouths = {k: rz(v, (mb[2]-mb[0], mb[3]-mb[1])) for k, v in mouths.items()}
        eyes = rz(eyes, (eb[2]-eb[0], eb[3]-eb[1]))
        if expr_patch: expr_patch = rz(expr_patch, (fb[2]-fb[0], fb[3]-fb[1]))
        if gaze: gaze = tuple(rz(g, (eb[2]-eb[0], eb[3]-eb[1])) for g in gaze)
        for ev in expr_timeline:
            if ev["expression"] not in expr_patches:
                expr_patches[ev["expression"]] = rz(make_expr(ev["expression"]), (fb[2]-fb[0], fb[3]-fb[1]))
        tilt_deg = 0 if job.get("keep_original_background") else c["motion"].get("tilt_deg", 1.1) * (1.4 if intent == "curious" else 0.5 if intent == "sleepy" else 1.0)
        breath = 0 if job.get("keep_original_background") else c["motion"].get("breath_scale", 0.004)
        blink_period = 4.5 if intent == "sleepy" else 3.4
        tmp_out = Path(td) / "out.mp4"
        ff = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "720x720",
                               "-r", str(fps), "-i", "-", "-i", str(wav_path),
                               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                               "-movflags", "+faststart", str(tmp_out)],
                              stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            for i in range(n_frames):
                tt = (i + 0.5) / fps
                frame = char_s.copy()
                cur_expr = expr_patch
                for ev in expr_timeline:
                    if ev["at_phrase"] < len(phrase_starts) and tt >= phrase_starts[ev["at_phrase"]] + ev.get("offset_frames", 0) / fps:
                        cur_expr = expr_patches.get(ev["expression"], cur_expr)
                if cur_expr:
                    fade_n = int(job.get("expression_fade_frames", 0))
                    if fade_n > 0 and expr_timeline:
                        last_t = max([phrase_starts[ev["at_phrase"]] + ev.get("offset_frames", 0) / fps for ev in expr_timeline if ev["at_phrase"] < len(phrase_starts)] or [0])
                        t01 = min(1.0, max(0.0, (tt - last_t) * fps / fade_n))
                        wgt = t01 * t01 * (3 - 2 * t01)
                        if wgt < 1.0:
                            ep2 = cur_expr.copy(); ep2.putalpha(ep2.split()[3].point(lambda a: int(a * wgt)))
                            frame = paste_rgba(frame, ep2, fb[:2])
                        else:
                            frame = paste_rgba(frame, cur_expr, fb[:2])
                    else:
                        frame = paste_rgba(frame, cur_expr, fb[:2])
                if gaze:
                    gx, prev_t, prev_x = 0.0, 0.0, 0.0
                    for ev in gaze_events:
                        if ev["at_phrase"] < len(phrase_starts):
                            et = phrase_starts[ev["at_phrase"]] + ev.get("offset_frames", 0) / fps
                            if tt >= et:
                                gx = prev_x + (ev["x"] - prev_x) * min(1.0, (tt - et) / 0.18)
                                prev_t, prev_x = et, ev["x"]
                    if abs(gx) > 0.02:
                        frame = paste_rgba(frame, gaze[0], eb[:2])
                        frame = paste_rgba(frame, gaze[1], (eb[0] + int(gx * 5), eb[1]))
                ph = (tt + 1.2) % blink_period
                blink = math.sin(math.pi * ph / 0.22) if ph < 0.22 else 0.0
                if tt > n_frames / fps - 0.4 and not job.get("close_eyes_end"): blink = 0.0
                if job.get("close_eyes_end") and tt > dur: blink = max(blink, min(1.0, (tt - dur) * 2))
                if blink > 0.02:
                    e = eyes.copy(); e.putalpha(e.split()[3].point(lambda a: int(a * blink)))
                    frame = paste_rgba(frame, e, eb[:2])
                shape, amt = "closed", 0.0
                for s0, e0, kind, val in events:
                    if s0 <= tt <= e0:
                        if kind == "vowel":
                            shape = c["mouth_map"].get(val[0], "open")
                            fade = min(0.06, (e0 - s0) / 3) if e0 > s0 else 0.01
                            amt = val[1] * min(1.0, (tt - s0) / fade, (e0 - tt) / fade)
                        break
                if shape == "closed" or amt <= 0.05:
                    frame = paste_rgba(frame, mouths["closed"], mb[:2])
                else:
                    mm = mouths[shape].copy()
                    mm.putalpha(mm.split()[3].point(lambda a: int(a * min(1.0, 0.55 + amt))))
                    frame = paste_rgba(frame, mm, mb[:2])
                    if amt < 0.35:
                        mc = mouths["closed"].copy()
                        mc.putalpha(mc.split()[3].point(lambda a: int(a * (1 - amt / 0.35))))
                        frame = paste_rgba(frame, mc, mb[:2])
                breathe = 1.0 + breath * math.sin(tt * 1.6)
                tilt = tilt_deg * math.sin(tt * 0.55)
                fr = frame.resize((int(WS * breathe), int(frame.height * breathe)), Image.LANCZOS)
                canvas_im = Image.new("RGBA", (WS, frame.height), (0, 0, 0, 0))
                canvas_im.paste(fr, ((WS - fr.width) // 2, frame.height - fr.height), fr)
                anchor = c.get("neck_anchor") or [0.5, 0.5125]
                canvas_im = canvas_im.rotate(tilt, resample=Image.BICUBIC,
                                             center=(anchor[0] * WS, anchor[1] * frame.height))
                small = canvas_im.resize((720, 720), Image.LANCZOS)
                comp = bg.copy(); comp.paste(small, (0, 18), small)
                if subtitle_mode in ("burn", "both") and sub_intervals:
                    for s0, s1, disp in sub_intervals:
                        if s0 <= tt < s1:
                            comp = draw_subtitle(comp, disp)
                            break
                ff.stdin.write(np.asarray(comp).tobytes())
            ff.stdin.close()
            err = ff.stderr.read().decode(errors="ignore")
            if ff.wait(timeout=TIMEOUT) != 0: die("ffmpeg failed: " + err[-300:])
        except BrokenPipeError:
            die("ffmpeg pipe broken")
        _published = []
        try:
            if subtitle_mode in ("srt", "both") and sub_intervals:
                _srt_out = Path(str(out)[:-4] + ".srt")
                _srt_tmp = Path(td) / "out.srt"
                write_srt(str(_srt_tmp), sub_intervals)
                os.link(_srt_tmp, _srt_out); _published.append(_srt_out)
            os.link(tmp_out, out); _published.append(out)
        except (FileExistsError, FileNotFoundError, OSError) as e:
            for p in _published: p.unlink(missing_ok=True)
            die(f"publish failed, rolled back: {e}")
    print(json.dumps({"ok": True, "output": str(out), "audio_seconds": round(dur, 3),
                      "timeline_end": round(tl_end, 3), "frames": n_frames,
                      "warnings": warnings, "credit": c.get("credit", "")}, ensure_ascii=False))

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "doctor":
        doctor()
    else:
        raw = sys.stdin.read(65536)
        render(json.loads(raw))
