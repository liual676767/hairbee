import { defineConfig } from "vite";
import uni from "@dcloudio/vite-plugin-uni";

export default defineConfig({
  plugins: [uni()],
  build: {
    // 小程序端无需 sourcemap，减小体积
    sourcemap: false,
  },
});
