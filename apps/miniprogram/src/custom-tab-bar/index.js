Component({
  data: { active: "home" },
  lifetimes: {
    attached() {
      this.syncActive();
    },
  },
  pageLifetimes: {
    show() {
      this.syncActive();
    },
  },
  methods: {
    syncActive() {
      const pages = getCurrentPages();
      const route = pages.length ? "/" + pages[pages.length - 1].route : "/pages/home/index";
      let active = "home";
      if (route.indexOf("pages/products/") >= 0 || route.indexOf("pages/product-detail/") >= 0) active = "products";
      else if (route.indexOf("pages/report/") >= 0 || route.indexOf("pages/history/") >= 0) active = "report";
      else if (route.indexOf("pages/profile/") >= 0) active = "profile";
      if (this.data.active !== active) this.setData({ active });
    },
    goTab(e) {
      const { key, url } = e.currentTarget.dataset;
      if (this.data.active === key) return;
      wx.switchTab({ url });
    },
    goScan() {
      wx.navigateTo({ url: "/pages/detect/photo" });
    },
  },
});
