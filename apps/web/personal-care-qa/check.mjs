import { chromium } from 'playwright-core';
import fs from 'node:fs';
const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const out=[];
for (const [name,width,height] of [['mobile',390,844],['tablet',768,1024],['desktop',1440,900]]) {
 const context=await browser.newContext({viewport:{width,height},reducedMotion:'reduce'});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 for (const route of ['advisor','checkin','profile','ingredients']) {
  await page.goto(`http://127.0.0.1:5198/#/${route}`);await page.waitForTimeout(900);
  await page.screenshot({path:`personal-care-qa/${route}-${name}.png`,fullPage:true});
  out.push({name,route,title:await page.title(),overflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),errors:[...errors]});
 }
 await context.close();
}
const c=await browser.newContext();const p=await c.newPage();
await p.goto('http://127.0.0.1:5198/#/profile');await p.getByText('同意将以下个人养护记录保存在此浏览器',{exact:false}).locator('input').check();
await p.goto('http://127.0.0.1:5198/#/checkin');await p.getByPlaceholder('自行填写产品名称').fill('测试产品');await p.getByRole('button',{name:'完成并记录今天'}).click();await p.getByPlaceholder('自行填写产品名称').fill('测试产品更新');await p.getByRole('button',{name:'更新今天的记录'}).click();
const saved=await p.evaluate(()=>JSON.parse(localStorage.getItem('hairbee:personal-care:v1')));out.push({test:'consent-and-idempotent-update',days:Object.keys(saved.data.days).length,product:Object.values(saved.data.days)[0].product});
await p.reload();out.push({test:'reload',product:await p.getByPlaceholder('自行填写产品名称').inputValue()});
await p.goto('http://127.0.0.1:5198/#/advisor');await p.getByLabel('给小蜜发消息').fill('头皮出油快怎么办');await p.getByRole('button',{name:'发送',exact:true}).click();await p.waitForTimeout(1800);out.push({test:'advisor',reply:await p.locator('.msg--assistant .msg__text').allTextContents()});
await browser.close();fs.writeFileSync('personal-care-qa/results.json',JSON.stringify(out,null,2));console.log(JSON.stringify(out,null,2));
