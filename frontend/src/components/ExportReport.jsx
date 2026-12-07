import { useState } from "react";
import api, { errorMessage } from "../services/api";

export default function ExportReport({id}) {
  const [format,setFormat] = useState("pdf");
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  async function download(event) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const {data} = await api.get("/scans/"+encodeURIComponent(id)+"/export/"+format,{responseType:"blob",timeout:120000});
      const url = URL.createObjectURL(data);
      const link = document.createElement("a");
      try {
        link.href = url; link.download = "codepulse-"+id+"."+format;
        document.body.append(link); link.click();
      } finally {
        link.remove(); setTimeout(()=>URL.revokeObjectURL(url),1000);
      }
    } catch (err) { setError(errorMessage(err,"Export failed. Please try again.")); }
    finally { setBusy(false); }
  }
  return <section className="panel"><h2>Export report</h2><form onSubmit={download} className="fields">
    <label>File format<select value={format} onChange={e=>setFormat(e.target.value)} disabled={busy}>
      <option value="pdf">PDF report</option><option value="json">JSON report</option><option value="csv">CSV findings</option>
    </select></label><button disabled={busy}>{busy ? "Preparing file…" : "Download"}</button></form>
    {error && <p role="alert">{error}</p>}</section>;
}
