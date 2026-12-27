import { useEffect, useState } from 'react';
import { Users } from 'lucide-react';
import { api } from './api.js';

export default function GroupShare({ token, cart, link, onLink, onSync }) {
  const [status, setStatus] = useState({ active: false, contributions: [] });
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let stopped = false, timer;
    async function poll() {
      try {
        const next = await api('/api/group', token);
        if (stopped) return;
        setStatus(next);
        if (next.active) await onSync();
      } catch { /* The next poll retries. */ }
      if (!stopped) timer = setTimeout(poll, 4000);
    }
    poll();
    return () => { stopped = true; clearTimeout(timer); };
  }, [token, onSync, link]);

  async function run(action) {
    setBusy(true); setError(''); setCopied(false);
    try { await action(); } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  const start = () => run(async () => {
    const group = await api('/api/group', token, {});
    onLink(`${window.location.origin}/group/${group.token}`);
  });
  const stop = () => run(async () => {
    await api('/api/group/close', token, {});
    onLink(''); setStatus({ active: false, contributions: [] });
  });
  async function copy() {
    try { await navigator.clipboard.writeText(link); setCopied(true); }
    catch { setError('Select the link and copy it.'); }
  }

  return <section className="group-share">
    <h3><Users size={17}/> Group order</h3>
    {!status.active && <>
      <p>{cart?.items?.length ? 'Share a link so friends can add dishes. Only you can place the order.' : 'Add one dish first, then invite friends.'}</p>
      <button className="secondary" disabled={busy || !cart?.items?.length} onClick={start}>Create share link</button>
    </>}
    {status.active && <>
      {link
        ? <div className="group-link"><input readOnly value={link} aria-label="Share link" onFocus={e => e.target.select()}/><button className="secondary" onClick={copy}>{copied ? 'Copied' : 'Copy'}</button></div>
        : <p>A link is active. Create a new one if you lost it.</p>}
      {status.contributions.length === 0
        ? <p>Waiting for friends…</p>
        : <ul>{status.contributions.map((c, i) => <li key={i}><strong>{c.guest_name}</strong> added {c.quantity} × {c.dish_name}</li>)}</ul>}
      <div className="group-actions">
        {!link && <button className="secondary" disabled={busy} onClick={start}>New link</button>}
        <button className="text-button" disabled={busy} onClick={stop}>Close group</button>
      </div>
    </>}
    {error && <p role="alert" className="notice">{error}</p>}
  </section>;
}
