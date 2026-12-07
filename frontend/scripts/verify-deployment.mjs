// Opt-in live acceptance test. Run against a disposable, loopback Compose stack.
import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import process from "node:process";
import { chromium, expect } from "@playwright/test";

const origin = new URL(process.argv[2] || "http://localhost:8080");
assert.ok(["127.0.0.1","localhost","[::1]"].includes(origin.hostname), "Use a loopback verification stack");
const repository = "https://github.com/pypa/sampleproject";
const browser = await chromium.launch({channel: process.platform === "win32" ? "msedge" : undefined});
const page = await browser.newPage({baseURL:origin.origin});
const workspace = page.getByRole("navigation",{name:"Workspace"});
const categories = ["architecture","code_quality","performance","security"];

async function scan() {
  await workspace.getByRole("link",{name:"New scan"}).click();
  await page.getByLabel("Public GitHub repository").fill(repository);
  const branches = page.waitForResponse(r=>r.url().endsWith("/repositories/branches"));
  await page.getByRole("button",{name:"Load branches"}).click();
  assert.equal((await branches).status(), 200, "Public repository branches must be available");
  await page.getByLabel("Apply architecture layer policy").check();
  const queued = page.waitForResponse(r=>r.request().method()==="POST" && r.url().endsWith("/api/v1/scans"));
  await page.getByRole("button",{name:"Start scan"}).click();
  const submission = await queued;
  assert.equal(submission.status(), 202);
  const {id} = await submission.json();
  const open = page.getByRole("link",{name:"Open report"});
  await expect(open).toBeVisible({timeout:180000});
  const response = page.waitForResponse(r=>r.url().endsWith("/scans/"+id+"/report"));
  await open.click();
  const report = await (await response).json();
  assert.ok(["completed","partial"].includes(report.scan.status));
  assert.equal(report.scan.id, id);
  assert.match(report.snapshot.commit.sha,/^[a-f0-9]{40}$/);
  assert.deepEqual(Object.keys(report.assessments).sort(),categories);
  for (const key of ["intelligence",...categories]) {
    assert.ok(["success","partial"].includes(report.analyzers[key].status),key);
  }
  assert.ok(report.analyzers.retrieval.result.downloaded_files>0);
  await expect(page.getByRole("heading",{name:"Overall health"})).toBeVisible();
  console.log(JSON.stringify({scan:id,commit:report.snapshot.commit.sha,status:report.scan.status,
    downloaded:report.analyzers.retrieval.result.downloaded_files,severity:report.severity_counts,
    analyzers:Object.fromEntries(Object.entries(report.analyzers).map(([key,a])=>[key,a.status])),
    scores:Object.fromEntries(Object.entries(report.assessments).map(([key,a])=>[key,[a.score,a.status]]))}));
  return report;
}

try {
  const ready = await page.request.get("/api/v1/health/ready");
  assert.equal(ready.status(),200);
  await page.goto("/register");
  await page.getByLabel("Email").fill("release-"+randomUUID()+"@example.test");
  await page.getByLabel("Password").fill(randomBytes(30).toString("base64url"));
  await page.getByRole("button",{name:"Create account"}).click();
  await expect(page.getByRole("heading",{name:"Overview"})).toBeVisible();
  const first = await scan();
  const sections = page.getByRole("navigation",{name:"Report sections"});
  for (const [label,heading] of [["Intelligence","Repository tree"],["Code quality","Maintainability and complexity"],
    ["Security","Scanner coverage"],["Architecture","Application layers"],["Performance","Performance dimensions"],
    ["Recommendations","Prioritized fixes"]]) {
    await sections.getByRole("link",{name:label,exact:true}).click();
    await expect(page.getByRole("heading",{name:heading,exact:true})).toBeVisible();
  }
  await sections.getByRole("link",{name:"Summary"}).click();
  for (const format of ["json","csv","pdf"]) {
    await page.getByLabel("File format").selectOption(format);
    const pending = page.waitForEvent("download");
    await page.getByRole("button",{name:"Download"}).click();
    const file = await pending;
    assert.equal(file.suggestedFilename(),"codepulse-"+first.scan.id+"."+format);
    const bytes = await readFile(await file.path());
    if (format==="json") assert.equal(JSON.parse(bytes).commit,first.snapshot.commit.sha);
    if (format==="csv") assert.match(bytes.toString("utf8"),/^\uFEFF?fingerprint,rule,category,/);
    if (format==="pdf") assert.equal(bytes.subarray(0,5).toString(),"%PDF-");
    console.log(format+" download verified ("+bytes.length+" bytes)");
  }
  const second = await scan();
  await page.reload();
  await expect(page.getByRole("heading",{name:"Overall health"})).toBeVisible();
  await workspace.getByRole("link",{name:"Scan history"}).click();
  const baseline = page.getByRole("row").filter({has:page.locator('a[href="/scans/'+first.scan.id+'/report"]')});
  await baseline.getByRole("button",{name:"Use as baseline"}).click();
  const diff = page.waitForResponse(r=>r.url().endsWith("/"+second.scan.id+"/compare/"+first.scan.id));
  await page.getByRole("button",{name:"Compare",exact:true}).click();
  const response = await diff;
  assert.equal(response.status(),200);
  const comparison = await response.json();
  assert.deepEqual(comparison.commits,[first.snapshot.commit.sha,second.snapshot.commit.sha]);
  await expect(page.getByRole("heading",{name:"Score trends"})).toBeVisible();
  console.log(JSON.stringify(Object.fromEntries(["new","resolved","persistent","unverified"].map(k=>[k,comparison[k].length]))));
  await page.getByRole("button",{name:"Sign out"}).click();
  await expect(page.getByRole("heading",{name:"Sign in"})).toBeVisible();
  console.log("Live deployment acceptance passed.");
} finally {
  await browser.close();
}
