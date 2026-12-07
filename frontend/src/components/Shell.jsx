import { Activity, ArrowUpRight, History, LayoutDashboard, Plus, Settings, SquareActivity } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { useState } from "react";
import { logout, useSession } from "../services/session";

export default function Shell() {
  const {profile} = useSession();
  const [error, setError] = useState("");
  return <div className="app-shell" data-theme={profile?.preferences?.theme}>
    <a className="skip" href="#content">Skip to content</a>
    <aside className="sidebar">
      <NavLink to="/" className="brand"><span className="brand-icon"><Activity /></span>CodePulse</NavLink>
      <nav aria-label="Workspace">
        <NavLink to="/" end><LayoutDashboard /> Overview</NavLink>
        <NavLink to="/scans/new"><Plus /> New scan</NavLink>
        <NavLink to="/history"><History /> Scan history</NavLink>
        <NavLink to="/system"><SquareActivity /> System status</NavLink>
        <NavLink to="/settings"><Settings /> Settings</NavLink>
      </nav>
      <a className="api-link" href={(import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/api\/v1\/?$/, "") + "/docs"}>API reference <ArrowUpRight size={15} /></a>
      <div className="identity"><span>{profile?.preferences?.display_name || profile?.email}</span>
        <button onClick={() => logout().catch(() => setError("Sign-out failed. Please retry."))}>Sign out</button>
        {error && <small role="alert">{error}</small>}</div>
    </aside>
    <main id="content" tabIndex="-1"><Outlet /></main>
  </div>;
}
