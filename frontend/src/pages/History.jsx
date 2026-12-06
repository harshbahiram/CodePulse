import { useState } from "react";
import { Link } from "react-router-dom";
import useQuery from "../services/useQuery";
import QueryState from "../components/QueryState";
import DataTable from "../components/DataTable";
import { categoryNames } from "../services/scans";

function Comparison({current,baseline}) {
  const query = useQuery("/scans/"+encodeURIComponent(current.id)+"/compare/"+encodeURIComponent(baseline.id));
  if (!query.data) return <QueryState query={query}/>;
  const result = query.data;
  const trends = Object.entries(result.assessments).map(([k,v])=>({category:categoryNames[k],
    before:v.previous ? (v.previous.score ?? "—")+" · "+v.previous.status : null,
    after:v.current ? (v.current.score ?? "—")+" · "+v.current.status : null}));
  return <><section className="panel"><h2>Comparison · {current.repository}</h2><p className="mono">{result.commits.join(" → ")}</p>
    <p>{result.persistent.length} persistent findings</p></section>
    <DataTable title="Score trends" rows={trends} columns={[[ "category","Category"],["before","Baseline"],["after","Current"]]}/>
    {["new","resolved","unverified"].map(k=><DataTable key={k} title={k[0].toUpperCase()+k.slice(1)+" findings"}
      rows={result[k].map(id=>({...result.finding_labels?.[id],id}))} columns={[[ "rule","Rule"],["path","File"],["line","Line"],["severity","Severity"]]}/>)}</>;
}
export default function History() {
  const [filters,setFilters] = useState({});
  const [offset,setOffset] = useState(0);
  const [baseline,setBaseline] = useState(null);
  const [current,setCurrent] = useState(null);
  const [error,setError] = useState("");
  const query = useQuery("/scans?"+new URLSearchParams({...filters,offset,limit:20}));
  function apply(e) {
    e.preventDefault();
    const f = Object.fromEntries([...new FormData(e.currentTarget)].filter(([,v])=>v.trim()));
    if (f.since && f.until && f.since>f.until) {setError("Choose an end date on or after the start date."); return;}
    if (f.since) f.since += "T00:00:00Z";
    if (f.until) f.until += "T23:59:59.999999Z";
    setError(""); setFilters(f); setOffset(0);
  }
  return <><header className="page-head"><h1>Scan history</h1></header><section className="panel stack">
    <form className="fields" onSubmit={apply}><label>Repository<input name="repository" placeholder="owner/repository"/></label>
      <label>Status<select name="status"><option value="">All</option>{["queued","running","completed","partial","failed","cancelled"].map(k=><option key={k}>{k}</option>)}</select></label>
      <label>From (UTC)<input type="date" name="since"/></label><label>Through (UTC)<input type="date" name="until"/></label><button>Apply filters</button></form>
    {error && <p role="alert">{error}</p>}{baseline && <div className="row"><p>Baseline · {baseline.repository} · {new Date(baseline.created_at).toLocaleString()}</p>
      <button onClick={()=>{setBaseline(null);setCurrent(null);}}>Clear baseline</button></div>}
    {!query.data ? <QueryState query={query}/> : !query.data.total ? <p className="empty">No scans match these filters.</p> :
      <><div className="scroll"><table><thead><tr><th>Repository</th><th>Created</th><th>Status</th><th>Comparison</th></tr></thead>
        <tbody>{query.data.items.map(s=><tr key={s.id}><td><Link to={"/scans/"+s.id+(s.report_available ? "/report":"")}>{s.repository}</Link></td>
          <td>{new Date(s.created_at).toLocaleString()}</td><td><span className={"badge "+s.status}>{s.status}</span></td><td>{s.report_available &&
            <div className="fields"><button onClick={()=>{setBaseline(s);setCurrent(null);}}>Use as baseline</button>
              {baseline && baseline.repository_id===s.repository_id && s.id!==baseline.id && Date.parse(s.created_at)>=Date.parse(baseline.created_at) &&
                <button onClick={()=>setCurrent(s)}>Compare</button>}</div>}</td></tr>)}</tbody></table></div>
        <div className="row"><button disabled={!offset} onClick={()=>setOffset(offset-20)}>Previous</button>
          <span>Page {offset/20+1} of {Math.ceil(query.data.total/20)}</span><button disabled={offset+20>=query.data.total} onClick={()=>setOffset(offset+20)}>Next</button></div></>}
    </section>{current && baseline && <Comparison current={current} baseline={baseline}/>}</>;
}
