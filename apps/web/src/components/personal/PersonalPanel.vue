<script setup lang="ts">
import { request } from '@/services/http';
import { computed, ref, watch, onMounted } from 'vue';
import { personal, todayKey, clearPersonal, storageState } from './data';
import { useRouter } from 'vue-router';
const props = defineProps<{mode:'care'|'profile'|'ingredients'; saveCheckin?:()=>Promise<boolean>; checked?:boolean; tasks?:string[]; query?:string}>();
const router=useRouter();
const remote=import.meta.env.VITE_API_MODE==='remote' && props.mode==='care';
const today=todayKey();
type Entry={day:string;product:string;experience:string;oil:string;washed:boolean|null};
const path='/user-center/care-journal';
const entries=ref<Entry[]>([]);
const loaded=ref(false),more=ref(false),page=ref(1),serverDay=ref('');
const washed=ref<boolean|null>(null);
async function fetchEntries(index=1){
  const data=await request<{today:string;items:Entry[];has_more:boolean}>("GET",path,{query:{page:index}});
  if(index===1){
    const current=data.items.find(item=>item.day===data.today);
    draft.value={date:data.today,tasks:[],done:!!current,product:current?.product??'',experience:current?.experience??'',oil:current?.oil??''};
    washed.value=current?.washed??null;
    serverDay.value=data.today;
  }
  entries.value=index===1?data.items:[...entries.value,...data.items];
  more.value=data.has_more;page.value=index;loaded.value=true;
}
async function readEntries(index=1){
  saving.value=true;
  try{await fetchEntries(index);feedback.value=''}
  catch{feedback.value='记录加载失败，请重试。'}
  finally{saving.value=false}
}
async function removeEntry(day:string){
  if(!confirm('删除 '+day+' 的洗护笔记？保留打卡和奖励。'))return;
  saving.value=true;
  try{
    await request("DELETE",path+'/'+day);
    await fetchEntries();
    feedback.value='已删除该日笔记，打卡保留。';
  }catch{feedback.value='删除或刷新未确认，请重新读取。'}
  finally{saving.value=false}
}
onMounted(()=>{if(remote)void readEntries()});
const draft=ref(!remote && personal.data.days[today] ? {...personal.data.days[today]} : {date:today,tasks:[] as string[],product:'',experience:'',oil:'',done:false});
const feedback=ref('');
const completed=computed(()=>Object.values(personal.data.days).filter(d=>d.done).sort((a,b)=>a.date.localeCompare(b.date)));
const week=computed(()=>completed.value.slice(-7));
const saving=ref(false);
async function saveDay() {
  if (saving.value || !props.saveCheckin) return;
  if(remote){
    if(!loaded.value)return;
    saving.value=true;
    let checked=!!props.checked;
    try{
      const data=await request<{today:string}>("GET",path);
      if(data.today!==serverDay.value){feedback.value="日期已变化，请刷新页面后再记录。";return}
      checked=await props.saveCheckin();
      if(!checked){feedback.value='打卡未确认，请刷新核对。';return}
      const {product,experience,oil}=draft.value;
      if(washed.value!==null||product.trim()||experience.trim()||oil||entries.value.some(e=>e.day===serverDay.value)){
        await request("PUT",path,{body:{day:serverDay.value,washed:washed.value,product,experience,oil}});
        await fetchEntries();
        feedback.value='养护笔记已同步至账户。';
      }else feedback.value='已打卡，未填写笔记。';
    }catch{feedback.value=checked?'打卡已记录，笔记同步未确认，请重试。':'无法确认服务端状态，请刷新后重试。'}
    finally{saving.value=false}
    return;
  }
  if (todayKey()!==today) { feedback.value='日期已变化，请刷新后填写今天的记录。';return; }
  saving.value=true;
  try {
    if (!await props.saveCheckin()) { feedback.value='打卡未完成，请重试。'; return; }
    personal.data.days[today]={...draft.value,date:today,done:true,tasks:[...(props.tasks ?? [])]};
    feedback.value=personal.consent && !storageState.failed ? '已保存今天的记录。更新不会重复发放蜜豆。' : '已打卡。产品与自评仅保留在当前页面会话中。';
  } finally { saving.value=false; }
}
const download=()=>{ const blob=new Blob([JSON.stringify({version:1,personalCare:personal.data},null,2)],{type:'application/json'}); const url=URL.createObjectURL(blob); const a=document.createElement('a'); a.href=url;a.download='hairbee-personal-care.json';a.click();URL.revokeObjectURL(url);feedback.value='已导出个人养护数据。'; };
const clear=()=>{if(window.confirm('清除本机个人养护数据和保存授权？此操作不可撤销。')) {clearPersonal(); draft.value={date:today,tasks:[],product:'',experience:'',oil:'',done:false};feedback.value='已清除本模块的本机记录。';}};
const search=computed(()=>props.query?.trim() || '');
watch(()=>props.mode,()=>{feedback.value='';});
</script>
<template>
<section class="personal" :aria-label="mode === 'care' ? '个人养护日历' : mode === 'profile' ? '个人数字档案' : '个人成分记录'">
  <template v-if="mode === 'care'">
    <span class="eyebrow">YOUR RITUAL · 21 DAYS</span><h2>今天的养护记录</h2>
    <template v-if="remote">
      <p>产品和自评选填，保存到本人账户，可单独删除。以北京时间为准。自评仅记录个人感受。</p>
      <button v-if="!loaded && !saving" class="quiet" @click="readEntries()">重试读取笔记</button>
      <label>今天洗发了吗<select v-model="washed"><option :value="null">暂不填写</option><option :value="true">已洗发</option><option :value="false">未洗发</option></select></label>
    </template>
    <p v-else>打卡日期和任务用于计算进度。产品与自评可选，{{ personal.consent ? '已授权保存在此浏览器。' : '仅在当前会话保留，可在个人中心授权保存。' }}</p>
    <fieldset :disabled="remote && (!loaded || saving)"><label>使用的洗护产品<input v-model="draft.product" maxlength="100" placeholder="自行填写产品名称"></label>
    <label>洗后体验<textarea v-model="draft.experience" maxlength="300" placeholder="例如清爽、干涩或其他感受"></textarea></label>
    <label>自评出油时间<select v-model="draft.oil"><option value="">暂不填写</option><option>半天以内</option><option>约一天</option><option>约两天</option><option>三天或更久</option></select></label>
    <button class="action" :disabled="saving" @click="saveDay">{{ saving ? "记录中…" : checked ? '更新今天的记录' : '完成并记录今天' }}</button>
    </fieldset>
    <h3>最近自评与复测</h3>
    <div v-if="remote" style="overflow-wrap:anywhere">
      <p v-if="loaded&&!entries.length">还没有养护笔记</p>
      <details v-for="e in entries" :key="e.day">
        <summary>{{e.day}} · {{e.washed===null?'未填写':e.washed?'已洗发':'未洗发'}}</summary>
        <p>产品 · {{e.product||'未填写'}}<br>体验 · {{e.experience||'未填写'}}<br>出油时间 · {{e.oil||'未填写'}}</p>
        <button class="quiet" :disabled="saving" @click="removeEntry(e.day)">删除本条笔记</button>
      </details>
      <button v-if="more" class="quiet" :disabled="saving" @click="readEntries(page+1)">更早的记录</button>
    </div>
    <p v-else-if="week.length">最近 {{ week.length }} 次记录：{{ week.map(d=>d.date).join('、') }}。</p><p v-else>填写后可以在这里查看最近的自评日期。</p><p>建议在完成 21 天后考虑复测；此处为页面提醒，不会发送通知。</p><button class="quiet" @click="router.push('/detect/photo')">前往检测 →</button>
  </template>
  <template v-else-if="mode === 'profile'">
    <span class="eyebrow">YOUR PERSONAL SPACE</span><h2>你的发质数字档案</h2><p>自评和偏好默认只在当前会话保留。报告、商品收藏和打卡进度请在隐私与授权中管理。</p>
    <label class="consent"><input v-model="personal.consent" type="checkbox"> 同意将以下个人养护记录保存在此浏览器。包括产品、自评、偏好与成分笔记。取消后删除这些笔记的本地副本，打卡日期与任务另行保存。</label>
    <div class="links"><button @click="router.push('/history')">最近检测与历史报告 →</button><button @click="router.push('/checkin')">21 天养护日历 →</button><button @click="router.push('/advisor')">顾问对话 →</button><button @click="router.push('/ingredients')">成分查询 →</button></div>
    <h3>我的偏好</h3><label>洗护偏好<textarea v-model="personal.data.preferences" maxlength="300" placeholder="按需填写"></textarea></label><label>预算记录<input v-model="personal.data.budget" maxlength="100" placeholder="按需填写"></label><label>避用成分<textarea v-model="personal.data.avoid" maxlength="300" placeholder="按需填写；不代表医学诊断"></textarea></label>
    <h3>自评与使用记录</h3><p v-if="completed.length">{{ completed.length }} 天有笔记。{{ completed.filter(d=>d.product).map(d=>`${d.date}：${d.product}`).join('；') || '暂未填写产品。' }}</p><p v-else>暂无养护记录，完成每日记录后可在此查看。</p><details v-if="completed.length"><summary>查看每天的任务与洗后体验</summary><p v-for="d in [...completed].reverse()" :key="d.date"><strong>{{ d.date }}</strong> · {{ d.tasks.join('、') || '未勾选任务' }} · {{ d.experience || '未填写体验' }}</p></details><p v-if="completed.some(d=>d.oil)">出油时间自评：{{ completed.filter(d=>d.oil).map(d=>`${d.date} ${d.oil}`).join('；') }}</p><p v-else>暂无足够的出油时间自评。</p>
    <div class="links"><button @click="download">导出养护笔记 ↓</button><button @click="clear">清除本机养护笔记</button></div><p>导出和清除仅覆盖此处的养护笔记，不包含打卡日期、任务、账户、报告、对话和服务器数据。</p>
  </template>
  <template v-else>
    <span class="eyebrow">YOUR INGREDIENT NOTES</span><h2>我的成分记录</h2><p>输入需要避用的成分；下方资料来自现有成分库，演示商品不代表真实配方。</p><label>避用成分<textarea v-model="personal.data.avoid" maxlength="300" placeholder="自行填写，例如过敏时需避用的成分"></textarea></label><button class="quiet" :disabled="!search" @click="personal.data.searchHistory=[search, ...personal.data.searchHistory.filter(x=>x!==search)].slice(0,10)">保存当前搜索词 {{ search }}</button><p>{{ personal.data.searchHistory.length ? personal.data.searchHistory.join(' · ') : '暂无搜索记录' }}</p><p>收藏成分：{{ personal.data.favoriteIngredients.join(" · ") || "暂无收藏，请在下方成分详情中收藏。" }}</p><p>保存偏好：{{ personal.consent ? '已授权本机保存' : '仅本次会话，前往个人中心授权本机保存' }}。</p>
  </template><p v-if="storageState.failed" role="alert">浏览器存储不可用，未能更新本地副本。</p><p v-else-if="feedback" role="status">{{ feedback }}</p>
</section>
</template>
<style scoped>
.personal{margin:20px 18px;padding:clamp(20px,4vw,40px);background:#faf9f6;color:#352a24;border:1px solid #e2d6c6;border-radius:6px;line-height:1.7}.eyebrow{font-size:11px;letter-spacing:.16em;color:#86591f}.personal h2{font:normal clamp(26px,4vw,40px)/1.3 var(--bee-display);margin:10px 0}.personal h3{font:normal 21px var(--bee-display);margin:24px 0 8px}.personal p{font-size:14px;color:#71635a;margin:8px 0 14px}.personal label{display:block;font-size:14px;margin:12px 0}.personal input:not([type=checkbox]),.personal textarea,.personal select{display:block;width:100%;padding:10px;margin-top:5px;border:1px solid #d7c9b8;background:white;border-radius:4px;color:#352a24}.personal textarea{min-height:70px;resize:vertical}.personal fieldset{border:0;padding:0}.personal fieldset label{display:inline-block;margin-right:20px}.personal button{cursor:pointer}.action{background:#352a24;color:white;padding:12px 22px;border:0}.quiet,.links button{border:0;border-bottom:1px solid #c99443;background:transparent;color:#352a24;padding:10px 0;text-align:left}.links{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 24px}.consent{padding:12px;background:#f5ede1}.consent input{margin-right:8px}@media(max-width:480px){.links{grid-template-columns:1fr}.personal{margin:16px 12px;padding:20px}}
</style>
