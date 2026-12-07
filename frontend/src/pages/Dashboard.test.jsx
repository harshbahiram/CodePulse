import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { expect, it, vi } from "vitest";
import api from "../services/api";
import Dashboard from "./Dashboard";

it("renders owner statistics and provisional assessment labels", async () => {
  vi.spyOn(api, "get").mockResolvedValue({data:{total_repositories:2,total_scans:7,critical:0,high:5,
    recent:[],activity:[],improvements:[],health:[{repository:"owner/example",scan_id:"abc",branch:"main",
    assessments:{security:{score:83,status:"provisional"}}}]}});
  render(<MemoryRouter><Dashboard/></MemoryRouter>);
  expect(await screen.findByText("owner/example")).toBeTruthy();
  expect(screen.getByText("(provisional)")).toBeTruthy();
  expect(screen.getByRole("link",{name:"New scan"}).getAttribute("href")).toBe("/scans/new");
});
