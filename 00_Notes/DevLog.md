# music-discovery — Development Log

**Project spawned:** 2026-10-27  
**Project closed:** 2026-11-27  
**Client:** N/A (Personal / Hackathon)

## Technical Specs

- **Language:** Python 3.11, TypeScript
- **Backend:** FastAPI, Uvicorn, SQLite (WAL + FTS5), NumPy, PyTorch, Transformers (`laion/larger_clap_music_and_speech`), FFmpeg
- **Frontend:** React 19, Vite 6
- **Packaging:** `uv` lockfile + PowerShell portable Windows zip (`packaging/build-release.ps1`)

## Log

### 2026-10-27 — Setup, Stack Decision & First Experiment
- [x] Created repo and recorded stack decision (`docs/music-discovery-stack-decision.md`).
- [x] Built 40-track CLAP feasibility pipeline, sparse windowing, and blind-pack generator.
- [x] Caught collapsed text tower in `laion/larger_clap_music`, switched primary model to `laion/larger_clap_music_and_speech` (`195c3a3e…`), and added `check-model` health guard.

### 2026-10-29 — Blind Judging, Full Library, Lyrics & Local App
- [x] Indexed full music library (1,548 tracks, 7,524 sparse windows) with atomic checkpoint recovery.
- [x] Completed run-2 blind judging: Tier 1 `0.73`, Tier 2 `0.85`, Tier 3 `0.93`, overall `0.80` strict P@5.
- [x] Added vocal detection, Groq Whisper transcription pass, 3-word/no-speech trust filter (261 trusted windows), and soft lyric themes; Tier 4 v3 blind pack scored `1.00` (15/15).
- [x] Built FastAPI + React local app with full-track HTTP Range streaming, personal taste reranking, near-duplicate collapsing, on-demand dense passage refine, and swappable query-interpretation provider interface.

### 2026-10-31 — Portable Hackathon Packaging
- [x] Raised UI result limit to 20 (up to 50), added first-run folder indexing, and built Settings panel (model download progress, compute picker, optional Meta key).
- [x] Built portable Windows zip (`packaging/build-release.ps1`) and passed clean-room CPU test; tagged `hackathon-demo-2026-11-03`.

### 2026-11-27 — Project Closeout
- [x] Removed redundant untracked duplicate judging copies in `experiments/`.
- [x] Added root `README.md` summarizing features, measured results, setup, and deferred items.
- [x] Verified test suite (`30 passed, 1 skipped`) and frontend TypeScript check, committed closeout docs, and pushed to GitHub.
