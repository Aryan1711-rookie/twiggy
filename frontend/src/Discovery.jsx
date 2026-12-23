import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, ChefHat, Check, Clock3, Compass, Flame, Home, Leaf, LoaderCircle, LogOut, MapPin, Minus, Pause, Play, Plus, Search, ShieldCheck, ShoppingBag, SlidersHorizontal, Sparkles, Star, Utensils, X } from 'lucide-react';
import { Brand, dietLabels, allergyLabel } from './Auth.jsx';
import { ALLERGENS, CUISINES, DEFAULT_FILTERS, cartMutation, fetchMenu, flattenDishes, menuPath, searchBody, searchCatalogue } from './discoveryApi.js';
import { imageKey,imageUrl } from './foodImages.js';
import { useAppNavigate } from './navigation.js';

const money=n=>`₹${Number(n||0).toLocaleString('en-IN')}`;
export function DiscoveryNav({page,profile,cart,locked,onLogout}){
  const navigateApp=useAppNavigate();
  const count=cart?.items?.reduce((n,i)=>n+i.quantity,0)||0;
  const items=[['home','Home',Home],['food','Explore Food',Compass],['restaurants','Restaurants',Utensils],['genie','Genie',Sparkles],['cart','Cart',ShoppingBag]];
  return <header className="tg-nav"><button className="tg-brand-btn" onClick={()=>navigateApp('home')} disabled={locked} aria-label="Twiggy home"><Brand/></button><nav aria-label="Twiggy navigation">{items.map(([id,label,Icon])=><button key={id} className={page===id?'tg-current':''} aria-current={page===id?'page':undefined} disabled={locked&&page!==id} onClick={()=>navigateApp(id)}><Icon size={17}/><span>{label}</span>{id==='cart'&&count>0&&<span className="tg-nav-count">{count}</span>}</button>)}</nav><div className="tg-nav-right"><span className="tg-nav-city"><MapPin size={16}/>{profile.city}</span><button className="tg-icon-button" onClick={onLogout} disabled={locked} title="Sign out" aria-label="Sign out"><LogOut size={18}/></button></div></header>;
}

function FoodImage({dish,restaurant,wide=false}){
  const key=imageKey(dish?.name,restaurant?.cuisine,dish?.veg_type);
  const [failed,setFailed]=useState(false);
  useEffect(()=>{setFailed(false);},[key]);
  return <div className={`tg-photo ${wide?'tg-photo-wide':''}`}>
    {!failed?<img src={imageUrl(key)} alt="Illustrative food photograph" loading="lazy" decoding="async" width="320" height="320" onError={()=>setFailed(true)}/>:<div className="tg-photo-fallback" role="img" aria-label="Food illustration unavailable"><ChefHat size={42} strokeWidth={1.5}/></div>}
    <span className="tg-image-label">Illustrative photo</span>
  </div>;
}
// Dishes shown in the header slideshow. Vegetarian, Jain and eggetarian profiles only see the vegetarian set.
const HERO_DISHES={
  veg:[['Veg Dum Biryani','Biryani'],['Paneer Butter Masala','North Indian'],['Masala Dosa','South Indian'],['Veg Momos','Chinese']],
  nonveg:[['Hyderabadi Chicken Biryani','Biryani'],['Butter Chicken','North Indian'],['Chicken Momos','Chinese'],['Masala Dosa','South Indian','veg']]
};
function HeroSlides({diet}){
  const base=diet==='nonveg'?'nonveg':'veg';
  // Skip dishes that resolve to the same picture.
  const slides=[...new Map(HERO_DISHES[base].map(([name,cuisine,veg_type=base])=>[imageKey(name,cuisine,veg_type),{dish:{name,veg_type},restaurant:{cuisine}}])).entries()];
  const [index,setIndex]=useState(0);
  const [playing,setPlaying]=useState(()=>!window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const current=index%slides.length,previous=(current+slides.length-1)%slides.length;
  useEffect(()=>{
    if(!playing||slides.length<2)return;
    const timer=setTimeout(()=>setIndex((current+1)%slides.length),3500);
    return()=>clearTimeout(timer);
  },[current,playing,slides.length]);
  return <div className="tg-hero-image">
    {slides.map(([key,slide],i)=><div key={key} className={`tg-slide ${i===current?'is-on':i===previous?'is-past':''}`} aria-hidden={i!==current}><FoodImage {...slide}/></div>)}
    {slides.length>1&&<button type="button" className="tg-slide-toggle" onClick={()=>setPlaying(p=>!p)} aria-label={playing?'Pause photo slideshow':'Play photo slideshow'}>{playing?<Pause size={16}/>:<Play size={16}/>}</button>}
  </div>;
}
const DietMark=({type})=><span className={`tg-diet-icon ${type==='veg'?'veg':type==='egg'?'egg':'nonveg'}`} title={type==='veg'?'Vegetarian':type==='egg'?'Egg':'Non-vegetarian'} aria-label={type==='veg'?'Vegetarian':type==='egg'?'Contains egg':'Non-vegetarian'}><i/></span>;
function Rating({value}){return <span className="tg-rating"><Star size={13} fill="currentColor"/>{Number(value).toFixed(1)}</span>;}
function DishCard({dish,restaurant,cart,locked,onQuantity,onAsk,onMenu,orderable=true}){
  const qty=cart?.items?.find(i=>i.dish_id===dish.id)?.quantity||0,other=!!(cart?.restaurant_id&&cart.restaurant_id!==restaurant.id);
  const canAdd=!locked&&orderable&&restaurant.is_open&&!other;
  return <article className="tg-dish-card"><FoodImage dish={dish} restaurant={restaurant}/><div className="tg-card-content"><div className="tg-card-top"><DietMark type={dish.veg_type}/><Rating value={dish.rating}/></div><h3>{dish.name}</h3><button className="tg-restaurant-link" onClick={()=>onMenu(restaurant)}>{restaurant.name}</button><div className="tg-card-price"><strong>{money(dish.price)}</strong><span><Clock3 size={15}/>{dish.eta_minutes} min</span></div><div className="tg-dish-tags"><span><Flame size={14}/> Spice {dish.spice_level}/5</span>{dish.jain_friendly&&<span><Leaf size={13}/> Jain-friendly</span>}{!dish.within_default_budget&&<span className="tg-budget-tag">Above default budget</span>}</div><div className="tg-allergens"><strong>Allergens:</strong> {dish.allergens?.length?dish.allergens.map(allergyLabel).join(', '):'None listed in catalogue'}</div><div className="tg-card-actions"><button className="tg-ask" disabled={locked} onClick={()=>onAsk(`Tell me about ${JSON.stringify(dish.name)} (dish ID ${dish.id}) from ${JSON.stringify(restaurant.name)} (restaurant ID ${restaurant.id}). Use the catalogue to describe its price, dietary details and delivery time. Do not add or place an order yet.`)}><Sparkles size={16}/> Ask Genie</button>{qty>0?<div className="tg-qty"><button disabled={locked} aria-label={`Remove one ${dish.name}`} onClick={()=>onQuantity(dish,qty-1)}><Minus size={15}/></button><strong>{qty}</strong><button disabled={!canAdd||qty>=100} aria-label={`Add one ${dish.name}`} onClick={()=>onQuantity(dish,qty+1)}><Plus size={15}/></button></div>:<button className="tg-add" disabled={!canAdd} onClick={()=>onQuantity(dish,1)} title={other?'Finish or clear your existing restaurant cart first':undefined}><Plus size={16}/> Add</button>}</div>{other&&<small className="tg-other-cart">Cart belongs to another restaurant</small>}</div></article>;
}
function RestaurantCard({match,locked,onMenu,onAsk}){
  const r=match.restaurant,eta=match.dishes.length?Math.min(...match.dishes.map(d=>d.eta_minutes)):null;
  return <article className="tg-restaurant-card"><FoodImage dish={match.dishes[0]} restaurant={r} wide/><div className="tg-card-content"><div className="tg-card-top"><span className={`tg-open ${r.is_open?'':'closed'}`}><i/>{r.is_open?'Open':'Closed'}</span><Rating value={r.rating}/></div><h3>{r.name}</h3><p className="tg-res-meta">{r.cuisine} · {r.city}</p><div className="tg-res-stats"><span><Clock3 size={15}/>{eta==null?'ETA unavailable':`From ${eta} min`}</span><span><Utensils size={15}/>{match.matching_dish_count} matches</span></div><div className="tg-card-actions"><button className="tg-ask" disabled={locked} onClick={()=>onAsk(`Show me suitable dishes from ${JSON.stringify(r.name)} (restaurant ID ${r.id}) using the catalogue and my dietary preferences. Do not add anything to the cart yet.`)}><Sparkles size={16}/> Ask Genie</button><button className="tg-add" onClick={()=>onMenu(r)}>View menu <ArrowRight size={16}/></button></div></div></article>;
}

function FilterPanel({filters,set,profile,expanded,setExpanded,onReset}){
  const allergenSet=new Set(profile.allergens||[]);
  return <section className="tg-filter-panel"><div className="tg-filter-heading"><span><SlidersHorizontal size={18}/> Filters</span><button className="tg-inline" onClick={onReset}>Reset</button><button className="tg-mobile-filters" aria-expanded={expanded} onClick={()=>setExpanded(v=>!v)}>{expanded?'Hide':'Show'}</button></div><div className={`tg-filter-fields ${expanded?'tg-filters-expanded':''}`}>
    <label>Diet<select value={filters.diet} onChange={e=>set('diet',e.target.value)}><option value="">My profile · {dietLabels[profile.diet]}</option><option value="veg">Vegetarian</option><option value="jain">Jain-friendly</option><option value="eggetarian">Egg / vegetarian</option><option value="nonveg">All profile-compatible types</option></select></label>
    <span className="tg-filter-label">Price per dish (₹)</span><div className="tg-price-fields"><input aria-label="Minimum dish price" type="number" min="0" step="1" placeholder="Min" value={filters.minPrice} onChange={e=>set('minPrice',e.target.value)}/><span>–</span><input aria-label="Maximum dish price" type="number" min="1" step="1" placeholder="Max" value={filters.maxPrice} onChange={e=>set('maxPrice',e.target.value)}/></div>
    <label className="tg-check"><input type="checkbox" checked={filters.withinBudget} onChange={e=>set('withinBudget',e.target.checked)}/> Within my {money(profile.budget)} budget</label>
    <label>Delivery within (minutes)<input type="number" min="1" step="1" placeholder="Any time" value={filters.eta} onChange={e=>set('eta',e.target.value)}/></label>
    <label>Minimum restaurant rating<select value={filters.rating} onChange={e=>set('rating',e.target.value)}><option value="">Any rating</option>{['3','3.5','4','4.5','5'].map(v=><option key={v} value={v}>{v}+</option>)}</select></label>
    <span className="tg-filter-label">Spice level</span><div className="tg-price-fields"><select aria-label="Minimum spice" value={filters.minSpice} onChange={e=>set('minSpice',e.target.value)}><option value="">Min</option>{[0,1,2,3,4,5].map(v=><option key={v} value={v}>{v}</option>)}</select><span>–</span><select aria-label="Maximum spice" value={filters.maxSpice} onChange={e=>set('maxSpice',e.target.value)}><option value="">Max</option>{[0,1,2,3,4,5].map(v=><option key={v} value={v}>{v}</option>)}</select></div>
    <fieldset className="tg-allergen-filter"><legend>Exclude allergens</legend>{ALLERGENS.map(a=><label className="tg-check" key={a}><input type="checkbox" checked={allergenSet.has(a)||filters.allergens.includes(a)} disabled={allergenSet.has(a)} onChange={e=>set('allergens',e.target.checked?[...filters.allergens,a]:filters.allergens.filter(x=>x!==a))}/>{allergyLabel(a)}{allergenSet.has(a)&&<small>Profile</small>}</label>)}</fieldset><p className="tg-filter-note"><ShieldCheck size={16}/> Saved restrictions always apply. Photos are not ingredient evidence.</p>
  </div></section>;
}
function Skeleton({restaurants=false}){return <div className={`tg-grid ${restaurants?'tg-restaurant-grid':''}`} aria-label="Loading catalogue" role="status">{Array.from({length:6},(_,i)=><div className="tg-skeleton" key={i}><div/><span/><span/><span/></div>)}</div>;}
function Empty({title,description,onReset}){return <div className="tg-empty"><ChefHat size={47} strokeWidth={1.5}/><h3>{title}</h3><p>{description}</p>{onReset&&<button className="secondary" onClick={onReset}>Reset filters</button>}</div>;}

function useCatalogue(active,filters,profile,token,onAuthError,retry){
  const cache=useRef(new Map());const [result,setResult]=useState(null),[loading,setLoading]=useState(false),[error,setError]=useState('');
  let bodyKey='',validation='';try{bodyKey=JSON.stringify(searchBody(filters,profile));}catch(e){validation=e.message;}
  useEffect(()=>{
    if(!active||validation)return;
    let stopped=false;const ac=new AbortController();setError('');setLoading(true);
    const cacheKey=bodyKey,hit=cache.current.get(cacheKey);
    if(hit&&Date.now()-hit.time<30000){setResult(hit.data);setLoading(false);return;}
    const timer=setTimeout(async()=>{try{const data=await searchCatalogue(token,JSON.parse(bodyKey),ac.signal);if(stopped)return;cache.current.set(cacheKey,{data,time:Date.now()});if(cache.current.size>20)cache.current.delete(cache.current.keys().next().value);setResult(data);}catch(err){if(!stopped&&err.name!=='AbortError'&&!onAuthError(err)){setError(err.message);setResult(null);}}finally{if(!stopped)setLoading(false);}},300);
    return()=>{stopped=true;clearTimeout(timer);ac.abort();};
  },[active,bodyKey,validation,token,onAuthError,retry]);
  return {result,loading:loading||(!result&&!error&&!validation),error:validation||error,refresh:()=>cache.current.clear()};
}
function useRestaurantMenu(active,restaurant,filters,token,onAuthError,retry){
  const cache=useRef(new Map()),[result,setResult]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(false);
  const path=restaurant?menuPath(restaurant.id,filters):'';
  useEffect(()=>{if(!active||!path)return;let stopped=false;const ac=new AbortController();setError('');setLoading(true);setResult(null);const hit=cache.current.get(path);if(hit&&Date.now()-hit.time<45000){setResult(hit.data);setLoading(false);return;}
    fetchMenu(token,path,ac.signal).then(data=>{if(stopped)return;cache.current.set(path,{data,time:Date.now()});if(cache.current.size>16)cache.current.delete(cache.current.keys().next().value);setResult(data);}).catch(err=>{if(!stopped&&err.name!=='AbortError'&&!onAuthError(err))setError(err.message);}).finally(()=>{if(!stopped)setLoading(false);});return()=>{stopped=true;ac.abort();};},[active,path,token,onAuthError,retry]);
  return {result,error,loading:loading||(!result&&!error),refresh:()=>cache.current.clear()};
}

export default function Discovery({active,view,token,profile,cart,locked,notice,onEdit,onAsk:sendAsk,onAuthError}){
  const navigateApp=useAppNavigate();
  const [filters,setFilters]=useState({...DEFAULT_FILTERS}),[menu,setMenu]=useState(null),[expanded,setExpanded]=useState(false),[visible,setVisible]=useState(12),[retry,setRetry]=useState(0),[menuRetry,setMenuRetry]=useState(0);
  const restaurants=view==='restaurants';
  const catalogue=useCatalogue(active&&!menu,filters,profile,token,onAuthError,retry);
  const fullMenu=useRestaurantMenu(active,menu,filters,token,onAuthError,menuRetry);
  const items=useMemo(()=>flattenDishes(catalogue.result?.results||[],filters.sort),[catalogue.result,filters.sort]);
  useEffect(()=>{setMenu(null);setVisible(12);},[view]);
  const set=(key,value)=>{setFilters(prev=>({...prev,[key]:value}));setVisible(12);};
  const reset=()=>{setFilters({...DEFAULT_FILTERS});setVisible(12);};
  function openMenu(restaurant){setMenu(restaurant);setVisible(12);window.scrollTo({top:0,behavior:'instant'});}
  function changeQuantity(dish,quantity,fromMenu=false){if(!locked)onEdit(cartMutation(dish,quantity,filters,profile,fromMenu));}
  function onAsk(message){const constraints=[];if(filters.diet)constraints.push(`Additional dietary restriction: ${dietLabels[filters.diet]||filters.diet}.`);if(filters.allergens.length)constraints.push(`Also exclude these allergens: ${filters.allergens.map(allergyLabel).join(', ')}.`);if(!menu&&filters.withinBudget)constraints.push(`Keep the total within ₹${profile.budget}.`);if(!menu&&filters.eta)constraints.push(`Delivery within ${filters.eta} minutes.`);sendAsk([message,...constraints].join(' '));}
  const canBrowse=active&&(view==='food'||view==='restaurants');
  if(!canBrowse)return null;
  const resMatches=[...(catalogue.result?.results||[])];
  // The city has at most 20 restaurants, matching the existing server limit.
  if(restaurants&&filters.sort==='rating')resMatches.sort((a,b)=>b.restaurant.rating-a.restaurant.rating||a.restaurant.id.localeCompare(b.restaurant.id));
  const showCount=restaurants?resMatches.length:items.length;
  return <main className="tg-discovery"><div className="tg-discovery-wrap">
    {menu?<><button className="tg-back" onClick={()=>{setMenu(null);setVisible(12);}}><ArrowLeft size={17}/> Back to {restaurants?'restaurants':'food'}</button><header className="tg-menu-hero"><FoodImage restaurant={fullMenu.result?.restaurant||menu} dish={fullMenu.result?.dishes?.[0]} wide/><div><span className="tg-kicker">Restaurant menu</span><h1>{menu.name}</h1><p>{menu.cuisine} · {menu.city}</p><div className="tg-menu-meta"><Rating value={menu.rating}/><span className={`tg-open ${(fullMenu.result?.restaurant||menu).is_open?'':'closed'}`}><i/>{(fullMenu.result?.restaurant||menu).is_open?'Open':'Closed'}</span></div><button className="tg-ask" disabled={locked} onClick={()=>onAsk(`Recommend a suitable dish from ${JSON.stringify(menu.name)} (restaurant ID ${menu.id}), using the menu and my dietary profile. Don't change my cart yet.`)}><Sparkles size={16}/> Ask Genie about this menu</button></div></header><div className="tg-menu-note"><ShieldCheck size={18}/> Full menu filtered by your profile and selected diet/allergens. Other discovery filters are not applied here.</div>{notice&&<div className="tg-toast" role="status">{notice} <button onClick={()=>navigateApp('cart')}>View cart</button></div>}{fullMenu.error?<div className="tg-error" role="alert">{fullMenu.error}<button onClick={()=>{fullMenu.refresh();setMenuRetry(n=>n+1);}}>Retry</button></div>:fullMenu.loading?<Skeleton/>:!fullMenu.result?.orderable?<Empty title="No orderable dishes" description="This restaurant may be closed or there may be no dishes matching your dietary and allergen preferences."/>:<><div className="tg-results-title"><h2>{fullMenu.result.dishes.length} matching menu items</h2><span>Prices and ingredients from Twiggy</span></div><div className="tg-grid">{fullMenu.result.dishes.map(d=><DishCard key={d.id} dish={d} restaurant={fullMenu.result.restaurant} cart={cart} locked={locked} onQuantity={(dish,q)=>changeQuantity(dish,q,true)} onAsk={onAsk} onMenu={openMenu} orderable={fullMenu.result.orderable}/>)}</div></>}</>:<>
      <header className="tg-discovery-hero"><div><span className="tg-kicker"><MapPin size={15}/>{profile.city}</span><h1>{restaurants?'Find your next favourite restaurant.':'What are you hungry for?'}</h1><p>{restaurants?'Explore restaurants with dishes that match your profile.':'Discover real menu items from Twiggy’s catalogue, personalised to your dietary preferences.'}</p><div className="tg-hero-profile"><span><ShieldCheck size={15}/>{dietLabels[profile.diet]}</span><span>{money(profile.budget)} default budget</span>{profile.allergens?.length>0&&<span>Avoids {profile.allergens.map(allergyLabel).join(', ')}</span>}</div></div><HeroSlides diet={profile.diet}/></header>
      <div className="tg-search-row"><label className="tg-search"><Search size={20}/><input aria-label="Search dishes" value={filters.dish} onChange={e=>set('dish',e.target.value)} placeholder="Search dishes, e.g. paneer biryani"/>{filters.dish&&<button aria-label="Clear dish search" onClick={()=>set('dish','')}><X size={17}/></button>}</label><label className="tg-search"><Search size={20}/><input aria-label="Search restaurants" value={filters.restaurant} onChange={e=>set('restaurant',e.target.value)} placeholder="Search restaurant name"/>{filters.restaurant&&<button aria-label="Clear restaurant search" onClick={()=>set('restaurant','')}><X size={17}/></button>}</label></div>
      <div className="tg-cuisine-bar" aria-label="Cuisine filters"><button className={!filters.cuisine?'selected':''} onClick={()=>set('cuisine','')}>All cuisines</button>{CUISINES.map(c=><button key={c} className={filters.cuisine===c?'selected':''} onClick={()=>set('cuisine',filters.cuisine===c?'':c)}>{c}</button>)}</div>
      <div className="tg-layout"><FilterPanel filters={filters} set={set} profile={profile} expanded={expanded} setExpanded={setExpanded} onReset={reset}/><section className="tg-results"><div className="tg-results-title"><div><h2>{restaurants?'Restaurants near you':'Food for you'}</h2>{catalogue.result&&!catalogue.loading&&<p>{restaurants?`${catalogue.result.matched_restaurants} matching restaurants`:`${catalogue.result.matched_dishes} matching dishes · ${catalogue.result.matched_restaurants} restaurants`}</p>}</div><label className="tg-sort">Sort by <select aria-label="Sort results" value={filters.sort} onChange={e=>set('sort',e.target.value)}><option value="recommended">Recommended</option><option value="price">Lowest price</option><option value="rating">{restaurants?'Highest restaurant rating':'Highest dish rating'}</option><option value="eta">Fastest delivery</option></select></label></div>
      {notice&&<div className="tg-toast" role="status">{notice}<button onClick={()=>navigateApp('cart')}>View cart</button></div>}
      {catalogue.error?<div className="tg-error" role="alert">{catalogue.error}<button onClick={()=>{catalogue.refresh();setRetry(n=>n+1);}}>Retry</button></div>:catalogue.loading?<Skeleton restaurants={restaurants}/>:!showCount?<Empty title="No matching food found" description="Try a different search, cuisine or price range. Your saved diet and allergy restrictions stay active." onReset={reset}/>:<><div className={`tg-grid ${restaurants?'tg-restaurant-grid':''}`}>{restaurants?resMatches.slice(0,visible).map(m=><RestaurantCard key={m.restaurant.id} match={m} onMenu={openMenu} onAsk={onAsk} locked={locked}/>):items.slice(0,visible).map(({dish,restaurant})=><DishCard key={dish.id} dish={dish} restaurant={restaurant} cart={cart} locked={locked} onQuantity={changeQuantity} onMenu={openMenu} onAsk={onAsk}/>)}</div><div className="tg-pagination"><span>Showing {Math.min(visible,showCount)} of {showCount} returned {restaurants?'restaurants':'dish previews'}.{!restaurants&&catalogue.result.matched_dishes>showCount?' Open restaurant menus to see more items.':''}</span>{visible<showCount&&<button className="secondary" onClick={()=>setVisible(n=>n+12)}>Show more <ArrowRight size={15}/></button>}</div></>}
      <p className="tg-disclosure">All imagery is illustrative. Search includes open restaurants with matching dishes; delivery times are backend estimates. All orders are simulated.</p></section></div>
    </>}
  </div></main>;
}