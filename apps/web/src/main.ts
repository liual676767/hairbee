import { createApp } from "vue";
import App from "./App.vue";
import router from "./router";
import "./styles/tokens.css";
import "./styles/global.css";
import "./styles/editorial.css";

import "./styles/atelier.css";
import "./styles/system.css";

// Resolve the initial route before painting the page-specific frame.
const app = createApp(App).use(router);
void router.isReady().then(() => app.mount("#app"));
