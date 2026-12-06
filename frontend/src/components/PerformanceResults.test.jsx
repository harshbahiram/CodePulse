import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import PerformanceResults from "./PerformanceResults";
it("maps asynchronous observations to the blocking operations dimension", () => {
  render(<PerformanceResults data={{statistics:{analyzed_files:1,affected_files:1,dimension_counts:{asynchronous:3}}}}/>);
  const row = screen.getByText("Blocking operations").closest("tr");
  expect(within(row).getByText("3")).toBeTruthy();
  expect(screen.getByText(/Profile the workload/)).toBeTruthy();
});
