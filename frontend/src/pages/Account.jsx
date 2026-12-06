import { useState } from "react";
import { Activity, ArrowRight } from "lucide-react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import api, { errorMessage } from "../services/api";
import { login } from "../services/session";

export default function Account({ register = false }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true); setError("");
    try {
      if (register) await api.post("/auth/register", fields);
      await login(fields);
      const target = location.state?.from;
      navigate(typeof target === "string" && /^\/(?!\/)/.test(target) ? target : "/", {replace: true});
    } catch (err) { setError(errorMessage(err, "Unable to access your account.")); }
    finally { setBusy(false); }
  }
  return <main className="account"><div className="account-card"><div className="brand"><span className="brand-icon"><Activity /></span>CodePulse</div>
    <h1>{register ? "Create an account" : "Sign in"}</h1><form className="stack" onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
      <label>Password<input name="password" type="password" autoComplete={register ? "new-password" : "current-password"}
        required minLength={register ? 12 : 1} maxLength={256} /></label>
      {register && <p className="muted">Use at least 12 characters.</p>}
      {error && <p role="alert" className="error">{error}</p>}
      <button className="primary" disabled={busy}>{busy ? "Please wait…" : register ? "Create account" : "Sign in"} <ArrowRight size={16}/></button>
    </form><Link to={register ? "/login" : "/register"} state={location.state}>{register ? "Sign in to an existing account" : "Create an account"}</Link>
    </div></main>;
}
