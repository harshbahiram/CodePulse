import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import RepositoryTree from "./RepositoryTree";
it("navigates directories and searches the entire saved tree", () => {
  render(<RepositoryTree paths={["app","app/main.py","tests/test_main.py"]}/>);
  fireEvent.click(screen.getByRole("button",{name:"app"}));
  expect(screen.getByText("main.py")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Search repository paths"),{target:{value:"test_main"}});
  expect(screen.getByText("tests/test_main.py")).toBeTruthy();
});
