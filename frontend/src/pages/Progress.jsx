import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api, { errorMessage } from "../services/api";
import { categoryNames } from "../services/scans";

function Tracking({id}) {
  const [scan, setScan] = useState(null);
  const [failure, setFailure] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState("");
  const path = "/scans/" + encodeURIComponent(id);
  useEffect(() => {
    const controller = new AbortController();
    let timer;
    async function poll() {
      try {
        const {data} = await api.get(path + "/status", {signal: controller.signal});
        if (controller.signal.aborted) return;
        setScan(data); setFailure("");
        if (["queued","running"].includes(data.status)) timer = setTimeout(poll, 2000);
      } catch (err) {
        if (!controller.signal.aborted) setFailure(errorMessage(err,"Could not load scan progress."));
      }
    }
    poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [path, attempt]);
  async function cancel() {
    setCancelling(true); setCancelError("");
    try {
      await api.post(path + "/cancel");
      setAttempt(i=>i+1);
    } catch (err) { setCancelError(errorMessage(err,"Cancellation failed.")); }
    finally { setCancelling(false); }
  }
  const selected = scan?.options?.options?.categories || [];
  const index = selected.indexOf(scan?.stage);
  function analyzerStatus(key, n) {
    if (scan.analyzer_statuses?.[key]) return scan.analyzer_statuses[key];
    if (["cancelled","failed"].includes(scan.status)) return "Unconfirmed";
    if (n < index || ["persisting","recommendations"].includes(scan.stage)) return "Processed";
    if (n === index) return "Running";
    return "Pending";
  }
  return <><header className="page-head"><div><p className="eyebrow">Scan progress</p><h1>{scan?.repository || "Scan"}</h1></div>
    {scan?.report_available && <Link className="btn primary" to={path+"/report"}>Open report</Link>}</header>
    {failure && <div className="panel"><p role="alert">{failure}</p><button onClick={()=>setAttempt(i=>i+1)}>Retry status</button></div>}
    {!scan && !failure && <p role="status">Loading scan…</p>}
    {scan && <><section className="panel stack"><div className="row"><h2>Current stage</h2>
      <span className={"badge "+scan.status}>{scan.status}</span></div><strong>{categoryNames[scan.stage] || scan.stage}</strong>
      <progress className="progress" aria-label="Scan progress" max="100" value={scan.progress}/>
      <div className="row"><span>{scan.progress}%</span><span>{Math.floor(scan.elapsed_seconds)} seconds elapsed</span></div>
      {scan.error_code && <p className="error">Worker status · {scan.error_code}</p>}
      {["queued","running"].includes(scan.status) && <div><button onClick={cancel} disabled={cancelling}>Cancel scan</button></div>}
      {cancelError && <p role="alert">{cancelError}</p>}</section>
      <section className="panel"><h2>Analyzers</h2><ul className="stage-list">{selected.map((k,n)=><li key={k}>
        <span>{categoryNames[k] || k}</span><span className="badge">{analyzerStatus(k,n)}</span></li>)}</ul></section></>}
  </>;
}
export default function Progress() {
  const {id} = useParams();
  return <Tracking key={id} id={id}/>;
}
