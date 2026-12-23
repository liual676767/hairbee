<script setup lang="ts">
import { onLaunch, onShow } from "@dcloudio/uni-app";
import { syncRoute } from "@/router";

onLaunch(() => syncRoute());
onShow(() => syncRoute());
</script>

<style>
@import "./styles/global.css";
@import "./styles/editorial.css";
</style>
