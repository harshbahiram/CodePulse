import { useMemo, useState } from "react";
import { Folder } from "lucide-react";
import DataTable from "./DataTable";

export default function RepositoryTree({paths = [], truncated = false}) {
  const [folder,setFolder] = useState("");
  const [search,setSearch] = useState("");
  const rows = useMemo(()=>{
    if (search.trim()) return paths.filter(p=>p.toLowerCase().includes(search.trim().toLowerCase())).map(name=>({name}));
    const children = new Map();
    const prefix = folder ? folder+"/" : "";
    for (const path of paths) {
      if (!path.startsWith(prefix)) continue;
      const tail = path.slice(prefix.length);
      const [name,...rest] = tail.split("/");
      children.set(name, children.get(name) || rest.length>0);
    }
    return [...children].sort(([a,ad],[b,bd])=>Number(bd)-Number(ad)||a.localeCompare(b)).map(([name,dir])=>({
      name:dir ? <button onClick={()=>setFolder(prefix+name)}><Folder size={15}/>{name}</button> : name,
    }));
  },[folder,paths,search]);
  return <><div className="panel stack"><label>Search repository paths<input type="search" value={search} onChange={e=>setSearch(e.target.value)}/></label>
    {folder && !search && <div className="row"><code>/{folder}</code><button onClick={()=>setFolder(folder.split("/").slice(0,-1).join("/"))}>Parent folder</button></div>}
    {truncated && <p className="muted">The saved tree covers part of the repository.</p>}</div>
    <DataTable key={folder+":"+search} title="Repository tree" rows={rows} columns={[[ "name",search ? "Matching path" : "Name" ]]}/></>;
}
