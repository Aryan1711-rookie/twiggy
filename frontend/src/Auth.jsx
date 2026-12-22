import { useState } from 'react';
import { ArrowRight, Leaf, ShieldCheck, Sparkles, Utensils } from 'lucide-react';
import { api } from './api.js';

export const cities = { Bengaluru: [12.9716,77.5946], Mumbai: [19.076,72.8777], Delhi: [28.6139,77.209], Hyderabad: [17.385,78.4867], Pune: [18.5204,73.8567], Chennai: [13.0827,80.2707] };
export const dietLabels = { veg: 'Vegetarian', jain: 'Jain', eggetarian: 'Eggetarian', nonveg: 'Non-vegetarian' };
const allergyLabels = { peanut: 'Peanuts', tree_nut: 'Tree nuts', dairy: 'Dairy', gluten: 'Gluten', soy: 'Soy', egg: 'Egg', shellfish: 'Shellfish' };
export const allergyLabel = value => allergyLabels[value] || value;
export function Brand() { return <div className="brand"><span className="brand-mark"><Utensils size={21}/></span><span>twiggy<span className="brand-dot">.</span><small>GENIE</small></span></div>; }

export default function Auth({ onLogin, notice }) {
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ name:'',email:'',password:'',address:'',city:'Bengaluru',diet:'veg',budget:500,allergens:[],lat:cities.Bengaluru[0],lng:cities.Bengaluru[1] });
  const [busy,setBusy] = useState(false), [error,setError] = useState('');
  const change = (key,value) => setForm(prev=>({...prev,[key]:value}));
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError('');
    const profile = { city:form.city,diet:form.diet,budget:Number(form.budget),allergens:form.allergens };
    try {
      const path = mode==='demo' ? '/api/eval/token' : `/api/auth/${mode}`;
      const body = mode==='demo' ? profile : mode==='login' ? {email:form.email,password:form.password} : {...profile,name:form.name,email:form.email,password:form.password,address:form.address,lat:Number(form.lat),lng:Number(form.lng)};
      const { token } = await api(path,null,body); onLogin(token);
    } catch(err) {setError(err.message);} finally {setBusy(false);}
  }
  return <main className="auth-layout">
    <section className="auth-story"><Brand/><div className="story-content"><span className="story-icon"><Sparkles size={44}/></span><h1>Good food.<br/>Just ask.</h1><p>Your personal food assistant finds meals around your taste, budget and delivery time.</p><div><ShieldCheck size={19}/> Dietary and allergen checks</div><div><Leaf size={19}/> Your preferences, remembered in your profile</div></div><small>All orders are simulated for this demo.</small></section>
    <section className="auth-body"><div className="auth-card"><h2>{mode==='login'?'Welcome back':mode==='signup'?'Create your account':'Try Genie'}</h2><p className="muted">{mode==='demo'?'Create a fresh evaluation profile.':'Set up your personalized food ordering experience.'}</p>
      <div className="tabs">{[['login','Sign in'],['signup','Sign up'],['demo','Demo']].map(([key,label])=><button key={key} type="button" className={mode===key?'active':''} disabled={busy} onClick={()=>{setMode(key);setError('');}}>{label}</button>)}</div>
      {notice&&<div className="notice">{notice}</div>}{error&&<div role="alert" className="error">{error}</div>}
      <form onSubmit={submit}>
        {mode==='signup'&&<label>Full name<input required maxLength={100} value={form.name} onChange={e=>change('name',e.target.value)}/></label>}
        {mode!=='demo'&&<><label>Email<input type="email" autoComplete="email" required value={form.email} onChange={e=>change('email',e.target.value)}/></label><label>Password<input type="password" autoComplete={mode==='signup'?'new-password':'current-password'} minLength={mode==='signup'?10:1} maxLength={128} required value={form.password} onChange={e=>change('password',e.target.value)}/></label></>}
        {mode!=='login'&&<><div className="form-row"><label>City<select value={form.city} onChange={e=>{const city=e.target.value;setForm(p=>({...p,city,lat:cities[city][0],lng:cities[city][1]}));}}>{Object.keys(cities).map(c=><option key={c}>{c}</option>)}</select></label><label>Diet<select value={form.diet} onChange={e=>change('diet',e.target.value)}>{Object.entries(dietLabels).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label></div><label>Default budget (₹)<input type="number" min={1} step={1} required value={form.budget} onChange={e=>change('budget',e.target.value)}/></label><fieldset><legend>Allergens to avoid</legend><div className="allergen-options">{Object.entries(allergyLabels).map(([v,l])=><label className="check-label" key={v}><input type="checkbox" checked={form.allergens.includes(v)} onChange={()=>setForm(p=>({...p,allergens:p.allergens.includes(v)?p.allergens.filter(x=>x!==v):[...p.allergens,v]}))}/>{l}</label>)}</div></fieldset></>}
        {mode==='signup'&&<><label>Delivery address<input minLength={5} maxLength={500} required value={form.address} onChange={e=>change('address',e.target.value)}/></label><details><summary>Delivery coordinates (approximate city centre by default)</summary><div className="form-row"><label>Latitude<input type="number" step="any" min="-90" max="90" required value={form.lat} onChange={e=>change('lat',e.target.value)}/></label><label>Longitude<input type="number" step="any" min="-180" max="180" required value={form.lng} onChange={e=>change('lng',e.target.value)}/></label></div></details></>}
        <button type="submit" className="primary auth-submit" disabled={busy}>{busy?'Connecting…':mode==='login'?'Sign in':mode==='signup'?'Create account':'Start demo'}<ArrowRight size={18}/></button>
      </form></div></section>
  </main>;
}
