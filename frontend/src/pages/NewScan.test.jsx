import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import api from "../services/api";
import NewScan from "./NewScan";

afterEach(cleanup);
function open() {
  render(<MemoryRouter><Routes><Route index element={<NewScan/>}/>
    <Route path="scans/123" element={<p>Scan queued</p>}/></Routes></MemoryRouter>);
  return userEvent.setup();
}
it("rejects unsupported repository URLs before fetching branches", async () => {
  const post = vi.spyOn(api,"post");
  const user = open();
  await user.type(screen.getByLabelText("Public GitHub repository"),"https://example.org/org/repo");
  await user.click(screen.getByRole("button",{name:"Load branches"}));
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(post).not.toHaveBeenCalled();
});
it("queues a validated branch and options with a retry key", async () => {
  const post = vi.spyOn(api,"post").mockResolvedValueOnce({data:{branches:[{name:"work"}]}})
    .mockResolvedValueOnce({data:{id:"123"}});
  const user = open();
  await user.type(screen.getByLabelText("Public GitHub repository"),"https://github.com/org/repo.git");
  await user.click(screen.getByRole("button",{name:"Load branches"}));
  await user.type(await screen.findByLabelText("Branch"),"work");
  await user.click(screen.getByLabelText("Generate AI recommendations"));
  await user.click(screen.getByRole("button",{name:"Start scan"}));
  expect(await screen.findByText("Scan queued")).toBeTruthy();
  expect(post.mock.calls[1][1]).toMatchObject({branch:"work",repository_url:"https://github.com/org/repo",options:{include_ai:true}});
  expect(post.mock.calls[1][2].headers["Idempotency-Key"]).toBeTruthy();
});
