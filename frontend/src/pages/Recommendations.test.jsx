import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter, Outlet, Routes, Route } from "react-router-dom";
import { expect, it, vi } from "vitest";
import api from "../services/api";
import Recommendations from "./Recommendations";
it("keeps saved fixes visible through a provider error", async () => {
  vi.spyOn(api,"get").mockImplementation(async url=>({data:{items:url.endsWith("recommendations") ?
    [{kind:"fix",fingerprint:"a",details:{fix_priority:"high",solution:"Close the handle."}}]:[]}}));
  vi.spyOn(api,"post").mockRejectedValue({response:{data:{detail:"AI_TIMEOUT"}}});
  render(<MemoryRouter><Routes><Route element={<Outlet context={{base:"/scans/a",report:{scan:{},snapshot:{branch:{},commit:{}}}}}/>}>
    <Route index element={<Recommendations/>}/></Route></Routes></MemoryRouter>);
  await screen.findByText("high · Close the handle.");
  fireEvent.click(screen.getByRole("button",{name:"Generate summary"}));
  expect((await screen.findByRole("alert")).textContent).toBe("AI_TIMEOUT");
  expect(screen.getByText("high · Close the handle.")).toBeTruthy();
});
