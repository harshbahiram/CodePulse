import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import api from "../services/api";
import History from "./History";
afterEach(cleanup);
it("validates inclusive date filters before requesting history", async () => {
  const get = vi.spyOn(api,"get").mockResolvedValue({data:{total:0,items:[]}});
  render(<MemoryRouter><History/></MemoryRouter>);
  await screen.findByText("No scans match these filters.");
  fireEvent.change(screen.getByLabelText("From (UTC)"),{target:{value:"2026-12-06"}});
  fireEvent.change(screen.getByLabelText("Through (UTC)"),{target:{value:"2026-12-05"}});
  fireEvent.click(screen.getByRole("button",{name:"Apply filters"}));
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(get).toHaveBeenCalledTimes(1);
});
it("compares an earlier report with a later report of the same repository", async () => {
  const scans = ["2026-12-06","2026-12-05"].map((date,index)=>({id:"scan"+index,repository_id:"repo",
    repository:"org/project",created_at:date+"T12:00:00Z",status:"completed",report_available:true}));
  const get = vi.spyOn(api,"get").mockImplementation(async path=>({data:path.includes("/compare/") ?
    {commits:["old","new"],assessments:{security:{previous:{score:60,status:"complete"},current:{score:85,status:"complete"}}},
      persistent:[],new:[],resolved:["f"],unverified:[],finding_labels:{f:{rule:"SEC-001",path:"app.py",line:4,severity:"high"}}}
    : {total:2,items:scans}}));
  render(<MemoryRouter><History/></MemoryRouter>);
  const buttons = await screen.findAllByRole("button",{name:"Use as baseline"});
  fireEvent.click(buttons[1]);
  fireEvent.click(screen.getByRole("button",{name:"Compare"}));
  expect(await screen.findByText("85 · complete")).toBeTruthy();
  expect(within(screen.getByRole("table",{name:"Resolved findings"})).getByText("SEC-001")).toBeTruthy();
  expect(get.mock.calls.at(-1)[0]).toBe("/scans/scan0/compare/scan1");
});
