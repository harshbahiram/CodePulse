import { useState } from "react";

export function CopyButton({text}) {
  const [message,setMessage] = useState("");
  async function copy() {
    try { await navigator.clipboard.writeText(text); setMessage("Copied"); }
    catch { setMessage("Clipboard unavailable"); }
  }
  return <span><button type="button" onClick={copy}>Copy</button> <small role="status">{message}</small></span>;
}
export default function Advice({value}) {
  return <div className="stack"><h3>AI suggestion · Unverified</h3>
    {[["Explanation",value.explanation],["Root cause",value.root_cause],["Technical impact",value.technical_impact],
      ["Business impact",value.business_impact],["Uncertainty",value.uncertainty],["Suggested fix",value.solution],
      ["Priority",value.fix_priority],["Estimated effort",value.estimated_effort]].filter(([,v])=>v).map(([label,v])=>
      <p key={label}><strong>{label}</strong><br/>{v}</p>)}
    {[["Implementation steps",value.implementation_steps],["Alternatives",value.alternatives],["Side effects",value.side_effects],
      ["Verification steps",value.verification_steps]].filter(([,items])=>items?.length).map(([title,items])=>
      <div key={title}><h3>{title}</h3><ol>{items.map((item,i)=><li key={i}>{item}</li>)}</ol></div>)}
    {value.changes?.map((c,i)=><div key={i}><h3>Suggested replacement · {c.path}</h3><pre><code>{c.replacement_example}</code></pre>
      <CopyButton text={c.replacement_example}/></div>)}</div>;
}
