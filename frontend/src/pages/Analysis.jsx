import { useOutletContext } from "react-router-dom";
import { categoryNames } from "../services/scans";
import FindingList from "../components/FindingList";
import DataTable from "../components/DataTable";
import SecurityResults from "../components/SecurityResults";
import ArchitectureResults from "../components/ArchitectureResults";
import PerformanceResults from "../components/PerformanceResults";

function Quality({data}) {
  const rows = Object.entries(data.metrics || {}).filter(([,v])=>typeof v==="number")
    .map(([key,value])=>({metric:key.replaceAll("_"," "),value}));
  return <DataTable title="Maintainability and complexity" rows={rows} columns={[[ "metric","Metric"],["value","Value"]]}/>;
}
export default function Analysis({category}) {
  const {report,base} = useOutletContext();
  const execution = report.analyzers[category];
  const assessment = report.assessments[category];
  const Section = {code_quality:Quality,security:SecurityResults,architecture:ArchitectureResults,performance:PerformanceResults}[category];
  return <><section className="panel"><div className="row"><h2>{categoryNames[category]}</h2>
    <span className={"badge "+(assessment?.status || "")}>{assessment?.status || "unavailable"}</span></div>
    <p><strong className="health-score">{assessment?.score ?? "—"}</strong> / 100 {assessment?.grade && " · Grade "+assessment.grade}</p>
    {!execution && <p className="empty">This analyzer was not included in the scan.</p>}</section>
    {execution && <><Section data={execution.result} assessment={assessment}/><FindingList base={base} category={category} report={report}/></>}</>;
}
