import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';
import Landing from './Landing.jsx';
import './styles.css';
import './landing.css';

function Router() {
  const [route, setRoute] = React.useState(window.location.hash);
  React.useEffect(() => {
    const change = () => { setRoute(window.location.hash); window.scrollTo(0, 0); };
    window.addEventListener('hashchange', change);
    return () => window.removeEventListener('hashchange', change);
  }, []);
  return route === '#/app' ? <App/> : <Landing/>;
}

createRoot(document.getElementById('root')).render(<React.StrictMode><Router /></React.StrictMode>);
