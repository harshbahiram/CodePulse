import DataTable from "./DataTable";

const names = {algorithmic:"Algorithmic complexity",database:"Database queries",resource:"Resource management",
  memory:"Memory usage",asynchronous:"Blocking operations",redundancy:"Repeated work"};
export default function PerformanceResults({data,assessment}) {
  const stats = data.statistics;
  const rows = Object.entries(names).map(([k,name])=>({name,
    count:stats ? stats.dimension_counts?.[k] ?? 0 : null,score:assessment?.dimensions?.[k]?.score}));
  return <><section className="panel"><h2>Potential bottlenecks</h2>
    <p>These checks inspect source code. Profile the workload to measure runtime impact.</p>
    {stats && <p className="muted">{stats.analyzed_files} files analyzed · {stats.affected_files} files with findings</p>}</section>
    <DataTable title="Performance dimensions" rows={rows} columns={[[ "name","Dimension"],["count","Findings"],["score","Score"]]}/></>;
}
