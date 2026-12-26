<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { personal, todayKey, clearPersonal } from './data';
import { useRouter } from 'vue-router';
const props = defineProps<{mode:'care'|'profile'|'ingredients'}>();
const router=useRouter();
const today=todayKey();
const draft=ref(personal.data.days[today] ?? {date:today,tasks:[] as string[],product:'',experience:'',oil:'',done:false});
const feedback=ref('');
const completed=computed(()=>Object.values(personal.data.days).filter(d=>d.done).sort((a,b)=>a.date.localeCompare(b.date)));
const week=computed(()=>completed.value.slice(-7));
const saveDay=()=>{ personal.data.days[today]={...draft.value,date:today,done:true,tasks:[...draft.value.tasks]}; feedback.value='今天的记录已保存；再次保存会更新同一天。'+(personal.consent?'':'当前仅在本次页面会话中保留。'); };
const download=()=>{ const blob=new Blob([JSON.stringify({version:1,personalCare:personal.data},null,2)],{type:'application/json'}); const url=URL.createObjectURL(blob); const a=document.createElement('a'); a.href=url;a.download='hairbee-personal-care.json';a.click();URL.revokeObjectURL(url);feedback.value='已导出个人养护数据。'; };
const clear=()=>{if(window.confirm('清除本机个人养护数据和保存授权？此操作不可撤销。')) {clearPersonal(); draft.value={date:today,tasks:[],product:'',experience:'',oil:'',done:false};feedback.value='已清除本模块的本机记录。';}};
const search=ref('');
watch(()=>props.mode,()=>{feedback.value='';});
</script>
<template>
<section class="personal" :aria-label="mode === 'care' ? '个人养护日历' : mode === 'profile' ? '个人数字档案' : '个人成分记录'">
  <template v-if="mode === 'care'">
    <span class="eyebrow">YOUR RITUAL · 21 DAYS</span><h2>每一天，慢慢了解自己</h2>
    <p>从今天开始记录。蜂巢按已完成的不同日期点亮，记录仅为个人自评。</p>
    <div class="honeycomb" role="img" :aria-label="`已完成 ${Math.min(completed.length,21)} 天，共 21 天`"><span v-for="n in 21" :key="n" :class="{lit:n<=completed.length}">{{ n }}</span></div>
    <h3>今天的养护记录</h3><p>建议：根据自身感受选择温和清洁，若出现明显不适请咨询专业人士。</p>
    <fieldset><legend>今天完成了什么？</legend><label v-for="task in ['温和清洁','头皮放松','规律休息']" :key="task"><input v-model="draft.tasks" type="checkbox" :value="task"> {{ task }}</label></fieldset>
    <label>使用的洗护产品<input v-model="draft.product" maxlength="100" placeholder="自行填写产品名称"></label>
    <label>洗后体验<textarea v-model="draft.experience" maxlength="300" placeholder="例如清爽、干涩或其他感受"></textarea></label>
    <label>自评出油时间<select v-model="draft.oil"><option value="">暂不填写</option><option>半天以内</option><option>约一天</option><option>约两天</option><option>三天或更久</option></select></label>
    <button class="action" @click="saveDay">{{ personal.data.days[today]?.done ? '更新今天的记录' : '完成并记录今天' }}</button>
    <h3>最近记录与复测</h3><p v-if="week.length">最近 {{ week.length }} 次完成：{{ week.map(d=>d.date).join('、') }}。</p><p v-else>还没有完成记录。完成后这里会显示最近记录。</p><p>建议在完成 21 天后考虑复测；此处为页面提醒，不会发送通知。</p><button class="quiet" @click="router.push('/detect/photo')">前往检测 →</button>
  </template>
  <template v-else-if="mode === 'profile'">
    <span class="eyebrow">YOUR PERSONAL SPACE</span><h2>你的发质数字档案</h2><p>个人记录由你决定是否保存在这台设备。报告、收藏与对话仍由原有功能管理，演示数据以页面标识为准。</p>
    <label class="consent"><input v-model="personal.consent" type="checkbox"> 同意将以下个人养护记录保存在此浏览器；取消后删除本模块的本地副本。</label>
    <div class="links"><button @click="router.push('/history')">最近检测与历史报告 →</button><button @click="router.push('/checkin')">21 天养护日历 →</button><button @click="router.push('/advisor')">顾问对话 →</button><button @click="router.push('/ingredients')">成分查询 →</button></div>
    <h3>我的偏好</h3><label>洗护偏好<textarea v-model="personal.data.preferences" maxlength="300" placeholder="按需填写"></textarea></label><label>预算记录<input v-model="personal.data.budget" maxlength="100" placeholder="按需填写"></label><label>避用成分<textarea v-model="personal.data.avoid" maxlength="300" placeholder="按需填写；不代表医学诊断"></textarea></label>
    <h3>自评与使用记录</h3><p v-if="completed.length">{{ completed.length }} 天已完成。{{ completed.filter(d=>d.product).map(d=>`${d.date}：${d.product}`).join('；') || '暂未填写产品。' }}</p><p v-else>暂无养护记录，完成每日记录后可在此查看。</p><p v-if="completed.some(d=>d.oil)">出油时间自评：{{ completed.filter(d=>d.oil).map(d=>`${d.date} ${d.oil}`).join('；') }}</p><p v-else>暂无足够的出油时间自评。</p>
    <div class="links"><button @click="download">导出本模块数据 ↓</button><button @click="clear">清除本模块本地数据</button></div><p>导出和清除仅覆盖此处的个人养护记录，不包含原有账户、报告、对话和服务器数据。</p>
  </template>
  <template v-else>
    <span class="eyebrow">YOUR INGREDIENT NOTES</span><h2>我的成分记录</h2><p>输入需要避用的成分；下方资料来自现有成分库，演示商品不代表真实配方。</p><label>避用成分<textarea v-model="personal.data.avoid" maxlength="300" placeholder="自行填写，例如过敏时需避用的成分"></textarea></label><label>搜索记录（手动保存）<input v-model="search" placeholder="输入中文或英文名称"></label><button class="quiet" @click="search.trim() && (personal.data.searchHistory = [search.trim(), ...personal.data.searchHistory.filter(x => x !== search.trim())].slice(0,10)); search=''">保存搜索词</button><p>{{ personal.data.searchHistory.length ? personal.data.searchHistory.join(' · ') : '暂无搜索记录' }}</p><p>收藏成分：{{ personal.data.favoriteIngredients.join(" · ") || "暂无收藏，请在下方成分详情中收藏。" }}</p><p>保存偏好：{{ personal.consent ? '已授权本机保存' : '仅本次会话，前往个人中心授权本机保存' }}。</p>
  </template><p v-if="feedback" role="status">{{ feedback }}</p>
</section>
</template>
<style scoped>
.personal{margin:20px 18px;padding:clamp(20px,4vw,40px);background:#faf9f6;color:#352a24;border:1px solid #e2d6c6;border-radius:6px;line-height:1.7}.eyebrow{font-size:11px;letter-spacing:.16em;color:#86591f}.personal h2{font:normal clamp(26px,4vw,40px)/1.3 var(--bee-display);margin:10px 0}.personal h3{font:normal 21px var(--bee-display);margin:24px 0 8px}.personal p{font-size:14px;color:#71635a;margin:8px 0 14px}.personal label{display:block;font-size:14px;margin:12px 0}.personal input:not([type=checkbox]),.personal textarea,.personal select{display:block;width:100%;padding:10px;margin-top:5px;border:1px solid #d7c9b8;background:white;border-radius:4px;color:#352a24}.personal textarea{min-height:70px;resize:vertical}.personal fieldset{border:0;padding:0}.personal fieldset label{display:inline-block;margin-right:20px}.personal button{cursor:pointer}.action{background:#352a24;color:white;padding:12px 22px;border:0}.quiet,.links button{border:0;border-bottom:1px solid #c99443;background:transparent;color:#352a24;padding:10px 0;text-align:left}.links{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 24px}.honeycomb{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:5px;max-width:480px;margin:24px 0}.honeycomb span{aspect-ratio:1.12;display:grid;place-items:center;clip-path:polygon(25% 4%,75% 4%,100% 50%,75% 96%,25% 96%,0 50%);background:#e8dfd3;color:#71635a;font-size:12px;transition:background .7s}.honeycomb .lit{background:#c99443;color:#fff}.consent{padding:12px;background:#f5ede1}.consent input{margin-right:8px}@media(max-width:480px){.links{grid-template-columns:1fr}.personal{margin:16px 12px;padding:20px}}@media(prefers-reduced-motion:reduce){.honeycomb span{transition:none}}
</style>
