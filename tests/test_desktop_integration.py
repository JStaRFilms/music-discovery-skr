"""Opt-in offline smoke test using generated noise only, never a user's library."""
import os
import time
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

from music_discovery.server import create_app
from music_discovery.settings import save_settings


@pytest.mark.integration
@pytest.mark.skipif(os.getenv('MUSIC_DISCOVERY_RUN_INTEGRATION') != '1', reason='requires pinned local CLAP and FFmpeg')
def test_cpu_index_search_and_audition(tmp_path, monkeypatch):
    monkeypatch.setenv('HF_HUB_OFFLINE', '1')
    save_settings({'device': 'cpu'}, tmp_path)
    folder = tmp_path / 'Noise fixtures'
    folder.mkdir()
    path = folder / 'Paper rustle.wav'
    noise = np.random.default_rng(42).integers(-3000, 3000, 48000 * 18, dtype='<i2')
    with wave.open(str(path), 'wb') as clip:
        clip.setparams((1, 2, 48000, 0, 'NONE', 'NONE'))
        clip.writeframes(noise.tobytes())

    app = create_app(db_path=tmp_path / 'index' / 'library.db', require_model_download=True)
    with TestClient(app) as client:
        started = client.post('/api/setup/index', json={'root': str(folder)})
        assert started.status_code == 200, started.text
        deadline = time.monotonic() + 360
        while time.monotonic() < deadline:
            status = client.get('/api/setup/status').json()
            if status['state'] not in ('inventory', 'indexing'):
                break
            time.sleep(.25)
        assert status['state'] == 'done', status
        assert client.get('/api/status').json()['device'] == 'cpu'
        result, = client.post('/api/search', json={'query': 'paper rustling'}).json()['results']
        assert result['source_path'] == str(path)
        assert 0 <= result['start_seconds'] < result['end_seconds'] <= 18
        stream = client.get(result['track_url'], headers={'Range': 'bytes=0-15'})
        assert stream.status_code == 206 and stream.content[:4] == b'RIFF'
        peaks = client.get(f"/api/peaks/{result['track_id']}", params={'start': result['start_seconds']}).json()
        assert len(peaks) == 240 and max(peaks) == 1
