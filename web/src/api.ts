export type Passage = {
  track_id: number;
  window_id: number;
  file_name: string;
  rel_path: string;
  source_path: string;
  start_seconds: number;
  end_seconds: number;
  duration_seconds: number;
  score: number;
  sound_score: number | null;
  word_score: number | null;
  personal_adjustment: number | null;
  lyric_text: string | null;
  lyric_trusted: boolean;
  track_url: string;
  excerpt_url: string;
  windows_scanned?: number;
};

export type Library = {
  tracks_indexed: number;
  sparse_windows: number;
  lyric_windows_trusted: number;
  device: string;
};

export type Settings = {
  device: string;
  setup: { state: string; message: string; root: string | null; current: number; total: number };
  model: {
    downloaded: boolean;
    revision: string;
    total_bytes: number;
    downloaded_bytes: number;
    message: string;
    state: string;
  };
};

export async function api<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(`/api/${path}`, body && {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(typeof error?.detail === 'string' ? error.detail : 'Could not complete this request. Please try again.');
  }
  return response.json();
}

export function time(value: number) {
  const ms = Math.round(value * 1000);
  return `${String(Math.floor(ms / 60000)).padStart(2, '0')}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}.${String(ms % 1000).padStart(3, '0')}`;
}

export function message(error: unknown) {
  return error instanceof Error ? error.message : 'Please try again.';
}
