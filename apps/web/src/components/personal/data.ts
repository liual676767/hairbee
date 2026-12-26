import { reactive, watch } from 'vue';
import {getStoredUser} from "@/services/session";
import {dateKey} from "@/domain/recommendation";
import {store} from "@/store";
const remote = import.meta.env.VITE_API_MODE === 'remote';
export const key = 'hairbee:personal-care:v1' + (remote ? ':' + (getStoredUser()?.id || 'guest') : '');
type Day = { date:string; tasks:string[]; product:string; experience:string; oil:string; done:boolean };
type Data = { days:Record<string,Day>; preferences:string; budget:string; avoid:string; favoriteIngredients:string[]; searchHistory:string[] };
const empty = ():Data => ({ days:{}, preferences:'', budget:'', avoid:'', favoriteIngredients:[], searchHistory:[] });
let initial = empty();
let consent = false;
try {
  const saved = JSON.parse(localStorage.getItem(key) || 'null');
  if (saved?.consent && saved.data && typeof saved.data.days === 'object' && saved.data.days) {
    initial = { ...empty(), ...saved.data };
    initial.days=Object.fromEntries(Object.entries(initial.days).filter(([day,d])=>d?.date===day && Array.isArray(d.tasks)));
    if(!Array.isArray(initial.favoriteIngredients)) initial.favoriteIngredients=[];
    if(!Array.isArray(initial.searchHistory)) initial.searchHistory=[];
    consent = true;
  }
} catch { /* New session if storage is unavailable. */ }
if (!remote) {
  const dates = Object.values(initial.days).filter(d => d?.done && /^\d{4}-\d{2}-\d{2}$/.test(d.date)).map(d => d.date);
  store.checkins = [...new Set([...store.checkins, ...dates])].sort();
}
export const personal = reactive({ consent, data: initial });
export const storageState = reactive({ failed:false });
watch(personal, () => {
  try {
    if (personal.consent) localStorage.setItem(key, JSON.stringify({consent:true,data:personal.data}));
    else localStorage.removeItem(key);
    storageState.failed = false;
  } catch { storageState.failed = true; }
}, {deep:true,flush:'sync'});
export function clearPersonal() {
  personal.consent = false;
  personal.data = empty();
}
export const todayKey = () => dateKey(new Date());
