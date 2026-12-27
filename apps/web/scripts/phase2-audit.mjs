import fs from "node:fs";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { chromium } from "playwright-core";
const files = fs
  .readdirSync("src", { recursive: true })
  .filter((f) => /\.(vue|ts|css)$/.test(f));
const hash = (f) =>
  createHash("sha256").update(fs.readFileSync(f)).digest("hex");
const router = fs.readFileSync("src/router.ts", "utf8");
const paths = [
  ...router.matchAll(/\bpath: "([^"]+)"(?:,\s*redirect:|,\s*name:)/g),
].map((m) => m[1]);
const names = [...router.matchAll(/\bname: "([^"]+)",/g)].map((m) => m[1]);
assert.equal(new Set(paths).size, paths.length);
assert.equal(new Set(names).size, names.length);
const components = files.filter((f) => f.endsWith(".vue"));
assert.equal(
  new Set(components.map((f) => hash("src/" + f))).size,
  components.length,
);
const pkg = JSON.parse(fs.readFileSync("package.json"));
assert.deepEqual(
  Object.keys(pkg.dependencies).filter((k) => k in pkg.devDependencies),
  [],
);
const metrics = {
  paths,
  names,
  source: files.length,
  components: components.length,
  lock: hash("package-lock.json"),
  duplicateVue: 0,
  duplicatedDirectDependencies: 0,
};
console.log(metrics);
fs.mkdirSync("artifacts/extra", { recursive: true });
fs.writeFileSync(
  "artifacts/extra/static.json",
  JSON.stringify(metrics, null, 2),
);
const b = await chromium.launch({ channel: "msedge" });
try {
  console.log("Edge", b.version());
  for (const [width, height] of [
    [320, 640],
    [390, 844],
    [768, 1024],
    [844, 390],
    [1440, 900],
  ]) {
    const p = await b.newPage({
      viewport: { width, height },
      reducedMotion: "reduce",
    });
    p.setDefaultTimeout(6500);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    for (const [route, selector] of Object.entries({
      home: ".bee-home",
      "detect/photo": ".hair-lab",
      "detect/quiz": ".topic",
      report: ".signal",
      history: ".empty",
      products: ".shelf article",
      "product/prod-001": ".folio .angles",
      profile: ".personal",
      advisor: ".composer",
      checkin: ".task",
      ingredients: ".ing-search",
    })) {
      await p.goto(
        (process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/" + route,
      );
      await p.locator(selector).first().waitFor();
      await p.waitForTimeout(110);
      const state = await p.evaluate(() => {
        const nav = document.querySelector(".bee-nav"),
          bar = document.querySelector(".shelf nav,.folio nav");
        const gap =
          bar && nav?.clientHeight && innerWidth > 960
            ? bar.getBoundingClientRect().top -
              nav.getBoundingClientRect().bottom
            : 0;
        return { width: document.documentElement.scrollWidth, gap };
      });
      assert(
        state.width <= width + 1 && state.gap >= -1,
        route + JSON.stringify(state),
      );
      if (route === "products" || route.startsWith("product/")) {
        await p.evaluate(() => scrollTo(0, 520));
        await p.waitForTimeout(100);
        const clickable = await p.locator(".compare").evaluate((btn) => {
          const r = btn.getBoundingClientRect();
          return btn.contains(
            document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2),
          );
        });
        assert(clickable, width + " sticky " + route);
      }
    }
    assert.deepEqual(errors, []);
    console.log(width, "PASS 11 routes, horizontal bounds, sticky controls");
    await p.close();
  }
} finally {
  await b.close();
}
