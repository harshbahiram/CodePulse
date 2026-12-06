import { useEffect } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { restoreSession, useSession } from "../services/session";

export default function Guard() {
  const session = useSession();
  const location = useLocation();
  useEffect(() => { if (session.status === "loading") restoreSession(); }, [session.status]);
  if (session.status === "loading") return <p className="panel" role="status">Restoring session…</p>;
  if (session.status === "error") return <div className="panel"><p role="alert">Could not reach CodePulse.</p><button onClick={restoreSession}>Retry connection</button></div>;
  if (session.status === "guest") return <Navigate to="/login" replace state={{from: location.pathname + location.search}} />;
  return <Outlet />;
}
