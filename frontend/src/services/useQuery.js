import { useEffect, useState } from "react";
import api, { errorMessage } from "./api";

export default function useQuery(url) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);
  useEffect(() => {
    if (!url) return;
    const controller = new AbortController();
    api.get(url, {signal: controller.signal}).then(({data}) => {
      if (!controller.signal.aborted) setResult({url, attempt, data});
    }).catch(err => {
      if (!controller.signal.aborted) setResult({url, attempt, error: errorMessage(err)});
    });
    return () => controller.abort();
  }, [url, attempt]);
  const current = result?.url === url && result.attempt === attempt ? result : {};
  return {...current, retry: () => setAttempt(i => i + 1)};
}
