import { useEffect, useRef, useState } from 'react';
import { ArrowDown, ArrowRight, Check, ChevronRight, Clock3, Leaf, MessageCircle, Pause, Play, ShieldCheck, ShoppingBag, Sparkles, Utensils } from 'lucide-react';
import { createFoodScene } from './foodScene.js';

const goApp = () => { window.location.hash = '/app'; };
const goSection = id => document.getElementById(id)?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });

function LandingBrand() {
  return <a href="#/" aria-label="Twiggy home" className="tl-brand"><span><Utensils size={23} strokeWidth={2.6}/></span>twiggy<span className="tl-brand-period">.</span><small>GENIE</small></a>;
}

function FoodStage() {
  const canvas = useRef(null), stage = useRef(null), scene = useRef(null);
  const [failed,setFailed]=useState(false);
  const [paused,setPaused]=useState(()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  useEffect(()=>{
    try { scene.current=createFoodScene(canvas.current,stage.current); }
    catch(error){console.warn('3D hero fallback:',error);setFailed(true);return;}
    const media=window.matchMedia('(prefers-reduced-motion: reduce)');
    const change=e=>setPaused(e.matches);media.addEventListener('change',change);
    return()=>{media.removeEventListener('change',change);scene.current?.dispose();scene.current=null;};
  },[]);
  useEffect(()=>{scene.current?.setPaused(paused);},[paused]);
  return <div className="tl-stage" ref={stage} onPointerMove={e=>scene.current?.pointer(e.clientX,e.clientY)} onPointerLeave={()=>scene.current?.pointer(null,null)}>
    <div className="tl-sun"/><div className="tl-grain"/>
    <div className="tl-stage-floor"/>
    <canvas ref={canvas} className={`tl-food-canvas ${failed?'tl-hidden':''}`} role="img" aria-label="An illustrated 3D bowl with floating tomato, chilli, broccoli, lemon, paneer and dumpling"/>
    {failed&&<div className={`tl-food-fallback ${paused?'tl-paused':''}`} aria-hidden="true"><span>🍅</span><span>🥦</span><span>🌶️</span><span>🍋</span><span>🥟</span><span>🍲</span></div>}
    <div className="tl-chat-float tl-float-user"><div className="tl-bubble-icon"><MessageCircle size={18}/></div><div><small>YOU</small><strong>Something spicy, under ₹300.</strong></div></div>
    <div className="tl-chat-float tl-float-genie"><div className="tl-bubble-icon"><Sparkles size={18}/></div><div><small>GENIE</small><strong>Let’s find your perfect meal.</strong><div className="tl-float-tags"><span><Leaf size={12}/> Veg</span><span><Clock3 size={12}/> Quick</span></div></div></div>
    <button className="tl-motion" onClick={()=>setPaused(p=>!p)} aria-label={paused?'Play food animation':'Pause food animation'} aria-pressed={paused} title={paused?'Play animation':'Pause animation'}>{paused?<Play size={15}/>:<Pause size={15}/>}</button>
    {!failed&&<button className="tl-replay" onClick={()=>{setPaused(false);scene.current?.replay();}} title="Replay falling food animation" aria-label="Replay falling food animation">↻</button>}
  </div>;
}

const steps=[{icon:MessageCircle,title:'Say what you crave',text:'Tell Genie your mood, budget, diet and delivery time in your own words.'},{icon:Sparkles,title:'Find your match',text:'Genie searches real menus and checks your preferences before adding anything.'},{icon:ShoppingBag,title:'Review, then order',text:'See the price and ETA, make changes, and confirm only when you’re ready.'}];

export default function Landing(){
  const [sample,setSample]=useState(0);
  const prompts=['Something spicy under ₹300.','A Jain-friendly lunch for me.','Chicken biryani for two.','A quick vegetarian dinner.'];
  useEffect(()=>{document.title='Twiggy Genie — Good food, just ask';return()=>{document.title='Twiggy Genie — Your food assistant';};},[]);
  return <main className="tl-page">
    <header className="tl-nav tl-shell"><LandingBrand/><nav aria-label="Landing page navigation"><button onClick={()=>goSection('how-it-works')}>How it works</button><button onClick={()=>goSection('why-genie')}>Why Genie</button></nav><button className="tl-nav-cta" onClick={goApp}>Open Genie <ArrowRight size={17}/></button></header>
    <section className="tl-hero tl-shell">
      <div className="tl-hero-copy"><div className="tl-kicker"><span><Sparkles size={15} fill="currentColor"/></span> Your AI food assistant</div><h1>Good food.<br/><em>Just ask<span>.</span></em></h1><p>From a craving to your cart. Tell Genie what you want, and it finds food that fits your taste, budget and preferences.</p>
      <div className="tl-prompt"><MessageCircle size={19}/><span>{prompts[sample]}</span><button onClick={()=>setSample((sample+1)%prompts.length)} aria-label="Show another example request"><ChevronRight size={18}/></button></div>
      <button className="tl-start" onClick={goApp}>Let’s find food <span><ArrowRight size={22}/></span></button><div className="tl-caption"><ShieldCheck size={16}/> Your order. Your approval. Always.</div></div>
      <FoodStage/>
    </section>
    <div className="tl-strip"><div className="tl-shell"><span><strong>3,000</strong> dishes</span><span><strong>120</strong> restaurants</span><span><strong>6</strong> cities</span><span><strong>1</strong> food-loving Genie <Sparkles size={17}/></span></div></div>
    <section className="tl-how tl-shell" id="how-it-works"><div className="tl-section-heading"><h2>Crave it. <em>Chat it.</em></h2><p>Ordering food should be as easy as telling a friend what you feel like eating.</p></div><div className="tl-steps">{steps.map(({icon:Icon,title,text},i)=><article key={title}><span className={`tl-step-icon tl-step-${i}`}><Icon size={25} strokeWidth={2}/></span><h3>{title}</h3><p>{text}</p></article>)}</div></section>
    <section className="tl-safety tl-shell" id="why-genie"><div className="tl-safety-box"><div><ShieldCheck size={32}/><h2>Deliciously <em>in control.</em></h2><p>Genie respects the profile you set. The commerce backend checks diet and allergens, protects your budget, and requires a valid confirmation before placing an order.</p></div><ul><li><Check size={17}/> Dietary preference checks</li><li><Check size={17}/> Allergen exclusions from catalogue data</li><li><Check size={17}/> Explicit checkout confirmation</li><li><Check size={17}/> Order status tracking</li></ul></div></section>
    <footer className="tl-footer tl-shell"><LandingBrand/><small>Demo project · All orders are simulated</small><button className="tl-footer-cta" onClick={goApp}>Try Genie <ArrowRight size={16}/></button></footer>
  </main>;
}
