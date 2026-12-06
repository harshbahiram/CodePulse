import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { expect, it, vi } from "vitest";
import api from "../services/api";
import Report from "./Report";
import ReportOverview from "./ReportOverview";

it("ties provisional health to the saved commit and preserves a zero score", async () => {
  vi.spyOn(api,"get").mockImplementation(async url=>({data:url.endsWith("/report") ? {
    scan:{repository:"org/repo",status:"partial"},snapshot:{repository:{},branch:{name:"main"},commit:{sha:"a".repeat(40)}},
    assessments:{security:{score:0,status:"provisional"}},severity_counts:{high:2},analyzers:{security:{status:"partial"}}} : {items:[]}}));
  render(<MemoryRouter initialEntries={["/scans/s/report"]}><Routes>
    <Route path="scans/:id/report" element={<Report/>}><Route index element={<ReportOverview/>}/></Route>
  </Routes></MemoryRouter>);
  expect(await screen.findByText(/main · a{40}/)).toBeTruthy();
  expect(screen.getAllByText("provisional")).toHaveLength(2);
  expect(screen.getByText(/Average of 1 available/)).toBeTruthy();
  expect(await screen.findByText(/no saved executive summary/)).toBeTruthy();
});
