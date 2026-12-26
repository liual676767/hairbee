import { createServer, preview } from "vite";
import { spawn } from "node:child_process";
import fs from "node:fs";
process.env.VITE_API_MODE = "remote";
process.env.VITE_API_BASE_URL = "/api/v1";
fs.mkdirSync("artifacts/extra/detection-qa", { recursive: true });
const host = "127.0.0.1",
  strictPort = true;
const child = (file) =>
  new Promise((resolve, reject) => {
    const c = spawn(process.execPath, [file], { stdio: "inherit" });
    c.on("exit", (code) =>
      code === 0 ? resolve() : reject(Error(file + " " + code)),
    );
  });
const dev = await createServer({ server: { port: 49363, strictPort, host } });
await dev.listen();
try {
  const prod = await preview({
    build: { outDir: "dist-remote" },
    preview: { port: 49364, strictPort, host },
  });
  try {
    await child("detection-qa/remote.mjs");
    await child("report-v2/remote.cjs");
  } finally {
    prod.httpServer.close();
  }
} finally {
  await dev.close();
}
