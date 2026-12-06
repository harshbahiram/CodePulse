import { useState } from "react";
import useQuery from "../services/useQuery";
import QueryState from "./QueryState";

export default function FindingList({base,category}) {
  const [filters,setFilters] = useState({});
  const [offset,setOffset] = useState(0);
  const params = new URLSearchParams({category,limit:20,offset,...filters});
  const query = useQuery(base+"/findings?"+params);
  function apply(e) {
    e.preventDefault();
    setFilters(Object.fromEntries([...new FormData(e.currentTarget)].filter(([,v])=>v.trim())));
    setOffset(0);
  }
  return <section className="panel stack"><h2>Findings</h2><form className="fields" onSubmit={apply}>
      <label>Search<input type="search" name="search" placeholder="Rule, title or path" maxLength={150}/></label>
      <label>Exact file path<input name="path" maxLength={4096}/></label>
      <label>Severity<select name="severity"><option value="">All severities</option>
        {["critical","high","medium","low","info"].map(k=><option key={k}>{k}</option>)}</select></label><button>Apply filters</button></form>
    {!query.data ? <QueryState query={query}/> : <>
      <p className="muted">{query.data.total} matching findings</p>
      {query.data.items.map(f=><details key={f.fingerprint}><summary><span className={"badge "+f.severity}>{f.severity}</span> {f.finding_type === "hardcoded_secret" ? "Potential exposed credential" : f.title}</summary>
        <div className="stack"><code>{f.rule_id} · {f.location.file_path}:{f.location.start_line}</code>
          <p>{f.finding_type === "hardcoded_secret" ? "The scanner flagged a possible credential at this location." : f.description}</p>
          <p>{f.finding_type?.replaceAll("_"," ")} {f.security?.references?.map(r=>r.identifier).join(" · ")}</p>
          <p><strong>Recommended fix</strong><br/>{f.finding_type === "hardcoded_secret" ? "Revoke and rotate the credential and remove it from tracked source." : f.recommendation}</p></div></details>)}
      {query.data.total>20 && <div className="row"><button disabled={offset===0} onClick={()=>setOffset(offset-20)}>Previous findings</button>
        <span>Page {offset/20+1}</span><button disabled={offset+20>=query.data.total} onClick={()=>setOffset(offset+20)}>Next findings</button></div>}</>}
    </section>;
}
