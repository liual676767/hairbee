import { reactive, watch } from 'vue';
const key = 'hairbee:personal-care:v1';
type Day = { date:string; tasks:string[]; product:string; experience:string; oil:string; done:boolean };
type Data = { days:Record<string,Day>; preferences:string; budget:string; avoid:string; favoriteIngredients:string[]; searchHistory:string[] };
const empty = ():Data => ({ days:{}, preferences:'', budget:'', avoid:'', favoriteIngredients:[], searchHistory:[] });
let initial = empty();
let consent = false;
try { const saved = JSON.parse(localStorage.getItem(key) || 'null'); if (saved?.consent && saved.data) { initial = { ...empty(), ...saved.data }; consent = true; } } catch { /* invalid local data */ }
export const personal = reactive({ consent, data: initial });
watch(personal, () => { try { if (personal.consent) localStorage.setItem(key, JSON.stringify({ consent:true, data:personal.data })); else localStorage.removeItem(key); } catch { /* storage unavailable */ } }, {deep:true, flush:'sync'});
export function clearPersonal() { personal.data = empty(); personal.consent = false; localStorage.removeItem(key); }
export function todayKey() { const d=new Date(); return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`; }
