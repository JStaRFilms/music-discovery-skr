import { useEffect, useState } from 'react';
import { api, message, type Settings } from './api';

declare global {
  interface Window {
    chrome?: { webview?: EventTarget & { postMessage(value: string): void } };
  }
}

const mb = (bytes: number) => `${Math.round(bytes / 1e6)} MB`;

export function Setup({ settings, refresh, active, ready, close }: {
  settings: Settings; refresh: () => Promise<void>; active: boolean; ready: boolean; close: () => void;
}) {
  const { model, setup } = settings;
  const [folder, setFolder] = useState(setup.root ?? '');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const bridge = window.chrome?.webview;
  const downloading = model.state === 'downloading';
  const waiting = active || sending || downloading;
  const remaining = model.total_bytes - model.downloaded_bytes;
  const step = model.downloaded ? 2 : 1;

  useEffect(() => {
    function picked(event: Event) {
      if (event instanceof MessageEvent && typeof event.data === 'string') setFolder(event.data);
    }
    bridge?.addEventListener('message', picked);
    return () => bridge?.removeEventListener('message', picked);
  }, [bridge]);

  async function send(path: string, body: object) {
    setSending(true);
    setError('');
    try { await api(path, body); await refresh(); }
    catch (e) { setError(message(e)); }
    finally { setSending(false); }
  }

  return <main className="setup">
    <aside>
      <div className="eyebrow">{ready ? 'Library settings' : `Setup  /  0${step} of 02`}</div>
      <h1>{ready ? 'Your library' : <>From a scene<br />to a sound.</>}</h1>
      <p>Describe the moment you’re cutting. Hear the closest passages in your own music, right where they start.</p>
      <svg className="reel" viewBox="0 0 360 105" aria-hidden="true">
        {Array.from({length: 90}, (_, i) => {
          const h = 2 + Math.abs(Math.sin(i * 3.8) * Math.cos(i * .048) * Math.sin(i * .16)) * 46;
          return <path key={i} d={`M${i * 4} ${52 - h}v${2 * h}`} stroke={i >= 47 && i <= 65 ? 'var(--cue)' : 'var(--line)'} strokeWidth="2" />;
        })}
        <path stroke="var(--cue)" fill="none" d="M194 1h-6v102h6m60 0h6V1h-6" />
      </svg>
      <small>Local processing · No account or API key</small>
    </aside>
    <section className="steps">
      <div className="step"><span className={model.downloaded ? 'verified' : 'number'}>{model.downloaded ? '✓' : '01'}</span>
        <div><h2>{model.downloaded ? 'Search model verified' : 'Get the search model'}</h2>
          {!model.downloaded && <>
            <p>Download LAION CLAP from Hugging Face once. After that, indexing and search work offline. Your audio stays on this computer.</p>
            <p className="meta">{mb(model.total_bytes)} on disk · SHA-256 checked · CPU supported</p>
            {(downloading || model.downloaded_bytes > 0) && <><progress value={model.downloaded_bytes} max={model.total_bytes} />
              <small>{mb(model.downloaded_bytes)} of {mb(model.total_bytes)} {remaining < 1 && '· Verifying…'}</small></>}
            {model.message && <p role="status" className={model.state === 'error' ? 'error' : ''}>{model.message}</p>}
            <button className="primary" disabled={waiting} onClick={() => void send('model/download', {})}>
              {downloading ? 'Downloading…' : model.downloaded_bytes ? 'Resume download' : `Download model · ${mb(model.total_bytes)}`}</button>
          </>}
          {model.downloaded && <small>CLAP · {model.revision.slice(0, 8)} · {mb(model.total_bytes)} · SHA-256</small>}
        </div>
      </div>
      <div className="step"><span className={model.downloaded ? 'number' : ''}>02</span><div>
        <h2>Choose your music folder</h2>
        {!model.downloaded ? <p>Next, build a searchable index without moving the originals.</p> : <>
          <p>Includes subfolders. Add another folder or rescan to pick up changes. Closing the app keeps completed tracks.</p>
          <form onSubmit={event => { event.preventDefault(); void send('setup/index', { root: folder.trim() }); }}>
            <div className="inline"><input aria-label="Music folder" placeholder="D:\Music" value={folder} disabled={waiting} onChange={event => setFolder(event.target.value)} />
              {bridge && <button type="button" disabled={waiting} onClick={() => bridge.postMessage('folder')}>Browse…</button>}</div>
            <label>Compute <select value={settings.device} disabled={waiting} onChange={event => void send('settings', { device: event.target.value })}>
              <option value="auto">Automatic · CPU fallback</option><option value="cpu">CPU only</option>
            </select></label>
            {active && <progress value={setup.total ? setup.current : undefined} max={setup.total || 1} />}
            {setup.message && <p role="status" className={setup.state === 'error' ? 'error' : 'meta'}>{setup.message}</p>}
            <div className="inline">{ready && !active && <button className="primary" type="button" onClick={close}>Go to search</button>}
              <button className={ready ? '' : 'primary'} disabled={waiting || !folder.trim()}>{active ? 'Indexing…' : setup.root === folder && setup.state !== 'done' ? 'Resume indexing' : 'Index folder'}</button></div>
          </form>
        </>}
      </div></div>
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  </main>;
}
