import { useState } from "react";

export default function DataTable({title, columns, rows = [], empty = "No entries recorded."}) {
  const [page, setPage] = useState(0);
  const last = Math.max(0,Math.ceil(rows.length / 20)-1);
  const current = Math.min(page,last);
  return <section className="panel"><h2>{title}</h2>{!rows.length ? <p className="empty">{empty}</p> :
    <><div className="scroll"><table aria-label={title}><thead><tr>{columns.map(([k,label])=><th key={k}>{label}</th>)}</tr></thead>
      <tbody>{rows.slice(current*20,current*20+20).map((row,i)=><tr key={current*20+i}>{columns.map(([k])=>
        <td key={k}>{row[k] ?? "—"}</td>)}</tr>)}</tbody></table></div>{last>0 && <div className="row">
        <button disabled={!current} onClick={()=>setPage(current-1)}>Previous</button>
        <span>Page {current+1} of {last+1}</span><button disabled={current>=last} onClick={()=>setPage(current+1)}>Next</button></div>}</>}
    </section>;
}
