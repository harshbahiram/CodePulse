import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import ArchitectureResults from "./ArchitectureResults";
it("bounds the visual neighborhood and filters import edges", () => {
  const edges = Array.from({length:15},(_,i)=>({source_path:"main.py",target_path:"module"+i+".py",import_count:1}));
  render(<ArchitectureResults data={{edges}}/>);
  const figure = screen.getByRole("figure",{name:"Outgoing dependencies"});
  expect(within(figure).getAllByRole("listitem")).toHaveLength(12);
  fireEvent.change(screen.getByLabelText("Filter dependency graph"),{target:{value:"module14"}});
  expect(within(figure).getAllByRole("listitem")).toHaveLength(1);
});
