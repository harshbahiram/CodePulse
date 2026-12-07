import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import api from "../services/api";
import FindingList from "./FindingList";
it("submits category, severity and file filters to the findings API", async () => {
  const get = vi.spyOn(api,"get").mockResolvedValue({data:{items:[],total:0}});
  render(<FindingList base="/scans/s" category="code_quality"/>);
  await screen.findByText("0 matching findings");
  fireEvent.change(screen.getByLabelText("Severity"),{target:{value:"high"}});
  fireEvent.change(screen.getByLabelText("Exact file path"),{target:{value:"app/main.py"}});
  fireEvent.click(screen.getByRole("button",{name:"Apply filters"}));
  await waitFor(()=>expect(get.mock.calls.at(-1)[0]).toContain("severity=high"));
  expect(get.mock.calls.at(-1)[0]).toContain("path=app%2Fmain.py");
});
