import { useState } from "react";
import api, { errorMessage } from "../services/api";
import Advice, { CopyButton } from "./Advice";

export default function FindingDetails({finding:f,report}) {
  const [advice,setAdvice] = useState(null);
  const [busy,setBusy] = useState("");
  const [error,setError] = useState("");
  const secret = f.finding_type === "hardcoded_secret";
  const excerpt = !secret && f.source_tokens?.map(r=>r.line+"  "+r.tokens).join("\n");
  async function generate(kind) {
    setBusy(kind); setError("");
    try {
      const {data} = await api.post("/repositories/ai/"+kind,{repository_url:report.scan.repository_url,
        branch:report.snapshot.branch.name,commit_sha:report.snapshot.commit.sha,category:f.category,finding_fingerprint:f.fingerprint},
        {timeout:120000});
      setAdvice(data);
    } catch (err) { setError(errorMessage(err,"AI provider unavailable. Try again.")); }
    finally { setBusy(""); }
  }
  return <details><summary><span className={"badge "+f.severity}>{f.severity}</span> {secret ? "Potential exposed credential" : f.title}</summary>
    <div className="stack"><code>{f.rule_id} · {f.location.file_path}:{f.location.start_line}{f.location.end_line && "–"+f.location.end_line}</code>
      <p>Confidence · {f.confidence} · {f.finding_type?.replaceAll("_"," ")}</p>
      <p>{secret ? "The scanner flagged a possible credential at this location." : f.description}</p>
      {f.security?.references?.length>0 && <p>{f.security.references.map(r=>r.identifier).join(" · ")}</p>}
      {!secret && f.evidence?.length>0 && <div><h3>Scanner evidence</h3><ul>{f.evidence.map((e,i)=><li key={i}>
        {e.description}{e.metric_name && " · "+e.metric_name}{e.observed_value != null && " · observed "+e.observed_value}
        {e.threshold_value != null && " · threshold "+e.threshold_value}</li>)}</ul></div>}
      {excerpt && <div><h3>Redacted source tokens</h3><pre><code>{excerpt}</code></pre><CopyButton text={excerpt}/></div>}
      <p><strong>Recommended fix</strong><br/>{secret ? "Revoke and rotate the credential and remove it from tracked source." : f.recommendation}</p>
      <div className="fields"><button disabled={!!busy} onClick={()=>generate("explanation")}>Explain finding</button>
        <button disabled={!!busy} onClick={()=>generate("recommendation")}>Suggest fix</button></div>
      {busy && <p role="status">Generating suggestion…</p>}{error && <p role="alert">{error}</p>}
      {advice && <Advice value={advice}/>}</div></details>;
}
