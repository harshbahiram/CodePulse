import { useState } from "react";
import api, { errorMessage } from "../services/api";
import { loadProfile, useSession } from "../services/session";
import { categories, categoryNames } from "../services/scans";

export default function Settings() {
  const {profile} = useSession();
  const defaults = profile.preferences || {};
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState("");
  const [error,setError] = useState("");
  async function save(e) {
    e.preventDefault();
    const fields = new FormData(e.currentTarget);
    const selected = fields.getAll("category");
    setError(""); setMessage("");
    if (!selected.length) {setError("Select at least one default category.");return;}
    setBusy(true);
    try {
      await api.put("/auth/preferences",{display_name:fields.get("display_name"),categories:selected,
        include_ai:fields.has("include_ai"),theme:fields.get("theme")});
      await loadProfile(); setMessage("Preferences saved.");
    } catch (err) {setError(errorMessage(err));}
    finally {setBusy(false);}
  }
  async function revoke() {
    setError(""); setMessage(""); setBusy(true);
    try { await api.post("/auth/sessions/revoke-others"); setMessage("Other sessions signed out."); }
    catch (err) {setError(errorMessage(err));}
    finally {setBusy(false);}
  }
  return <><header className="page-head"><h1>Settings</h1></header><form className="panel stack scan-form" onSubmit={save}>
    <h2>Profile</h2><p>{profile.email}</p><label>Display name<input name="display_name" maxLength={80} defaultValue={defaults.display_name || ""}/></label>
    <label>Workspace theme<select name="theme" defaultValue={defaults.theme || "light"}><option value="light">Light</option><option value="dark">Dark</option></select></label>
    <fieldset><legend>Default scan categories</legend>{categories.map(k=><label key={k} className="check"><input type="checkbox" name="category"
      value={k} defaultChecked={(defaults.categories || categories).includes(k)}/>{categoryNames[k]}</label>)}</fieldset>
    <label className="check"><input type="checkbox" name="include_ai" defaultChecked={!!defaults.include_ai}/>Generate AI recommendations by default</label>
    <button className="primary" disabled={busy}>Save preferences</button></form>
    <section className="panel"><h2>Sessions</h2><button disabled={busy} onClick={revoke}>Sign out other sessions</button></section>
    {message && <p role="status">{message}</p>}{error && <p className="error" role="alert">{error}</p>}</>;
}
