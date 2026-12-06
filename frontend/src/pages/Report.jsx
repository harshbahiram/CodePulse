import { NavLink, Outlet, useParams } from "react-router-dom";
import QueryState from "../components/QueryState";
import useQuery from "../services/useQuery";

export default function Report() {
  const {id} = useParams();
  const base = "/scans/" + encodeURIComponent(id);
  const query = useQuery(base + "/report");
  if (!query.data) return <QueryState query={query}/>;
  const report = query.data;
  return <><header className="page-head"><div><p className="eyebrow">Repository report</p><h1>{report.scan.repository}</h1></div>
    <span className={"badge "+report.scan.status}>{report.scan.status}</span></header>
    <p className="muted mono">{report.snapshot.branch.name} · {report.snapshot.commit.sha}</p>
    <nav className="report-nav" aria-label="Report sections"><NavLink end to={base+"/report"}>Summary</NavLink>
      <NavLink to={base+"/report/intelligence"}>Intelligence</NavLink>
      <NavLink to={base+"/report/quality"}>Code quality</NavLink>
      <NavLink to={base+"/report/security"}>Security</NavLink>
      <NavLink to={base+"/report/architecture"}>Architecture</NavLink>
      <NavLink to={base+"/report/performance"}>Performance</NavLink>
      <NavLink to={base+"/report/recommendations"}>Recommendations</NavLink></nav>
    <Outlet context={{report,base}}/></>;
}
