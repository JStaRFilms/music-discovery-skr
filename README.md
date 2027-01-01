# Music Discovery

Find the part of a local track that fits a scene. Search by sound, audition the matched passage, then copy the source path and in/out times for your edit.

## Windows desktop

Run **MusicDiscovery-Setup-x64.exe** on Windows 10/11 x64 with Microsoft Edge WebView2 Runtime and .NET Framework 4.8. This unsigned evaluation build installs for the current user. No terminal, Python, Node, API key or GPU required.

1. Choose **Download model** to fetch 780 MB from Hugging Face. An interrupted download can resume; all eight files must pass SHA-256 verification. There is no automatic model download.
2. Browse to a music folder and choose **Index folder**. Leave the originals in place. To continue interrupted work, open **Library settings** and resume indexing the same folder. The CPU model can take a while to load on first use.
3. Describe your scene and press Enter. Click a result to play from the match. Scrub the waveform within the cue or use the full-track slider and 0.1-second nudges. **Refine passage** checks the same track more densely. **Copy cue** puts the source path and matched (not playhead) times on the clipboard. **Show file** selects the original in Explorer.

Search and indexing work offline after model setup. Uninstall through Windows Settings. Your model, local index, preferences and feedback stay in `%LOCALAPPDATA%\MusicDiscovery`, separate from program files. See the [desktop notes and screenshots](docs/features/WindowsDesktop.md).

### Build the installer

From the repository root on Windows x64, run `python packaging/build-desktop.py`. The builder needs Python 3.11+, uv with Python 3.11, npm, Inno Setup 6, Visual Studio 2022 Build Tools (C++ redistributables), and Gyan FFmpeg 8.0 full-build ffmpeg/ffprobe on PATH. Use a clean `data/pkg` staging path. The builder checks the embedded Python and WebView2 SDK archives, FFmpeg executables and GPL text by SHA-256, uses the locked dependencies, and creates `release/MusicDiscovery-Setup-x64.exe`. Keep this local: distribution requires a license and corresponding-source review, including the full FFmpeg build. The legacy hackathon snapshot is tagged `hackathon-demo-2026-11-03`.

## What it does

- **Passage-level audio search:** Indexes five 10-second sparse windows per track (10%, 30%, 50%, 70%, 90% with a 5-second edge guard) using `laion/larger_clap_music_and_speech` (pinned revision `195c3a3e…`, Apache-2.0) and ranks tracks by cosine similarity in NumPy.
- **On-demand dense refine:** Clicking **Refine passage** runs a contiguous 10-second / 5-second-hop scan over a single track and caches the result for the server session.
- **Full-track playback from the matched moment:** Streams original local files via HTTP Range requests (`/api/track/{track_id}`) starting at the matched passage, with a 10-second WAV excerpt fallback (`/api/excerpt/{window_id}`).
- **Separate lyrics track:** Optional **Include trusted lyrics** mode ranks over trust-filtered vocal windows (requiring at least 3 words and passing no-speech / hallucination checks), shows sound and word scores separately, and adds a soft theme-agreement tilt across eight lyric themes.
- **Personal taste reranking:** Usable / close / wrong votes stored in SQLite nudge similar passages (`+0.10` / `+0.05` / `-0.12`) and display the adjustment on each result.
- **Near-duplicate collapsing:** Groups duplicate releases (such as clean/explicit pairs or `.mp3`/`.mp4` copies) by mean sparse embedding similarity (`>= 0.995`) so search returns distinct songs.
- **Local-first UI and setup:** The desktop app starts a private loopback service on a dynamic port. The source server uses `127.0.0.1:8765`. Both support up to 50 results per query (default 20). Audio never leaves the machine during search or indexing.

## Measured evaluation

Full run records and blind-judging methodology live in [experiments/SCORECARD.md](experiments/SCORECARD.md) and [experiments/RUN-2026-10-27.md](experiments/RUN-2026-10-27.md).

- **Full library indexed:** 1,548 audio tracks (7,524 sparse windows) at 5.50 windows/s on a GTX 1650 (4 GB VRAM).
- **Primary model blind judging (40-track sample, 15 queries, strict Precision@5):**
  - Tier 1 (concrete sound): `0.73` (11/15) — cleared the pre-set `0.40` kill bar
  - Tier 2 (emotional / vague language): `0.85` (34/40)
  - Tier 3 (temporal / constraint, single passages judged): `0.93` (14/15)
  - Tier 4 (lyric vs. sound, before lyrics): `0.20` (1/5)
  - Overall strict usable: `0.80` (60/75)
- **Tier 4 with trusted Groq Whisper lyrics (3-word trust filter, 261 trusted windows):** `1.00` (15/15) strict usable in `blind_pack_tier4v3` (down from 0/5 on audible words for one query in v2 before the 3-word filter).
- **Checkpoint health check:** Caught a collapsed text tower in `laion/larger_clap_music` (`0.999` pairwise cosine across unrelated prompts) and replaced it with `laion/larger_clap_music_and_speech`, guarded by `music-discovery check-model` and a regression test.
- **Portable build clean-room test:** Verified end to end from `release/MusicDiscovery-win64.zip` on CPU — 6-track folder indexed (30 passages in ~1 minute including model load) and returned the expected top match.

## Running from source

### Prerequisites

- Python `3.11` and [`uv`](https://docs.astral.sh/uv/)
- `ffmpeg` and `ffprobe` on `PATH`
- Node.js + npm (for building `web/`)

### Quick start (Windows)

Double-click [start-music-discovery.bat](start-music-discovery.bat), or run manually:

```powershell
# 1. Install Python dependencies
uv sync --extra embed --extra app --extra dev

# Optional: switch to CUDA PyTorch on NVIDIA GPUs (uv.lock defaults to CPU torch)
uv pip install --reinstall torch --torch-backend=cu126

# 2. Build the frontend
Push-Location web
npm install
npm run build
Pop-Location

# 3. Start the local server (opens on http://127.0.0.1:8765)
uv run --extra embed --extra app python -m music_discovery.server
```

On first launch, choose **Download model**, then enter a full folder path. The source server uses the Hugging Face cache; the desktop app has its own cache. Set `MUSIC_DISCOVERY_DATA` to store the SQLite database, embeddings, and settings outside `./data`.

### CLI commands

```powershell
uv run music-discovery inventory --root "path\to\music"
uv run music-discovery index-all
uv run music-discovery search --query "happy with a twist of fate" --top 20
uv run music-discovery duplicates
uv run music-discovery check-model
```

Other subcommands (`select-sample`, `index`, `index-dense`, `compare-dense`, `blind-pack`, `scorecard`, `lyrics-detect`, `lyrics-transcribe`, `lyrics-themes`, `tier4-pack`, `lyrics-review`, `queries`) are defined in [src/music_discovery/cli.py](src/music_discovery/cli.py).

### Legacy hackathon zip (not the desktop installer)

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build-release.ps1
```

Outputs `release/MusicDiscovery-win64.zip` with the prebuilt frontend, Python source, `uv.lock`, launcher ([packaging/MusicDiscovery.bat](packaging/MusicDiscovery.bat)), judge instructions ([packaging/JUDGE-README.txt](packaging/JUDGE-README.txt)), and bundled `uv.exe` / `ffmpeg.exe` / `ffprobe.exe` when found on `PATH`. No music or index data is included.

### Tests

```powershell
# Unit and API tests (no model download required)
uv run --extra dev --extra app --extra embed pytest

# Frontend typecheck and build
Push-Location web
npx tsc --noEmit
npm run build
Pop-Location
```

Set `MUSIC_DISCOVERY_RUN_INTEGRATION=1` to include the live CLAP checkpoint health check test (`tests/test_clap_integration.py`).

## Repository layout

- `src/music_discovery/` — Python backend: FFmpeg inventory, CLAP embedding & atomic checkpointing, sparse/dense search, duplicate grouping, lyrics detection/transcription/themes, provider interface, settings, CLI, and FastAPI server.
- `web/` — React + TypeScript + Vite single-page UI served directly by FastAPI.
- `tests/` — Pytest suite covering windowing, checkpoint recovery, model health, search, lyrics trust rules, settings, and API endpoints.
- `packaging/` — Portable Windows zip build script, `.bat` launcher, and `JUDGE-README.txt`.
- `experiments/` — Reproducible sample/query manifests, blind-pack instructions/results, scorecard, and run log. Local audio excerpts and sealed mappings are gitignored.
- `docs/` — Exploration brief, external research report, stack decision ([docs/music-discovery-stack-decision.md](docs/music-discovery-stack-decision.md)), and packaging/roadmap audit ([docs/hackathon-packaging.md](docs/hackathon-packaging.md)).

## Known limits and deferred work

Documented in detail in [docs/hackathon-packaging.md](docs/hackathon-packaging.md#L106-L178):

- **Portable zip uses CPU PyTorch:** Indexing a small demo folder takes a few minutes; large libraries take much longer without the CUDA wheel. The desktop installer also uses CPU PyTorch; there is no separate CUDA installer.
- **Meta Spark query interpretation:** Provider interface and SQLite response cache are wired (`src/music_discovery/provider.py`), but `MetaSparkProvider.interpret` remains unimplemented and unbenchmarked against verbatim search. Verbatim local search is the default.
- **Unjudged / open experiments:** The `laion/clap-htsat-fused` comparator pack is sealed and unjudged; dense-vs-sparse quality was measured by top-5 overlap (`3.4/5`) rather than blind judging; timestamp hit rate was left unrecorded in the judging sheets; CLaMP 3 was not indexed (CC-BY-NC-4.0 dependency).
- **Lyrics on fresh installs:** Full-library transcription in the experiment used Groq Whisper (`whisper-large-v3-turbo`) via CLI with a temporary environment key. Automatic local `faster-whisper` transcription, vocal isolation, and `.lrc` import were not wired into the portable UI.
- **Unbuilt roadmap items:** Ordered temporal transition scoring (early vs. late window), SFX collection switcher, and scene-to-music video input.
