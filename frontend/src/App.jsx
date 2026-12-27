import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowUp, Check, ChevronDown, CircleAlert, Clock3, Leaf, LoaderCircle, LogOut, MapPin, MessageSquarePlus, Minus, Plus, ReceiptText, ShieldCheck, ShoppingBag, Sparkles, Square, Trash2, Truck, UserRound } from 'lucide-react';
import Auth, { Brand, dietLabels, allergyLabel } from './Auth.jsx';
import { api, streamChat } from './api.js';
import Discovery, { DiscoveryNav } from './Discovery.jsx';
import { useAppNavigate } from './navigation.js';
import { useLocation } from 'react-router-dom';
import GroupShare from './GroupShare.jsx';
import { resolvePage } from './routes.js';
import { useVoice } from './useVoice.js';
import { mergeDraft } from './voice.mjs';
import { VoiceSettings, VoiceMic, ReplyAudio } from './VoiceControls.jsx';

const money = n => `₹${Number(n||0).toLocaleString('en-IN')}`;
const toolNames = { view_cart:'Checking your cart',search_restaurants:'Finding matching dishes',get_menu:'Reading menu',add_to_cart:'Updating your cart',preview_order:'Preparing order preview',place_order:'Placing your confirmed order',track_order:'Checking order status',cancel_order:'Cancelling order' };
const stages = ['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED'];
const stageLabels = { PLACED:'Order placed',ACCEPTED:'Restaurant accepted',PREPARING:'Preparing your food',OUT_FOR_DELIVERY:'Out for delivery',DELIVERED:'Delivered',CANCELLED:'Cancelled' };
const examples = [ ['🌶️','Something spicy','Find me something spicy under ₹300 in 30 minutes.'],['🥗','A light meal','Order a light meal that matches my dietary preferences.'],['🍛','Dinner for two','Find a dinner for two within ₹600.'],['⚡','Quick delivery','What can arrive in 25 minutes?'] ];
const TOKEN_KEY = 'twiggy_session_token';

function ToolTrace({ tools }) {
  if (!tools.length) return null;
  return <details className="trace" open={tools.some(t=>!t.result)||undefined}><summary><span><Sparkles size={14}/> {tools.length} tool call{tools.length!==1?'s':''}</span><ChevronDown size={15}/></summary><div className="trace-list">{tools.map(t=><div className="trace-item" key={t.call_id}><span className="tool-icon">{!t.result?<LoaderCircle className="spin" size={16}/>:t.result.ok?<Check size={16}/>:<CircleAlert size={16}/>}</span><div><strong>{toolNames[t.tool]||t.tool}</strong><code>{t.tool}</code>{t.result?.matched_dishes!=null&&<small>{t.result.matched_dishes} matching dishes · {t.result.matched_restaurants} restaurants</small>}{t.result?.total_amount!=null&&<small>{money(t.result.total_amount)}</small>}{t.result?.error&&<small className="error-text">{typeof t.result.error==='string'?t.result.error:'Tool reported an error'}</small>}<details className="args"><summary>Arguments</summary><pre>{JSON.stringify(t.arguments||{},null,2)}</pre></details></div><small>{t.result?.latency_ms!=null?`${(t.result.latency_ms/1000).toFixed(2)}s`:'…'}</small></div>)}</div></details>;
}

function Cart({ cart, profile, locked, pending, onEdit, onPreview, notice }) {
  return <section className="cart-section"><div className="panel-title"><ShoppingBag size={21}/><h2>Your cart</h2><span className="count">{cart?.items?.reduce((n,i)=>n+i.quantity,0)||0}</span></div>
    {!cart?<p className="muted">Loading cart…</p>:cart.items.length===0?<div className="empty-cart"><div className="bag-icon"><ShoppingBag size={31} strokeWidth={1.5}/></div><h3>Nothing in your cart yet</h3><p>Ask Genie to find something delicious.</p></div>:<><div className="cart-items">{cart.items.map(item=><article key={item.dish_id} className="cart-item"><div className="dish-icon"><Leaf size={18}/></div><div className="dish-body"><h3>{item.name}</h3><p>{money(item.unit_price)} each</p>{item.allergens?.length>0&&<small>Contains: {item.allergens.map(allergyLabel).join(', ')}</small>}<div className="quantity"><button disabled={locked} aria-label={`Decrease ${item.name}`} onClick={()=>onEdit({operation:item.quantity===1?'remove':'set',dish_id:item.dish_id,quantity:Math.max(0,item.quantity-1)})}><Minus size={14}/></button><span>{item.quantity}</span><button disabled={locked||item.quantity>=100} aria-label={`Increase ${item.name}`} onClick={()=>onEdit({operation:'set',dish_id:item.dish_id,quantity:item.quantity+1})}><Plus size={14}/></button></div></div><strong>{money(item.total_price)}</strong></article>)}</div>
    <button className="text-button clear" disabled={locked} onClick={()=>{if(window.confirm('Clear your current cart?'))onEdit({operation:'clear'});}}><Trash2 size={14}/> Clear cart</button><div className="cart-summary"><div><span>Estimated delivery</span><strong>{cart.eta_minutes!=null?`${cart.eta_minutes} min`:'—'}</strong></div><div><span>Default budget</span><strong>{money(profile.budget)}</strong></div>{cart.max_total!=null&&<div><span>Requested limit</span><strong>{money(cart.max_total)}</strong></div>}<div className="total"><span>Total</span><strong>{money(cart.total_amount)}</strong></div></div>{cart.over_default_budget&&<p className="notice">Above your default budget.</p>}{cart.requires_high_value_confirmation&&<p className="notice">An additional approval is required for this amount.</p>}<button className="primary review" disabled={locked||!!pending} onClick={onPreview}><ReceiptText size={17}/>{pending?'Awaiting your approval':'Review order in chat'}</button></>}
    {notice&&<p role="status" className="notice">{notice}</p>}<div className="safe-note"><ShieldCheck size={16}/> Diet and allergens checked by the backend.</div></section>;
}

function Tracking({ order, trackingError, onCancel, locked }) {
  if(!order) return <section className="tracking-section"><div className="panel-title"><Truck size={21}/><h2>Order tracking</h2></div><p className="muted">Your confirmed order will appear here.</p></section>;
  const active = stages.indexOf(order.status);
  return <section className="tracking-section"><div className="panel-title"><Truck size={21}/><h2>Order tracking</h2></div><div className="order-top"><strong>{stageLabels[order.status]||order.status}</strong><span>{money(order.total_amount)}</span></div><small className="muted">Order #{order.order_id?.slice(0,8)} · Simulated delivery</small>{order.status==='CANCELLED'?<div className="notice">This order was cancelled.</div>:<ol className="timeline">{stages.map((s,i)=><li key={s} className={i<=active?'complete':''}><span>{i<=active?<Check size={13}/>:i+1}</span>{stageLabels[s]}</li>)}</ol>}{order.simulated_remaining_seconds>0&&<small className="muted">Simulation: approximately {order.simulated_remaining_seconds}s remaining.</small>}{trackingError&&<p className="notice">{trackingError}</p>}{order.can_cancel&&<button className="secondary cancel-order" disabled={locked} onClick={onCancel}>Cancel order</button>}</section>;
}

function Workspace({ token, profile, initialCart, onLogout, page }) {
  const navigateApp=useAppNavigate();
  const [cart,setCart]=useState(initialCart),[turns,setTurns]=useState([]),[draft,setDraft]=useState(''),[busy,setBusy]=useState(false),[editing,setEditing]=useState(false),[status,setStatus]=useState(''),[pending,setPending]=useState(null),[cartNotice,setCartNotice]=useState(''),[order,setOrder]=useState(null),[trackingError,setTrackingError]=useState('');
  const conv=useRef(null),lock=useRef(false),controller=useRef(null),bottom=useRef(null),previewRef=useRef(null),composer=useRef(null), mounted=useRef(true);
  const location=useLocation();
  const draftRef=useRef(draft);
  draftRef.current=draft;
  const appendVoiceDraft=useCallback(text=>{
    const merged=mergeDraft(draftRef.current,text);
    if(merged===null)return false;
    draftRef.current=merged;
    setDraft(merged);
    composer.current?.focus();
    return true;
  },[]);
  const voice=useVoice({active:page==='genie'&&resolvePage(location.pathname)==='genie',onTranscript:appendVoiceDraft,token});
  const handleError=useCallback(err=>{if(err.status===401){onLogout('Session expired. Please sign in again.');return true;}return false;},[onLogout]);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;controller.current?.abort();};},[]);
  useEffect(()=>{bottom.current?.scrollIntoView({behavior:'smooth',block:'end'});},[turns,status,pending]);
  const orderId=order?.order_id, orderStatus=order?.status;
  useEffect(()=>{
    if(!orderId||['DELIVERED','CANCELLED'].includes(orderStatus))return;
    const ac=new AbortController(); let stopped=false,timer;
    async function poll(){try{const result=await api(`/api/orders/${orderId}`,token,undefined,ac.signal);if(!stopped){setOrder(result);setTrackingError('');if(['DELIVERED','CANCELLED'].includes(result.status))return;}}catch(err){if(stopped||err.name==='AbortError')return;if(handleError(err))return;setTrackingError('Tracking temporarily unavailable. Retrying…');}if(!stopped)timer=setTimeout(poll,4000);}
    poll();return()=>{stopped=true;clearTimeout(timer);ac.abort();};
  },[orderId,orderStatus,token,handleError]);
  const updateTurn=(id,fn)=>setTurns(prev=>prev.map(t=>t.id===id?fn(t):t));
  // Preserve the existing conversation and tracked order when sections change.
  const [groupLink,setGroupLink]=useState('');
  const cartVersion=useRef(initialCart?.version); cartVersion.current=cart?.version;
  // Picks up dishes friends add; a changed cart makes any pending preview stale.
  const syncGroupCart=useCallback(async()=>{if(lock.current)return;const fresh=await api('/api/cart',token);if(!mounted.current||lock.current||fresh.version===cartVersion.current)return;cartVersion.current=fresh.version;setCart(fresh);setPending(null);previewRef.current=null;},[token]);
  async function refreshCart(){try{const fresh=await api('/api/cart',token);if(mounted.current)setCart(fresh);}catch(err){handleError(err);}}
  async function send(raw){
    const message=raw.trim();if(!message||lock.current||message.length>2000)return;
    voice.stopAll();
    lock.current=true;setBusy(true);setStatus('Connecting to Twiggy…');setDraft('');setCartNotice('');setPending(null);previewRef.current=null;
    const id=crypto.randomUUID();setTurns(prev=>[...prev,{id,user:message,tools:[],reply:'',running:true}]);
    const ac=new AbortController();controller.current=ac;
    let completedReply=null;
    const applyFinal=data=>{if(data.cart)setCart(data.cart);if(data.order)setOrder(data.order);if(data.conversation_id)conv.current=data.conversation_id;setPending(data.awaiting_confirmation?{...(previewRef.current||{}),cart:data.cart}:null);updateTurn(id,t=>({...t,reply:data.reply||t.reply,running:false}));};
    try{await streamChat(token,message,conv.current,ac.signal,(event,data)=>{
      if(!mounted.current)return;
      if(event==='session')conv.current=data.conversation_id;
      if(event==='status')setStatus(data.message||'Genie is working…');
      if(event==='tool_start')updateTurn(id,t=>({...t,tools:[...t.tools,{...data}]}));
      if(event==='tool_result')updateTurn(id,t=>({...t,tools:t.tools.map(tool=>tool.call_id===data.call_id?{...tool,result:data}:tool)}));
      if(event==='cart_update')setCart(data);
      if(event==='preview'){previewRef.current=data;if(data.cart)setCart(data.cart);}
      if(event==='order_update')setOrder(data);
      if(event==='final'){applyFinal(data);completedReply=data.reply;}
      if(event==='error'&&data.partial_result)applyFinal(data.partial_result);
    });if(completedReply&&mounted.current)voice.speakFinal(id,completedReply);}catch(err){if(!mounted.current)return;if(!handleError(err)){
      setPending(null);previewRef.current=null;
      const msg=err.name==='AbortError'?'Request stopped. Check your cart and order status before trying again.':`${err.message}${err.retryAfter?` Try again in ${err.retryAfter} seconds.`:''} Check your cart and order status before repeating an order.`;
      updateTurn(id,t=>({...t,running:false,error:msg}));await refreshCart();
    }}finally{lock.current=false;controller.current=null;if(mounted.current){setBusy(false);setStatus('');}}
  }
  async function edit(body){if(lock.current)return;voice.stopAll();lock.current=true;setEditing(true);setCartNotice('');try{const result=await api('/api/cart/items',token,body);setCart(result);setPending(null);previewRef.current=null;setCartNotice(result.items.length?'Cart updated. Review the new total before confirming.':'Cart cleared.');}catch(err){setPending(null);previewRef.current=null;if(!handleError(err)){setCartNotice(err.message);await refreshCart();}}finally{lock.current=false;setEditing(false);}}
  async function cancel(){if(lock.current||!order?.can_cancel||!window.confirm('Cancel this simulated order?'))return;voice.stopAll();lock.current=true;setEditing(true);try{setOrder(await api(`/api/orders/${order.order_id}/cancel`,token,{}));setTrackingError('');}catch(err){if(!handleError(err))setTrackingError(err.message);}finally{lock.current=false;setEditing(false);}}
  function newChat(){if(lock.current)return;voice.stopAll();conv.current=null;previewRef.current=null;setPending(null);setTurns([]);setDraft('');setStatus('');}
  function selectPrompt(message){voice.stopAll();setDraft(message);composer.current?.focus();}
  const isLocked=busy||editing;
  const [discoveryVisited,setDiscoveryVisited]=useState(page==='food'||page==='restaurants');
  useEffect(()=>{if(page==='food'||page==='restaurants')setDiscoveryVisited(true);},[page]);
  const engageGenie=message=>{if(lock.current)return;voice.stopAll();setDraft(message);navigateApp('genie');requestAnimationFrame(()=>composer.current?.focus());};
  const showChat=page==='genie';
  const showCart=page==='cart';
  const showDiscovery=page==='food'||page==='restaurants';
  return <div className="tg-app-shell"><DiscoveryNav page={page} profile={profile} cart={cart} locked={isLocked} onLogout={()=>onLogout()}/><div className={showChat?'workspace tg-chat-workspace':'workspace tg-chat-workspace tg-view-hidden'} aria-hidden={!showChat}><aside className="sidebar"><Brand/><button className="primary new-chat" disabled={isLocked} onClick={newChat}><MessageSquarePlus size={18}/> New chat</button><div className="sidebar-label">YOUR PROFILE</div><div className="profile-block"><div className="profile-heading"><span className="avatar"><UserRound size={19}/></span><div><strong>{profile.name}</strong><small>{profile.city}</small></div></div><div className="profile-line"><MapPin size={16}/><span>{profile.address}</span></div><div className="profile-line"><Leaf size={16}/><span>{dietLabels[profile.diet]||profile.diet}</span></div><div className="profile-line"><ShieldCheck size={16}/><span>{profile.allergens?.length?`Avoids ${profile.allergens.map(allergyLabel).join(', ')}`:'No allergens specified'}</span></div><div className="profile-line"><ReceiptText size={16}/><span>{money(profile.budget)} default budget</span></div></div><div className="sidebar-footer"><small>Demo environment · Simulated orders</small><button className="text-button" disabled={isLocked} onClick={()=>onLogout()}><LogOut size={17}/> Sign out</button></div></aside>
  <main className="chat"><header className="chat-header"><div className="genie-avatar"><Sparkles size={24}/></div><div><h1>Genie</h1><small><span className="online-dot"/> Food ordering assistant</small></div><div className="location"><MapPin size={16}/>{profile.city}</div></header><div className="conversation" aria-live="polite">
    {!turns.length&&<div className="welcome"><div className="welcome-icon"><Sparkles size={36}/></div><h2>What are you craving?</h2><p>Tell me what you'd like. I'll find dishes, respect your preferences, and show you the order before you confirm.</p><div className="examples">{examples.map(([emoji,label,prompt])=><button key={label} className="example" disabled={isLocked} onClick={()=>selectPrompt(prompt)}><span>{emoji}</span><div><strong>{label}</strong><small>{prompt}</small></div><ArrowUp size={16} className="example-arrow"/></button>)}</div></div>}
    {turns.map(t=><div className="turn" key={t.id}><div className="user-message">{t.user}</div><div className="agent-message"><div className="mini-avatar"><Sparkles size={17}/></div><div className="agent-content"><ToolTrace tools={t.tools}/>{t.reply&&<><div className="reply">{t.reply}</div><ReplyAudio voice={voice} turn={t} disabled={isLocked}/></>}{t.running&&<p className="working"><LoaderCircle size={16} className="spin"/>{status||'Working on it…'}</p>}{t.error&&<p className="error" role="alert">{t.error}</p>}</div></div></div>)}
    {pending&&!busy&&<div className="approval"><div className="approval-heading"><ShieldCheck size={22}/><div><strong>{pending.requires_additional_confirmation?'Review high-value order':'Confirm your order'}</strong><small>{money(pending.cart?.total_amount ?? cart?.total_amount)}{pending.cart?.eta_minutes!=null?` · ${pending.cart.eta_minutes} min`:''}</small></div></div>{pending.requires_additional_confirmation&&<p>This order needs additional confirmation. Genie will present the next approval step.</p>}{pending.expires_at&&<small>Preview expires at {new Date(pending.expires_at).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit'})}.</small>}<div className="approval-buttons"><button className="secondary" onClick={()=>send('no')} disabled={isLocked}>Not now</button><button className="primary" onClick={()=>send('yes')} disabled={isLocked}><Check size={17}/>{pending.requires_additional_confirmation?'Acknowledge amount':'Yes, place order'}</button></div></div>}
    <div ref={bottom}/></div><div className="composer-area"><VoiceSettings voice={voice} disabled={isLocked}/><form className="composer" onSubmit={e=>{e.preventDefault();if(!voice.recording)send(draft);}}><textarea ref={composer} aria-label="Message Genie" placeholder="Ask Genie for something delicious…" value={draft} rows={2} maxLength={2000} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();if(!voice.recording)send(draft);}}}/><VoiceMic voice={voice} disabled={isLocked}/>{busy?<button type="button" className="send-button" aria-label="Stop request" onClick={()=>controller.current?.abort()}><Square size={20}/></button>:<button type="submit" className="send-button" disabled={!draft.trim()||editing||voice.recording} aria-label="Send message"><ArrowUp size={24}/></button>}</form><small>Genie will ask for your approval before placing an order.</small></div></main>
  <aside className="right-panel"><Cart cart={cart} profile={profile} locked={isLocked} pending={pending} onEdit={edit} onPreview={()=>send('Preview my current cart without changing any items.')} notice={cartNotice}/><Tracking order={order} trackingError={trackingError} onCancel={cancel} locked={isLocked}/></aside></div>
  {(discoveryVisited||showDiscovery)&&<div className={showDiscovery?'':'tg-view-hidden'} aria-hidden={!showDiscovery}><Discovery active={showDiscovery} view={page} token={token} profile={profile} cart={cart} onEdit={edit} locked={isLocked} notice={cartNotice} onAsk={engageGenie} onAuthError={handleError}/></div>}
  {showCart&&<main className="tg-cart-page"><div className="tg-cart-heading"><h1>Your cart</h1><p>Review your items. Genie will show a preview and ask for your explicit confirmation.</p></div><div className="tg-cart-columns"><div className="tg-cart-card"><Cart cart={cart} profile={profile} locked={isLocked} pending={pending} onEdit={edit} onPreview={()=>{navigateApp('genie');send('Preview my current cart without changing any items.');}} notice={cartNotice}/><GroupShare token={token} cart={cart} link={groupLink} onLink={setGroupLink} onSync={syncGroupCart}/>{pending&&<button className="primary tg-full" onClick={()=>navigateApp('genie')}>Review pending confirmation in Genie</button>}</div><div className="tg-cart-card"><Tracking order={order} trackingError={trackingError} onCancel={cancel} locked={isLocked}/><button className="secondary tg-full" onClick={()=>navigateApp('food')}>Continue exploring food</button></div></div></main>}
  </div>;
}

export default function App({page='genie'}){
  const [token,setToken]=useState(()=>sessionStorage.getItem(TOKEN_KEY)),[session,setSession]=useState(null),[notice,setNotice]=useState(''),[loadError,setLoadError]=useState(''),[retry,setRetry]=useState(0);
  const logout=useCallback((message='')=>{sessionStorage.removeItem(TOKEN_KEY);setToken(null);setSession(null);setNotice(message);setLoadError('');},[]);
  const login=value=>{sessionStorage.setItem(TOKEN_KEY,value);setSession(null);setNotice('');setToken(value);};
  useEffect(()=>{if(!token)return;const ac=new AbortController();setLoadError('');Promise.all([api('/api/auth/me',token,undefined,ac.signal),api('/api/cart',token,undefined,ac.signal)]).then(([profile,cart])=>{if(!ac.signal.aborted)setSession({profile,cart});}).catch(err=>{if(ac.signal.aborted)return;if(err.status===401)logout('Session expired. Please sign in again.');else setLoadError(err.message);});return()=>ac.abort();},[token,retry,logout]);
  if(!token)return <Auth onLogin={login} notice={notice}/>;
  if(!session)return <div className="loading-screen"><Brand/>{loadError?<><p role="alert" className="error">{loadError}</p><button className="primary" onClick={()=>setRetry(n=>n+1)}>Retry connection</button><button className="text-button" onClick={()=>logout()}>Sign out</button></>:<p><LoaderCircle className="spin" size={20}/> Connecting to your account…</p>}</div>;
  return <Workspace token={token} profile={session.profile} initialCart={session.cart} onLogout={logout} page={page}/>;
}
