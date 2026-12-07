import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import Advice from "../components/Advice";
import FindingDetails from "../components/FindingDetails";
import QueryState from "../components/QueryState";
import useQuery from "../services/useQuery";
import api, { errorMessage } from "../services/api";

const rank = {immediate:0,high:1,normal:2,low:3};
export default function Recommendations() {
  const {report,base} = useOutletContext();
  const saved = useQuery(base+"/recommendations");
  const findings = useQuery(base+"/findings?limit=10");
  const [generated,setGenerated] = useState(null);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const fixes = saved.data?.items.filter(i=>i.kind==="fix").sort((a,b)=>rank[a.details.fix_priority]-rank[b.details.fix_priority]) || [];
  const summary = generated || saved.data?.items.find(i=>i.kind==="summary")?.details;
  async function generate() {
    setBusy(true); setError("");
    try {
      const {data} = await api.post("/repositories/ai/summary",{repository_url:report.scan.repository_url,
        branch:report.snapshot.branch.name,commit_sha:report.snapshot.commit.sha,regenerate:!!summary},{timeout:120000});
      setGenerated(data);
    } catch (err) { setError(errorMessage(err,"Could not generate an executive summary.")); }
    finally { setBusy(false); }
  }
  return <><section className="panel stack"><h2>Executive recommendations</h2>
    {summary && <><p className="muted">Source · {summary.generated_by}</p>
      {summary.provider_status && <p role="status">Provider unavailable · {summary.provider_status}. Showing scanner observations.</p>}
      {[["Observations",summary.summary.observations],["Quick wins",summary.summary.quick_wins],
        ["Long-term improvements",summary.summary.long_term_improvements]].filter(([,items])=>items?.length).map(([title,items])=>
          <div key={title}><h3>{title}</h3><ul>{items.map((i,n)=><li key={n}>{i.observation}</li>)}</ul></div>)}</>}
    <div><button onClick={generate} disabled={busy}>{busy ? "Generating…" : summary ? "Regenerate summary" : "Generate summary"}</button></div>
    {error && <p role="alert">{error}</p>}</section>
    <section className="panel"><h2>Prioritized fixes</h2>{!saved.data ? <QueryState query={saved}/> : fixes.length ?
      fixes.map(i=><details key={i.fingerprint}><summary>{i.details.fix_priority} · {i.details.solution}</summary><Advice value={i.details}/></details>) :
      <p className="empty">No fixes were saved with this scan.</p>}</section>
    <section className="panel"><h2>Suggestions for leading findings</h2>{!findings.data ? <QueryState query={findings}/> :
      findings.data.items.length ? findings.data.items.map(f=><FindingDetails key={f.fingerprint} finding={f} report={report}/>) :
      <p className="empty">No findings recorded.</p>}</section></>;
}
