import { Activity, ArrowUpRight, LayoutDashboard, SquareActivity } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

export default function Shell() {
  return <div className="app-shell">
    <a className="skip" href="#content">Skip to content</a>
    <aside className="sidebar">
      <NavLink to="/" className="brand"><span className="brand-icon"><Activity /></span>CodePulse</NavLink>
      <nav aria-label="Workspace">
        <NavLink to="/" end><LayoutDashboard /> Overview</NavLink>
        <NavLink to="/system"><SquareActivity /> System status</NavLink>
      </nav>
      <a className="api-link" href={(import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/api\/v1\/?$/, "") + "/docs"}>API reference <ArrowUpRight size={15} /></a>
    </aside>
    <main id="content" tabIndex="-1"><Outlet /></main>
  </div>;
}
