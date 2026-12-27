<script setup lang="ts">
import {ref,onMounted,watch} from "vue"
import {request} from "@/services/http"
type Plan = {id:string,title:string,status:string,completed_days:number,today_task?:{title:string,description:string}}
const props=defineProps<{checked:boolean}>()
const goals={oil_control:"清爽控油",anti_dandruff:"头屑护理",repair_damage:"染烫修护",scalp_soothing:"温和舒缓"}
const goal=ref<keyof typeof goals>("oil_control")
const current=ref<Plan>(),busy=ref(false),error=ref("")
const path="/user-center/plans"
async function sync(change=false){
 if(busy.value)return
 busy.value=true;error.value=""
 try{
  if(change){
   const plan=current.value
   if(plan) await request("PATCH",path+"/"+plan.id,{body:{status:plan.status==="active"?"paused":"active"}})
   else await request("POST",path,{body:{title:goals[goal.value],goal:goal.value}})
  }
  const result=await request<{active_plan:Plan|null,history:Plan[]}>("GET",path)
  current.value=result.active_plan??result.history.find(x=>x.status==="paused")
 }catch(e){error.value=e instanceof Error?e.message:"计划读取失败"}
 finally{busy.value=false}
}
watch(()=>props.checked,()=>sync())
onMounted(()=>sync())
</script>
<template>
<section class="page-pad checkin-sec">
 <h2>我的 21 天养护计划</h2>
 <p v-if="error" role="alert">{{error}} <button @click="sync()">重新读取</button></p>
 <template v-else>
 <div v-if="current">
 <p>{{current.title}} · 已完成 {{current.completed_days}} 天</p>
 <p v-if="current.today_task">{{current.today_task.title}} · {{current.today_task.description}}</p>
 <small>暂停期间原定结束日期不变。</small>
 </div>
 <select v-else v-model="goal" aria-label="选择护理目标"><option v-for="(label,key) in goals" :key="key" :value="key">{{label}}</option></select>
 <button :disabled="busy" @click="sync(true)">{{current?(current.status==='active'?'暂停计划':'恢复计划'):'确认创建计划'}}</button>
 </template>
</section>
</template>
<style scoped>
p{line-height:1.7;margin:.6rem 0}button,select{border:1px solid #e3c78c;background:#fff3d8;padding:10px 14px;border-radius:18px;color:#51381c;margin:10px 8px 0 0}
</style>
