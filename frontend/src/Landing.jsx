import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAppNavigate } from './navigation.js';
import { ArrowRight, Check, MessageCircle, ShieldCheck, ShoppingBag, Sparkles, Utensils } from 'lucide-react';

const goSection = id => document.getElementById(id)?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });

// Unsplash photos (Unsplash License). For production, download them and serve your own copies.
const photo = (id, w) => `https://images.unsplash.com/${id}?auto=format&fit=crop&q=75&w=${w}`;
const cravings = [
  { name: 'Biryani', id: 'photo-1631515243349-e0cb75fb8d3a', alt: 'A white bowl of biryani with rice and meat', ask: 'Chicken biryani for two.' },
  { name: 'Paneer', id: 'photo-1631452180519-c014fe946bc7', alt: 'Paneer butter masala in a metal bowl beside rice', ask: 'A vegetarian lunch with paneer.' },
  { name: 'Dosa', id: 'photo-1694849789325-914b71ab4075', alt: 'Crispy dosa with chutney and sambar on a banana leaf', ask: 'A quick vegetarian dinner.' },
  { name: 'Momos', id: 'photo-1784550346608-11efc581d6d7', alt: 'Steamed momos with dipping sauce on a white plate', ask: 'Something spicy under ₹300.' },
];

const steps = [
  { icon: MessageCircle, title: 'Say what you crave', text: 'Tell Genie your mood, budget, diet and delivery time in your own words.' },
  { icon: Sparkles, title: 'Find your match', text: 'Genie searches real menus and checks your preferences before adding anything.' },
  { icon: ShoppingBag, title: 'Review, then order', text: 'See the price and ETA, make changes, and confirm only when you’re ready.' },
];

function LandingBrand() {
  return <Link to="/" aria-label="Twiggy home" className="tl-brand"><span><Utensils size={19} strokeWidth={2.4}/></span>twiggy<small>genie</small></Link>;
}

export default function Landing() {
  const navigateApp = useAppNavigate();
  const goApp = () => navigateApp('genie');
  const [pick, setPick] = useState(0);
  const dish = cravings[pick];
  useEffect(() => {
    document.title = 'Twiggy Genie — Good food, just ask';
    return () => { document.title = 'Twiggy Genie — Your food assistant'; };
  }, []);

  return <main className="tl-page">
    <header className="tl-nav tl-shell">
      <LandingBrand/>
      <nav aria-label="Landing page navigation">
        <button onClick={() => navigateApp('food')}>Explore food</button>
        <button onClick={() => navigateApp('restaurants')}>Restaurants</button>
        <button onClick={() => goSection('how-it-works')}>How it works</button>
        <button onClick={() => goSection('why-genie')}>Why Genie</button>
      </nav>
      <button className="tl-nav-cta" onClick={goApp}>Open Genie</button>
    </header>

    <section className="tl-hero tl-shell">
      <div className="tl-hero-copy">
        <h1>Hungry?<br/>Just ask.</h1>
        <p>Tell Genie what you’re craving. It finds food that fits your taste, budget and diet, from first thought to cart.</p>
        <div className="tl-ask" aria-live="polite"><MessageCircle size={20}/><span>“{dish.ask}”</span></div>
        <button className="tl-start" onClick={goApp}>Find my food <ArrowRight size={20}/></button>
        <div className="tl-caption"><ShieldCheck size={16}/> Nothing is ordered until you approve it.</div>
      </div>

      <div className="tl-table">
        <div className="tl-plate">
          {cravings.map((c, i) => <img key={c.id} src={photo(c.id, 1200)} alt={i === pick ? c.alt : ''} aria-hidden={i !== pick}
            className={i === pick ? 'is-on' : ''} onError={e => { e.currentTarget.style.visibility = 'hidden'; }}/>)}
        </div>
        <div className="tl-picker" role="group" aria-label="Pick a craving">
          {cravings.map((c, i) => <button key={c.id} aria-pressed={i === pick} onClick={() => setPick(i)}>
            <span className="tl-thumb"><img src={photo(c.id, 160)} alt="" onError={e => { e.currentTarget.style.visibility = 'hidden'; }}/></span>
            {c.name}
          </button>)}
        </div>
      </div>
    </section>

    <div className="tl-strip"><div className="tl-shell">
      <span><strong>3,000</strong> dishes</span><span><strong>120</strong> restaurants</span><span><strong>6</strong> cities</span><span><strong>1</strong> food-loving Genie</span>
    </div></div>

    <section className="tl-how tl-shell" id="how-it-works">
      <div className="tl-heading"><h2>From craving to doorstep</h2><p>Ordering should feel like telling a friend what you want to eat.</p></div>
      <ol className="tl-steps">{steps.map(({ icon: Icon, title, text }) => <li key={title}><span><Icon size={24}/></span><h3>{title}</h3><p>{text}</p></li>)}</ol>
    </section>

    <section className="tl-safety" id="why-genie"><div className="tl-shell">
      <div><h2>You stay in charge of the plate</h2><p>Genie respects the profile you set. The commerce backend checks diet and allergens, protects your budget, and requires a valid confirmation before placing an order.</p></div>
      <ul>
        {['Dietary preference checks', 'Allergen exclusions from catalogue data', 'Explicit checkout confirmation', 'Order status tracking'].map(t => <li key={t}><Check size={18}/> {t}</li>)}
      </ul>
    </div></section>

    <footer className="tl-footer tl-shell"><LandingBrand/><small>Demo project. All orders are simulated.</small><button onClick={goApp}>Try Genie</button></footer>
  </main>;
}