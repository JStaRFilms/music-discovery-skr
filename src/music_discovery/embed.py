from __future__ import annotations

import subprocess
import time
from pathlib import Path

import numpy as np

from . import db as dbmod
from .config import SAMPLE_RATE, WINDOW_SECONDS
from .windows import dense_windows, sparse_windows


def save_checkpoint(rows: list[np.ndarray], out_path: Path) -> None:
    """Atomically replace the embeddings file, retrying transient Windows locks."""
    import os
    import time as _time

    tmp = out_path.with_suffix(".tmp.npy")
    np.save(tmp, np.stack(rows))
    for attempt in range(6):
        try:
            os.replace(tmp, out_path)
            return
        except OSError:
            if attempt == 5:
                raise
            _time.sleep(0.5 * (attempt + 1))

TARGET_SAMPLES = SAMPLE_RATE * WINDOW_SECONDS


def decode_window(path: Path, start: float, seconds: float = WINDOW_SECONDS) -> np.ndarray:
    cmd = [
        "ffmpeg", "-v", "error", "-protocol_whitelist", "file,pipe", "-ss", f"{start:.3f}", "-t", f"{seconds:.3f}",
        "-i", str(path), "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-f", "f32le", "-acodec", "pcm_f32le", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or b"ffmpeg decode failed").decode("utf-8", "replace")[:500])
    audio = np.frombuffer(proc.stdout, dtype=np.float32).copy()
    if audio.size < TARGET_SAMPLES:
        audio = np.pad(audio, (0, TARGET_SAMPLES - audio.size))
    return audio[:TARGET_SAMPLES]


def resolve_device(pref: str = "auto", cuda_available: bool = False) -> str:
    """User device pick from Settings. 'auto' means GPU when available."""
    if pref == "cpu":
        return "cpu"
    if pref == "cuda":
        return "cuda" if cuda_available else "cpu"
    return "cuda" if cuda_available else "cpu"


def load_clap(model_id: str, revision: str, device_pref: str = "auto"):
    import torch
    from transformers import AutoProcessor, ClapModel

    device = resolve_device(device_pref, torch.cuda.is_available())
    if device == "cpu":
        torch.set_num_threads(min(4, torch.get_num_threads()))
    from .config import PRIMARY_MODEL_ID, PRIMARY_MODEL_REVISION
    from .model_store import snapshot
    from .settings import model_cache_dir

    local = (model_id, revision) == (PRIMARY_MODEL_ID, PRIMARY_MODEL_REVISION)
    source = str(snapshot(model_cache_dir())) if local else model_id
    model = ClapModel.from_pretrained(source, revision=revision, local_files_only=local).to(device)
    model.eval()
    processor = AutoProcessor.from_pretrained(source, revision=revision, local_files_only=local)
    return model, processor, device


def features_to_numpy(feats) -> np.ndarray:
    """Unwrap a Transformers feature output to a normalized float32 array.

    Transformers v5 returns BaseModelOutputWithPooling (pooler_output holds
    the projected vector); older versions return a bare tensor.
    """
    tensor = feats if hasattr(feats, "detach") else feats.pooler_output
    arr = tensor.detach().cpu().numpy().astype(np.float32)
    return arr / np.maximum(np.linalg.norm(arr, axis=1, keepdims=True), 1e-12)


def embed_texts(model, processor, device: str, texts: list[str]) -> np.ndarray:
    import torch

    inputs = processor(text=texts, return_tensors="pt", padding=True)
    inputs = {k: v.to(device) for k, v in inputs.items()}
    with torch.no_grad():
        feats = model.get_text_features(**inputs)
    return features_to_numpy(feats)


def embed_audio(model, processor, device: str, waves: list[np.ndarray]) -> np.ndarray:
    import torch

    inputs = processor(audio=waves, sampling_rate=SAMPLE_RATE, return_tensors="pt", padding=True)
    inputs = {k: v.to(device) if hasattr(v, "to") else v for k, v in inputs.items()}
    with torch.no_grad():
        feats = model.get_audio_features(**inputs)
    return features_to_numpy(feats)


def run_index(db_path: Path, model_id: str, revision: str, limit_tracks: int | None = None, batch: int = 4,
              kind: str = "sparse", all_tracks: bool = False, device_pref: str = "auto", progress=None, loaded_model=None) -> dict:
    conn = dbmod.connect(db_path)
    where = "status='ok'" if all_tracks else "selected=1 AND status='ok'"
    tracks = conn.execute(f"SELECT * FROM tracks WHERE {where} ORDER BY id").fetchall()
    if limit_tracks:
        tracks = tracks[:limit_tracks]
    out_path = db_path.parent / f"embeddings-{model_id.replace('/', '_')}.npy"
    existing = np.load(out_path) if out_path.exists() else np.empty((0, 512), dtype=np.float32)
    rows: list[np.ndarray] = [r for r in existing]
    next_row = len(rows)
    # Self-heal: embedding rows recorded in the DB past the end of the file
    # were lost in a failed checkpoint save. Drop them so they re-embed.
    conn.execute(
        "DELETE FROM embeddings WHERE model_id=? AND model_revision=? AND row_index>=?",
        (model_id, revision, next_row),
    )
    conn.commit()

    model, processor, device = loaded_model or load_clap(model_id, revision, device_pref=device_pref)
    started = time.time()
    n_windows = 0
    for done_tracks, track in enumerate(tracks):
        wins = dense_windows(float(track["duration_seconds"])) if kind == "dense" else sparse_windows(float(track["duration_seconds"]))
        waves, win_ids = [], []
        for start, end in wins:
            conn.execute(
                "INSERT OR IGNORE INTO windows(track_id,start_seconds,end_seconds,kind) VALUES(?,?,?,?)",
                (track["id"], start, end, kind),
            )
            wid = conn.execute(
                "SELECT id FROM windows WHERE track_id=? AND start_seconds=? AND kind=?",
                (track["id"], start, kind),
            ).fetchone()["id"]
            already = conn.execute(
                "SELECT 1 FROM embeddings WHERE window_id=? AND model_id=? AND model_revision=?",
                (wid, model_id, revision),
            ).fetchone()
            if already:
                continue
            waves.append(decode_window(Path(track["path"]), start, end - start))
            win_ids.append(wid)
        for i in range(0, len(waves), batch):
            chunk = embed_audio(model, processor, device, waves[i : i + batch])
            for vec, wid in zip(chunk, win_ids[i : i + batch]):
                if len(rows) <= next_row:
                    rows.append(vec)
                else:
                    rows[next_row] = vec
                conn.execute(
                    "INSERT OR REPLACE INTO embeddings(window_id,model_id,model_revision,dim,row_index) VALUES(?,?,?,?,?)",
                    (wid, model_id, revision, int(vec.shape[0]), next_row),
                )
                next_row += 1
                n_windows += 1
        # Publish vectors first: a crash may leave unused rows, never missing ones.
        if win_ids:
            save_checkpoint(rows, out_path)
        conn.commit()
        if progress:
            progress(done_tracks + 1, len(tracks), n_windows)
        print(f"indexed track {track['id']} windows+={len(waves)} total_rows={next_row}", flush=True)
    elapsed = max(time.time() - started, 1e-9)
    conn.close()
    return {"device": device, "windows_embedded": n_windows, "seconds": round(elapsed, 2),
            "windows_per_second": round(n_windows / elapsed, 3) if n_windows else 0.0,
            "embeddings_path": str(out_path)}
