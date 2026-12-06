import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import api from "../services/api";
import FindingDetails from "./FindingDetails";
it("suppresses credential excerpts and pins AI requests to the saved commit", async () => {
  const post = vi.spyOn(api,"post").mockResolvedValue({data:{explanation:"Review the configuration."}});
  render(<FindingDetails report={{scan:{repository_url:"https://github.com/org/r"},snapshot:{branch:{name:"main"},commit:{sha:"a".repeat(40)}}}}
    finding={{title:"hidden fixture value",description:"hidden fixture value",finding_type:"hardcoded_secret",category:"security",
      fingerprint:"f".repeat(64),location:{file_path:"app.py",start_line:3},source_tokens:[{line:3,tokens:"hidden fixture value"}]}}/>);
  fireEvent.click(screen.getByText("Potential exposed credential"));
  expect(screen.queryByText(/hidden fixture value/)).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Explain finding"}));
  expect(await screen.findByText("Review the configuration.")).toBeTruthy();
  expect(post.mock.calls[0][1].commit_sha).toBe("a".repeat(40));
});
