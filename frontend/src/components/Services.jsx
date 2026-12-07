import { Database, Server } from "lucide-react";
import { useEffect, useState } from "react";
import { healthAPI } from "../services/api";

export default function Services() {
  const [services, setServices] = useState(["Checking", "Checking"]);
  useEffect(() => {
    const controller = new AbortController();
    [healthAPI.checkBackend, healthAPI.checkDatabase].forEach((check, index) => {
      const update = (status) => {
        if (!controller.signal.aborted) setServices(old => old.map((s, i) => i === index ? status : s));
      };
      check({signal: controller.signal}).then(r => update(r.data.status)).catch(() => update("unavailable"));
    });
    return () => controller.abort();
  }, []);
  return <section className="panel" aria-label="Service health"><h2>Service health</h2>
    <div className="services">{["Backend API", "PostgreSQL"].map((name, i) => <div key={name}>
      {i ? <Database size={18}/> : <Server size={18}/>}<span>{name}</span>
      <span className={"badge " + services[i]} role="status">{services[i]}</span>
    </div>)}</div></section>;
}
