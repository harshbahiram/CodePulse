import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("sign in, submit, inspect the saved report, download, and sign out",async({page})=>{
  const scan = {id:"s",repository:"org/project",repository_url:"https://github.com/org/project",status:"completed",
    stage:"completed",progress:100,elapsed_seconds:2,report_available:true,options:{options:{categories:["security"]}}};
  const report = {scan,snapshot:{repository:{language:"Python"},branch:{name:"main"},commit:{sha:"a".repeat(40)}},
    assessments:{security:{score:83,status:"provisional"}},analyzers:{security:{status:"partial",result:{}}},severity_counts:{high:1}};
  let signedIn = false;
  let checkedBranches = false;
  const unexpected = [];
  await page.route("**/api/v1/**",async route=>{
    const request=route.request(), path=new URL(request.url()).pathname.slice("/api/v1".length);
    function json(data,status=200){return route.fulfill({status,json:data});}
    if(path==="/auth/refresh") return json(signedIn?{access_token:"fixture-access"}:{detail:"Sign in"},signedIn?200:401);
    if(path==="/auth/login"){signedIn=true;return json({access_token:"fixture-access"});}
    if(!signedIn || request.headers().authorization!=="Bearer fixture-access") return json({},401);
    if(path==="/auth/me") return json({email:"dev@example.test",preferences:{}});
    if(path==="/scans/overview") return json({total_repositories:0,total_scans:0,critical:0,high:0,recent:[],activity:[],health:[],improvements:[]});
    if(path==="/repositories/branches"){checkedBranches=true;return json({branches:[{name:"main"}]});}
    if(path==="/scans" && request.method()==="POST"){
      expect(checkedBranches).toBe(true);
      expect(request.postDataJSON().repository_url).toBe(scan.repository_url);
      return json(scan,202);
    }
    if(path==="/scans/s/status") return json(scan);
    if(path==="/scans/s/report") return json(report);
    if(path==="/scans/s/recommendations") return json({items:[]});
    if(path==="/scans/s/export/json") return json({commit:report.snapshot.commit.sha});
    if(path==="/auth/logout"){signedIn=false;return route.fulfill({status:204});}
    unexpected.push(path);return json({},404);
  });
  await page.goto("/");
  await expect(page.getByRole("heading",{name:"Sign in"})).toBeVisible();
  await page.getByLabel("Email").fill("dev@example.test");
  await page.getByLabel("Password").fill("browser-fixture-password");
  await page.getByRole("button",{name:"Sign in"}).click();
  await expect(page.getByRole("heading",{name:"Overview"})).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading",{name:"Overview"})).toBeVisible();
  const audit = await new AxeBuilder({page}).withTags(["wcag2a","wcag2aa","wcag21aa"]).analyze();
  expect(audit.violations.map(v=>v.id)).toEqual([]);
  await page.keyboard.press("Tab");
  await expect(page.getByText("Skip to content")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#content")).toBeFocused();
  await page.getByRole("main").getByRole("link",{name:"New scan"}).click();
  await page.getByLabel("Public GitHub repository").fill(scan.repository_url);
  await page.getByRole("button",{name:"Load branches"}).click();
  await page.getByRole("button",{name:"Start scan"}).click();
  await page.getByRole("link",{name:"Open report"}).click();
  await expect(page.getByRole("heading",{name:"Overall health"})).toBeVisible();
  await expect(page.getByText(/main · a{40}/)).toBeVisible();
  const width = await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth);
  expect(width).toBeLessThanOrEqual(1);
  await page.getByLabel("File format").selectOption("json");
  const download = page.waitForEvent("download");
  await page.getByRole("button",{name:"Download"}).click();
  expect((await download).suggestedFilename()).toBe("codepulse-s.json");
  await page.getByRole("button",{name:"Sign out"}).click();
  await expect(page.getByRole("heading",{name:"Sign in"})).toBeVisible();
  expect(unexpected).toEqual([]);
});
