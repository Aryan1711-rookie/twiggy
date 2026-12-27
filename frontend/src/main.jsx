import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Navigate, useLocation } from 'react-router-dom';
import App from './App.jsx';
import Landing from './Landing.jsx';
import GroupJoin from './GroupJoin.jsx';
import { redirectFor, resolvePage } from './routes.js';
import './styles.css';
import './landing.css';
import './discovery.css';
import './group.css';

function Router() {
  const location = useLocation();
  const page = resolvePage(location.pathname);
  const inApp = page !== 'home';
  const [visited, setVisited] = useState(inApp);

  useEffect(() => {
    if (inApp) setVisited(true);
  }, [inApp]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  // Guests join a group order without signing in.
  const group = location.pathname.match(/^\/group\/([\w-]+)\/?$/);
  if (group) return <GroupJoin token={group[1]} />;

  const redirect = redirectFor(location);
  return (
    <>
      {redirect && <Navigate to={redirect} replace />}
      {!inApp && <Landing />}
      {/* Keep one authenticated App mounted across all routes. */}
      {(visited || inApp) && (
        <div hidden={!inApp}>
          <App page={inApp ? page : 'genie'} />
        </div>
      )}
    </>
  );
}

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <Router />
    </BrowserRouter>
  </React.StrictMode>
);
