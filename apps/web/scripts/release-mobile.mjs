import { preview } from "vite";
import { spawn } from "node:child_process";
const live = process.argv[2] === "live";
const server = live ? null : await preview({ base: "/hairbee/", preview: { host:"127.0.0.1",port:49403,strictPort:true } });
const env = { ...process.env, QA_MOBILE:"1", QA_OUT:process.env.QA_OUT || "docs/qa/mobile",
  QA_BASE:live ? "https://liual676767.github.io/hairbee" : "http://127.0.0.1:49403/hairbee" };
try {
  for (const group of [[360,375,390],[393,414,430]]) {
    await Promise.all(group.map(width => new Promise(resolve => {
      spawn(process.execPath,["scripts/phase2-flow.mjs",String(width)],{env,stdio:"inherit"})
        .on("exit",code => { if(code !== 0) process.exitCode=1; resolve(); });
    })));
  }
} finally { server?.httpServer.close(); }
