import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import Account from "./Account";
import Guard from "../components/Guard";
import api from "../services/api";
import * as session from "../services/session";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

function open(register = false) {
  render(<MemoryRouter initialEntries={["/account"]}><Routes>
    <Route path="/account" element={<Account register={register}/>} />
    <Route index element={<p>Workspace ready</p>} />
  </Routes></MemoryRouter>);
}
async function credentials() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email"), "dev@example.test");
  await user.type(screen.getByLabelText("Password"), "test-only-account");
  return user;
}
it("registers and signs in before opening the workspace", async () => {
  const register = vi.spyOn(api, "post").mockResolvedValue({});
  const login = vi.spyOn(session, "login").mockResolvedValue();
  open(true);
  const user = await credentials();
  await user.click(screen.getByRole("button", {name: "Create account"}));
  expect(await screen.findByText("Workspace ready")).toBeTruthy();
  expect(register).toHaveBeenCalledWith("/auth/register", expect.objectContaining({email: "dev@example.test"}));
  expect(login).toHaveBeenCalledOnce();
});
it("keeps the form available when sign-in fails", async () => {
  vi.spyOn(session, "login").mockRejectedValue({response: {data: {detail: "Authentication failed"}}});
  open();
  const user = await credentials();
  await user.click(screen.getByRole("button", {name: "Sign in"}));
  expect((await screen.findByRole("alert")).textContent).toBe("Authentication failed");
});
it("redirects guests away from protected content", async () => {
  vi.spyOn(session, "useSession").mockReturnValue({status: "guest"});
  render(<MemoryRouter initialEntries={["/private"]}><Routes>
    <Route element={<Guard />}><Route path="private" element={<p>Internal data</p>} /></Route>
    <Route path="login" element={<p>Login required</p>} />
  </Routes></MemoryRouter>);
  expect(await screen.findByText("Login required")).toBeTruthy();
  expect(screen.queryByText("Internal data")).toBeNull();
});
