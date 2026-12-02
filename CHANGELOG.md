# Changelog

All notable changes to **ClipHaven** are documented in this file.


## [[3.4.1](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.4.1)] - 2026-12-02

### Changed & Improved
- **Refined ClipHaven Brand Logo (`logo.svg`, `android/.../res/mipmap-*`, `ic_stat_cliphaven.xml`)**: Replaced the application logo with a sculpted Deep Slate + Teal shield icon featuring a bold download arrow, play triangle, clip-cutting scissors, local folder, clean privacy padlock, and Haven house—along with a matching monochrome Android status-bar vector (`ic_stat_cliphaven.xml`).
- **High-Resolution Android Launcher Icons (`scripts/generate_icons.py`, `mipmap-*`)**: Upgraded Android mipmap launcher icons (`ic_launcher.png` & full-bleed circular `ic_launcher_round.png`) to crisp 2× high-DPI resolutions (`96px` to `512px`) so icons remain sharp on modern high-density screens and galleries.
- **Synced Raw Logo URLs (`docs/index.html`, `index.html`, `npm-publish.yml`, `pypi-publish.yml`)**: Switched legacy commit-pinned `logo.svg` URLs to `refs/heads/main/logo.svg` so GitHub Pages Docs, npm, and PyPI automatically display the updated logo.


## [[3.4.0](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.4.0)] - 2026-11-28

### Added
- **Live Multi-Platform Download Counters (`README.md`, `README_BN.md`, `docs/index.html`)**: Added live Shields.io download badges for GitHub Releases, npm, and PyPI in both READMEs, plus a real-time Total Downloads hero metric, GitHub/npm/PyPI breakdown pills, and per-asset download counts in the interactive Docs site with 15-minute `localStorage` caching and CORS-safe Shields.io JSON fallbacks.
- **Official PyPI Package & Release-Only Auto-Publish (`pyproject.toml`, `MANIFEST.in`, `.github/workflows/pypi-publish.yml`)**: Configured `[project.scripts]` (`cliphaven = "server:main"`), `share/cliphaven` UI asset packaging with automatic `_resolve_bundle_dir()` lookup in `server.py` for `pipx run cliphaven` / `pip install cliphaven` (with full CLI parity: `--version`, `--help`, `--doctor`, `--update`, `<URL>`, and 4-hour cached `Y/Yes/Yas` & `N/No` update prompt), CI wheel verification, and automated PyPI publishing on stable GitHub Releases (Trusted Publisher OIDC with `PYPI_API_TOKEN` fallback).
- **Official npm / npx CLI Package (`@asadullahalmunib/cliphaven`, `package.json`, `bin/cliphaven.js`)**: Added zero-dependency Node.js CLI (`npx @asadullahalmunib/cliphaven` / `npm install -g @asadullahalmunib/cliphaven` → `cliphaven`) with direct `<URL>` launch (`cliphaven https://...`), one-command `--update` / `-u` engine refresher, `--port`, `--no-browser`, `--force-binary`, `--version`, `--doctor`, `--no-update-check`, and `--help` flags, a 4-hour cached CLI update notifier with interactive `Y/Yes/Yas` & `N/No` auto-update prompt (with smart `npx` vs global detection), automatic old cached binary cleanup, plus developer scripts (`npm start`, `npm run check`, `npm test`, `npm run pack:check`).
- **Hybrid Runtime Launcher (`bin/cliphaven.js`)**: Automatically checks for Python 3.10+ first (Option A: runs `server.py` inside a cached isolated `~/.cliphaven/venv`), and seamlessly falls back to downloading & caching the OS/architecture-matched GitHub Release binary (`~/.cliphaven/bin/v<version>/`) if Python is unavailable (Option B).
- **Server CLI & Env Configuration (`server.py`)**: Added `--port` / `-p`, `--no-browser`, `CLIPHAVEN_PORT`, and `CLIPHAVEN_NO_BROWSER` support in `server.py` with unit test coverage (`test_resolve_cli_options`).
- **Automated npm CI & Release-Only Publishing (`.github/workflows/ci.yml`, `.github/workflows/npm-publish.yml`)**: Added `npm-cli` verification job in CI (`npm run check`, CLI flags, `npm pack --dry-run`) and a dedicated `npm-publish.yml` workflow triggered exclusively when a stable GitHub Release is published (`release: types: [published]`, skipping drafts and pre-releases) with `--provenance` supply-chain attestation plus automatic parallel publishing to **GitHub Packages** (`https://npm.pkg.github.com`) using `GITHUB_TOKEN`.


## [[3.3.0](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.3.0)] - 2026-11-21

### Added
- **Redesigned Bilingual Studio UI (`index.html`, `style.css`, `app.js`)**: Added real-time `EN / বাংলা` switching, responsive `Docs`/`Documentation` (`নথি`/`নির্দেশিকা`) and target-state language/theme toggles, sliding `Video / Audio` mode tabs with quick format & resolution chips, visual dual-handle clip trimmer with max-duration clamping guard, playlist search with zero-selection validation, context-aware `Download Now` → `Download Next` (`Up Next` sequential queue), auto platform icons, drag-and-drop URL support, GPU-composited micro-animations (platform icon spring-pop, animated complete checkmark, focus highlights), 0-KB offline Web Audio UI sound cues, and Android haptic feedback.
- **Android CI Pipeline (`.github/workflows/ci.yml`)**: Added automated `gradle -p android assembleDebug lintDebug` verification on every push and pull request alongside cross-platform Python tests.
- **Modular Backend & Android Architecture**: Extracted `core/subtitles.py` and `core/playlist.py` from `server.py`, and split `FormatUtils.kt`, `SubtitleSyncHelper.kt`, and `PlaylistHelper.kt` out of `MainActivity.kt` for cleaner maintenance and faster debugging.
- **Expanded Automated Test Suite (`tests/test_server.py`)**: Added unit tests for HTTP `Host` header DNS rebinding protection, PowerShell literal path escaping, and recursive YouTube playlist JSON parsing.

### Changed & Improved
- **Ultra-Fast Multi-Platform Previews (`server.py`, `core/playlist.py`, `MainActivity.kt`, `PlaylistHelper.kt`)**: Added lightweight OpenGraph (`64 KB` `<head>` meta) fast-path for Facebook, Instagram, Threads, LinkedIn, Pinterest, and Twitch, official `publish.twitter.com/oembed` for X/Twitter, and direct `ytInitialData` Page-1 extraction for YouTube playlists (~0.3–1.0s previews) with automatic transparent fallback to `yt-dlp`.
- **Adaptive Download Speed Optimization (`server.py`, `MainActivity.kt`)**: Added `--http-chunk-size 10M` to bypass YouTube single-stream throttling, upgraded parallel DASH/HLS downloads to `--concurrent-fragments 6` with automatic safe fallback retry to `4` threads on HTTP 429 rate-limit errors, tuned `--buffer-size` (`64K` Desktop / `32K` Android), and added automatic optional `aria2c` acceleration on Desktop when available in `PATH`.
- **Upgraded Android Notifications (`DownloadForegroundService.kt`, `ic_stat_cliphaven.xml`, `notification_download_progress.xml`)**: Added 3-line `DecoratedCustomViewStyle` layout (full title on line 1, `#14B8A6` Teal progress bar on line 2, live status/speed/ETA neatly below the bar on line 3), 1:1 center-cropped square thumbnail (`192×192`), cached launcher logo fallback, custom `logo.svg` status bar silhouette, silent active channel + separate sound-enabled completion channel, and `EN / বাংলা` language sync.
- **Instant YouTube Startup & Fast Duration Verification (`server.py`, `MainActivity.kt`, `app.js`)**: Switched primary YouTube requests to `player_client=android` to bypass slow `[jsc:quickjs]` web JS challenge solving (cutting `Preparing` time from 10–20s to ~1–2s with automatic `android,web,default` fallback), added zero-extra-request OpenGraph `video:duration`/JSON-LD parsing and lightweight `160 KB` YouTube fast duration lookup with non-blocking background `yt-dlp` reconciliation.
- **Android UX & Lifecycle Fixes (`AndroidManifest.xml`, `MainActivity.kt`, `app.js`, `style.css`)**: Added `android:launchMode="singleTask"` to prevent duplicate ClipHaven instances on Share intents, updated `Browse` folder picker to open directly inside the currently selected folder (Scoped-Storage-safe), enforced strict Select-All sync on `Entire Playlist`, polished `Recent Downloads` 1-line truncated cards, moved preview duration badge cleanly below uploader, and upgraded `#progress-fill` & `.slider-fill` to smooth animated gradients.
- **Android Bounded Thread Pools & Lifecycle Cleanup (`MainActivity.kt`)**: Replaced raw `thread {}` spawns with bounded `apiExecutor` (`newFixedThreadPool(4)`) and `bgExecutor` (`newCachedThreadPool()`) pools to eliminate per-poll thread creation overhead, and added `onDestroy()` cleanup for executors and `WebView`.

### Security
- **Android WebView Hardening (`MainActivity.kt`, `AndroidManifest.xml`)**: Migrated local asset loading to `androidx.webkit.WebViewAssetLoader` (`https://appassets.androidplatform.net/assets/index.html`), disabled `allowFileAccess`, `allowUniversalAccessFromFileURLs`, `MIXED_CONTENT_ALWAYS_ALLOW`, and `usesCleartextTraffic`.
- **TLS Verification by Default (`MainActivity.kt`)**: Removed unconditional `--no-check-certificates` on primary `yt-dlp` requests and restricted it to automatic fallback retries when SSL certificate errors occur.
- **Desktop Backend Hardening (`server.py`)**: Added localhost `Host` header validation (HTTP 403 on non-local hosts to prevent DNS rebinding), safe PowerShell single-quote escaping in `pick_folder_dialog()`, and list-argument `explorer.exe` invocation in `open_in_explorer()`.

## [[3.2.3](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.2.3)] - 2026-11-11

### Added & Improved
- **Unlimited Progressive Playlist Selector (Removed 100-Video Cap)**: Removed the `--playlist-end 100` / `playlistend: 100` limit across Desktop (`server.py`) and Android (`MainActivity.kt`). Playlist previews now stream all playlist items progressively in the background via lazy playlist iteration and `--flat-playlist --dump-json` line streaming, supporting playlists of any size (100, 500, 2,000+ videos).
- **500ms Smooth Batch DOM Rendering (`DocumentFragment`)**: Added a 500ms batch rendering and polling pipeline (`PLAYLIST_BATCH_INTERVAL_MS = 500`) in `app.js` that appends newly streamed playlist videos in single `DocumentFragment` batches without resetting user scroll position or custom checkbox selections.
- **Smart Range Compression (`compressPlaylistIndices`)**: Compressed custom playlist video selections from verbose comma-separated lists (`1,2,4,5,6...500`) into compact `start-end` range strings (`1-2,4-500`) across `app.js`, `server.py`, and `MainActivity.kt`, keeping command arguments tiny even on massive playlists.
- **Auto-Stop Background Preview on Download (`cancel_active_preview` / `/api/cancel-preview`)**: Automatically terminates any running background playlist preview process the moment a user starts a download or clears/changes the URL, ensuring 100% network bandwidth and CPU are dedicated to the active download.


## [[3.2.2](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.2.2)] - 2026-11-07

### Added & Fixed
- **Play Protect Safe System Update Manager (`DownloadManager`) with Versioned Auto-Rename**: Removed `REQUEST_INSTALL_PACKAGES` permission from `AndroidManifest.xml` to eliminate Google Play Protect false-positive dropper warnings ("Harmful app blocked"). In-app self-updates now leverage Android's native `DownloadManager` with live in-app progress tracking, system notification, automatic versioned file naming (`ClipHaven-Android-64bit_(v3.2.2).apk` / `ClipHaven-Android-32bit_(v3.2.2).apk`), and automatic Downloads screen launch upon completion.
- **Automatic Old Update APK Cleanup**: Automatically removes previous update `.apk` packages (`DownloadManager.remove()` + cache and `Downloads` folder sweep for `ClipHaven-Android*.apk` and `ClipHaven-update.apk`) on app startup and prior to new update downloads so duplicate `(1)`/`(2)` files never accumulate.
- **FileProvider Storage Path Fix (`file_paths.xml`)**: Added `<external-path>` and `<external-files-path>` so downloaded media files saved in external storage (`Downloads/ClipHaven`) can be opened directly via the notification card's **`▶️ Play`** action button without root configuration errors.
- **Rich Notification Actions & Size Metrics**: Displayed detailed downloaded size in notification header (`📥 48% of 29.5 MB • ⚡ 3.5 MB/s`), and added interactive **`▶️ Play`** (direct video player launch) and **`📂 Open Folder`** action buttons on the completion notification card.
- **Clean Video Filenames Without Video ID Bracket**: Removed the trailing `[%(id)s]` video ID code from downloaded filenames while preserving `[clip <start>_to_<end>]` on trimmed clips (`%(title).160B{clip_suffix}.%(ext)s`), and stripped internal cache paths from Android status logs.
- **Smart Playlist Checkbox Guard (`#allow-playlist`)**: Automatically keeps the `Download Entire Playlist` checkbox disabled when a single-video link (or empty URL) is entered, enabling it only when a playlist link is detected.
- **Premium Info-Centric Android Notification**: Replaced raw engine console logs with clean, structured user-focused indicators: SubText header (`[📑 3/10 •] 48% • ⚡ 3.5 MB/s`), clear video title, and actionable stage descriptions (`✂️ Cutting Clip (05:00 - 15:00) • ⏱ 00:24 left`, `🎬 Merging video & audio…`, `🎵 Converting audio…`).
- **Preserved Status Bar & Thumbnail Design**: Retained the clean monochrome vector status bar icon (`ic_stat_cliphaven`) and kept the square thumbnail preview on the right side of notifications.


## [[3.2.1](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.2.1)] - 2026-11-04

### Added & Fixed
- **Rich Android Download Notification (`ic_stat_cliphaven` + Thumbnail + Cancel & Complete)**: Replaced the grey square placeholder icon with a monochrome vector status icon and brand accent color, added video thumbnail (`LargeIcon`) preview, cleaned up raw `yt-dlp` console logs into live `%/Speed/ETA` metrics, added an interactive **`✕ Cancel`** action button during downloads, and added a **`Download complete!`** notification upon finish.
- **Non-Blocking Background Duration Preview**: Displays video thumbnail, title, and channel instantaneously (~0.2s via `oEmbed`), then resolves and populates the exact video duration (`duration` & `duration_seconds`) asynchronously in the background via `yt-dlp` without delaying link previews or active downloads.
- **Startup Auto-Update Check**: Triggered `checkForAppUpdates()` automatically after startup initialization (`init()`) in addition to post-download checks so users receive update prompts immediately upon opening the app.
- **Android Incremental Playlist File Tracking**: Tracked all incrementally exported playlist files (`allExportedFiles`) across playlist items so completed playlist downloads accurately report total saved files and never fail if the final item is skipped.
- **Single-Video Mode on Direct Playlist Links**: Handled `Single Video Only` selection on direct `/playlist?list=...` URLs by passing `--playlist-items 1` so the first video downloads cleanly.
- **GitHub Secrets Keystore Integration**: Moved Android release keystore signing (`CLIPHAVEN_KEYSTORE_BASE64`, `CLIPHAVEN_KEYSTORE_PASSWORD`, `CLIPHAVEN_KEY_ALIAS`, `CLIPHAVEN_KEY_PASSWORD`) exclusively to GitHub Actions Secrets and excluded `.jks`/`.keystore` files from version control.
- **Documentation Language Support**: Added comprehensive bilingual support with English (`README.md`) and Bangla (`README_BN.md`) documentation, complete with cross-language switching badges.


## [[3.2.0](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.2.0)] - 2026-10-30

### Added & Improved
- **In-App Update Checker & Android Auto-Updater (`FileProvider` + Release Notes Modal)**: Automatically checks GitHub Releases on startup (with 4-hour caching to prevent rate limits), displays an interactive update popup with expandable release notes, and on Android downloads the architecture-matched `.apk` in the background and launches the native package installer directly.
- **YouTube SABR & GVS PO Token Bypass (`player_client=android,web,default`)**: Switched primary extraction client to Android (`android,web,default`), completely bypassing YouTube's experimental SABR stream blocks on iOS and GVS PO Token requirements on mweb.
- **Direct Device Folder Picker on Android**: Eliminated confusing intermediate selection dialogs—tapping `📁 Browse` now directly opens the native device folder picker (SAF), grants persistent tree permissions, supports SD cards, and seamlessly writes to any chosen directory via DocumentsContract.
- **Android Package Identifier Renamed**: Updated package name and application ID to `com.asadullahalmunib.cliphaven` across Gradle build configurations, manifest, ProGuard rules, action intents, and directory structure.
- **Auto-Default Playlist Download & Interactive Video Selector Dropdown (`--playlist-items`)**: Automatically enables full playlist download when a playlist link is pasted and displays a collapsible dropdown listing all videos in the playlist with checkboxes (`✅ Select All` / `🎬 Single Video Only` / custom video selection).
- **Instant Sub-Second Video Previews (`oEmbed` + Direct Thumbnail + In-Memory Cache)**: Added lightweight `oEmbed` metadata resolution (~0.2s) for YouTube, TikTok, Vimeo, Dailymotion, SoundCloud, and Reddit alongside instant client-side YouTube thumbnail rendering and a 64-entry LRU preview cache, reducing preview load times from 1.5–2 minutes to under 1 second.
- **High-Speed Downloads & Clip Cutting (`--force-ipv4`, `--concurrent-fragments 4`, `-preset ultrafast`)**: Forced IPv4 routing (`-4`) to eliminate 25-second IPv6 blackhole timeouts, enabled 4-thread parallel DASH/HLS fragment downloads, used in-process `yt_dlp` on Desktop to avoid cold subprocess spawns, made Android engine updates non-blocking on startup/preview, and added `-preset ultrafast` for 3x–5x faster video clip cutting.
- **LinkedIn Video & Post Support**: Added native URL validation and extraction support for `linkedin.com` and `lnkd.in` share links across Desktop and Android.
- **YouTube-Style Native Original CC (`.*-orig,bn,en` + `skip=translated_subs`)**: Automatically embeds the exact original language spoken in the video (`.*-orig` — whether Bangla, English, Hindi, Arabic, or any other language) and skips robotic machine-translated subtitle tracks (`skip=translated_subs`), matching YouTube's native CC button behavior.
- **Android Background Downloads & Foreground Service**: Added `DownloadForegroundService` with live notification progress, `PARTIAL_WAKE_LOCK`, and Android 14 `dataSync` foreground service type so downloads and video conversions continue reliably when the screen turns off or the app is minimized.
- **Double Storage Elimination & Incremental Playlist Export**: Completed files are moved out of internal cache immediately upon completion, and playlist items are exported incrementally to `Downloads/ClipHaven` rather than waiting for the entire playlist to finish.
- **Mobile Connection Resilience**: Added `--retries 10`, `--fragment-retries 10`, `--file-access-retries 5`, and `--socket-timeout 30` to prevent mobile network dropouts or signal fluctuations from killing downloads.
- **Back Button Navigation Protection**: Added `OnBackPressedCallback` in `MainActivity` to minimize to background (`moveTaskToBack(true)`) during active downloads instead of terminating the app and cancelling progress.
- **Battery & CPU Optimization**: Tuned subtitle sync watcher polling from 80ms to 400ms to reduce mobile CPU load and flash storage I/O wakeups.



## [[3.1.2](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.1.2)] - 2026-10-30

### Fixed & Improved
- **Clipped Video Subtitle Sync & Time-Shifting**: Automatically trims `.vtt`/`.srt` subtitle cues (including inline word-level auto-caption timestamps) to the exact `[Start Time, End Time]` clip window and shifts all timestamps back by `-Start Time` so subtitles start at `00:00` in sync with the cut video.
- **Exact Clipped Container Duration**: Clamps boundary subtitle cues at the clip end timestamp, passes `--postprocessor-args "EmbedSubtitle+ffmpeg_o:-t <clip_duration>"`, and disables full-video chapter embedding (`--no-embed-chapters`) on clip jobs so embedded subtitle tracks never stretch the output `.mp4`/`.mkv`/`.webm` duration to the original full video length.


## [[3.1.1](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.1.1)] - 2026-10-30

### Fixed & Improved
- **YouTube Bot & Sign-In Bypass**: Added `--extractor-args "youtube:player_client=default,ios,mweb"` across Android and Desktop to eliminate `Precondition check failed (HTTP 400)` and `Please sign in` bot attestation blocks.
- **Runtime yt-dlp Auto-Sync**: Added background `updateYoutubeDL` engine sync in Android to ensure mobile extraction stays continually updated with YouTube API changes.
- **Clean Storage Path Display**: Stripped the raw internal Linux `/storage/emulated/0/` prefix across the mobile UI, folder picker, and toast messages while keeping full desktop drive paths (`C:\...`, `D:\...`) untouched.
- **Dedicated 64-bit & 32-bit APK Builds**: Generated separate slim APKs (`ClipHaven-Android-64bit.apk` and `ClipHaven-Android-32bit.apk`) with disabled R8 minification to prevent native startup crashes.

## [[3.1.0](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.1.0)] - 2026-10-29

### Android & Build Pipeline
- **Split 64-bit & 32-bit Slim APKs (~35 MB & ~32 MB)**: Replaced the 100+ MB universal APK with dedicated ABI-split builds (`ClipHaven-Android-64bit.apk` for modern 64-bit devices and `ClipHaven-Android-32bit.apk` for legacy 32-bit devices) while keeping R8 minification disabled so `youtubedl-android` runtime libraries never get stripped on launch.
- **Seamless Updates**: Added persistent release signing (`cliphaven-release.jks`) so future APKs update in place without reinstallation.
- **Clean Storage Path Display**: Replaced raw Linux `/storage/emulated/0/` with user-friendly `Internal Storage/` and `Downloads/` across the mobile UI and picker.
- **YouTube Anti-Bot & Sign-In Bypass**: Added `--extractor-args "youtube:player_client=default,ios,mweb"` and runtime `updateYoutubeDL` auto-sync to eliminate YouTube "Precondition check failed" and "Please sign in" errors.
- **Storage & Permissions**: Full Scoped Storage / MediaStore integration (`cacheDir` staging + `MediaStore.Downloads` fallback) for Android 11–14 and runtime permission support for Android 7–10.
- **Folder Picker & Gallery Sync**: Added SAF folder picker (`ACTION_OPEN_DOCUMENT_TREE`), safe custom subfolder path normalization, and instant `MediaScannerConnection` file indexing for Gallery/Music apps.
- **Engine Stability**: Mounted `WebView` first in `onCreate`, caught `Throwable` across all background threads/JNI calls, added synchronized Python/FFmpeg startup checks, and fixed mobile SSL handshake errors.

### Frontend & UX
- **Duplicate Job Guard**: Blocked accidental double submissions and orphaned downloads on `Enter` keypress.
- **Smart URL Parsing**: Auto-extracts clean media links from shared or pasted text across major social platforms.
- **Responsive UI States**: Clear preview error messages, format-aware toggle guards, and live playlist badge sync.

### Backend & Media Processing
- **Cover Art & Subtitles**: Fixed thumbnail/subtitle embedding for MP4, M4A, and MP3 using `mutagen`, `--convert-thumbnails jpg`, `--convert-subs srt`, and targeted language codes (`en,bn,en-orig`).
- **Live Trimming Progress**: Real-time progress, speed, and ETA calculation during clip cutting (`--downloader-args "ffmpeg:-stats -v warning"`).
- **Playlist & Concurrent Safety**: Accurate single-video playlist previews and stem-scoped cleanup for cancelled downloads.
- **Expanded Support**: Added native handling for `threads.com` and `snd.sc`.



## [[3.0.0](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v3.0.0)] - 2026-10-29

### Added
- **Multi-Platform Release Suite (10 Automated Release Assets in `release.yml`)**:
  - **Windows**: `ClipHaven-Windows-All.zip` (Full `--onedir` bundle + `ffmpeg.exe`) & `ClipHaven-Windows.exe` (Standalone).
  - **macOS**: `ClipHaven-macOS-All.zip` (Full bundle + `ffmpeg`) & `ClipHaven-macOS` (Standalone).
  - **Linux x64**: `ClipHaven-Linux-x64-All.zip` (Full bundle + `ffmpeg`) & `ClipHaven-Linux-x64` (Standalone).
  - **Linux ARM64**: `ClipHaven-Linux-ARM64-All.zip` (Full bundle + `ffmpeg`) & `ClipHaven-Linux-ARM64` (Standalone).
  - **Android**: `ClipHaven-Android.apk` (Self-contained Android app in `android/` powered by `youtubedl-android` with embedded Python, `yt-dlp`, and `FFmpeg` running in private app data).
  - **Source**: `ClipHaven-Source-Bat.zip` (Lightweight source bundle with `setup-and-run.bat`).
- **Native OS Folder Picker (`📁 Browse` & `/api/pick-folder`)**: Added a `📁 Browse` button next to the Save Folder input that opens a native folder selection dialog on Windows, macOS, and Linux without requiring `tkinter`.
- **Live Playlist Progress Counter (`📑 X/Y • Done • Left`)**: Parses playlist item progress from `yt-dlp` and displays a live badge in the status bar showing current video index, total videos, completed count, and remaining count, while resetting stream counters per item.
- **Real-Time Clip Cutter Progress, Speed & ETA**: Added `--downloader-args "ffmpeg:-stats"` and FFmpeg `time=` / `speed=` parsing so trimming video clips (`Start Time` / `End Time`) displays live percentage progress (`0%–100%`), encoding speed, and remaining `ETA`, plus an animated indeterminate shimmer bar during post-processing stages (`Subtitles (CC)`, `Embedding cover`, `Merging`, `Converting audio`).
- **Smart Multi-Language Subtitles (`orig,bn.*,en.*`)**: Automatically downloads and embeds the video's original language alongside Bangla and English subtitles without triggering YouTube `HTTP 429` rate limits.
- **Pixel-Faithful `logo.svg` Icon Generator (`scripts/generate_icons.py`)**: Replaced the placeholder rectangle icon in `release.yml` with a high-resolution supersampled renderer that converts `logo.svg` into multi-size `logo.ico` and Android launcher icons.
- **Expanded Platform Domains**: Added support for `t.co` (X/Twitter mobile share links), `threads.net`, `pinterest.com`, `pin.it`, and `soundcloud.com`, plus automatic `https://` normalization for bare domain links and mid-text `http://` share links.
- **Interactive Download Dropdown in `README.md`**: Added an expandable `<details>` download selector at the top of `README.md` alongside the comparison table.

### Fixed
- **Windows Explorer File Highlight Fix (`open_in_explorer`)**: Passed `explorer.exe /select,"<path>"` with proper quoting so paths containing spaces highlight the downloaded file in its true folder instead of opening `Documents`.
- **FFmpeg Discovery Cache Fix (`get_ffmpeg_path`)**: Only caches `get_ffmpeg_path()` once a valid binary is found so installing FFmpeg while the server is running is detected immediately without restarting.
- **Preview Card Reset Fix (`hidePreview`)**: Reset `lastPreviewUrl = ""` inside `hidePreview()` so clearing the URL with the keyboard and re-pasting the same link always triggers the video preview card.
- **Social Media Thumbnail Loading (`referrerpolicy="no-referrer"`)**: Added `referrerpolicy="no-referrer"` and an `onerror` fallback on `#preview-thumb` so Instagram, Facebook, and TikTok CDN thumbnails load without `403 Forbidden` blocks.
- **Thumbnail Embedding Container Guard**: Skipped `--embed-thumbnail` when `WEBM` or `WAV` is selected so `yt-dlp` never fails at post-processing on unsupported containers.
- **Clip End-Time Endpoint Validation**: Validated `end_time <= start_time` even when `start_time` is omitted (`00:00`) directly in `/api/download`.
- **Page Refresh Completed Job Recovery**: Jobs that finish while the browser tab is refreshing are now recorded in `Recent Downloads` (`addToHistory`) and displayed in the status panel.
- **Windows Process Tree Cancellation & Stream Cleanup**: Used `taskkill /F /T /PID` on Windows to terminate child `ffmpeg.exe` processes on cancel and cleaned up unmerged `*.f[0-9]*.*` stream files.
- **Batch Launcher Fallback Quoting (`setup-and-run.bat`)**: Fixed `%RUN_PY%` quoting when `.venv` is absent and added a real Python 3.10+ version check.



## [[2.1.1](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v2.1.1)] - 2026-10-28

### Added & Improved
- **Three Release Assets in GitHub Actions (`release.yml`)**:
  - `ClipHaven-Windows-EXE.zip` (**Recommended**): Full Windows `--onedir` app bundle with all dependencies and `ffmpeg.exe` pre-included for instant startup and minimal antivirus false positives.
  - `ClipHaven.exe`: Standalone single-file executable with embedded `ffmpeg.exe`.
  - `ClipHaven-Source-Bat.zip`: Lightweight source code bundle with `setup-and-run.bat`.
- **Cached FFmpeg Resolution (`@lru_cache`)**: Cached `get_ffmpeg_path()` in memory and auto-provisioned a standard `ffmpeg.exe` binary from `imageio-ffmpeg` on first run so `yt-dlp` never fails on non-standard binary names or repeated disk scans.
- **Clip Trimmer Filename Collision Fix**: Appended `[clip <start>_to_<end>]` to output filenames when `Start Time` or `End Time` is used, preventing `yt-dlp` from skipping clipped downloads when the full video already exists in the folder.
- **Fast Playlist Previews (`--playlist-end 50`)**: Capped playlist metadata scanning during link preview so large playlists load in 1–2 seconds instead of timing out.
- **Clean Child Process Termination & Memory Bounds**: Used process groups (`CREATE_NEW_PROCESS_GROUP` / `CTRL_BREAK_EVENT`) so cancelling a job cleanly terminates child `ffmpeg` processes and unlocks `.part` files, and re-added bounded job pruning (`MAX_JOBS = 40`).
- **Frontend Polling Retry Tolerance & HTTP-to-HTTPS Upgrade**: Added retry tolerance (up to 4 consecutive retries) in `app.js` status polling so brief hiccups do not abort progress tracking, and automatically upgraded `http://` links pasted in the UI to `https://`.
- **CI Linter Safety (`E402`)**: Updated `.github/workflows/ci.yml` to ignore
`E402` alongside `E501` for test path imports.



## [[2.1.0](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v2.1.0)] - 2026-10-27

### Added
- **Custom SVG Brand Logo (`logo.svg`)**: Added vector logo and browser favicon, plus automated multi-resolution Windows `.ico` generation in GitHub Actions.
- **Automatic FFmpeg Bundling (`imageio-ffmpeg`)**: Included `imageio-ffmpeg` in `requirements.txt` and passed `--ffmpeg-location` automatically in `server.py`, eliminating missing FFmpeg errors for 1080p/4K merging, MP3/WAV conversion, and clip cutting.
- **Antivirus-Friendly GitHub Actions Release (`release.yml`)**:
  - Switched Windows `.exe` build from `--onefile` to `--onedir` with pre-bundled `ffmpeg.exe` (`ClipHaven-Windows-EXE.zip`) to eliminate PyInstaller temp-unpacking false positives in Windows Defender and Chrome Safe Browsing.
  - Separated `ClipHaven-Windows-EXE.zip` and `ClipHaven-Source-Bat.zip` so `.exe` and `.bat` files are never mixed in the same archive.

### Changed & Fixed
- **Streamlined `server.py` Codebase**: Reduced `server.py` from 945 lines to ~460 lines while keeping all core download, preview, clip trimming, subtitle, and thumbnail features intact.
- **Clean `setup-and-run.bat`**: Removed Windows Registry queries (`reg query HKLM\SYSTEM...`) and silent `winget` installs that triggered antivirus heuristic warnings and batch variable expansion bugs.
- **Removed Unnecessary Bloat**: Removed local `build-exe.bat`, Tkinter folder picker (`--exclude-module tkinter`), and browser cookie extraction to improve security and eliminate false-positive malware flags.



## [[2.0.0](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v2.0.0)] - 2026-10-26

### Added
- **Dual Launch Architecture (`.exe` + `setup-and-run.bat`)**:
  - Added full PyInstaller frozen `.exe` support (`ClipHaven.exe`) so users without Python installed can run the app with a double-click.
  - Kept the classic `setup-and-run.bat` workflow so users can also run directly from source with automatic `.venv` and `yt-dlp` updates.
  - Added `build-exe.bat` for one-click local `.exe` compilation and `.github/workflows/release.yml` for automated GitHub Releases.
- **Auto Video Preview Card**: Automatically displays the video thumbnail, title, channel/uploader, duration, and playlist count as soon as a link is pasted.
- **One-Click Clipboard Paste & Clear**: Added `📋 Paste` and `✕` clear buttons to the URL field.
- **Multi-Platform Support**: Added support for Instagram, TikTok, X (Twitter), Reddit, Vimeo, Dailymotion, and Twitch alongside YouTube and Facebook.
- **Smart URL Extraction**: Automatically extracts the video URL even when pasted with surrounding share text from mobile apps.
- **4K & 2K Quality Options**: Added `2160p (4K)`, `1440p (2K)`, and `360p (Data Saver)` quality presets.
- **Live Speed, ETA & Stage Tracking**: Real-time download speed (`⚡ MB/s`), remaining time (`⏱ ETA`), and stage indicators (`Downloading video`, `Downloading audio track`, `Merging`).
- **One-Click Open Folder & Recent Downloads History**: Added `📂 Open Folder` button upon completion (highlights the file in Windows Explorer) and a persistent **Recent Downloads** list.
- **Collapsible Extra Options**:
  - **✂️ Cut Clip (Time Range)**: Download specific sections (`Start Time` to `End Time` in `MM:SS` or `HH:MM:SS`).
  - **Subtitles (CC)**: Download and embed English/Bangla subtitles.
  - **Embed Cover Art / Thumbnail**: Embed video thumbnail into downloaded media.
  - **Playlist Toggle**: Option to download an entire playlist or single video.
  - **Browser Login Cookies**: Support for Chrome, Edge, Firefox, Brave, and Opera cookies to download private or age-restricted videos.
- **GitHub Actions CI/CD & Dependabot**:
  - Upgraded `.github/workflows/ci.yml` with `ruff` linting, pip caching, and multi-OS (`windows-latest`, `ubuntu-latest`, `macos-latest`) + multi-Python (`3.10`, `3.11`, `3.12`) matrix testing.
  - Added `.github/workflows/release.yml` to automatically build and publish both `ClipHaven-Windows-EXE.zip` and `ClipHaven-Source-Bat.zip` to GitHub Releases.
  - Added `.github/dependabot.yml` for weekly dependency updates.

### Fixed
- **Cross-Drive Default Folder Fallback**: Automatically falls back to `Downloads\ClipHaven` when a `D:` drive is not present on the user's computer.
- **Batch Launcher (`setup-and-run.bat`)**: Fixed system Python command quoting crash (`"py -3"`) and added immediate Windows `PATH` refresh after installing FFmpeg via `winget`.
- **Clean Cancellation**: Terminates the entire child process tree (including `ffmpeg`) on cancel and cleans up leftover `.part` and `.ytdl` files.
- **Graceful FFmpeg Fallback**: Falls back to pre-merged video streams if FFmpeg is not installed, and displays a helpful banner at startup.
- **Session & Folder Persistence**: Remembers the user's chosen save folder in `localStorage` and automatically resumes progress tracking if the browser tab is refreshed mid-download.
- **Automatic Port Fallback**: Automatically binds to the next available port (`8765`–`8775`) if port `8765` is already in use.



## [[1.0.0](https://github.com/AsadullahAlMunib/ClipHaven/releases/tag/v1.0.0)] - Initial Release
- Local browser UI at `http://127.0.0.1:8765/` for YouTube and Facebook downloads.
- Basic format (`MP4`, `MKV`, `WEBM`, `MP3`, `M4A`, `WAV`) and quality (`best`, `1080p`, `720p`, `480p`) selection.
- Dark/light theme toggle and `setup-and-run.bat` launcher.
