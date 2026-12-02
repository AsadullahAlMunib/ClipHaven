#!/usr/bin/env python3
"""Local-only backend for ClipHaven Video & Audio Downloader (v3.4.1).
Developed by Md Asadullah Al Munib (https://github.com/AsadullahAlMunib/ClipHaven/)."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote
import urllib.request
from pathlib import Path
import threading
import subprocess
import signal
import shutil
import sys
import os
import json
import uuid
import re
import time
import webbrowser
import logging
import html as _html_mod

VERSION = "3.4.1"
AUTHOR = "Md Asadullah Al Munib"
REPO_URL = "https://github.com/AsadullahAlMunib/ClipHaven/"
IS_FROZEN = getattr(sys, "frozen", False)


def _resolve_bundle_dir(base_dir: Path | None = None, prefixes: tuple[Path, ...] | None = None) -> Path:
    """Locate UI assets (index.html, style.css, app.js, logo.svg) across repo, PyInstaller, npm, and PyPI wheel installs."""
    if IS_FROZEN:
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    local = base_dir if base_dir is not None else Path(__file__).resolve().parent
    if (local / "index.html").exists():
        return local
    search_prefixes = prefixes if prefixes is not None else (
        Path(sys.prefix),
        Path(sys.base_prefix),
        Path.home() / ".local",
    )
    for pref in search_prefixes:
        cand = pref / "share" / "cliphaven"
        if (cand / "index.html").exists():
            return cand
    return local


BUNDLE_DIR = _resolve_bundle_dir()
APP_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parent
HTML_FILE = BUNDLE_DIR / "index.html"
DEFAULT_FOLDER = (Path.home() / "Downloads" / "ClipHaven") if (Path.home() / "Downloads").exists() else (APP_DIR / "downloads")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

ALLOWED = {
    "youtube.com", "youtu.be", "youtube-nocookie.com", "facebook.com", "fb.watch", "fb.com", "fb.gg",
    "instagram.com", "instagr.am", "threads.net", "threads.com", "linkedin.com", "lnkd.in",
    "tiktok.com", "twitter.com", "x.com", "t.co", "reddit.com", "redd.it", "vimeo.com",
    "dailymotion.com", "dai.ly", "twitch.tv", "pinterest.com", "pin.it", "soundcloud.com", "snd.sc",
}
VALID_FORMATS = {"mp4", "mkv", "webm", "mp3", "m4a", "wav"}
VALID_QUALITIES = {"best", "2160", "1440", "1080", "720", "480", "360"}
from core.subtitles import (
    SUB_OR_THUMB_EXTS,
    SUB_TEXT_EXTS,  # noqa: F401
    SUB_SHIFT_MARKER,  # noqa: F401
    _SUB_TS_LINE_RE,  # noqa: F401
    _SUB_INLINE_TS_RE,  # noqa: F401
    parse_sub_timestamp_ms,  # noqa: F401
    format_sub_timestamp_ms,  # noqa: F401
    trim_and_shift_subtitle_text,  # noqa: F401
    trim_and_shift_subtitle_file,  # noqa: F401
    _has_active_video_file_in_dir,
    sync_clip_subtitles_in_dir,
)
from core.playlist import (
    _format_playlist_entry,
    _find_inner_continuation_token,  # noqa: F401
    _parse_youtube_video_item,  # noqa: F401
    _collect_playlist_videos_and_tokens,  # noqa: F401
    _extract_yt_items_and_token,  # noqa: F401
    _post_youtube_innertube_browse,  # noqa: F401
    _fetch_youtube_playlist_direct_continuations as _yt_fetch_direct_continuations,
    fetch_youtube_playlist_page1_fast as _yt_fetch_playlist_page1_fast,
)
MAX_JOBS = 40

lock = threading.Lock()
_ffmpeg_lock = threading.Lock()
jobs = {}
procs = {}
_FFMPEG_CACHED_PATH: str | None = None


def get_ytdlp_cmd() -> list[str]:
    return [sys.executable, "--run-ytdlp"] if IS_FROZEN else [sys.executable, "-m", "yt_dlp"]


def get_ffmpeg_path() -> str | None:
    """Locate ffmpeg binary path thread-safely and cache only when found."""
    global _FFMPEG_CACHED_PATH
    with _ffmpeg_lock:
        if _FFMPEG_CACHED_PATH and Path(_FFMPEG_CACHED_PATH).is_file():
            return _FFMPEG_CACHED_PATH

        exe_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
        for base in (APP_DIR, BUNDLE_DIR):
            candidate = base / exe_name
            if candidate.is_file() and candidate.stat().st_size > 0:
                if os.name != "nt" and not os.access(candidate, os.X_OK):
                    try:
                        candidate.chmod(0o755)
                    except Exception:
                        pass
                _FFMPEG_CACHED_PATH = str(candidate)
                return _FFMPEG_CACHED_PATH

        which_ff = shutil.which("ffmpeg")
        if which_ff:
            _FFMPEG_CACHED_PATH = which_ff
            return _FFMPEG_CACHED_PATH

        try:
            import imageio_ffmpeg
            pkg_ff = imageio_ffmpeg.get_ffmpeg_exe()
            if pkg_ff and Path(pkg_ff).is_file():
                local_target = APP_DIR / exe_name
                if not local_target.exists() or local_target.stat().st_size == 0:
                    tmp_target = APP_DIR / f"{exe_name}.{os.getpid()}.tmp"
                    try:
                        shutil.copyfile(pkg_ff, tmp_target)
                        if os.name != "nt":
                            tmp_target.chmod(0o755)
                        os.replace(tmp_target, local_target)
                        _FFMPEG_CACHED_PATH = str(local_target)
                        return _FFMPEG_CACHED_PATH
                    except Exception:
                        try:
                            tmp_target.unlink(missing_ok=True)
                        except Exception:
                            pass
                        _FFMPEG_CACHED_PATH = str(pkg_ff)
                        return _FFMPEG_CACHED_PATH
                _FFMPEG_CACHED_PATH = str(local_target)
                return _FFMPEG_CACHED_PATH
        except Exception:
            pass

        if os.name == "nt":
            winget_pkgs = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
            if winget_pkgs.exists():
                for exe in winget_pkgs.rglob("ffmpeg.exe"):
                    _FFMPEG_CACHED_PATH = str(exe)
                    return _FFMPEG_CACHED_PATH
        return None


def ffmpeg_available() -> bool:
    return get_ffmpeg_path() is not None


def _is_allowed_host(host: str) -> bool:
    h = (host or "").lower().rstrip(".")
    return any(h == d or h.endswith("." + d) for d in ALLOWED)


def extract_url(raw: str) -> str:
    if not raw:
        return ""
    s = str(raw).strip()
    m = re.search(r"https?://[^\s<>\"']+", s)
    if m:
        return m.group(0).rstrip(".,;)!]>")
    m_bare = re.search(r"(?:www\.)?(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}/[^\s<>\"']*", s)
    if m_bare:
        candidate = m_bare.group(0).rstrip(".,;)!]>")
        host_part = candidate.split("/", 1)[0].lower()
        if _is_allowed_host(host_part):
            return "https://" + candidate
    return s


def valid_url(raw: str) -> bool:
    url = extract_url(raw)
    try:
        p = urlparse(url)
    except Exception:
        return False
    if p.scheme != "https" or not p.hostname:
        return False
    return _is_allowed_host(p.hostname)


def validate_folder(folder) -> Path | None:
    if not folder or not str(folder).strip():
        return None
    raw = str(folder).strip()
    if re.match(r"^[a-zA-Z]:[\\/]*$", raw) or raw in {"/", "\\"}:
        return None
    try:
        raw_low = raw.lower()
        if raw_low.startswith("downloads/") or raw_low == "downloads":
            sub = raw[10:].lstrip("/\\") if raw_low.startswith("downloads/") else ""
            p = (Path.home() / "Downloads" / sub) if (Path.home() / "Downloads").exists() else (APP_DIR / "downloads" / sub)
        elif raw_low.startswith("internal storage/") or raw_low == "internal storage":
            sub = raw[17:].lstrip("/\\") if raw_low.startswith("internal storage/") else ""
            p = (Path.home() / "Downloads" / sub) if (Path.home() / "Downloads").exists() else (APP_DIR / "downloads" / sub)
        else:
            p = Path(raw).expanduser()
            if not p.is_absolute():
                p = (APP_DIR / p).resolve()
        resolved = str(p.resolve()).lower().rstrip("\\/")
        blocked = {str(x).lower().rstrip("\\/") for x in (Path.home().anchor, "C:\\", "D:\\", "/") if x}
        if resolved in blocked:
            return None
        p.mkdir(parents=True, exist_ok=True)
        return p if p.is_dir() else None
    except Exception:
        return None


def parse_timestamp(ts: str) -> int | None:
    if not ts or not str(ts).strip():
        return None
    s = str(ts).strip()
    if not re.match(r"^\d{1,3}(:\d{1,2}){0,2}$", s):
        return None
    parts = [int(x) for x in s.split(":")]
    if len(parts) == 2 and parts[1] < 60:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3 and parts[1] < 60 and parts[2] < 60:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return parts[0] if len(parts) == 1 else None


def format_seconds(sec: int) -> str:
    sec = max(0, int(sec))
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def terminate_process(proc: subprocess.Popen):
    if not proc:
        return
    try:
        if os.name == "nt":
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=4,
                )
            except Exception:
                try:
                    proc.send_signal(signal.CTRL_BREAK_EVENT)
                except Exception:
                    pass
                proc.terminate()
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=3)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def cleanup_partial_files(folder: Path, started_at: float, target_file: str = "", is_clip_job: bool = False):
    time.sleep(0.25)
    try:
        if target_file:
            tp = Path(target_file)
            stem = tp.stem
            # Clean up partial/temp files matching this specific download's filename stem
            for f in folder.iterdir():
                if not f.is_file():
                    continue
                if f.name.startswith(stem) and (
                    is_clip_job
                    or ".part" in f.name
                    or ".temp" in f.name
                    or f.suffix in {".ytdl", ".vtt", ".srt", ".webp"}
                    or re.search(r"\.f\d+\.", f.name)
                ):
                    try:
                        f.unlink(missing_ok=True)
                    except Exception:
                        pass
            return

        # Fallback when cancelled before Destination filename was printed:
        # Only sweep recent partial files if no other job is actively downloading in the same folder.
        with lock:
            other_active = any(
                v.get("state") in {"Queued", "Downloading"} and v.get("folder") == str(folder)
                for v in jobs.values()
            )
        if other_active:
            return

        for pattern in ("*.part*", "*.ytdl", "*.temp*", "*.f[0-9]*.*"):
            for f in folder.glob(pattern):
                try:
                    st = f.stat()
                    if max(st.st_mtime, st.st_ctime) >= started_at - 5:
                        f.unlink(missing_ok=True)
                except Exception:
                    pass
    except Exception:
        pass


def update(jid: str, **kwargs):
    with lock:
        if jid in jobs:
            if jobs[jid].get("state") == "Cancelled" and kwargs.get("state") != "Cancelled":
                return
            jobs[jid].update(kwargs, updated_at=time.time())


def prune_jobs():
    with lock:
        if len(jobs) <= MAX_JOBS:
            return
        done = [k for k, v in jobs.items() if v.get("state") in {"Complete", "Error", "Cancelled"}]
        for k in done[: max(0, len(jobs) - MAX_JOBS)]:
            jobs.pop(k, None)


_update_cache: dict = {"checked_at": 0.0, "data": None}
UPDATE_CACHE_TTL = 4 * 3600  # 4 hours to respect GitHub API rate limits
GITHUB_LATEST_RELEASE_API = "https://api.github.com/repos/AsadullahAlMunib/ClipHaven/releases/latest"


PUBLIC_RELEASE_TAG_RE = re.compile(r"^[vV](\d+\.\d+\.\d+)(?:[-+].*)?$")


def extract_public_release_version(tag_name: str) -> str | None:
    """Return normalized X.Y.Z only for public tags starting with v/V + X.Y.Z (allows -beta/+meta)."""
    m = PUBLIC_RELEASE_TAG_RE.match(str(tag_name or "").strip())
    return m.group(1) if m else None


def parse_semver(ver: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", str(ver or ""))
    return tuple(int(x) for x in nums[:4]) if nums else (0, 0, 0)


def is_newer_version(latest: str, current: str = VERSION) -> bool:
    return parse_semver(latest) > parse_semver(current)


def check_github_update(force: bool = False) -> dict:
    now = time.time()
    with lock:
        cached = _update_cache.get("data")
        if not force and cached and (now - _update_cache.get("checked_at", 0.0) < UPDATE_CACHE_TTL):
            return dict(cached)

    try:
        req = urllib.request.Request(
            GITHUB_LATEST_RELEASE_API,
            headers={
                "User-Agent": f"ClipHaven/{VERSION}",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status != 200:
                raise RuntimeError(f"GitHub API HTTP {resp.status}")
            rel = json.loads(resp.read().decode("utf-8", errors="replace"))

        raw_tag = str(rel.get("tag_name") or "").strip()
        tag = extract_public_release_version(raw_tag)
        if not tag:
            result = {
                "ok": True,
                "update_available": False,
                "current_version": VERSION,
                "latest_version": VERSION,
                "release_title": "",
                "release_notes": "",
                "release_url": f"{REPO_URL.rstrip('/')}/releases/latest",
                "is_android": False,
            }
            with lock:
                _update_cache["checked_at"] = now
                _update_cache["data"] = dict(result)
            return result
        notes = str(rel.get("body") or "Bug fixes and performance improvements.").strip()
        html_url = str(rel.get("html_url") or f"{REPO_URL.rstrip('/')}/releases/latest").strip()
        result = {
            "ok": True,
            "update_available": is_newer_version(tag, VERSION),
            "current_version": VERSION,
            "latest_version": tag,
            "release_title": str(rel.get("name") or f"ClipHaven v{tag}").strip(),
            "release_notes": notes[:4000],
            "release_url": html_url,
            "is_android": False,
        }
        with lock:
            _update_cache["checked_at"] = now
            _update_cache["data"] = dict(result)
        return result
    except Exception:
        with lock:
            if _update_cache.get("data"):
                return dict(_update_cache["data"])
        return {
            "ok": True,
            "update_available": False,
            "current_version": VERSION,
            "latest_version": VERSION,
            "release_title": "",
            "release_notes": "",
            "release_url": f"{REPO_URL.rstrip('/')}/releases/latest",
            "is_android": False,
        }


_info_cache: dict[str, dict] = {}
_YT_ID_RE = re.compile(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})")


def _extract_yt_id(url: str) -> str:
    m = _YT_ID_RE.search(url or "")
    return m.group(1) if m else ""


def _fetch_fast_oembed_info(clean_url: str, parsed, has_video_and_list: bool) -> dict | None:
    """Instant (~200ms) lightweight preview via official oEmbed APIs before falling back to yt-dlp."""
    host = (parsed.hostname or "").lower().rstrip(".")
    oembed_url = ""
    yt_id = ""
    is_playlist = has_video_and_list or "/playlist" in (parsed.path or "")

    if any(host == d or host.endswith("." + d) for d in ("youtube.com", "youtu.be", "youtube-nocookie.com")):
        yt_id = _extract_yt_id(clean_url)
        target = f"https://www.youtube.com/watch?v={yt_id}" if yt_id else clean_url
        oembed_url = f"https://www.youtube.com/oembed?url={quote(target, safe='')}&format=json"
    elif host == "tiktok.com" or host.endswith(".tiktok.com"):
        oembed_url = f"https://www.tiktok.com/oembed?url={quote(clean_url, safe='')}"
    elif host == "vimeo.com" or host.endswith(".vimeo.com"):
        oembed_url = f"https://vimeo.com/api/oembed.json?url={quote(clean_url, safe='')}"
    elif any(host == d or host.endswith("." + d) for d in ("dailymotion.com", "dai.ly")):
        oembed_url = f"https://www.dailymotion.com/services/oembed?url={quote(clean_url, safe='')}&format=json"
    elif any(host == d or host.endswith("." + d) for d in ("soundcloud.com", "snd.sc")):
        oembed_url = f"https://soundcloud.com/oembed?format=json&url={quote(clean_url, safe='')}"
    elif any(host == d or host.endswith("." + d) for d in ("reddit.com", "redd.it")):
        oembed_url = f"https://www.reddit.com/oembed?url={quote(clean_url, safe='')}"
    elif any(host == d or host.endswith("." + d) for d in ("twitter.com", "x.com")):
        oembed_url = f"https://publish.twitter.com/oembed?omit_script=true&url={quote(clean_url, safe='')}"

    if not oembed_url:
        return None

    try:
        req = urllib.request.Request(
            oembed_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        title = (data.get("title") or "").strip()
        if not title and any(host == d or host.endswith("." + d) for d in ("twitter.com", "x.com")):
            raw_html = str(data.get("html") or "")
            pm = re.search(r"<p[^>]*>([\s\S]*?)</p>", raw_html, re.I)
            if pm:
                title = _html_mod.unescape(re.sub(r"<[^>]+>", " ", pm.group(1))).strip()
                title = re.sub(r"\s+", " ", title)[:140]
            if not title and data.get("author_name"):
                title = f"{str(data.get('author_name')).strip()} on X"
        if not title:
            return None
        thumb = (data.get("thumbnail_url") or "").strip()
        if not thumb and yt_id:
            thumb = f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg"
        dur = data.get("duration")
        dur_sec = int(dur) if isinstance(dur, (int, float)) and dur > 0 else 0
        return {
            "title": title,
            "uploader": (data.get("author_name") or data.get("provider_name") or "Video").strip(),
            "duration": format_seconds(dur_sec) if dur_sec > 0 else "",
            "duration_seconds": dur_sec,
            "thumbnail": thumb,
            "is_playlist": is_playlist,
            "playlist_count": 2 if is_playlist else 1,
            "webpage_url": clean_url,
        }
    except Exception:
        return None



_OG_GENERIC_TITLES = {
    "log in", "login", "sign in", "sign up", "facebook", "instagram", "threads",
    "linkedin", "pinterest", "twitch", "x", "twitter", "just a moment...",
    "just a moment", "page not found", "content not found", "error", "watch",
}


def _extract_opengraph_from_html(html_text: str) -> tuple[str, str, str]:
    """Extract (title, image_url, site_name) from HTML <head> meta tags, rejecting login walls."""
    if not html_text:
        return ("", "", "")

    def _meta(names: tuple[str, ...]) -> str:
        for nm in names:
            esc = re.escape(nm)
            for pat in (
                rf"""<meta[^>]+(?:property|name)=["']{esc}["'][^>]+content=["']([^"']+)["']""",
                rf"""<meta[^>]+content=["']([^"']+)["'][^>]+(?:property|name)=["']{esc}["']""",
            ):
                m = re.search(pat, html_text, re.I)
                if m and m.group(1).strip():
                    return _html_mod.unescape(m.group(1).strip())
        return ""

    title = _meta(("og:title", "twitter:title"))
    image = _meta(("og:image", "og:image:secure_url", "twitter:image"))
    site = _meta(("og:site_name",))

    t_low = title.lower().strip()
    if (
        len(t_low) < 3
        or t_low in _OG_GENERIC_TITLES
        or t_low.startswith("log in")
        or t_low.startswith("sign in")
        or "log into facebook" in t_low
    ):
        return ("", "", "")
    if not image or not image.lower().startswith(("http://", "https://")):
        return ("", "", "")
    return (title[:200], image, site[:80])



def _parse_iso8601_duration(raw: str) -> int:
    """Parse ISO-8601 duration (e.g. PT1H2M3S, PT4M20S, PT45S) or integer seconds."""
    val = (raw or "").strip().upper()
    if not val:
        return 0
    if val.isdigit():
        return int(val)
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$", val)
    if not m:
        return 0
    h = int(m.group(1) or 0)
    mn = int(m.group(2) or 0)
    sec = int(float(m.group(3) or 0))
    return h * 3600 + mn * 60 + sec


def _extract_duration_from_html(html_text: str) -> int:
    """Extract video duration in seconds from OpenGraph/Schema.org meta tags or JSON-LD (zero extra requests)."""
    if not html_text:
        return 0
    for pat in (
        r"""<meta[^>]+(?:property|name|itemprop)=["'](?:video:duration|duration)["'][^>]+content=["']([^"']+)["']""",
        r"""<meta[^>]+content=["']([^"']+)["'][^>]+(?:property|name|itemprop)=["'](?:video:duration|duration)["']""",
        r'"duration"\s*:\s*"(PT[0-9HMS.]+)"',
        r'"lengthSeconds"\s*:\s*"(\d+)"',
    ):
        m = re.search(pat, html_text, re.I)
        if m:
            sec = _parse_iso8601_duration(m.group(1))
            if 0 < sec < 86400 * 7:
                return sec
    return 0


def _fetch_fast_youtube_duration(clean_url: str) -> int:
    """Fast (~0.3-0.6s) YouTube single-video duration lookup from lightweight HTML head before yt-dlp verifies."""
    yt_id = _extract_yt_id(clean_url)
    if not yt_id:
        return 0
    try:
        req = urllib.request.Request(
            f"https://www.youtube.com/watch?v={yt_id}&hl=en&gl=US",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
                "Cookie": "CONSENT=YES+cb.20210328-17-p0.en+FX+410",
            },
        )
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            if resp.status != 200:
                return 0
            chunk = resp.read(163840).decode("utf-8", errors="replace")
        return _extract_duration_from_html(chunk)
    except Exception:
        return 0

def _fetch_fast_opengraph_info(clean_url: str, parsed, has_video_and_list: bool) -> dict | None:
    """Fast (~0.3-0.8s) OpenGraph preview for Facebook, Instagram, Threads, LinkedIn, Pinterest & Twitch."""
    host = (parsed.hostname or "").lower().rstrip(".")
    og_domains = (
        "facebook.com", "fb.watch", "fb.com", "fb.gg",
        "instagram.com", "instagr.am",
        "threads.net", "threads.com",
        "linkedin.com", "lnkd.in",
        "pinterest.com", "pin.it",
        "twitch.tv",
    )
    if not any(host == d or host.endswith("." + d) for d in og_domains):
        return None
    try:
        req = urllib.request.Request(
            clean_url,
            headers={
                "User-Agent": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            if resp.status != 200:
                return None
            chunk = resp.read(65536).decode("utf-8", errors="replace")
        title, thumb, site = _extract_opengraph_from_html(chunk)
        if not title or not thumb:
            return None
        dur_sec = _extract_duration_from_html(chunk)
        return {
            "title": title,
            "uploader": site or host.removeprefix("www.").split(".")[0].capitalize(),
            "duration": format_seconds(dur_sec) if dur_sec > 0 else "",
            "duration_seconds": dur_sec,
            "duration_approx": bool(dur_sec > 0),
            "thumbnail": thumb,
            "is_playlist": has_video_and_list,
            "playlist_count": 2 if has_video_and_list else 1,
            "webpage_url": clean_url,
        }
    except Exception:
        return None

_preview_lock = threading.Lock()
_preview_proc: subprocess.Popen | None = None
_preview_stop_event: threading.Event | None = None
_preview_url: str = ""


def cancel_active_preview():
    """Immediately stop any running background playlist preview stream so downloads get 100% bandwidth/CPU."""
    global _preview_proc, _preview_stop_event, _preview_url
    with _preview_lock:
        ev = _preview_stop_event
        proc = _preview_proc
        url = _preview_url
        _preview_stop_event = None
        _preview_proc = None
        _preview_url = ""
    if ev:
        ev.set()
    if proc:
        terminate_process(proc)
    if url:
        with lock:
            if url in _info_cache and _info_cache[url].get("playlist_loading"):
                _info_cache[url]["playlist_loading"] = False
                entries_now = _info_cache[url].get("entries") or []
                if entries_now:
                    _info_cache[url]["playlist_count"] = len(entries_now)



def _snapshot_cached_info(cached: dict) -> dict:
    snap = dict(cached)
    if "entries" in cached and isinstance(cached["entries"], list):
        snap["entries"] = list(cached["entries"])
    return snap


def _fetch_youtube_playlist_direct_continuations(list_id: str, clean_url: str, stop_event: threading.Event, reported_count: int = 0) -> bool:
    return _yt_fetch_direct_continuations(
        list_id,
        clean_url,
        stop_event,
        reported_count=reported_count,
        info_cache=_info_cache,
        cache_lock=lock,
    )


def _fetch_playlist_page_dict(clean_url: str, has_list_param: bool, start_idx: int = 1, end_idx: int = 100) -> dict | None:
    data = None
    try:
        import yt_dlp  # type: ignore
        ydl_opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": False if has_list_param else True,
            "extract_flat": "in_playlist",
            "socket_timeout": 15 if (has_list_param and start_idx > 1) else 10,
            "source_address": "0.0.0.0",
        }
        if has_list_param:
            if start_idx > 1:
                ydl_opts["playliststart"] = start_idx
            if end_idx > 0:
                ydl_opts["playlistend"] = end_idx
        else:
            ydl_opts["extractor_args"] = {"youtube": {"player_client": ["android"], "player_skip": ["webpage", "configs"]}}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            data = ydl.extract_info(clean_url, download=False)
    except Exception:
        data = None

    if isinstance(data, dict):
        return data

    if has_list_param:
        playlist_flags = ["--yes-playlist", "--flat-playlist"]
        if start_idx > 1:
            playlist_flags.extend(["--playlist-start", str(start_idx)])
        if end_idx > 0:
            playlist_flags.extend(["--playlist-end", str(end_idx)])
        extractor_flags: list[str] = []
    else:
        playlist_flags = ["--no-playlist"]
        extractor_flags = ["--extractor-args", "youtube:player_client=android;player_skip=webpage,configs"]

    cmd = get_ytdlp_cmd() + [
        "--dump-single-json",
        "--force-ipv4",
        "--socket-timeout",
        "15" if (has_list_param and start_idx > 1) else "10",
        *playlist_flags,
        *extractor_flags,
        "--no-warnings",
        "--",
        clean_url,
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", timeout=18, cwd=str(APP_DIR))
    if res.returncode != 0 or not res.stdout.strip():
        if start_idx == 1:
            err_lines = [line.strip() for line in res.stderr.splitlines() if line.strip()]
            err_msg = next((x for x in reversed(err_lines) if "ERROR:" in x), err_lines[-1] if err_lines else "Could not fetch video details.")
            raise RuntimeError(err_msg.replace("ERROR:", "").strip()[:300])
        return None

    raw_out = res.stdout.strip()
    try:
        return json.loads(raw_out)
    except json.JSONDecodeError:
        json_line = next((ln.strip() for ln in reversed(raw_out.splitlines()) if ln.strip().startswith("{")), raw_out.splitlines()[-1])
        return json.loads(json_line)


def fetch_video_info(url: str, full: bool = False, verify: bool = False) -> dict:
    global _preview_stop_event, _preview_url
    clean_url = extract_url(url)
    if not valid_url(clean_url):
        raise ValueError("Enter a valid HTTPS video URL (YouTube, Facebook, Instagram, LinkedIn, TikTok, X, etc.).")

    with lock:
        if clean_url in _info_cache:
            c = _info_cache[clean_url]
            has_verified_dur = bool(c.get("duration")) and not bool(c.get("duration_approx"))
            if not full or (has_verified_dur and not verify) or c.get("is_playlist"):
                return _snapshot_cached_info(c)

    parsed = urlparse(clean_url)
    qs = parse_qs(parsed.query)
    has_list_param = bool(qs.get("list")) or "/playlist" in (parsed.path or "")
    has_video_and_list = bool(qs.get("list")) and bool(qs.get("v") or parsed.hostname in {"youtu.be"})

    # 1. Fast-path: try lightweight oEmbed API (~0.2s) or OpenGraph (~0.4s) for single videos (when not a playlist URL)
    if not has_list_param and not full:
        fast_info = _fetch_fast_oembed_info(clean_url, parsed, False) or _fetch_fast_opengraph_info(clean_url, parsed, False)
        if fast_info:
            fast_info["entries"] = []
            fast_info["playlist_loading"] = False
            with lock:
                if len(_info_cache) >= 64:
                    _info_cache.pop(next(iter(_info_cache)), None)
                _info_cache[clean_url] = dict(fast_info)
            return fast_info

    stop_event = threading.Event()
    if has_list_param:
        cancel_active_preview()
        with _preview_lock:
            _preview_stop_event = stop_event
            _preview_url = clean_url

    # 2. Fetch Page 1 (items 1..100): try direct YouTube ytInitialData (~0.5-1s) first, then fallback to proven yt-dlp flat-playlist
    data = None
    if has_list_param:
        yt_list_id_fast = (qs.get("list") or [""])[0].strip()
        if yt_list_id_fast:
            data = _yt_fetch_playlist_page1_fast(yt_list_id_fast)
    try:
        if not isinstance(data, dict):
            data = _fetch_playlist_page_dict(clean_url, has_list_param, 1, 100)
    except Exception:
        if has_video_and_list:
            fast_info = _fetch_fast_oembed_info(clean_url, parsed, True)
            if fast_info:
                fast_info["entries"] = []
                fast_info["playlist_loading"] = False
                return fast_info
        raise

    if not isinstance(data, dict):
        if has_video_and_list:
            fast_info = _fetch_fast_oembed_info(clean_url, parsed, True)
            if fast_info:
                fast_info["entries"] = []
                fast_info["playlist_loading"] = False
                return fast_info
        raise RuntimeError("Could not fetch video details.")

    raw_entries_obj = data.get("entries")
    initial_raw: list[dict] = []
    entries_iter = None
    is_loading_more = False

    if isinstance(raw_entries_obj, list):
        initial_raw = [e for e in raw_entries_obj if isinstance(e, dict)]
    elif raw_entries_obj is not None:
        entries_iter = iter(raw_entries_obj)
        exhausted = False
        for _ in range(100):
            if stop_event.is_set():
                exhausted = True
                break
            try:
                item = next(entries_iter)
                if isinstance(item, dict):
                    initial_raw.append(item)
            except StopIteration:
                exhausted = True
                break
            except Exception:
                exhausted = True
                break
        is_loading_more = not exhausted

    playlist_entries = [_format_playlist_entry(entry, idx) for idx, entry in enumerate(initial_raw, 1)]
    is_playlist = has_list_param or data.get("_type") == "playlist" or bool(playlist_entries)
    dur = data.get("duration")
    thumb = data.get("thumbnail") or (data["thumbnails"][-1].get("url", "") if data.get("thumbnails") else "")
    if not thumb and is_playlist and initial_raw:
        first = initial_raw[0]
        thumb = first.get("thumbnail") or (first["thumbnails"][-1].get("url", "") if first.get("thumbnails") else "")
    if not thumb:
        yt_id = _extract_yt_id(clean_url)
        if yt_id:
            thumb = f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg"

    reported_count = int(data.get("playlist_count") or data.get("n_entries") or 0) if isinstance(data.get("playlist_count") or data.get("n_entries"), (int, float)) else 0
    has_more_pages = bool(
        is_playlist
        and not is_loading_more
        and (len(playlist_entries) >= 95 or reported_count > len(playlist_entries))
    )
    result = {
        "title": data.get("title") or "Untitled video",
        "uploader": data.get("uploader") or data.get("channel") or data.get("creator") or data.get("extractor_key") or "Video",
        "duration": format_seconds(int(dur)) if isinstance(dur, (int, float)) and dur > 0 else "",
        "duration_seconds": int(dur) if isinstance(dur, (int, float)) else 0,
        "duration_approx": False,
        "thumbnail": thumb,
        "is_playlist": is_playlist,
        "playlist_count": max(len(playlist_entries), reported_count) if (playlist_entries or reported_count) else (2 if is_playlist else 1),
        "playlist_loading": bool((is_loading_more or has_more_pages) and is_playlist),
        "entries": playlist_entries,
        "webpage_url": data.get("webpage_url") or clean_url,
    }
    with lock:
        if len(_info_cache) >= 64 and clean_url not in _info_cache:
            _info_cache.pop(next(iter(_info_cache)), None)
        _info_cache[clean_url] = dict(result)
        _info_cache[clean_url]["entries"] = list(playlist_entries)

    if has_more_pages:
        yt_list_id = (qs.get("list") or [""])[0].strip()

        def _fetch_remaining_pages():
            next_start = len(playlist_entries) + 1
            page_size = 150
            try:
                handled = _fetch_youtube_playlist_direct_continuations(yt_list_id, clean_url, stop_event, reported_count) if yt_list_id else False
                while not handled and not stop_event.is_set():
                    next_end = next_start + page_size - 1
                    p_data = _fetch_playlist_page_dict(clean_url, True, next_start, next_end)
                    if stop_event.is_set() or not isinstance(p_data, dict):
                        break
                    p_entries = [e for e in (p_data.get("entries") or []) if isinstance(e, dict)]
                    if not p_entries:
                        break
                    with lock:
                        cached = _info_cache.get(clean_url)
                        if not cached:
                            break
                        cur_idx = len(cached["entries"])
                        for item in p_entries:
                            cur_idx += 1
                            cached["entries"].append(_format_playlist_entry(item, cur_idx))
                        cached["playlist_count"] = max(int(cached.get("playlist_count") or 0), len(cached["entries"]))
                    if len(p_entries) < page_size or (reported_count > 0 and next_end >= reported_count):
                        break
                    next_start += page_size
            except Exception:
                pass
            finally:
                with lock:
                    cached = _info_cache.get(clean_url)
                    if cached:
                        cached["playlist_loading"] = False
                        if cached.get("entries"):
                            cached["playlist_count"] = len(cached["entries"])

        threading.Thread(target=_fetch_remaining_pages, daemon=True).start()

    if is_loading_more and entries_iter is not None:
        def _stream_remaining_entries():
            idx_counter = len(playlist_entries)
            try:
                for item in entries_iter:
                    if stop_event.is_set():
                        break
                    if not isinstance(item, dict):
                        continue
                    idx_counter += 1
                    formatted = _format_playlist_entry(item, idx_counter)
                    with lock:
                        cached = _info_cache.get(clean_url)
                        if not cached:
                            break
                        cached["entries"].append(formatted)
                        cached["playlist_count"] = max(int(cached.get("playlist_count") or 0), len(cached["entries"]))
                        if not cached.get("thumbnail"):
                            t_url = item.get("thumbnail") or (item["thumbnails"][-1].get("url", "") if item.get("thumbnails") else "")
                            if t_url:
                                cached["thumbnail"] = t_url
            except Exception:
                pass
            finally:
                with lock:
                    cached = _info_cache.get(clean_url)
                    if cached:
                        cached["playlist_loading"] = False
                        if cached.get("entries"):
                            cached["playlist_count"] = len(cached["entries"])

        threading.Thread(target=_stream_remaining_entries, daemon=True).start()

    return _snapshot_cached_info(_info_cache[clean_url])


_PLAYLIST_ITEMS_RE = re.compile(r"^\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*$")


def compress_playlist_indices(indices) -> str:
    """Compress 1-based playlist video numbers into compact start-end ranges (e.g. '1-50,52-500')."""
    if not indices:
        return ""
    cleaned: list[int] = sorted(
        {int(x) for x in indices if isinstance(x, (int, str)) and str(x).strip().isdigit() and int(x) > 0}
    )
    if not cleaned:
        return ""
    ranges: list[str] = []
    start = prev = cleaned[0]
    for cur in cleaned[1:]:
        if cur == prev + 1:
            prev = cur
        else:
            ranges.append(f"{start}" if start == prev else f"{start}-{prev}")
            start = prev = cur
    ranges.append(f"{start}" if start == prev else f"{start}-{prev}")
    return ",".join(ranges)


def validate_playlist_items(raw: str) -> str | None:
    if not raw or not str(raw).strip():
        return ""
    cleaned = re.sub(r"\s+", "", str(raw))
    if not _PLAYLIST_ITEMS_RE.match(cleaned):
        return None
    # Also compress comma-separated individual integers if passed uncompressed
    if "-" not in cleaned and "," in cleaned:
        parts = [int(p) for p in cleaned.split(",") if p.isdigit()]
        return compress_playlist_indices(parts)
    return cleaned


def _is_youtube_client_error(msg: str) -> bool:
    """Detect YouTube client/format blocks so desktop downloads can fall back to web+default clients."""
    low = (msg or "").lower()
    return any(
        tok in low
        for tok in (
            "precondition check failed",
            "please sign in",
            "sign in to confirm",
            "http error 400",
            "http error 403",
            "requested format is not available",
            "nsig extraction failed",
        )
    )


def _is_rate_limit_error(msg: str) -> bool:
    """Detect HTTP 429 / throttling / rate-limit errors so downloads can retry safely with 4 fragments."""
    low = (msg or "").lower()
    return any(
        tok in low
        for tok in (
            "http error 429",
            "429: too many requests",
            "too many requests",
            "rate limit",
            "rate-limit",
            "ratelimit",
            "throttl",
        )
    )


def download(
    jid: str,
    url: str,
    folder: str,
    quality: str,
    fmt_choice: str,
    start_time: str = "",
    end_time: str = "",
    subtitles: bool = False,
    embed_thumbnail: bool = False,
    allow_playlist: bool = False,
    duration_hint: int = 0,
    playlist_items: str = "",
):
    proc, started_at, out = None, time.time(), validate_folder(folder)
    saved_file = ""
    is_clip_job = False
    sub_watcher_stop = threading.Event()
    sub_sync_lock = threading.Lock()
    try:
        if out is None:
            raise ValueError("Invalid or inaccessible save folder.")
        cancel_active_preview()
        clean_url = extract_url(url)
        logging.info("Starting download [%s] %s", jid, clean_url)

        ffmpeg_bin = get_ffmpeg_path()
        has_ffmpeg = ffmpeg_bin is not None
        has_aria2c = bool(shutil.which("aria2c"))

        clip_suffix = ""
        clip_duration = 0
        s_sec = parse_timestamp(start_time) if start_time else 0
        e_sec = parse_timestamp(end_time) if end_time else None
        if (start_time and s_sec is None) or (end_time and e_sec is None) or (e_sec is not None and s_sec is not None and e_sec <= s_sec):
            raise ValueError("Invalid clip time range. Use MM:SS or HH:MM:SS.")

        is_clip_job = bool((s_sec and s_sec > 0) or e_sec is not None)
        if fmt_choice in {"mp3", "m4a", "wav"} and not has_ffmpeg and fmt_choice in {"mp3", "wav"}:
            raise RuntimeError(f"FFmpeg is required to convert audio to {fmt_choice.upper()}. Run setup-and-run.bat or choose M4A / MP4.")
        if is_clip_job:
            if not has_ffmpeg:
                raise RuntimeError("FFmpeg is required for cutting/trimming video clips.")
            if e_sec is not None:
                clip_duration = max(1, e_sec - (s_sec or 0))
            elif duration_hint and duration_hint > (s_sec or 0):
                clip_duration = max(1, int(duration_hint) - (s_sec or 0))
            clip_suffix = f" [clip {(start_time or '0').replace(':', '-')}_to_{(end_time or 'end').replace(':', '-')}]"

        expect_srt_subs = bool(subtitles and has_ffmpeg and fmt_choice in {"mp4", "mkv"})

        def _build_cmd(concurrent_fragments: int = 6, allow_aria2c: bool = True, use_fallback_client: bool = False) -> list[str]:
            use_aria2c = bool(allow_aria2c and has_aria2c and not is_clip_job)
            yt_client_arg = (
                "youtube:player_client=android,web,default;skip=translated_subs"
                if use_fallback_client
                else "youtube:player_client=android;skip=translated_subs"
            )
            c = get_ytdlp_cmd() + [
                "--yes-playlist" if allow_playlist else "--no-playlist",
                "--force-ipv4",
                "--concurrent-fragments",
                str(concurrent_fragments),
                "--buffer-size",
                "64K",
                "--retries",
                "10",
                "--fragment-retries",
                "10",
                "--socket-timeout",
                "20",
                "--newline",
                "--progress",
                "--no-mtime",
                "--windows-filenames",
                "--extractor-args",
                yt_client_arg,
            ]
            if not is_clip_job:
                if use_aria2c:
                    c.extend([
                        "--downloader",
                        "http,https:aria2c",
                        "--downloader-args",
                        "aria2c:-x 8 -s 8 -k 1M --file-allocation=none --console-log-level=warn",
                    ])
                else:
                    c.extend(["--http-chunk-size", "10M"])
            if allow_playlist:
                c.append("--ignore-errors")
                if playlist_items:
                    c.extend(["--playlist-items", playlist_items])
            if ffmpeg_bin:
                c.extend(["--ffmpeg-location", ffmpeg_bin])

            if fmt_choice in {"mp3", "m4a", "wav"}:
                c.extend(["-x", "--audio-format", fmt_choice, "--audio-quality", "0"])
            elif has_ffmpeg:
                h_filter = "" if quality == "best" else f"[height<={quality}]"
                if fmt_choice == "mp4":
                    fmt = f"bv*{h_filter}[ext=mp4]+ba[ext=m4a]/bv*{h_filter}+ba/b{h_filter}[ext=mp4]/b"
                else:
                    fmt = f"bv*{h_filter}+ba/b{h_filter}/b"
                c.extend(["--format", fmt, "--merge-output-format", fmt_choice])
            else:
                c.extend(["--format", "b" if quality == "best" else f"b[height<={quality}]/b"])

            if is_clip_job:
                c.extend([
                    "--download-sections",
                    f"*{s_sec or 0}-{e_sec if e_sec is not None else 'inf'}",
                    "--no-embed-chapters",
                    "--downloader-args",
                    "ffmpeg:-stats -v warning",
                ])

            if subtitles and fmt_choice in {"mp4", "mkv", "webm"}:
                # On YouTube, every original auto-caption track has a <lang>-orig key AND a duplicate <lang> alias.
                # Using ".*-orig" on YouTube downloads only 1 track (cutting CC download & FFmpeg conversion time in half).
                is_yt = any(d in clean_url.lower() for d in ("youtube.com", "youtu.be", "youtube-nocookie.com"))
                sub_langs_expr = ".*-orig" if is_yt else ".*-orig,bn.*,en.*"
                c.extend([
                    "--write-subs",
                    "--write-auto-subs",
                    "--sub-langs",
                    sub_langs_expr,
                    "--compat-options",
                    "no-keep-subs",
                    "--ignore-errors",
                ])
                if has_ffmpeg:
                    if fmt_choice in {"mp4", "mkv"}:
                        c.extend(["--convert-subs", "srt"])
                    if is_clip_job and clip_duration > 0:
                        c.extend(["--postprocessor-args", f"EmbedSubtitle+ffmpeg_o:-t {clip_duration}"])
                    c.append("--embed-subs")

            if embed_thumbnail and has_ffmpeg and fmt_choice in {"mp4", "mkv", "mp3", "m4a"}:
                # Convert WebP thumbnails to JPG first so MP4/M4A/MP3 containers never reject the cover art format.
                c.extend(["--convert-thumbnails", "jpg", "--embed-thumbnail"])

            c.extend(["--output", str(out / f"%(title).160B{clip_suffix}.%(ext)s"), "--", clean_url])
            return c

        with lock:
            if jobs.get(jid, {}).get("state") == "Cancelled":
                cleanup_partial_files(out, started_at, saved_file, is_clip_job)
                return

        update(
            jid,
            state="Downloading",
            title="Preparing clip cutter…" if is_clip_job else "Starting download",
            detail="Connecting to media stream…",
            percent=0,
            indeterminate=is_clip_job,
            speed="",
            eta="",
            stage="Cutting clip" if is_clip_job else "Preparing",
        )

        child_env = os.environ.copy()
        child_env["PYTHONUNBUFFERED"] = "1"
        popen_kwargs = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", cwd=str(APP_DIR), bufsize=1, env=child_env)
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        else:
            popen_kwargs["start_new_session"] = True

        recent, stream_count = [], 0
        pl_idx, pl_total = 0, 0
        clip_started_ts = time.time()
        media_phase_started = False

        def _try_sync_subs():
            if not (is_clip_job and subtitles):
                return
            if not media_phase_started and not _has_active_video_file_in_dir(out, started_at, clip_suffix):
                return
            with sub_sync_lock:
                sync_clip_subtitles_in_dir(
                    out,
                    started_at,
                    float(s_sec or 0),
                    float(e_sec) if e_sec is not None else None,
                    clip_suffix,
                    expect_srt=expect_srt_subs,
                )

        if is_clip_job and subtitles:
            def _sub_watcher():
                while not sub_watcher_stop.wait(0.35):
                    _try_sync_subs()

            threading.Thread(target=_sub_watcher, daemon=True).start()

        def _run_attempt(cmd_args: list[str]) -> int:
            nonlocal proc, recent, stream_count, pl_idx, pl_total, clip_started_ts, media_phase_started, saved_file
            recent, stream_count = [], 0
            clip_started_ts = time.time()
            media_phase_started = False
            proc = subprocess.Popen(cmd_args, **popen_kwargs)
            with lock:
                if jobs.get(jid, {}).get("state") == "Cancelled":
                    terminate_process(proc)
                else:
                    procs[jid] = proc

            for raw in proc.stdout:
                with lock:
                    if jobs.get(jid, {}).get("state") == "Cancelled":
                        terminate_process(proc)
                        break
                line = raw.strip()
                if not line:
                    continue
                recent = (recent + [line])[-15:]

                m_pl = re.search(r"\[download\] Downloading (?:item|video)\s+(\d+)\s+of\s+(\d+)", line, re.I)
                if m_pl:
                    pl_idx, pl_total = int(m_pl.group(1)), int(m_pl.group(2))
                    stream_count = 0
                    media_phase_started = False
                    update(
                        jid,
                        playlist_index=pl_idx,
                        playlist_total=pl_total,
                        playlist_done=max(0, pl_idx - 1),
                        playlist_left=max(0, pl_total - pl_idx),
                        percent=0,
                        indeterminate=False,
                        speed="",
                        eta="",
                        stage=f"Video {pl_idx}/{pl_total}",
                        title=f"Downloading video {pl_idx} of {pl_total}…",
                        detail=line[:600],
                    )
                    continue

                for pat, inc in (
                    (r"\[download\] Destination:\s+(.+)$", 1),
                    (r'\[Merger\] Merging formats into "(.+?)"', 0),
                    (r"\[ExtractAudio\] Destination:\s+(.+)$", 0),
                    (r"\[VideoRemuxer\] Remuxing video from \w+ to \w+; Destination:\s+(.+)$", 0),
                    (r"\[download\]\s+(.+?)\s+has already been downloaded", 0),
                ):
                    m = re.search(pat, line)
                    if m:
                        candidate_file = m.group(1).strip().strip('"')
                        if Path(candidate_file).suffix.lower() not in SUB_OR_THUMB_EXTS:
                            saved_file = candidate_file
                            media_phase_started = True
                            stream_count += inc
                            if inc > 0:
                                clip_started_ts = time.time()

                prog = re.search(
                    r"\[download\]\s+([\d.]+)%(?:\s+of\s+~?\s*[\d.]+\s*\w+)?(?:\s+at\s+(?:([\d.]+\s*\w+/s)|Unknown\s*\w*/s))?(?:\s+ETA\s+([\d:]+))?",
                    line,
                )
                aria_prog = None if prog else re.search(
                    r"\[#[0-9a-fA-F]+\s+[^\s(]+\((\d+)%\).*?DL:([\d.]+\s*\w+)(?:\s+ETA:([^\s\]]+))?",
                    line,
                )
                dl_elapsed = re.search(
                    r"\[download\]\s+([\d.]+\s*\w+)(?:\s+at\s+([\d.]+\s*\w+/s))?\s+\((\d{2}):(\d{2}):(\d{2})\)",
                    line,
                )
                ff_prog = re.search(r"time=(\d{2}):(\d{2}):(\d{2}(?:\.\d+)?)", line)
                if (
                    ff_prog
                    or dl_elapsed
                    or "Input #0," in line
                    or "Output #0," in line
                    or "Downloading 1 time ranges" in line
                    or "[Merger]" in line
                    or "Merging formats" in line
                    or "[EmbedSubtitle]" in line
                ):
                    media_phase_started = True

                if is_clip_job and subtitles:
                    _try_sync_subs()

                line_clean_units = re.sub(r"([KMGTP])iB", r"\1B", line)
                kw = {"detail": line_clean_units[:600]}

                if prog or aria_prog:
                    m_p = prog or aria_prog
                    pct = float(m_p.group(1))
                    base_label = (
                        "Cutting & downloading clip"
                        if is_clip_job
                        else ("Downloading audio" if fmt_choice in {"mp3", "m4a", "wav"} else ("Downloading video" if stream_count <= 1 else "Downloading audio track"))
                    )
                    stage_label = f"Video {pl_idx}/{pl_total}" if pl_total > 1 else ("Cutting clip" if is_clip_job else base_label)
                    raw_sp = (m_p.group(2) or "").strip()
                    if aria_prog and raw_sp and not raw_sp.endswith("/s"):
                        raw_sp += "/s"
                    sp_clean = re.sub(r"([KMGTP])iB", r"\1B", raw_sp)
                    kw.update(
                        percent=pct,
                        indeterminate=False,
                        speed=sp_clean,
                        eta=(m_p.group(3) or "").strip(),
                        stage=stage_label,
                        title=f"{base_label} ({pct:.0f}%)" + (f" [{pl_idx}/{pl_total}]" if pl_total > 1 else ""),
                    )
                elif dl_elapsed:
                    sp_str = re.sub(r"([KMGTP])iB", r"\1B", (dl_elapsed.group(2) or "").strip())
                    cur_sec = int(dl_elapsed.group(3)) * 3600 + int(dl_elapsed.group(4)) * 60 + int(dl_elapsed.group(5))
                    if clip_duration > 0 and cur_sec > 0:
                        pct = min(99.0, max(1.0, (cur_sec / clip_duration) * 100.0))
                        wall_elapsed = max(0.5, time.time() - clip_started_ts)
                        rate = cur_sec / wall_elapsed
                        eta_str = format_seconds(int(max(0.0, clip_duration - cur_sec) / rate)) if rate > 0 else ""
                        kw.update(
                            percent=pct,
                            indeterminate=False,
                            speed=sp_str,
                            eta=eta_str,
                            stage="Cutting clip",
                            title=f"Cutting & downloading clip ({pct:.0f}%)",
                        )
                    else:
                        kw.update(
                            indeterminate=True,
                            speed=sp_str,
                            eta="",
                            stage="Cutting clip",
                            title=f"Cutting clip ({format_seconds(cur_sec)} processed)…",
                        )
                elif ff_prog and is_clip_job:
                    cur_sec = int(ff_prog.group(1)) * 3600 + int(ff_prog.group(2)) * 60 + float(ff_prog.group(3))
                    sp_match = re.search(r"speed=\s*([\d.]+)x", line)
                    sp_val = float(sp_match.group(1)) if sp_match else 0.0
                    sp_str = f"{sp_val:.1f}x" if sp_val > 0 else ""
                    if clip_duration > 0:
                        pct = min(99.0, max(1.0, (cur_sec / clip_duration) * 100.0))
                        eta_str = format_seconds(int(max(0.0, clip_duration - cur_sec) / sp_val)) if sp_val > 0 else ""
                        kw.update(
                            percent=pct,
                            indeterminate=False,
                            speed=sp_str,
                            eta=eta_str,
                            stage="Cutting clip",
                            title=f"Cutting & encoding clip ({pct:.0f}%)",
                        )
                    else:
                        kw.update(
                            indeterminate=True,
                            speed=sp_str,
                            eta="",
                            stage="Cutting clip",
                            title=f"Cutting clip ({format_seconds(int(cur_sec))} processed)…",
                        )

                if "Downloading 1 time ranges" in line or (
                    "[download] Destination:" in line and saved_file and saved_file in line
                ):
                    if is_clip_job and "percent" not in kw:
                        kw.update(title="Cutting & downloading clip…", stage="Cutting clip", indeterminate=True)
                    elif not is_clip_job and "percent" not in kw:
                        kw.update(title="Downloading media stream…", stage="Downloading", indeterminate=True)
                elif "Merging formats" in line or "[Merger]" in line:
                    kw.update(title="Merging video & audio (almost done)…", stage="Merging", speed="", eta="", indeterminate=True)
                elif "[ExtractAudio]" in line:
                    kw.update(title="Converting audio format…", stage="Converting audio", speed="", eta="", indeterminate=True)
                elif "Writing video subtitles" in line or "[SubtitlesConvertor]" in line:
                    kw.update(title="Preparing subtitles (CC)…", stage="Subtitles (CC)", speed="", eta="", indeterminate=True)
                elif "[EmbedSubtitle]" in line:
                    kw.update(title="Embedding subtitles (CC)…", stage="Subtitles (CC)", speed="", eta="", indeterminate=True)
                elif "Downloading video thumbnail" in line or "[ThumbnailsConvertor]" in line:
                    kw.update(title="Preparing cover art…", stage="Cover art", speed="", eta="", indeterminate=True)
                elif "[EmbedThumbnail]" in line:
                    kw.update(title="Embedding cover art / thumbnail…", stage="Embedding cover", speed="", eta="", indeterminate=True)

                if saved_file:
                    kw["file_path"] = saved_file
                update(jid, **kw)

            return proc.wait()

        rc = _run_attempt(_build_cmd(concurrent_fragments=6, allow_aria2c=True))
        with lock:
            _cancelled_after_first = jobs.get(jid, {}).get("state") == "Cancelled"
        _has_saved_after_first = bool(saved_file and Path(saved_file).is_file() and Path(saved_file).stat().st_size > 0)
        if rc != 0 and not _cancelled_after_first and not _has_saved_after_first:
            recent_joined = "\n".join(recent)
            if _is_rate_limit_error(recent_joined):
                logging.warning("Rate limit detected on [%s]; retrying safely with 4 concurrent fragments.", jid)
                update(
                    jid,
                    title="Rate limited — retrying safely…",
                    detail="Server rate-limited 6 threads; automatically switching to 4 parallel fragments…",
                    indeterminate=True,
                    speed="",
                    eta="",
                    stage="Retrying",
                )
                time.sleep(1.5)
                rc = _run_attempt(_build_cmd(concurrent_fragments=4, allow_aria2c=False))
            elif _is_youtube_client_error(recent_joined):
                logging.warning("YouTube fast client rejected [%s]; retrying with web+default fallback.", jid)
                update(
                    jid,
                    title="Retrying with full extractor…",
                    detail="Switching to fallback YouTube client…",
                    indeterminate=True,
                    speed="",
                    eta="",
                    stage="Retrying",
                )
                rc = _run_attempt(_build_cmd(concurrent_fragments=4, allow_aria2c=False, use_fallback_client=True))
        sub_watcher_stop.set()
        with lock:
            procs.pop(jid, None)
            job_snapshot = dict(jobs.get(jid, {}))
            is_cancelled = job_snapshot.get("state") == "Cancelled"

        if is_cancelled:
            cleanup_partial_files(out, started_at, saved_file, is_clip_job)
            update(jid, state="Cancelled", title="Download cancelled", detail="Download cancelled and temporary files cleaned up.", percent=0, indeterminate=False, speed="", eta="", stage="Cancelled")
        elif rc == 0 or (saved_file and Path(saved_file).is_file() and Path(saved_file).stat().st_size > 0):
            # Note: If --ignore-errors was active (e.g., optional subtitle track returned 429)
            # yt-dlp may exit with non-zero even though the main video file was downloaded and merged cleanly.
            final_name = Path(saved_file).name if saved_file else ""
            if final_name and (not job_snapshot.get("video_title_locked") or not allow_playlist):
                clean_title = re.sub(r"(?:\s*\[[A-Za-z0-9_-]{3,}\])?(?:\s*\[clip [^\]]+\])?\.[A-Za-z0-9]+$", "", final_name)
                if clean_title and pl_total <= 1:
                    update(jid, video_title=clean_title)
            done_overrides = {}
            if pl_total > 1:
                done_overrides = {"playlist_index": pl_total, "playlist_done": pl_total, "playlist_left": 0}
            detail_msg = (
                f"Saved {pl_total} playlist items to: {out}"
                if pl_total > 1
                else (f"Saved: {final_name}" if final_name else f"Saved to: {out}")
            )
            update(
                jid,
                state="Complete",
                title="Download complete!",
                detail=detail_msg,
                percent=100,
                indeterminate=False,
                speed="",
                eta="",
                stage="Complete",
                folder=str(out),
                file_path=str(out) if pl_total > 1 else (saved_file or str(out)),
                **done_overrides,
            )
        else:
            raw_err = next((x for x in reversed(recent) if "ERROR:" in x), recent[-1] if recent else "Download failed.").replace("ERROR:", "").strip()
            update(jid, state="Error", title="Download failed", detail=raw_err[:600], percent=0, indeterminate=False, speed="", eta="", stage="Error")
    except Exception as e:
        sub_watcher_stop.set()
        with lock:
            procs.pop(jid, None)
        update(jid, state="Error", title="Download failed", detail=str(e)[:600], percent=0, indeterminate=False, speed="", eta="", stage="Error")
    finally:
        sub_watcher_stop.set()
        prune_jobs()


def open_in_explorer(target_path: str) -> bool:
    if not target_path:
        return False
    p = Path(target_path).expanduser()
    if not p.exists():
        p = p.parent if p.parent.exists() else p
    if not p.exists():
        return False
    try:
        resolved = p.resolve()
        if os.name == "nt":
            if resolved.is_file():
                subprocess.Popen(["explorer.exe", f"/select,{resolved}"])
            else:
                os.startfile(str(resolved))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(resolved)] if resolved.is_file() else ["open", str(resolved)])
        else:
            subprocess.Popen(["xdg-open", str(resolved.parent if resolved.is_file() else resolved)])
        return True
    except Exception:
        return False



def _ps_single_quote(value: str) -> str:
    """Safely quote a literal string for PowerShell without variable or backtick expansion."""
    return "'" + str(value).replace("'", "''") + "'"


def _is_local_host_header(host_header: str) -> bool:
    """Validate HTTP Host header against localhost/loopback to prevent DNS rebinding."""
    raw = (host_header or "").strip().lower()
    if not raw:
        return True
    if raw.startswith("["):
        host = raw.split("]", 1)[0] + "]"
    else:
        host = raw.split(":", 1)[0]
    return host in {"127.0.0.1", "localhost", "[::1]"}


def pick_folder_dialog(initial_dir: str = "") -> str | None:
    """Open a native OS folder selection dialog without requiring Tkinter."""
    start_path = Path(initial_dir).expanduser() if initial_dir else DEFAULT_FOLDER
    if not start_path.exists():
        start_path = Path.home()
    start_str = str(start_path.resolve())

    try:
        if os.name == "nt":
            ps_script = (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "[System.Windows.Forms.Application]::EnableVisualStyles(); "
                "$f = New-Object System.Windows.Forms.FolderBrowserDialog; "
                "$f.Description = 'Select Save Folder for ClipHaven'; "
                "$f.ShowNewFolderButton = $true; "
                f"$f.SelectedPath = {_ps_single_quote(start_str)}; "
                "if ($f.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { "
                "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
                "Write-Output $f.SelectedPath }"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Sta", "-WindowStyle", "Hidden", "-Command", ps_script],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            chosen = res.stdout.strip()
            return chosen if chosen else None

        if sys.platform == "darwin":
            res = subprocess.run(
                ["osascript", "-e", 'POSIX path of (choose folder with prompt "Select Save Folder for ClipHaven:")'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            chosen = res.stdout.strip()
            return chosen if chosen and res.returncode == 0 else None

        for cmd in (
            ["zenity", "--file-selection", "--directory", "--title=Select Save Folder for ClipHaven", f"--filename={start_str}/"],
            ["kdialog", "--getexistingdirectory", start_str, "--title", "Select Save Folder for ClipHaven"],
        ):
            if shutil.which(cmd[0]):
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", timeout=120)
                chosen = res.stdout.strip()
                return chosen if chosen and res.returncode == 0 else None
    except Exception:
        return None
    return None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BUNDLE_DIR), **kwargs)

    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def json(self, code: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not _is_local_host_header(self.headers.get("Host", "")):
            return self.json(403, {"ok": False, "error": "Invalid Host header."})
        p = urlparse(self.path)
        if p.path in {"/", "/index.html", "/style.css", "/app.js", "/logo.svg"}:
            self.path = "/index.html" if p.path == "/" else p.path
            return super().do_GET()
        if p.path == "/api/config":
            with lock:
                recent_list = [{"id": k, **v} for k, v in list(jobs.items())[-10:]]
            return self.json(200, {"ok": True, "version": VERSION, "author": AUTHOR, "repo_url": REPO_URL, "default_folder": str(DEFAULT_FOLDER), "ffmpeg": ffmpeg_available(), "jobs": recent_list})
        if p.path == "/api/ffmpeg":
            return self.json(200, {"ok": True, "available": ffmpeg_available()})
        if p.path == "/api/check-update":
            force = parse_qs(p.query).get("force", ["0"])[0] == "1"
            return self.json(200, check_github_update(force=force))
        if p.path == "/api/status":
            jid = parse_qs(p.query).get("id", [""])[0]
            with lock:
                data = dict(jobs[jid]) if jid in jobs else None
            return self.json(200, {"ok": True, **data}) if data else self.json(404, {"ok": False, "error": "Download job not found."})
        return self.json(404, {"ok": False, "error": "Not found."})

    def do_POST(self):
        if not _is_local_host_header(self.headers.get("Host", "")):
            return self.json(403, {"ok": False, "error": "Invalid Host header."})
        origin = self.headers.get("Origin", "")
        if origin:
            parsed_origin = urlparse(origin)
            if parsed_origin.scheme != "http" or parsed_origin.hostname not in {"127.0.0.1", "localhost"}:
                return self.json(403, {"ok": False, "error": "Request origin not allowed."})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 20000:
                return self.json(413, {"ok": False, "error": "Request payload too large."})
            body = json.loads(self.rfile.read(n).decode("utf-8") if n > 0 else "{}")
            if not isinstance(body, dict):
                body = {}
        except Exception:
            return self.json(400, {"ok": False, "error": "Invalid request."})

        req_path = urlparse(self.path).path

        if req_path == "/api/cancel-preview":
            cancel_active_preview()
            return self.json(200, {"ok": True})

        if req_path == "/api/info":
            url = extract_url(str(body.get("url", "")))
            if not valid_url(url):
                return self.json(400, {"ok": False, "error": "Enter a valid HTTPS link (YouTube, Facebook, Instagram, LinkedIn, TikTok, X, etc.)."})
            if body.get("fast_duration"):
                dur_sec = _fetch_fast_youtube_duration(url)
                return self.json(200, {"ok": True, "info": {
                    "duration": format_seconds(dur_sec) if dur_sec > 0 else "",
                    "duration_seconds": dur_sec,
                    "duration_approx": True,
                }})
            try:
                return self.json(200, {"ok": True, "info": fetch_video_info(url, full=bool(body.get("full", False)), verify=bool(body.get("verify", False)))})
            except Exception as e:
                return self.json(400, {"ok": False, "error": str(e)})

        if req_path == "/api/download":
            url = extract_url(str(body.get("url", "")))
            validated_folder = validate_folder(body.get("folder", str(DEFAULT_FOLDER)))
            if not validated_folder:
                return self.json(400, {"ok": False, "error": "Invalid save folder. Please enter an accessible folder path."})
            if not valid_url(url):
                return self.json(400, {"ok": False, "error": "Enter a valid HTTPS link (YouTube, Facebook, Instagram, LinkedIn, TikTok, X, etc.)."})
            fmt_choice = str(body.get("format", "mp4")).lower().strip()
            quality = str(body.get("quality", "best")).strip()
            if fmt_choice not in VALID_FORMATS or (fmt_choice in {"mp4", "mkv", "webm"} and quality not in VALID_QUALITIES):
                return self.json(400, {"ok": False, "error": "Choose a valid format and quality."})

            start_time, end_time = str(body.get("start_time", "")).strip(), str(body.get("end_time", "")).strip()
            s_sec = parse_timestamp(start_time) if start_time else 0
            e_sec = parse_timestamp(end_time) if end_time else None
            if (start_time and s_sec is None) or (end_time and e_sec is None):
                return self.json(400, {"ok": False, "error": "Clip time must be in MM:SS or HH:MM:SS format (e.g. 01:20)."})
            if e_sec is not None and s_sec is not None and e_sec <= s_sec:
                return self.json(400, {"ok": False, "error": "End time must be after start time."})

            subtitles = bool(body.get("subtitles", False))
            embed_thumbnail = bool(body.get("embed_thumbnail", False))
            allow_playlist = bool(body.get("allow_playlist", False))
            playlist_items = validate_playlist_items(str(body.get("playlist_items", "")))
            if playlist_items is None:
                return self.json(400, {"ok": False, "error": "Invalid playlist video selection."})
            raw_hint = str(body.get("title_hint", "")).strip()
            try:
                duration_hint = int(body.get("duration_hint", 0) or 0)
            except Exception:
                duration_hint = 0
            if duration_hint > 0 and s_sec is not None and s_sec >= duration_hint:
                return self.json(400, {"ok": False, "error": "Start time exceeds video duration."})

            jid, now = uuid.uuid4().hex, time.time()
            with lock:
                jobs[jid] = {
                    "state": "Queued",
                    "title": "Download queued",
                    "video_title": raw_hint or "Video download",
                    "video_title_locked": bool(raw_hint),
                    "url": url,
                    "format": fmt_choice.upper(),
                    "quality": "Audio" if fmt_choice in {"mp3", "m4a", "wav"} else ("Best" if quality == "best" else f"{quality}p"),
                    "detail": "Waiting to start…",
                    "percent": 0,
                    "indeterminate": False,
                    "speed": "",
                    "eta": "",
                    "stage": "Queued",
                    "playlist_index": 0,
                    "playlist_total": 0,
                    "playlist_done": 0,
                    "playlist_left": 0,
                    "folder": str(validated_folder),
                    "file_path": str(validated_folder),
                    "created_at": now,
                    "updated_at": now,
                }
            threading.Thread(
                target=download,
                args=(jid, url, str(validated_folder), quality, fmt_choice, start_time, end_time, subtitles, embed_thumbnail, allow_playlist, duration_hint, playlist_items),
                daemon=True,
            ).start()
            return self.json(202, {"ok": True, "id": jid, "folder": str(validated_folder)})

        if req_path == "/api/cancel":
            jid = str(body.get("id", "")).strip()
            with lock:
                if jid in jobs:
                    jobs[jid]["state"] = "Cancelled"
                proc = procs.get(jid)
            if proc:
                terminate_process(proc)
            return self.json(200, {"ok": True})

        if req_path == "/api/open-folder":
            target = str(body.get("path", "")).strip()
            jid = str(body.get("id", "")).strip()
            if not target and jid:
                with lock:
                    target = jobs.get(jid, {}).get("file_path") or jobs.get(jid, {}).get("folder") or ""
            return self.json(200, {"ok": True}) if open_in_explorer(target or str(DEFAULT_FOLDER)) else self.json(400, {"ok": False, "error": "Could not open folder on this system."})

        if req_path == "/api/pick-folder":
            current = str(body.get("current", "")).strip()
            chosen = pick_folder_dialog(current)
            if not chosen:
                return self.json(200, {"ok": True, "cancelled": True, "folder": ""})
            validated = validate_folder(chosen)
            if not validated:
                return self.json(400, {"ok": False, "error": "Selected folder is restricted or inaccessible."})
            return self.json(200, {"ok": True, "cancelled": False, "folder": str(validated)})

        if req_path == "/api/ffmpeg":
            return self.json(200, {"ok": True, "available": ffmpeg_available()})

        return self.json(404, {"ok": False, "error": "Not found."})


def _resolve_cli_options(argv: list[str], env: dict | None = None) -> tuple[int | None, bool, str]:
    """Parse optional --port / -p, --no-browser, and positional URL (or CLIPHAVEN_* env vars)."""
    env_map = env if env is not None else os.environ
    port_raw = str(env_map.get("CLIPHAVEN_PORT", "") or "").strip()
    no_browser = str(env_map.get("CLIPHAVEN_NO_BROWSER", "") or "").strip().lower() in {"1", "true", "yes"}
    initial_url = str(env_map.get("CLIPHAVEN_INITIAL_URL", "") or "").strip()
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--no-browser":
            no_browser = True
        elif arg in {"-p", "--port"} and i + 1 < len(argv):
            port_raw = argv[i + 1].strip()
            i += 1
        elif arg.startswith("--port="):
            port_raw = arg.split("=", 1)[1].strip()
        elif not arg.startswith("-") and arg.lower().startswith(("http://", "https://")) and not initial_url:
            initial_url = arg.strip()
        i += 1
    custom_port = int(port_raw) if port_raw.isdigit() and 1024 <= int(port_raw) <= 65535 else None
    return custom_port, no_browser, initial_url


def _print_cli_help() -> None:
    print(
        f"""ClipHaven v{VERSION} — Local-only Video & Audio Downloader
Usage:
  cliphaven [url] [options]
  python server.py [url] [options]

Options:
  -p, --port <port>     Bind local server to a specific port (default: 8765)
      --no-browser      Start server without opening the browser automatically
  -u, --update          Upgrade yt-dlp, imageio-ffmpeg & mutagen dependencies
      --doctor          Check Python, UI assets, yt-dlp, FFmpeg & aria2c status
      --no-update-check Skip checking for new ClipHaven CLI releases
  -v, --version         Show ClipHaven version
  -h, --help            Show this help message"""
    )


def _run_cli_update_engine() -> int:
    if IS_FROZEN:
        print("[ClipHaven] Standalone binary cannot self-update pip packages. Download the latest release from GitHub.")
        return 0
    print("[ClipHaven] Upgrading yt-dlp, imageio-ffmpeg, and mutagen…")
    res = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", "yt-dlp", "imageio-ffmpeg", "mutagen"]
    )
    if res.returncode == 0:
        print("[ClipHaven] Engine updated successfully.")
    return res.returncode


def _parse_yes_no_input(raw: str) -> bool | None:
    v = (raw or "").strip().lower()
    if v in {"", "y", "yes", "yas"}:
        return True
    if v in {"n", "no"}:
        return False
    return None


def _check_and_prompt_pypi_cli_update() -> bool:
    """Check GitHub latest stable release (4h cache, 1.8s timeout) and prompt Y/Yes/Yas or N/No."""
    cache_dir = Path.home() / ".cliphaven"
    cache_file = cache_dir / "cli_update_cache.json"
    info = None
    try:
        if cache_file.exists():
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and (time.time() * 1000 - float(cached.get("checkedAt", 0))) < 4 * 3600 * 1000:
                info = cached
    except Exception:
        info = None

    if info is None:
        try:
            req = urllib.request.Request(
                "https://api.github.com/repos/AsadullahAlMunib/ClipHaven/releases/latest",
                headers={"User-Agent": f"ClipHaven-PyPI/{VERSION}", "Accept": "application/vnd.github+json"},
            )
            with urllib.request.urlopen(req, timeout=1.8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    if not data.get("draft") and not data.get("prerelease"):
                        tag = str(data.get("tag_name") or "").strip()
                        m = re.match(r"^[vV](\d+\.\d+\.\d+)$", tag)
                        if m:
                            info = {
                                "checkedAt": int(time.time() * 1000),
                                "latestVersion": m.group(1),
                                "releaseUrl": data.get("html_url") or f"https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/{tag}",
                            }
                            try:
                                cache_dir.mkdir(parents=True, exist_ok=True)
                                cache_file.write_text(json.dumps(info), encoding="utf-8")
                            except Exception:
                                pass
        except Exception:
            return False

    if not info or not is_newer_version(info.get("latestVersion", ""), VERSION):
        return False

    latest = info["latestVersion"]
    rel_url = info.get("releaseUrl", REPO_URL + "releases/latest")
    line1 = f"  Update available: v{VERSION} -> v{latest}"
    line2 = f"  Release: {rel_url}"
    width = max(len(line1), len(line2)) + 2
    bar = "─" * width
    print(f"\n╭{bar}╮")
    print(f"│{line1.ljust(width)}│")
    print(f"│{line2.ljust(width)}│")
    print(f"╰{bar}╯")

    if not (sys.stdin and sys.stdout and sys.stdin.isatty() and sys.stdout.isatty()):
        print("Run: pip install --upgrade cliphaven (or pipx upgrade cliphaven)\n")
        return False

    prompt = "Do you want to update cliphaven now? (Y/n): "
    while True:
        try:
            ans = input(prompt)
        except (EOFError, KeyboardInterrupt):
            return False
        parsed = _parse_yes_no_input(ans)
        if parsed is not None:
            break
        prompt = "Please type Y / Yes / Yas or N / No: "

    if not parsed:
        print("[ClipHaven] Skipping update. Starting ClipHaven…\n")
        return False

    try:
        cache_file.unlink(missing_ok=True)
    except Exception:
        pass

    is_pipx = "pipx" in sys.executable.lower()
    if is_pipx and shutil.which("pipx"):
        print(f"\n[ClipHaven] Updating cliphaven to v{latest} via pipx…")
        res = subprocess.run(["pipx", "upgrade", "cliphaven"])
    else:
        print(f"\n[ClipHaven] Updating cliphaven to v{latest} via pip…")
        res = subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "cliphaven"])
    if res.returncode == 0:
        print(f"\n[ClipHaven] Updated to v{latest}! Please run 'cliphaven' again to use the new version.")
        return True
    print("\n[ClipHaven] Automatic update failed. Update manually with: pip install --upgrade cliphaven\n")
    return False


def _run_cli_doctor() -> None:
    try:
        import yt_dlp  # type: ignore
        ytdlp_ver = getattr(getattr(yt_dlp, "version", None), "__version__", "installed")
    except Exception:
        ytdlp_ver = "Not installed"
    ff = get_ffmpeg_path()
    aria = shutil.which("aria2c")
    print(f"ClipHaven Doctor (v{VERSION})")
    print(f"  Python          : {sys.version.split()[0]} ({sys.executable})")
    print(f"  UI Bundle Dir   : {BUNDLE_DIR} ({'OK' if HTML_FILE.exists() else 'MISSING index.html'})")
    print(f"  Default Folder  : {DEFAULT_FOLDER}")
    print(f"  yt-dlp          : {ytdlp_ver}")
    print(f"  FFmpeg          : {ff or 'Not found'}")
    print(f"  aria2c          : {aria or 'Not installed (optional)'}")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--run-ytdlp":
        import yt_dlp
        sys.argv = ["yt-dlp"] + sys.argv[2:]
        yt_dlp.main()
        return

    args = sys.argv[1:]
    if any(a in {"-h", "--help"} for a in args):
        _print_cli_help()
        return
    if any(a in {"-v", "--version"} for a in args):
        print(f"ClipHaven v{VERSION}")
        return
    if "--doctor" in args:
        _run_cli_doctor()
        return
    if any(a in {"-u", "--update"} for a in args):
        sys.exit(_run_cli_update_engine())

    if not IS_FROZEN and "--no-update-check" not in args and os.environ.get("CLIPHAVEN_FROM_NPM") != "1":
        if _check_and_prompt_pypi_cli_update():
            return

    if not HTML_FILE.exists():
        raise SystemExit(f"Missing HTML file: {HTML_FILE}")

    custom_port, no_browser, initial_url = _resolve_cli_options(sys.argv[1:])
    candidate_ports = [custom_port] if custom_port else list(range(8765, 8776))

    server, bound_port = None, None
    for port in candidate_ports:
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            bound_port = port
            break
        except OSError:
            continue

    if not server or not bound_port:
        if custom_port:
            sys.exit(f"Error: Could not bind to requested port {custom_port}.")
        sys.exit("Error: Could not bind to any port between 8765 and 8775.")

    url = f"http://127.0.0.1:{bound_port}/"
    launch_url = f"{url}?url={quote(initial_url, safe='')}" if initial_url else url
    print(f"ClipHaven v{VERSION} — Developed by {AUTHOR} ({REPO_URL})")
    print(f"Catch, keep, and enjoy your clips. Running at {url}")
    print("Keep this window open while downloading. Press Ctrl+C to stop the app.")
    if not no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(launch_url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping…")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
