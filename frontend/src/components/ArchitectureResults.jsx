import DataTable from "./DataTable";
import DependencyGraph from "./DependencyGraph";

export default function ArchitectureResults({data}) {
  const modules = (data.modules?.modules || []).map(m=>({path:m.file_path,incoming:m.coupling.afferent_coupling,
    outgoing:m.coupling.efferent_coupling,cohesion:m.cohesion.cohesion,signals:m.god_module_signals?.join(", ") || "None"}));
  return <><section className="panel"><h2>Layer policy</h2>{data.violations?.policy_enabled ?
      <p>{data.violations.statistics.violating_dependencies} violating dependencies out of {data.violations.statistics.evaluated_dependencies} evaluated.</p>
      : <p className="empty">Layer policy checks were unavailable or disabled.</p>}</section>
    <DataTable title="Application layers" rows={data.layers?.classifications} columns={[[ "module_name","Module"],["layer","Layer"],["confidence","Confidence"]]}/>
    <DataTable title="Module coupling and cohesion" rows={modules} columns={[[ "path","File"],["incoming","Incoming"],["outgoing","Outgoing"],["cohesion","Cohesion"],["signals","God module signals"]]}/>
    <DataTable title="Circular dependencies" rows={data.cycles?.components?.map(c=>({paths:c.modules.join(", "),count:c.internal_edge_count}))}
      columns={[[ "paths","Connected modules"],["count","Internal edges"]]}/>
    <DependencyGraph edges={data.edges}/></>;
}
