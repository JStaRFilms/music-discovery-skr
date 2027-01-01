import { useEffect, useState } from 'react';
import { api, message, time, type Library, type Passage, type Settings } from './api';
import { Player } from './Player';
import { Setup } from './Setup';

const prompts = ['Quiet piano, hesitant and intimate', 'Dark strings building to a reveal', 'Restless drums for a chase'];
const marks = ['usable', 'close', 'wrong'] as const;

export default function App() {
  const [state, setState] = useState<{ library: Library; settings: Settings }>();
  const [manage, setManage] = useState(false);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const [lyrics, setLyrics] = useState(false);
  const [limit, setLimit] = useState(20);
  const [busy, setBusy] = useState('');
  const [search, setSearch] = useState<{ query: string; results: Passage[] }>();
  const [votes, setVotes] = useState<Record<number, string>>({});
  const [selected, setSelected] = useState(0);
  const [request, setRequest] = useState(0);
  const active = ['inventory', 'indexing'].includes(state?.settings.setup.state ?? '');
  const pending = active || state?.settings.model.state === 'downloading';

  async function refresh() {
    try {
      const [settings, library] = await Promise.all([api<Settings>('settings'), api<Library>('status')]);
      setState({ settings, library });
      if (['inventory', 'indexing'].includes(settings.setup.state)) setSearch(undefined);
      setError('');
    } catch { setError('Cannot reach the local service. Reopen Music Discovery or retry.'); }
  }

  useEffect(() => { void refresh(); }, []);
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(() => void refresh(), 1200);
    return () => clearInterval(timer);
  }, [pending]);

  async function find(text: string) {
    if (!text.trim() || busy) return;
    setQuery(text);
    setBusy(state?.library.device === 'not loaded' ? 'Loading the local model and searching…' : 'Searching passages…');
    setError('');
    setSearch(undefined);
    try {
      const found = await api<{ query: string; results: Passage[] }>('search', { query: text.trim(), top: limit, include_lyrics: lyrics });
      setSearch(found);
      setVotes({});
      setSelected(0);
      setRequest(0);
      void refresh();
    } catch (e) { setError(message(e)); }
    finally { setBusy(''); }
  }

  async function refine(row: Passage) {
    if (!search) return;
    setBusy('Checking this track every five seconds…');
    setError('');
    try {
      const result = await api<Pick<Passage, 'start_seconds' | 'end_seconds' | 'windows_scanned' | 'score'>>('refine', { query: search.query, track_id: row.track_id });
      setSearch({ ...search, results: search.results.map(item => item === row ? { ...row, ...result } : item) });
      setRequest(value => value + 1);
    } catch (e) { setError(message(e)); }
    finally { setBusy(''); }
  }

  async function vote(row: Passage, mark: typeof marks[number]) {
    try {
      await api('feedback', { query_text: search?.query, track_id: row.track_id, window_id: row.window_id, mark });
      setVotes(current => ({ ...current, [row.window_id]: mark }));
    } catch (e) { setError(message(e)); }
  }

  const row = search?.results[selected];
  const ready = !!state?.settings.model.downloaded && !!state.library.tracks_indexed;
  const setup = manage || !ready || active;
  return <div className="app">
    <header>
      <strong><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M2 13v6m5-12v18m6-23v28m6-20v12m6-17v22m5-15v8" /></svg>Music Discovery</strong>
      {state && <div className="inline"><small>{state.library.tracks_indexed.toLocaleString()} tracks　/　{state.library.sparse_windows.toLocaleString()} passages</small>
        {state.settings.model.downloaded && <span className="verified">●　{state.library.device === 'not loaded' ? 'Offline ready' : state.library.device.toUpperCase()}</span>}
        {ready && !active && <button disabled={!!busy} onClick={() => setManage(!manage)}>{manage ? 'Back to search' : 'Library settings'}</button>}
      </div>}
    </header>
    {error && <div className="alert error" role="alert">{error} <button onClick={() => void refresh()}>Refresh</button></div>}
    {!state ? <main className="loading" role="status">{!error && 'Checking your local library…'}</main> : setup ?
      <Setup settings={state.settings} active={active} ready={ready} refresh={refresh} close={() => setManage(false)} /> :
      <>
        <main className="workspace">
          <h1>Find a passage</h1>
          <form onSubmit={event => { event.preventDefault(); void find(query); }}>
            <div className="search"><input aria-label="Describe the scene" autoFocus placeholder="Describe the scene, mood or instrumentation…" maxLength={500} value={query} onChange={event => setQuery(event.target.value)} />
              <button className="primary" disabled={!query.trim() || !!busy}>Search　↵</button></div>
            <div className="filters"><label>Results <select value={limit} onChange={event => setLimit(+event.target.value)}>{[5, 10, 20, 50].map(n => <option key={n}>{n}</option>)}</select></label>
              {state.library.lyric_windows_trusted > 0 && <label><input type="checkbox" checked={lyrics} onChange={e => setLyrics(e.target.checked)} /> Include trusted lyrics</label>}
              <small role="status">{busy || (search ? `${search.results.length} matches for “${search.query}”` : 'Search by sound · On this device')}</small>
            </div>
          </form>
          {!search && !busy && <section className="ideas"><h2>Try a scene</h2>{prompts.map(prompt => <button key={prompt} onClick={() => void find(prompt)}>{prompt}　↗</button>)}</section>}
          {search && !row && <p>No passages found. {lyrics ? 'Try searching without lyrics.' : 'Try rescanning your library.'}</p>}
          {row && search && <section className="results" aria-label="Ranked passages">
            <div className="columns eyebrow"><span>Rank</span><span>Source</span><span>Passage</span><span>Score</span></div>
            {search.results.map((item, index) => <div key={item.track_id} className={index === selected ? 'selected result' : 'result'}>
              <button className="columns" aria-label={`Play ${item.file_name}`} aria-pressed={index === selected} disabled={!!busy} onClick={() => { setSelected(index); setRequest(value => value + 1); }}>
                <span className="rank">{String(index + 1).padStart(2, '0')}　▶</span>
                <span className="filename" title={item.source_path}><strong>{item.file_name}</strong>{item.rel_path !== item.file_name && <small>{item.rel_path}</small>}</span>
                <time>{time(item.start_seconds)} — {time(item.end_seconds)}</time><time>{item.score.toFixed(3)}</time>
              </button>
              {index === selected && <div className="details">
                {item.windows_scanned ? <small>Refined · {item.windows_scanned} windows checked</small> : <>
                  <button disabled={!!busy} onClick={() => void refine(item)}>Refine passage</button>
                  <small>For this scene:</small>{marks.map(mark => <button className="vote" aria-pressed={votes[item.window_id] === mark} key={mark} onClick={() => void vote(item, mark)}>{mark}</button>)}
                  {!!item.personal_adjustment && <small>Taste {item.personal_adjustment.toFixed(3)}</small>}
                  {item.word_score != null && <small>Sound {item.sound_score?.toFixed(3)} · Words {item.word_score.toFixed(3)}</small>}
                  {item.lyric_trusted && <small>{item.lyric_text}</small>}
                </>}
              </div>}
            </div>)}
          </section>}
        </main>
        {row && <Player key={`${row.track_id}:${row.start_seconds}`} passage={row} request={request} playOnLoad={request > 0} />}
      </>}
  </div>;
}
