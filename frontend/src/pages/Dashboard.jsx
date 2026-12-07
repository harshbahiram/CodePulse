import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import useQuery from "../services/useQuery";
import QueryState from "../components/QueryState";

export default function Dashboard() {
  const query = useQuery("/scans/overview");
  const data = query.data;
  return <><header className="page-head"><div><p className="eyebrow">Workspace</p>
    <h1>Overview</h1></div><Link className="btn primary" to="/scans/new"><Plus size={16}/> New scan</Link></header>
    {!data ? <QueryState query={query}/> : <>
      <section className="grid stats" aria-label="Audit totals">
        {[[data.total_repositories,"Repositories"],[data.total_scans,"Scans"],
          [data.critical,"Critical findings"],[data.high,"High findings"]].map(([value,label]) =>
          <div className="stat" key={label}><p>{label}</p><strong>{value}</strong></div>)}
      </section>
      <div className="dashboard-grid"><section className="panel"><h2>Recent scans</h2>{!data.recent.length ?
        <p className="empty">Your first scan will appear here.</p> : <div className="scroll"><table><thead><tr>
        <th>Repository</th><th>Started or queued</th><th>Status</th></tr></thead><tbody>{data.recent.map(s =>
          <tr key={s.id}><td><Link to={'/scans/'+s.id}>{s.repository}</Link></td>
            <td>{new Date(s.created_at).toLocaleString()}</td><td><span className={'badge '+s.status}>{s.status}</span></td></tr>
        )}</tbody></table></div>}</section>
        <section className="panel"><h2>Scan activity</h2><p className="muted">Last seven days · UTC</p>
        <ul className="activity">{data.activity.map(d => <li key={d.date}>
          <span>{d.date.slice(5)}</span><meter min="0" max={Math.max(1,...data.activity.map(item=>item.count))}
           value={d.count} aria-label={'Scans on '+d.date}/><b>{d.count}</b></li>)}</ul></section></div>
      <section className="panel"><h2>Repository health</h2><p className="muted">Scores from the latest report for each recently audited repository.</p>
       {!data.health.length ? <p className="empty">No reports available.</p> :
        <div className="scroll"><table><thead><tr><th>Repository</th>{["Quality","Security","Architecture","Performance"].map(k=><th key={k}>{k}</th>)}</tr></thead>
          <tbody>{data.health.map(row=><tr key={row.scan_id}><td>{row.repository}<br/><small>{row.branch}</small></td>
            {["code_quality","security","architecture","performance"].map(k=><td key={k}>{row.assessments[k]?.score ?? "—"}
              {row.assessments[k]?.status === "provisional" && <small> (provisional)</small>}</td>)}</tr>)}</tbody></table></div>}</section>
      <section className="panel"><h2>Recent improvements</h2>{data.improvements.length ? <ul>{data.improvements.map(i =>
        <li key={i.repository+i.category}>{i.repository} · {i.category.replaceAll("_"," ")} · {i.previous} → {i.current}</li>)}</ul> :
        <p className="empty">No score increases between comparable complete assessments.</p>}</section>
    </>}
  </>;
}
