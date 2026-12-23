import { useEffect, useState } from 'react';
import { ArrowRight, Leaf, LocateFixed, Pause, Play, ShieldCheck, Utensils } from 'lucide-react';
import { api } from './api.js';
import './auth.css';
import { Link } from "react-router-dom";
export const cities = { Bengaluru: [12.9716,77.5946], Mumbai: [19.076,72.8777], Delhi: [28.6139,77.209], Hyderabad: [17.385,78.4867], Pune: [18.5204,73.8567], Chennai: [13.0827,80.2707] };
export const dietLabels = { veg: 'Vegetarian', jain: 'Jain', eggetarian: 'Eggetarian', nonveg: 'Non-vegetarian' };
const allergyLabels = { peanut: 'Peanuts', tree_nut: 'Tree nuts', dairy: 'Dairy', gluten: 'Gluten', soy: 'Soy', egg: 'Egg', shellfish: 'Shellfish' };
export const allergyLabel = value => allergyLabels[value] || value;
export function Brand() { return <div className="brand"><span className="brand-mark"><Utensils size={21}/></span><span>twiggy<span className="brand-dot">.</span><small>GENIE</small></span></div>; }

// Unsplash photos (Unsplash License). For production, serve your own copies.
const slides = ['photo-1631515243349-e0cb75fb8d3a','photo-1631452180519-c014fe946bc7','photo-1694849789325-914b71ab4075','photo-1784550346608-11efc581d6d7'];

function FoodSlides() {
  const [index,setIndex] = useState(0);
  const [playing,setPlaying] = useState(()=>!window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  useEffect(()=>{
    if (!playing) return;
    const timer = setTimeout(()=>setIndex((index+1)%slides.length),3500);
    return ()=>clearTimeout(timer);
  },[index,playing]);
  const previous = (index+slides.length-1)%slides.length;
  return <div className="ta-photos">
    {slides.map((id,i)=><img key={id} alt="" src={`https://images.unsplash.com/${id}?auto=format&fit=crop&q=75&w=1200`} className={i===index?'is-on':i===previous?'is-past':''} onError={e=>{e.currentTarget.style.visibility='hidden';}}/>)}
    <button type="button" className="ta-motion" onClick={()=>setPlaying(p=>!p)} aria-label={playing?'Pause photo slideshow':'Play photo slideshow'}>{playing?<Pause size={18}/>:<Play size={18}/>}</button>
  </div>;
}

// Rough distance in km, accurate enough to choose between far-apart cities.
const distanceKm = (lat1,lng1,lat2,lng2) => Math.hypot(lat1-lat2,(lng1-lng2)*Math.cos(lat1*Math.PI/180))*111;
const MAX_CITY_KM = 60;

export default function Auth({ onLogin, notice }) {
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ name:'',email:'',password:'',address:'',city:'Bengaluru',diet:'nonveg',budget:500,allergens:[],lat:cities.Bengaluru[0],lng:cities.Bengaluru[1] });
  const [busy,setBusy] = useState(false), [error,setError] = useState('');
  const change = (key,value) => setForm(prev=>({...prev,[key]:value}));
  const [locating,setLocating] = useState(false), [locationNote,setLocationNote] = useState('');
  function locate() {
    if (!navigator.geolocation) { setLocationNote('This browser can’t share a location. Choose your city below.'); return; }
    setLocating(true); setLocationNote('');
    navigator.geolocation.getCurrentPosition(({coords})=>{
      const { latitude, longitude } = coords;
      const [city,km] = Object.entries(cities).map(([name,[lat,lng]])=>[name,distanceKm(latitude,longitude,lat,lng)]).sort((a,b)=>a[1]-b[1])[0];
      setLocating(false);
      if (km>MAX_CITY_KM) { setLocationNote(`You seem to be outside our six cities (nearest is ${city}). Choose a city below.`); return; }
      setForm(p=>({...p,city,lat:Number(latitude.toFixed(6)),lng:Number(longitude.toFixed(6))}));
      setLocationNote(mode==='signup'?`Location set in ${city}. Type your delivery address below.`:`City set to ${city}.`);
    },err=>{
      setLocating(false);
      setLocationNote(err.code===1?'Location access is blocked. Allow it in your browser, or choose your city below.':'We couldn’t get your location. Try again, or choose your city below.');
    },{enableHighAccuracy:true,timeout:10000,maximumAge:60000});
  }
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError('');
    const profile = { city:form.city,diet:form.diet,budget:Number(form.budget),allergens:form.allergens };
    try {
      const path = mode==='demo' ? '/api/eval/token' : `/api/auth/${mode}`;
      const body = mode==='demo' ? profile : mode==='login' ? {email:form.email,password:form.password} : {...profile,name:form.name,email:form.email,password:form.password,address:form.address,lat:Number(form.lat),lng:Number(form.lng)};
      const { token } = await api(path,null,body); onLogin(token);
    } catch(err) {setError(err.message);} finally {setBusy(false);}
  }
  return <main className="ta-page">
    <section className="ta-story">
      <FoodSlides/>
      <Link className="ta-brand" to="/"><span><Utensils size={19}/></span>twiggy<small>genie</small></Link>
      <div className="ta-story-copy">
        <h1>Hungry?<br/>Just ask.</h1>
        <p>Your personal food assistant finds meals around your taste, budget and delivery time.</p>
        <ul><li><ShieldCheck size={18}/> Dietary and allergen checks</li><li><Leaf size={18}/> Your preferences, remembered in your profile</li></ul>
        <small>All orders are simulated for this demo.</small>
      </div>
    </section>
    <section className="ta-body"><div className="ta-card"><h2>{mode==='login'?'Welcome back':mode==='signup'?'Create your account':'Try Genie'}</h2><p className="ta-sub">{mode==='demo'?'Create a fresh evaluation profile.':'Set up your personalized food ordering experience.'}</p>
      <div className="ta-tabs">{[['login','Sign in'],['signup','Sign up'],['demo','Demo']].map(([key,label])=><button key={key} type="button" className={mode===key?'active':''} aria-pressed={mode===key} disabled={busy} onClick={()=>{setMode(key);setError('');setLocationNote('');}}>{label}</button>)}</div>
      {notice&&<div className="ta-notice">{notice}</div>}{error&&<div role="alert" className="ta-error">{error}</div>}
      <form onSubmit={submit}>
        {mode==='signup'&&<label>Full name<input required maxLength={100} value={form.name} onChange={e=>change('name',e.target.value)}/></label>}
        {mode!=='demo'&&<><label>Email<input type="email" autoComplete="email" required value={form.email} onChange={e=>change('email',e.target.value)}/></label><label>Password<input type="password" autoComplete={mode==='signup'?'new-password':'current-password'} minLength={mode==='signup'?10:1} maxLength={128} required value={form.password} onChange={e=>change('password',e.target.value)}/></label></>}
        {mode!=='login'&&<><button type="button" className="ta-locate" onClick={locate} disabled={locating||busy}><LocateFixed size={18}/>{locating?'Finding you…':'Use my current location'}</button>{locationNote&&<p className="ta-location-note" role="status">{locationNote}</p>}<div className="ta-row"><label>City<select value={form.city} onChange={e=>{const city=e.target.value;setLocationNote('');setForm(p=>({...p,city,lat:cities[city][0],lng:cities[city][1]}));}}>{Object.keys(cities).map(c=><option key={c}>{c}</option>)}</select></label><label>Diet<select value={form.diet} onChange={e=>change('diet',e.target.value)}>{Object.entries(dietLabels).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label></div><label>Default budget (₹)<input type="number" min={1} step={1} required value={form.budget} onChange={e=>change('budget',e.target.value)}/></label><fieldset><legend>Allergens to avoid</legend><div className="ta-chips">{Object.entries(allergyLabels).map(([v,l])=><label className="ta-chip" key={v}><input type="checkbox" checked={form.allergens.includes(v)} onChange={()=>setForm(p=>({...p,allergens:p.allergens.includes(v)?p.allergens.filter(x=>x!==v):[...p.allergens,v]}))}/>{l}</label>)}</div></fieldset></>}
        {mode==='signup'&&<><label>Delivery address<input minLength={5} maxLength={500} required value={form.address} onChange={e=>change('address',e.target.value)}/></label><details><summary>Delivery coordinates (approximate city centre by default)</summary><div className="ta-row"><label>Latitude<input type="number" step="any" min="-90" max="90" required value={form.lat} onChange={e=>change('lat',e.target.value)}/></label><label>Longitude<input type="number" step="any" min="-180" max="180" required value={form.lng} onChange={e=>change('lng',e.target.value)}/></label></div></details></>}
        <button type="submit" className="ta-submit" disabled={busy}>{busy?'Connecting…':mode==='login'?'Sign in':mode==='signup'?'Create account':'Start demo'}<ArrowRight size={18}/></button>
      </form></div></section>
  </main>;
}