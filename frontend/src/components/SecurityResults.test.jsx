import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import SecurityResults from "./SecurityResults";
it("shows partial coverage with advisory and fixed version", () => {
  render(<SecurityResults assessment={{scanner_coverage:[{scanner:"dependency",status:"partial",failed_items:1}]}}
    data={{dependency_vulnerabilities:[{package_name:"sample",advisory_id:"CVE-2025-12345",fixed_versions:["2.1"]}]}}/>);
  for (const text of ["partial","CVE-2025-12345","2.1"]) expect(screen.getByText(text)).toBeTruthy();
});
