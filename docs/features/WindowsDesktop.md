# Music Discovery · Windows desktop

## Goal and baseline

Find a passage in a local library and take its source and in/out points to an editor without a development environment. Keep the pinned CLAP checkpoint, sparse sampling, cosine ranking, duplicate grouping, dense rescan, trusted lyrics and taste feedback. The archived blind sheets measure retrieval; synthetic noise can validate the pipeline, not musical taste or timestamp accuracy.

## Design

The demo stacks setup, provider options and many independent audio players. Instead, use a single edit bay: charcoal ground, steel rules, warm white text, amber for the cue and mint for confirmed readiness. Segoe UI at 14–16 px with semibold controls, a 28–32 px heading and tabular Consolas timecodes. Lead with the next unfinished setup step, then move library controls out of the search path. Keep one persistent transport below a scrollable ranked list. The selected row, playhead, in/out times and editor actions refer to the same source.

### Before: hackathon UI

![Original search and setup screen, rendered with an empty-library API fixture](screens/before.png)

### After: first launch and search

![Desktop setup showing model size and consent](screens/setup.png)

![Search results and waveform for generated nonmusical noise fixtures](screens/search.png)

[Installed WebView2 window on relaunch](screens/windows.png)

The baseline uses the archived React build with an empty-library API fixture. The new screens use the embedded Python service with an empty profile and a separate five-file noise index. No private library was loaded.

## Components and data flow

The per-user Windows host opens WebView2 on a private loopback FastAPI service. React shows setup progress, sends local search and feedback requests, and uses range playback for audition. Folder selection and Explorer handoff stay on the machine. Only an explicit model download contacts Hugging Face. Check all eight files against pinned sizes and SHA-256 digests before local-only inference. Retain valid bytes on interruption.

The data directory holds settings, resumable setup state, the model and the existing SQLite `tracks`, `windows`, `embeddings`, `judgements` and `interpretations` tables plus NumPy checkpoints. No schema change. Keep data separate from installed files so a runtime update does not discard the library.

## Verification

- The build uses the original `195c3a3e` checkpoint. `evaluate.scorecard` on `experiments/blind_pack_run2/judgements-marked.csv` returns 60 usable out of 75 judgements over 15 queries (0.800). This reproduces the historical marks, not a new blind test. Timestamp hit rate remains unmeasured.
- An explicit download into a clean cache fetched 779,810,868 bytes in 168.55 seconds and verified all eight files. Unit tests cover range resume, full-response restart, corrupt bytes and blocking search, refine and indexing without a verified model. A real mid-download network cut was not simulated.
- On this development PC, a cold CPU run indexed five 38-second noise files (25 sparse passages) in 158.81 seconds including startup. The first query took 36.406 seconds; the next five took 0.219–0.453 seconds (median 0.328). A 1,000-byte range returned HTTP 206 in 0.203 seconds. Dense refinement scanned seven windows. These timings are not large-library benchmarks.
- To exercise the real CPU path locally, install the `app`, `embed` and `dev` extras, put FFmpeg on PATH, and complete the model download in the source app. Run `MUSIC_DISCOVERY_RUN_INTEGRATION=1 HF_HUB_OFFLINE=1 python -m pytest -q` from that environment (use `$env:` assignments in PowerShell). The integration test creates a temporary WAV from deterministic noise. No music is needed.

### Local installer acceptance

Unsigned `release/MusicDiscovery-Setup-x64.exe`: 271,169,675 bytes (258.61 MiB). SHA-256 `44cf074091d4aa500d28a81c89b3f79f8fd39319fbde5309bf2fac7ecfab197d`. Installed footprint: 993,013,531 bytes before the model. Binaries are deliberately not in Git.

The silent installer ran in a fresh worktree subdirectory with `/ISOLATED=1 /NOICONS` and a separate data path, not on a clean VM. Installation took 91.06 seconds. A fresh WebView2 window showed consent in 3.125 seconds without creating a model cache. With the verified model and fixture index available, a blocked HTTPS proxy and offline inference enabled, the installed window returned five matches plus a waveform in 16.203 seconds; relaunch took 3.281 seconds to reach search, then 12.125 seconds for the first result with waveform. The next three queries took 109 ms each. Switching rows reached the playback state in 78 ms on relaunch; the transport advanced and a +0.1 s seek moved the playhead by 0.1 s. These are UI timings, not speaker latency.

A separate empty index using the installed runtime, bundled FFmpeg and the same fixtures took 26.44 seconds to index 25 passages; six searches took 62–157 ms with the model already resident. The host and embedded-service checks used generated nonmusical WAVs. The browser test copied a source path and cue times and checked compact layout. Silent uninstall took 4.49 seconds, removed all installed files and preserved both test databases and the verified model byte-for-byte.

Not exercised: standard Start menu and Apps registration, a clean Windows installation without developer tools, missing WebView2, SmartScreen prompts, a physical network disconnect, Explorer selection, native clipboard paste into an editor, or a listening test. No signing or public release.
