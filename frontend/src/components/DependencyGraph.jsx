import { useState } from "react";
import DataTable from "./DataTable";

export default function DependencyGraph({edges = []}) {
  const [filter,setFilter] = useState("");
  const rows = edges.filter(e=>(e.source_path+" "+e.target_path).toLowerCase().includes(filter.toLowerCase()));
  const source = rows[0]?.source_path;
  const neighbors = rows.filter(e=>e.source_path===source);
  return <><div className="panel"><label>Filter dependency graph<input type="search" value={filter}
    onChange={e=>setFilter(e.target.value)}/></label>
    {source && <figure aria-label="Outgoing dependencies"><figcaption>Outgoing imports from <code>{source}</code></figcaption>
      <ul className="graph-edges">{neighbors.slice(0,12).map(e=><li key={e.target_path}><code>{e.target_path}</code></li>)}</ul>
      {neighbors.length>12 && <p className="muted">Showing 12 of {neighbors.length} connections. Filter to narrow the graph.</p>}</figure>}</div>
    <DataTable key={filter} title="Dependency graph" rows={rows} columns={[
      ["source_path","Importing module"],["target_path","Imported module"],["import_count","Imports"]]}/></>;
}
