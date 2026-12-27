<script setup lang="ts">
import {ref,onMounted} from "vue";
import {request} from "@/services/http";
import {clearSession} from "@/services/session";
type Task={id:string,state:string,created_at:string,photos:{id:string}[]}
const emit=defineEmits(["saved","logout"])
const name=ref(""), message=ref(""), password=ref(""), tasks=ref<Task[]>([]),busy=ref(false)
const root="/user-center"
async function refresh(){
  tasks.value=(await request<{items:Task[]}>("GET",root+"/analyses")).items
}
async function run(action:()=>Promise<unknown>,success:string){
  if(busy.value)return
  busy.value=true
  message.value=""
  try {await action(); message.value=success}
  catch(e){message.value=e instanceof Error?e.message:"请求失败"}
  finally{busy.value=false}
}
onMounted(()=>run(refresh,""))
function save(){
  run(async()=>{await request("PATCH",root+"/profile",{body:{nickname:name.value.trim()}});emit("saved")},"昵称已更新")
}
function revoke(){
  if(confirm("撤回敏感信息处理授权？已存记录不会自动删除。"))run(()=>request("PUT",root+"/privacy/consents/sensitive_personal_info",{body:{granted:false}}),"已撤回授权")
}
function remove(t:Task,id:string){
  if(confirm("永久删除所选照片？分析结果单独保留。"))run(async()=>{
    await request("DELETE",root+"/analyses/"+t.id+"/photos/"+id)
    await refresh()
  },"照片已删除")
}
function erase(){
  if(confirm("确认永久注销并删除账户数据？无法恢复。"))run(async()=>{
    await request("POST",root+"/account/delete",{body:{password:password.value,confirmation:"确认注销"}})
    clearSession();location.replace("#/home");location.reload()
  },"")
}
async function download(){
 const pages=[]
 for(let page=1;page<=100;page++){
   const part=await request<{has_more:boolean}>("GET",root+"/privacy/export",{query:{page}})
   pages.push(part)
   if(!part.has_more)break
   if(page===100)throw Error("数据量超过单次导出范围")
 }
 const link=document.createElement("a")
 link.href=URL.createObjectURL(new Blob([JSON.stringify(pages)],{type:"application/json"}))
 link.download="HairBee-account.json";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000)
}
</script>
<template>
<section class="page-pad profile-sec controls">
 <h2>账户与隐私</h2>
 <input aria-label="新昵称" placeholder="新昵称" maxlength="24" v-model="name"/>
 <button :disabled="!name.trim()||busy" @click="save">保存昵称</button>
 <button @click="emit('logout')">退出登录</button>
 <p role="status">{{message}}</p>
 <details><summary>检测记录与照片 · 最近 20 次</summary>
 <p v-if="!tasks.length">暂无记录</p>
 <div v-for="t in tasks" :key="t.id">{{t.created_at?.slice(0,10)}} · {{t.state}}
 <router-link v-if="t.state.startsWith('completed')" :to="{path:'/report',query:{id:'analysis:'+t.id}}">查看报告</router-link>
 <button v-for="(p,i) in t.photos" :key="p.id" @click="remove(t,p.id)">删除照片 {{i+1}}</button></div>
 </details>
 <details><summary>管理授权与账户数据</summary>
 <p>新照片上传 24 小时后开始清理，运行中的任务结束后重试。导出包含个人资料、授权、养护和报告等记录，请妥善保管。</p>
 <button @click="revoke">撤回分析授权</button><button @click="run(download,'已生成导出文件')">导出账户记录</button>
 <input type="password" placeholder="注销时输入当前密码" v-model="password"/>
 <button :disabled="!password||busy" @click="erase">注销账户</button>
 </details>
</section>
</template>
<style scoped>
.controls{line-height:1.8;overflow-wrap:anywhere}
button,input,summary{border-radius:16px;background:#fff6df;color:#573c22;padding:10px 14px;margin:5px 4px 5px 0;border:1px solid #e7d6b9;max-width:100%}
input{background:white;width:145px}summary,button{cursor:pointer}button:disabled{opacity:.55}
</style>
