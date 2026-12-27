import { spawnSync } from "node:child_process";
import fs from "node:fs";
let failed = false;
for (const [name, script] of Object.entries({
  detection: "detection-qa/check.mjs",
  resume: "detection-qa/resume.mjs",
  product: "product-qa/check.cjs",
  report: "report-v2/check.cjs",
  scroll: "scripts/motion-scroll.mjs",
  cycle: "scripts/motion-cycle.mjs",
})) {
  fs.mkdirSync(
    "artifacts/extra/" +
      (script.startsWith("scripts/")
        ? "design-v2/motion"
        : script.split("/")[0]),
    { recursive: true },
  );
  const r = spawnSync(process.execPath, [script], {
    encoding: "utf8",
    timeout: 120000,
  });
  fs.writeFileSync("artifacts/extra/" + name + ".log", r.stdout + r.stderr);
  console.log(name, r.status, r.stdout.slice(-250), r.stderr.slice(-500));
  if (r.status !== 0) failed = true;
}
if (failed) process.exitCode = 1;
