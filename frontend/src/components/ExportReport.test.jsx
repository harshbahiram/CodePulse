import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import api from "../services/api";
import ExportReport from "./ExportReport";
it("requests the selected scan format and shows export failures",async()=>{
  const get = vi.spyOn(api,"get").mockRejectedValue(new Error());
  render(<ExportReport id="scan1"/>);
  fireEvent.change(screen.getByLabelText("File format"),{target:{value:"csv"}});
  fireEvent.click(screen.getByRole("button",{name:"Download"}));
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(get.mock.calls[0]).toEqual(["/scans/scan1/export/csv",expect.objectContaining({responseType:"blob"})]);
});
