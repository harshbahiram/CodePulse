import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { errorMessage } from "../services/api";
import { categories, categoryNames, repositoryURL } from "../services/scans";
import { useSession } from "../services/session";

export default function NewScan() {
  const navigate = useNavigate();
  const preferences = useSession().profile?.preferences || {};
  const [url, setUrl] = useState("");
  const [branches, setBranches] = useState(null);
  const [branch, setBranch] = useState("");
  const [selected, setSelected] = useState(preferences.categories || categories);
  const [includeAI, setIncludeAI] = useState(preferences.include_ai || false);
  const [policy, setPolicy] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const submission = useRef({});
  async function verify() {
    const normalized = repositoryURL(url);
    if (!normalized) { setError("Enter an HTTPS GitHub URL with an owner and repository name."); return; }
    setBusy("branches"); setError("");
    try {
      const {data} = await api.post("/repositories/branches", {repository_url: normalized});
      if (!data.branches.length) throw new Error("empty");
      setBranches(data); setUrl(normalized); setBranch("");
    } catch (err) { setError(errorMessage(err, "Could not find branches. Check the public repository URL and retry.")); }
    finally { setBusy(""); }
  }
  async function start(event) {
    event.preventDefault();
    if (!branches) { await verify(); return; }
    if (!selected.length) { setError("Select at least one analysis category."); return; }
    const payload = {repository_url: url, branch: branch.trim() || null, options: {
      categories: categories.filter(k => selected.includes(k)), include_ai: includeAI,
      layer_policy_enabled: selected.includes("architecture") && policy,
    }};
    const encoded = JSON.stringify(payload);
    if (submission.current.payload !== encoded) submission.current = {payload: encoded, key: crypto.randomUUID()};
    setBusy("submit"); setError("");
    try {
      const {data} = await api.post("/scans", payload, {headers: {"Idempotency-Key": submission.current.key}});
      navigate("/scans/" + data.id);
    } catch (err) { setError(errorMessage(err, "Could not queue this scan. Retry the request.")); }
    finally { setBusy(""); }
  }
  function toggle(key) {
    setSelected(previous => previous.includes(key) ? previous.filter(item => item !== key) : [...previous, key]);
  }
  return <><header className="page-head"><h1>New scan</h1></header>
    <form className="panel stack scan-form" onSubmit={start}>
      <label>Public GitHub repository<input name="repository" type="url" required disabled={!!busy}
        placeholder="https://github.com/owner/repository" value={url} onChange={e=>{
          setUrl(e.target.value); setBranches(null); setBranch(""); setError("");
        }}/></label>
      {branches && <><label>Branch<input list="repository-branches" placeholder="Repository default"
        value={branch} maxLength={255} onChange={e=>setBranch(e.target.value)} /></label>
        <datalist id="repository-branches">{branches.branches.map(b=><option key={b.name} value={b.name}/>)}</datalist>
        {branches.truncated && <p className="muted">Enter the branch name if it is missing from the list.</p>}
        <fieldset><legend>Analysis categories</legend>{categories.map(key =>
          <label className="check" key={key}><input type="checkbox" checked={selected.includes(key)}
            onChange={()=>toggle(key)}/>{categoryNames[key]}</label>)}</fieldset>
        <fieldset><legend>Scan options</legend>
          {selected.includes("architecture") && <label className="check"><input type="checkbox" checked={policy}
            onChange={e=>setPolicy(e.target.checked)}/>Apply architecture layer policy</label>}
          <label className="check"><input type="checkbox" checked={includeAI} onChange={e=>setIncludeAI(e.target.checked)}/>
            Generate AI recommendations</label></fieldset></>}
      {error && <p role="alert" className="error">{error}</p>}
      <button className="primary" disabled={!!busy}>{busy ? "Please wait…" : branches ? "Start scan" : "Load branches"}</button>
    </form></>;
}
