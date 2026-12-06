export default function QueryState({query}) {
  return query.error ? <div className="panel"><p role="alert">{query.error}</p>
    <button onClick={query.retry}>Try again</button></div> : <p className="panel" role="status">Loading…</p>;
}
