import { useState } from "react";
import DataTable from "./DataTable";

export default function DependencyGraph({edges = []}) {
  const [filter,setFilter] = useState("");
  const rows = edges.filter(e=>(e.source_path+" "+e.target_path).toLowerCase().includes(filter.toLowerCase()));
  return <><div className="panel"><label>Filter dependency graph<input type="search" value={filter}
    onChange={e=>setFilter(e.target.value)}/></label></div>
    <DataTable key={filter} title="Dependency graph" rows={rows} columns={[
      ["source_path","Importing module"],["target_path","Imported module"],["import_count","Imports"]]}/></>;
}
