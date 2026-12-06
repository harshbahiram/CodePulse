import DataTable from "./DataTable";

export default function SecurityResults({data,assessment}) {
  return <><section className="panel"><h2>Security findings</h2>
    <p>{assessment?.severity_counts?.critical ?? "Unavailable"} critical · {assessment?.severity_counts?.high ?? "Unavailable"} high</p></section>
    <DataTable title="Scanner coverage" rows={assessment?.scanner_coverage} columns={[
      ["scanner","Scanner"],["status","Status"],["analyzed_items","Analyzed"],["skipped_items","Skipped"],["failed_items","Failed"]]}/>
    <DataTable title="Dependency advisories" rows={(data.dependency_vulnerabilities || []).map(v=>({...v,fixed:v.fixed_versions?.join(", ")}))}
      columns={[[ "package_name","Package"],["declared_version","Declared version"],["advisory_id","Advisory"],["fixed","Fixed versions"],["manifest_path","Manifest"]]}/></>;
}
