import { useOutletContext } from "react-router-dom";
import DataTable from "../components/DataTable";
import RepositoryTree from "../components/RepositoryTree";
import DependencyGraph from "../components/DependencyGraph";

export default function Intelligence() {
  const {report} = useOutletContext();
  const analysis = report.analyzers.intelligence;
  const data = analysis?.result || {};
  const tree = report.analyzers.retrieval?.result || {};
  const structure = data.structure;
  const symbols = (data.python_symbols?.files || []).flatMap(f=>
    [...(f.classes || []).map(s=>({...s,type:"Class"})),...(f.functions || []).map(s=>({...s,type:s.kind}))].map(s=>({...s,path:f.path})));
  return <><RepositoryTree paths={tree.tree} truncated={tree.tree_truncated}/>
    {!analysis ? <p className="panel">Intelligence was not included in this scan.</p> : <>
      <section className="panel"><h2>Project structure</h2><p>{structure?.project_type || "Unclassified"} · {structure?.organization || "Unknown layout"}</p>
        {structure?.statistics && <p className="muted">{structure.statistics.total_files} files · {structure.statistics.total_directories} directories · {structure.statistics.test_files} test files</p>}</section>
      <DataTable title="Languages" rows={data.language?.languages} columns={[[ "language","Language"],["file_count","Files"],["percentage","Share (%)"]]}/>
      <DataTable title="Frameworks" rows={data.framework?.frameworks} columns={[[ "name","Framework"],["category","Category"],["confidence","Confidence"]]}/>
      <DataTable title="Dependencies" rows={data.dependency?.dependencies} columns={[[ "name","Package"],["version_constraint","Version"],["manifest_path","Manifest"]]}/>
      <DataTable title="Entry points" rows={data.entry_point?.entry_points} columns={[[ "path","File"],["entry_type","Type"],["symbol","Symbol"]]}/>
      <DataTable title="Python modules" rows={data.dependency_graph?.nodes} columns={[[ "module_name","Module"],["path","File"]]}/>
      <DataTable title="Classes and functions" rows={symbols} columns={[[ "qualified_name","Name"],["type","Type"],["path","File"],["line_number","Line"]]}/>
      <DependencyGraph edges={data.dependency_graph?.edges}/></>}</>;
}
