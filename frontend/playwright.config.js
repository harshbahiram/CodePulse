import { defineConfig } from "@playwright/test";
import process from "node:process";

export default defineConfig({
  testDir: "./e2e", outputDir: "./tmp/playwright", reporter: "list", workers: 2,
  use: {baseURL:"http://127.0.0.1:4175",channel:process.platform === "win32" ? "msedge" : undefined},
  projects:[
    {name:"desktop",use:{viewport:{width:1280,height:800}}},
    {name:"mobile",use:{viewport:{width:390,height:844},isMobile:true,hasTouch:true}},
  ],
  webServer:{command:"npm run dev -- --host 127.0.0.1 --port 4175 --strictPort",url:"http://127.0.0.1:4175",
    reuseExistingServer:false,timeout:30000},
});
