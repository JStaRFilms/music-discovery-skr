import { useEffect, useRef, useState } from 'react';
import { api, message, time, type Passage } from './api';

export function Player({ passage, playOnLoad, request }: {
  passage: Passage; playOnLoad: boolean; request: number;
}) {
  const audio = useRef<HTMLAudioElement>(null);
  const { start_seconds: start, end_seconds: end, duration_seconds: duration } = passage;
  const [playing, setPlaying] = useState(false);
  const [position, setPosition] = useState(start);
  const [peaks, setPeaks] = useState<number[]>([]);
  const [notice, setNotice] = useState('');
  const [excerpt, setExcerpt] = useState(false);
  const offset = excerpt ? start : 0;
  const min = excerpt ? start : 0;
  const max = excerpt ? end : duration;
  const lastRequest = useRef(request);

  useEffect(() => {
    let current = true;
    api<number[]>(`peaks/${passage.track_id}?start=${start}`).then(data => {
      if (current) setPeaks(data);
    }).catch(() => { if (current) setNotice('Waveform unavailable. Check the source file.'); });
    return () => { current = false; };
  }, [passage.track_id, start]);

  function seek(value: number, play = false) {
    const player = audio.current;
    if (!player) return;
    const seconds = Math.min(max, Math.max(min, value));
    player.currentTime = seconds - offset;
    setPosition(seconds);
    if (play) void player.play().catch(() => setNotice('Press play to start the passage.'));
  }

  useEffect(() => {
    if (request !== lastRequest.current) {
      lastRequest.current = request;
      seek(start, true);
    }
  }, [request]);

  useEffect(() => {
    if (!playing) return;
    let frame: number;
    function update() {
      if (audio.current) setPosition(audio.current.currentTime + offset);
      frame = requestAnimationFrame(update);
    }
    update();
    return () => cancelAnimationFrame(frame);
  }, [playing, offset]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(`${passage.source_path}\tIN ${time(start)}\tOUT ${time(end)}`);
      setNotice('Source path and in/out times copied.');
    } catch { setNotice('Clipboard blocked. Select the source path and times below.'); }
  }

  return <footer>
    <audio ref={audio} src={excerpt ? passage.excerpt_url : passage.track_url} preload="auto"
      onLoadedMetadata={() => seek(start, playOnLoad)} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
      onError={() => {
        if (!excerpt && !passage.windows_scanned) { setExcerpt(true); setNotice('Passage preview only · format not supported for full playback.'); }
        else setNotice('Cannot play this source. Check that the file is still available.');
      }} />
    <div className="transport">
      <button className="play primary" aria-label={playing ? 'Pause' : 'Play'} onClick={() => playing ? audio.current?.pause() : seek(position >= max ? start : position, true)}>{playing ? 'Ⅱ' : '▶'}</button>
      <div className="now"><strong title={passage.source_path}>{passage.file_name}</strong><time>{time(position)} <small>/ {time(duration)}</small></time></div>
      <div className="wave">
        <svg viewBox="0 0 720 56" preserveAspectRatio="none" aria-hidden="true">
          {peaks.map((v, i) => <path key={i} strokeWidth="2" stroke={start + i / peaks.length * (end - start) < position ? 'var(--cue)' : '#829399'} d={`M${3 * i} ${28 - v * 26}v${Math.max(2, v * 52)}`} />)}
        </svg>
        <input aria-label="Seek in passage" type="range" min={start} max={end} step="0.001" value={Math.min(end, Math.max(start, position))} onChange={e => seek(+e.target.value)} />
      </div>
      <div className="inline"><button onClick={() => seek(start, true)}>Replay cue</button><button onClick={() => void copy()}>Copy cue</button>
        <button onClick={() => void api(`reveal/${passage.track_id}`, {}).catch(e => setNotice(message(e)))}>Show file</button></div>
    </div>
    <div className="timeline">
      <div className="inline"><button onClick={() => seek(position - .1)}>−0.1s</button><button onClick={() => seek(position + .1)}>+0.1s</button></div>
      <input type="range" aria-label="Seek in track" min={min} max={max} step="0.001" value={position} onChange={e => seek(+e.target.value)} />
      <time>IN {time(start)}　OUT {time(end)}</time>
    </div>
    {notice && <small role="status">{notice} {passage.source_path}</small>}
  </footer>;
}
