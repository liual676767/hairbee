const {chromium}=require('playwright-core'),fs=require('fs'),crypto=require('crypto');
const out=process.env.HB3_QA_DIR+'/',base='http://127.0.0.1:49183/',rows=[],events=[];
if(process.env.HB3_SESSION_TEST!=='isolated'||!process.env.HB3_QA_DIR) throw Error('Set HB3_SESSION_TEST=isolated and HB3_QA_DIR for a disposable local test server only')
for(const dir of ['screenshots','test-results'])fs.mkdirSync(out+dir,{recursive:true})
;(async()=>{const b=await chromium.launch({channel:'msedge',headless:true});let p;
const snap=async n=>{await p.waitForTimeout(900);await p.screenshot({path:out+'screenshots/'+n+'.png',fullPage:true});console.log(n,(await p.locator('body').innerText()).slice(-100))};
try{
p=await b.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});
p.setDefaultTimeout(6500)
p.on('response',r=>{if(r.url().includes('/api/'))events.push([r.request().method(),new URL(r.url()).pathname.replace(/[a-f0-9-]{20,}/g,'{id}'),r.status()])})
const id=crypto.randomUUID().slice(0,10)+'@example.invalid',pw=crypto.randomUUID()+'a5A!'
await p.goto(base+'#/login?mode=register');await snap('register')
let fields=p.locator('form input');await fields.nth(0).fill(id);await fields.nth(1).fill('验收');await fields.nth(2).fill(pw);await p.locator('.login__consent').click();await p.locator('.login__submit').click();await p.waitForTimeout(2200)
await p.goto(base+'#/profile');await snap('profile');await p.getByLabel('新昵称').fill('同步测试');await p.getByText('保存昵称').click();await p.waitForTimeout(800)
await p.goto(base+'#/checkin');await p.getByText('确认创建计划').click();await p.getByText('暂停计划').click();await p.getByText('恢复计划').click();await p.getByText('暂停计划').waitFor();await snap('plan');await p.locator('.task').first().click();await p.waitForTimeout(700);await p.getByText('完成并记录今天').click();await snap('checked')
await p.goto(base+'#/detect/photo');await p.locator('input[type=file]').setInputFiles(['src/assets/silk.webp','src/assets/micro.webp']);await p.locator('input[type=checkbox]').check();await snap('multi-upload');await p.getByText('确认并进入问卷').click();
for(let i=0;i<8;i++){await p.locator('.options button').first().click();await p.waitForTimeout(850)}
await snap('photo-review');await p.locator('input[type=checkbox]').check();await p.getByText('确认并开始分析').click();await p.waitForTimeout(2300);await snap('multi-result')
await p.goto(base+'#/profile');await p.getByText('退出登录',{exact:true}).first().click();await p.waitForTimeout(1200);await p.close()
p=await b.newPage({viewport:{width:414,height:896},reducedMotion:'reduce'});p.setDefaultTimeout(8000)
await p.goto(base+'#/login');await p.locator('form input').first().fill(id);await p.locator('form input').last().fill(pw);await p.locator('.login__submit').click();await p.waitForTimeout(2000)
await p.goto(base+'#/checkin'); await snap('sync'); console.log('sync',await p.locator('.task').first().getAttribute('aria-pressed'),await p.getByText('今日已打卡',{exact:true}).count())
await p.goto(base+'#/profile');await p.getByText('检测记录与照片',{exact:false}).click();await snap('multi-tasks')
p.on('dialog',d=>d.accept())
if(await p.getByText('删除照片 1').count()){await p.getByText('删除照片 1').first().click();await p.waitForTimeout(1100);await snap('multi-deleted')}
await p.getByText('管理授权与账户数据').click();await p.getByPlaceholder('注销时输入当前密码').fill(pw);await p.getByText('注销账户',{exact:true}).click();await p.waitForTimeout(1600);console.log('closed',p.url().endsWith('#/home'))
} catch(e){console.log(e.message.slice(0,320));if(p) await snap('exception');process.exitCode=1} finally{fs.writeFileSync(out+'test-results/multi.json',JSON.stringify({rows,events},null,2));await b.close()}})()
