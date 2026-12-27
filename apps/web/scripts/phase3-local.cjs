const {chromium}=require('playwright-core'),fs=require('fs'),crypto=require('crypto');
const out=process.env.HB3_QA_DIR+'/',base='http://127.0.0.1:49183/',rows=[],events=[];
if(process.env.HB3_SESSION_TEST!=='isolated'||!process.env.HB3_QA_DIR) throw Error('Set HB3_SESSION_TEST=isolated and HB3_QA_DIR for a disposable local test server only')
for(const dir of ['screenshots','test-results'])fs.mkdirSync(out+dir,{recursive:true})
;(async()=>{const b=await chromium.launch({channel:'msedge',headless:true});let p;
const snap=async n=>{await p.waitForTimeout(900);await p.screenshot({path:out+'screenshots/'+n+'.png',fullPage:true});console.log(n,(await p.locator('body').innerText()).slice(-100))};
try{
p=await b.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});
p.setDefaultTimeout(20000)
p.on('response',r=>{if(r.url().includes('/api/'))events.push([r.request().method(),new URL(r.url()).pathname.replace(/[a-f0-9-]{20,}/g,'{id}'),r.status()])})
const id=crypto.randomUUID().slice(0,10)+'@example.invalid',pw=crypto.randomUUID()+'a5A!'
await p.goto(base+'#/login?mode=register');await snap('register')
let fields=p.locator('form input');await fields.nth(0).fill(id);await fields.nth(1).fill('验收');await fields.nth(2).fill(pw);await p.locator('.login__consent').click();await p.locator('.login__submit').click();await p.waitForTimeout(2200)
await p.goto(base+'#/profile');await snap('profile');await p.getByLabel('新昵称').fill('同步测试');await p.getByText('保存昵称').click();await p.waitForTimeout(800)
await p.goto(base+'#/checkin');await p.getByText('确认创建计划').click();await p.getByText('暂停计划').click();await p.getByText('恢复计划').click();await p.getByText('暂停计划').waitFor();await snap('plan');await p.locator('.task').first().click();await p.waitForTimeout(700);await p.getByLabel('今天洗发了吗').selectOption({label:'已洗发'});
await p.getByLabel('使用的洗护产品').fill('测试记录');
await p.getByLabel('洗后体验').fill('第一版');
await p.getByLabel('自评出油时间').selectOption({label:'约一天'});
await p.getByText('完成并记录今天').click();
await p.getByText('养护笔记已同步至账户。').waitFor();
await p.getByLabel('洗后体验').fill('修改后自评');
const updated=p.waitForResponse(r=>r.url().endsWith('/care-journal')&&r.request().method()==='PUT'&&r.ok());
await p.getByText('更新今天的记录').click();await updated;await snap('checked')
await p.goto(base+'#/detect/photo');await p.locator('input[type=file]').setInputFiles(['src/assets/silk.webp','src/assets/micro.webp']);await p.locator('input[type=checkbox]').check();await snap('multi-upload');await p.getByText('确认并进入问卷').click();
for(let i=0;i<8;i++){await p.locator('.options button').first().click();await p.waitForTimeout(850)}
await snap('photo-review');await p.locator('input[type=checkbox]').check();await p.getByText('确认并开始分析').click();await p.waitForTimeout(2300);await snap('multi-result')
await p.goto(base+'#/advisor');
await p.getByText('历史会话',{exact:true}).click();
await p.getByText('暂无已保存的会话').waitFor();
await snap('advisor-empty');
await p.getByLabel('开启新对话').click();
const failed=p.waitForResponse(r=>r.url().endsWith('/advisor/messages')&&r.request().method()==='POST');
await p.locator('.starter').first().click();
if((await failed).status()!==503)throw Error('expected unavailable advisor on keyless local server');
await snap('advisor-unavailable');
await p.goto(base+'#/profile');await p.getByText('退出登录',{exact:true}).first().click();await p.waitForTimeout(1200);await p.close()
p=await b.newPage({viewport:{width:414,height:896},reducedMotion:'reduce'});p.setDefaultTimeout(20000)
await p.goto(base+'#/login');await p.locator('form input').first().fill(id);await p.locator('form input').last().fill(pw);await p.locator('.login__submit').click();await p.waitForTimeout(2000)
await p.goto(base+'#/checkin');
await p.waitForFunction(()=>document.querySelector('.personal textarea')?.value==='修改后自评');
if(await p.getByLabel('使用的洗护产品').inputValue()!=='测试记录')throw Error('product sync');
await p.locator('.personal summary').first().click();
await p.getByText('今日已打卡',{exact:true}).waitFor();
await snap('sync');
p.on('dialog',d=>d.accept());
await p.getByText('删除本条笔记').click();
await p.getByText('已删除该日笔记，打卡保留。').waitFor();
await p.reload();await p.getByText('还没有养护笔记').waitFor();await p.getByText('今日已打卡',{exact:true}).waitFor();
await snap('journal-removed'); console.log('sync',await p.locator('.task').first().getAttribute('aria-pressed'),await p.getByText('今日已打卡',{exact:true}).count())
await p.goto(base+'#/profile');await p.getByText('检测记录与照片',{exact:false}).click();await snap('multi-tasks')
if(await p.getByText('删除照片 1').count()){await p.getByText('删除照片 1').first().click();await p.waitForTimeout(1100);await snap('multi-deleted')}
await p.getByText('管理授权与账户数据').click();await p.getByPlaceholder('注销时输入当前密码').fill(pw);await p.getByText('注销账户',{exact:true}).click();await p.waitForTimeout(1600);if(!p.url().endsWith('#/home'))throw Error('account closure unconfirmed');console.log('closed',true)
} catch(e){console.log(e.message.slice(0,320));if(p) await snap('exception');process.exitCode=1} finally{fs.writeFileSync(out+'test-results/multi.json',JSON.stringify({rows,events},null,2));await b.close()}})()
