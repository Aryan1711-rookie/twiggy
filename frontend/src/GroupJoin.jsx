import { useCallback, useEffect, useState } from 'react';
import { api } from './api.js';

const ALLERGENS = ['peanut', 'tree_nut', 'dairy', 'gluten', 'soy', 'egg', 'shellfish'];
const DIETS = { nonveg: 'Anything', eggetarian: 'Eggetarian', veg: 'Vegetarian', jain: 'Jain' };
const money = value => `₹${Number(value).toLocaleString('en-IN')}`;
const label = value => value.replace('_', ' ');

export default function GroupJoin({ token }) {
  const [name, setName] = useState('');
  const [diet, setDiet] = useState('nonveg');
  const [allergens, setAllergens] = useState([]);
  const [view, setView] = useState(null);
  const [error, setError] = useState('');
  const [closed, setClosed] = useState(false);
  const [busy, setBusy] = useState('');
  const [notice, setNotice] = useState('');

  const fail = useCallback(err => {
    if (err.status === 404 || err.status === 410) setClosed(true);
    setError(err.message);
  }, []);
  const load = useCallback(() =>
    api(`/api/group/join/${token}`, null, { diet, allergens })
      .then(next => { setView(next); return true; }), [token, diet, allergens]);

  useEffect(() => {
    if (closed) return;
    let stopped = false, timer;
    async function poll() {
      try { await load(); } catch (err) { if (!stopped) fail(err); }
      if (!stopped) timer = setTimeout(poll, 5000);
    }
    setError('');
    poll();
    return () => { stopped = true; clearTimeout(timer); };
  }, [load, fail, closed]);

  async function add(dish) {
    if (!name.trim()) { setError('Enter your name first.'); return; }
    setBusy(dish.id); setError(''); setNotice('');
    try {
      setView(await api(`/api/group/join/${token}/items`, null,
        { name, diet, allergens, dish_id: dish.id, quantity: 1 }));
      setNotice(`Added ${dish.name}.`);
    } catch (err) { fail(err); } finally { setBusy(''); }
  }
  const toggle = value => setAllergens(list => list.includes(value) ? list.filter(a => a !== value) : [...list, value]);

  if (closed) return <main className="group-page"><h1>Group order closed</h1><p>{error}</p></main>;
  if (!view) return <main className="group-page"><h1>Twiggy group order</h1><p>{error || 'Loading… this can take a minute if the server is waking up.'}</p></main>;

  return <main className="group-page">
    <h1>{view.host_name}’s order</h1>
    <p>Add your dishes from <strong>{view.restaurant_name}</strong>. {view.host_name} will review and place the order.</p>

    <section>
      <label>Your name<input value={name} maxLength={30} onChange={e => setName(e.target.value)} placeholder="Priya"/></label>
      <label>Your diet<select value={diet} onChange={e => setDiet(e.target.value)}>{Object.entries(DIETS).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>
      <fieldset><legend>I’m allergic to</legend>{ALLERGENS.map(a => <label key={a} className="chip"><input type="checkbox" checked={allergens.includes(a)} onChange={() => toggle(a)}/>{label(a)}</label>)}</fieldset>
    </section>

    {notice && <p role="status" className="notice">{notice}</p>}
    {error && <p role="alert" className="notice">{error}</p>}

    <section>
      <h2>In the cart · {money(view.total_amount)}</h2>
      <ul>{view.items.map((item, i) => <li key={i}><span>{item.quantity} × {item.name}</span><span>{money(item.total_price)}</span></li>)}</ul>
    </section>

    <section>
      <h2>Menu</h2>
      {view.menu.length === 0 && <p>Nothing on this menu fits these choices.</p>}
      <ul>{view.menu.map(dish => <li key={dish.id}>
        <span><strong>{dish.name}</strong><small>{money(dish.price)}{dish.allergens.length > 0 && ` · contains ${dish.allergens.map(label).join(', ')}`}</small></span>
        <button className="secondary" disabled={!!busy} aria-label={`Add ${dish.name}`} onClick={() => add(dish)}>{busy === dish.id ? 'Adding…' : 'Add'}</button>
      </li>)}</ul>
    </section>
  </main>;
}
