import { onShow } from "@dcloudio/uni-app";

import { isRemoteMode, remoteAuth } from "@/services";

/**
 * remote 模式：从个人中心登录 / 退出后切回其它 tab 页时重新拉取数据。
 * tabBar 页面用 switchTab 切换不会重新挂载，所以需要监听登录态变化主动刷新；
 * mock 模式下不注册任何监听，行为与之前完全一致。
 */
export const useRemoteAuthWatch = (reload: () => void | Promise<void>): void => {
  if (!isRemoteMode) return;
  let last = remoteAuth.isLoggedIn();
  onShow(() => {
    const now = remoteAuth.isLoggedIn();
    if (now !== last) {
      last = now;
      void reload();
    }
  });
};
