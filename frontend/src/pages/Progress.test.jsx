import { cleanup, render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import api from "../services/api";
import Progress from "./Progress";

const running = {repository:"org/repo",status:"running",stage:"performance",progress:70,elapsed_seconds:4,
  options:{options:{categories:["security","performance"]}}};
function open() {
  return render(<MemoryRouter initialEntries={["/scans/a"]}><Routes>
    <Route path="scans/:id" element={<Progress/>}/></Routes></MemoryRouter>);
}
afterEach(cleanup);
it("refreshes state after cancelling a live scan", async () => {
  vi.spyOn(api,"get").mockResolvedValueOnce({data:running})
    .mockResolvedValue({data:{...running,status:"cancelled",stage:"cancelled"}});
  const post = vi.spyOn(api,"post").mockResolvedValue({});
  open();
  expect(await screen.findByText("Processed")).toBeTruthy();
  fireEvent.click(screen.getByRole("button",{name:"Cancel scan"}));
  await waitFor(()=>expect(screen.queryByRole("button",{name:"Cancel scan"})).toBeNull());
  expect(post).toHaveBeenCalledWith("/scans/a/cancel");
});
it("aborts status requests when leaving the page", async () => {
  const get = vi.spyOn(api,"get").mockResolvedValue({data:running});
  const view = open();
  await screen.findByText("Processed");
  view.unmount();
  expect(get.mock.calls[0][1].signal.aborted).toBe(true);
});
