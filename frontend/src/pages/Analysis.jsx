import { useOutletContext } from "react-router-dom";
import { categoryNames } from "../services/scans";
import FindingList from "../components/FindingList";
import DataTable from "../components/DataTable";

function Quality({data}) {
  const rows = Object.entries(data.metrics || {}).filter(([,v])=>typeof v==="number")
    .map(([key,value])=>({metric:key.replaceAll("_"," "),value}));
  return <DataTable title="Maintainability and complexity" rows={rows} columns={[[ "metric","Metric"],["value","Value"]]}/>;
}
export default function Analysis({category}) {
  const {report,base} = useOutletContext();
  const execution = report.analyzers[category];
  const assessment = report.assessments[category];
  return <><section className="panel"><div className="row"><h2>{categoryNames[category]}</h2>
    <span className={"badge "+(assessment?.status || "")}>{assessment?.status || "unavailable"}</span></div>
    <p><strong className="health-score">{assessment?.score ?? "—"}</strong> / 100 {assessment?.grade && " · Grade "+assessment.grade}</p>
    {!execution && <p className="empty">This analyzer was not included in the scan.</p>}</section>
    {execution && <><Quality data={execution.result}/><FindingList base={base} category={category}/></>}</>;
}
