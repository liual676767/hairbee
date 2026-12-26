import fs from "node:fs";
import { chromium } from "playwright-core";
import { pathToFileURL } from "node:url";
const b = await chromium.launch({ channel: "msedge" });
const dir = "artifacts/phase2/";
const files = fs.readdirSync(dir).filter((x) => /^\d+-\d\d-.+jpg$/.test(x));
const cards = files
  .map(
    (x) =>
      '<a href="' + x + '"><small>' + x + '</small><img src="' + x + '"></a>',
  )
  .join("");
const html =
  "<!DOCTYPE html><meta charset=utf-8><title>HairBee 2.0 · 验收截图</title><style>body{background:#f7f4ee;font:15px system-ui;margin:20px}main{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(232px,1fr))}a{color:#623c13;background:white;text-decoration:none;padding:6px}img{width:100%;height:350px;object-fit:cover;object-position:top;display:block;margin-top:6px}</style><h2>HairBee 2.0 · 第二阶段浏览器验收</h2><p>点击查看完整截图。手机 390 × 844　平板 768 × 1024　桌面 1440 × 900</p><main>" +
  cards +
  "</main>";
fs.writeFileSync(dir + "index.html", html);
for (const w of [390, 768, 1440]) {
  const p = await b.newPage({ viewport: { width: 1340, height: 800 } });
  await p.goto(pathToFileURL(dir + "index.html").href);
  await p.evaluate((w) => {
    for (const a of document.links)
      if (a.innerText.includes("-full") || !a.innerText.startsWith(w + "-"))
        a.hidden = true;
    for (const img of document.images)
      img.style.height = w === 390 ? "336px" : w === 768 ? "282px" : "154px";
  }, w);
  await p.screenshot({
    path: dir + w + "-overview.jpg",
    fullPage: true,
    quality: 87,
  });
  await p.close();
}
await b.close();
