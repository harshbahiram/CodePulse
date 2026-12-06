import { render, screen } from "@testing-library/react";
import { vi, it, expect } from "vitest";
import Services from "./Services";
import { healthAPI } from "../services/api";

it("shows each service outcome independently", async () => {
  vi.spyOn(healthAPI, "checkBackend").mockResolvedValue({data: {status: "healthy"}});
  vi.spyOn(healthAPI, "checkDatabase").mockRejectedValue(new Error());
  render(<Services />);
  expect(await screen.findByText("healthy")).toBeTruthy();
  expect(await screen.findByText("unavailable")).toBeTruthy();
});
