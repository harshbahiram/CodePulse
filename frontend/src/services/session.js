import { useSyncExternalStore } from "react";
import api, { refreshAccess, setAccess } from "./api";

let state = {status: "loading", profile: null};
const listeners = new Set();
let generation = 0;
let pending;
function publish(status, profile = null) {
  state = {status, profile};
  listeners.forEach(fn => fn());
}
function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
export function useSession() {
  return useSyncExternalStore(subscribe, () => state);
}
function signedOut() {
  generation++;
  publish("guest");
}
window.addEventListener("codepulse:signout", signedOut);

export function restoreSession() {
  if (!pending) {
    const version = generation;
    pending = refreshAccess().then(() => {
      if (version === generation) return loadProfile();
    }).catch(err => {
      if (version === generation) publish(err.response?.status === 401 ? "guest" : "error");
    }).finally(() => { pending = null; });
  }
  return pending;
}
export async function loadProfile() {
  const version = generation;
  const {data} = await api.get("/auth/me");
  if (version === generation) publish("authenticated", data);
}
export async function login(credentials) {
  if (pending) await pending;
  const version = ++generation;
  const {data} = await api.post("/auth/login", credentials);
  if (version !== generation) return;
  setAccess(data.access_token);
  await loadProfile();
}
export async function logout() {
  await api.post("/auth/logout");
  setAccess(null);
  signedOut();
}
