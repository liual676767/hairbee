<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import PageHeader from "@/components/PageHeader.vue";
import SheetModal from "@/components/SheetModal.vue";
import { setPhoto, store } from "@/store";
import { toast } from "@/composables/useToast";

const router = useRouter();

const consent = ref(false);
const shake = ref(false);
const privacyOpen = ref(false);

const photo = computed(() => store.photo);
const hasPhoto = computed(() => Boolean(photo.value));

const triggerCamera = () => choosePhoto(["camera"]);
const triggerGallery = () => choosePhoto(["album"]);

const choosePhoto = (sourceType: string[]) => {
  uni.chooseMedia({
    count: 1,
    mediaType: ["image"],
    sourceType: sourceType as any,
    success: (res) => {
      const file = res.tempFiles[0];
      if (!file) return;
      const sizeKB = Math.round(file.size / 1024);
      const ext = file.tempFilePath.split(".").pop()?.toLowerCase() || "jpg";
      try {
        const data = uni.getFileSystemManager().readFileSync(file.tempFilePath, "base64");
        setPhoto({
          name: `photo.${ext}`,
          dataUrl: `data:image/${ext === "png" ? "png" : "jpeg"};base64,${data}`,
          isSample: false,
          quality: sizeKB > 120 ? "good" : "fair",
          qualityLabel: sizeKB > 120 ? "图像清晰 · 可用于辅助分析" : "图片偏小 · 将结合问卷综合判断",
          sizeKB,
        });
        toast("照片已载入，仅保存在本机内存", "success");
      } catch {
        setPhoto({
          name: "photo.jpg",
          dataUrl: file.tempFilePath,
          isSample: false,
          quality: "good",
          qualityLabel: "图像清晰 · 可用于辅助分析",
          sizeKB,
        });
        toast("照片已载入，仅保存在本机内存", "success");
      }
    },
    fail: () => {},
  });
};

const useSample = () => {
  setPhoto({
    name: "sample-scalp.png",
    dataUrl: "",
    isSample: true,
    quality: "good",
    qualityLabel: "示例图 · 清晰度 86%",
    sizeKB: 842,
  });
  toast("已使用示例照片，可以继续下一步", "success");
};

const removePhoto = () => {
  setPhoto(null);
  toast("已移除照片，可重新拍摄或从相册选择");
};

const next = () => {
  if (!hasPhoto.value) {
    toast("请先拍照 / 选择照片，或跳过照片仅做问卷", "warn");
    return;
  }
  if (!consent.value) {
    shake.value = true;
    setTimeout(() => (shake.value = false), 500);
    toast("请先勾选照片使用说明", "warn");
    return;
  }
  router.push("/detect/quiz");
};

const skip = () => {
  setPhoto(null);
  router.push("/detect/quiz?from=skip");
};

const guideTips = [
  { icon: "sun", title: "光线", text: "自然光或明亮室内光，避免逆光与顶光阴影。" },
  { icon: "user-round", title: "角度", text: "低头 45°，露出头顶分缝与发根 3–5cm。" },
  { icon: "wind", title: "状态", text: "洗后 12 小时左右，不喷造型产品、不戴帽子。" },
];
</script>

<template>
  <view class="page photo">
    <PageHeader title="拍照检测" eyebrow="Step 01 · Scalp Photo" fallback="/home" />

    <view class="steps page-pad">
      <view class="step is-active"><text>1</text><text>拍照</text></view>
      <text></text>
      <view class="step"><text>2</text><text>问卷</text></view>
      <text></text>
      <view class="step"><text>3</text><text>报告</text></view>
    </view>

    <view class="photo-intro page-pad">
      <text class="eyebrow">Let your scalp speak</text>
      <view class="display">让头皮，先说话。</view>
      <view>一张清晰的头顶分缝照，能帮小蜜多读懂一部分头皮信号。不拍也没关系，问卷同样可以生成报告。</view>
    </view>

    <!-- 取景框 -->
    <view class="page-pad">
      <view class="frame" :class="{ 'frame--filled': hasPhoto, 'frame--sample': photo?.isSample }">
        <template v-if="photo && !photo.isSample">
          <image class="frame__img" :src="photo.dataUrl" mode="aspectFill" />
        </template>
        <template v-else>
          <!-- 头皮分缝示意插画（空状态 / 示例照片共用） -->
          <image class="frame__art" src="/static/assets/sample-scalp.png" mode="aspectFit" />

          <view class="frame__overlay">
            <text class="corner corner--tl"></text>
            <text class="corner corner--tr"></text>
            <text class="corner corner--bl"></text>
            <text class="corner corner--br"></text>
            <text v-if="!hasPhoto" class="frame__hint">
              <HbIcon name="sparkles" :size="13"   />
              将分缝对准取景框中央
            </text>
            <text v-else class="frame__hint frame__hint--ok">示例照片 · 仅供演示流程</text>
          </view>
        </template>

        <view v-if="hasPhoto" class="frame__scan"></view>

        <view v-if="hasPhoto && photo" class="frame__meta">
          <text class="frame__quality"><HbIcon name="check" :size="11" color="sage" /> {{ photo.qualityLabel }}</text>
          <view class="frame__remove" @tap="removePhoto">重选</view>
        </view>
      </view>
      <input ref="galleryInput" class="sr-only" type="file" accept="image/*" @change="onFileChange" />
    </view>

    <!-- 同意授权 -->
    <view class="page-pad">
      <view class="consent" :class="{ 'is-shake': shake }" @tap="consent = !consent">
        <text class="consent__box" :class="{ 'is-on': consent }">
          <HbIcon name="check" v-if="consent" :size="13" color="cream" />
        </text>
        <view>
          我同意将照片仅用于本次 AI 发质分析，原图 <text>30 天内自动删除</text>，可随时撤回授权。
          <view class="consent__link" @tap.stop="privacyOpen = true">查看说明</view>
        </view>
      </view>
    </view>

    <!-- 操作 -->
    <view class="photo-actions page-pad">
      <view class="btn btn--dark photo-actions__main" @tap="triggerCamera">
        <HbIcon name="camera" :size="18" color="cream" />
        {{ hasPhoto ? "重新拍照" : "拍照" }}
      </view>
      <view class="btn btn--ghost" @tap="triggerGallery">
        <HbIcon name="image-icon" :size="17"   />
        从相册选
      </view>
    </view>

    <view class="photo-secondary page-pad">
      <view class="photo-textbtn" @tap="useSample">
        <HbIcon name="sparkles" :size="13"   />
        使用示例照片体验
      </view>
      <text></text>
      <view class="photo-textbtn photo-textbtn--skip" @tap="skip">跳过照片，仅做问卷</view>
    </view>

    <!-- 下一步 -->
    <view class="photo-next page-pad">
      <view class="btn btn--primary btn--block btn--lg" @tap="next">
        下一步 · 回答 8 道小题
        <text class="photo-next__arrow">→</text>
      </view>
      <view><HbIcon name="shield-check" :size="12"   /> 照片分析为辅助参考，不用于疾病诊断</view>
    </view>

    <!-- 拍摄提示 -->
    <view class="page-pad tips">
      <view class="tips__head">
        <text class="eyebrow">Shooting guide</text>
        <text class="tips__secure"><HbIcon name="lock-icon" :size="12"   /> 照片仅用于本次分析</text>
      </view>
      <view class="tips__grid">
        <view v-for="tip in guideTips" :key="tip.title" class="tip">
          <text class="tip__icon"><HbIcon :name="tip.icon" :size="16" color="ink" /></text>
          <text>{{ tip.title }}</text>
          <view>{{ tip.text }}</view>
        </view>
      </view>
    </view>

    <SheetModal v-model="privacyOpen" title="照片与隐私说明" sub="你的照片，只为你这一次分析服务">
      <view class="privacy">
        <view class="privacy__item">
          <text>01 · 用途</text>
          <view>照片仅用于评估头皮可见状态（出油、可见头屑、发根密度等），与八题问卷一起生成护理建议，不用于疾病诊断。</view>
        </view>
        <view class="privacy__item">
          <text>02 · 存储与删除</text>
          <view>原始照片默认在 30 天内自动删除；报告只保留结构化结论，不包含原始照片。分析完成后，本地预览也会随页面关闭清除。</view>
        </view>
        <view class="privacy__item">
          <text>03 · 你的权利</text>
          <view>你可以随时跳过照片，仅用问卷生成报告；也可以在「个人中心 → 隐私与授权」中撤回同意或申请删除全部数据。</view>
        </view>
        <view class="privacy__item">
          <text>04 · 安全提示</text>
          <view>若头皮出现明显红斑、破损、渗液、疼痛或突然大量脱发，请直接前往医院皮肤科，不要依赖洗护建议。</view>
        </view>
      </view>
      <template #footer>
        <view class="btn btn--dark btn--block" @tap="privacyOpen = false; consent = true">我已了解并同意</view>
      </template>
    </SheetModal>
  </view>
</template>

<style scoped>
.photo {
  padding-bottom: 36px;
}

.steps {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-top: 4px;
  margin-bottom: 18px;
}

.step {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
  font-size: 11px;
  color: var(--muted);
  font-weight: 500;
  white-space: nowrap;
}

.step i {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--surface-3);
  border: 1px solid var(--line);
  font-style: normal;
  font-family: var(--font-num);
  font-size: 10px;
  color: var(--muted);
}

.step.is-active {
  color: var(--ink);
  font-weight: 700;
}

.step.is-active i {
  background: var(--espresso);
  border-color: var(--espresso);
  color: #ffe9c9;
}

.steps b {
  flex: 1;
  height: 1px;
  background: var(--line-strong);
}

.photo-intro {
  margin-bottom: 16px;
}

.photo-intro h1 {
  margin-top: 8px;
  font-size: 30px;
  line-height: 1.26;
}

.photo-intro p {
  margin-top: 9px;
  max-width: 318px;
  font-size: 12.3px;
  line-height: 1.72;
  color: var(--ink-3);

}


.frame {
  position: relative;
  height: 228px;
  border-radius: 28px;
  overflow: hidden;
  background: linear-gradient(160deg, #fff4ea 0%, #f8dccd 100%);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 26px 46px -30px rgba(130, 74, 42, 0.5);

}

.frame__art,
.frame__img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.frame__art {
  opacity: 0.94;
}

.frame--filled .frame__art {

}

.frame--sample .frame__art {
  transform: scale(1.04);
}

.frame__overlay {
  position: absolute;
  inset: 14px;
  z-index: 2;
  pointer-events: none;
}

.corner {
  position: absolute;
  width: 22px;
  height: 22px;
  border-color: rgba(255, 253, 247, 0.92);
  border-style: solid;
  border-width: 0;

}

.corner--tl {
  top: 0;
  left: 0;
  border-top-width: 2.5px;
  border-left-width: 2.5px;
  border-top-left-radius: 10px;
}

.corner--tr {
  top: 0;
  right: 0;
  border-top-width: 2.5px;
  border-right-width: 2.5px;
  border-top-right-radius: 10px;
}

.corner--bl {
  bottom: 0;
  left: 0;
  border-bottom-width: 2.5px;
  border-left-width: 2.5px;
  border-bottom-left-radius: 10px;
}

.corner--br {
  bottom: 0;
  right: 0;
  border-bottom-width: 2.5px;
  border-right-width: 2.5px;
  border-bottom-right-radius: 10px;
}

.frame__hint {
  position: absolute;
  left: 50%;
  bottom: 2px;
  transform: translateX(-50%);
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(44, 26, 17, 0.7);
  color: #fff1de;
  font-size: 10.5px;
  font-weight: 500;
  white-space: nowrap;

}

.frame__hint--ok {
  color: #ffe6bd;
}

.frame__scan {
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 42%;
  z-index: 1;
  background: linear-gradient(180deg, rgba(255, 250, 240, 0) 0%, rgba(255, 248, 235, 0.24) 72%, rgba(255, 248, 235, 0.85) 99%, rgba(255, 248, 235, 0) 100%);
  animation: scan 2.8s ease-in-out infinite;
  pointer-events: none;
}

@keyframes scan {
  0% {
    transform: translateY(-40%);
    opacity: 0;
  }
  15% {
    opacity: 0.9;
  }
  85% {
    opacity: 0.9;
  }
  100% {
    transform: translateY(250%);
    opacity: 0;
  }
}

.frame__meta {
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: 12px;
  z-index: 3;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.frame__quality {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 10px;
  border-radius: 999px;
  background: rgba(255, 251, 244, 0.9);
  color: var(--sage-deep);
  font-size: 10px;
  font-weight: 600;
  white-space: nowrap;

  box-shadow: 0 6px 14px -10px rgba(60, 30, 15, 0.4);
}

.frame__remove {
  padding: 6px 11px;
  border-radius: 999px;
  background: rgba(44, 26, 17, 0.72);
  color: #fff1de;
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;

}


.consent {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-top: 13px;
  padding: 11px 13px;
  border-radius: 16px;
  background: rgba(255, 253, 249, 0.75);
  border: 1px solid var(--line);


}

.consent.is-shake {
  animation: shake 0.4s ease;
}

@keyframes shake {
  0%,
  100% {
    transform: translateX(0);
  }
  25% {
    transform: translateX(-4px);
  }
  50% {
    transform: translateX(4px);
  }
  75% {
    transform: translateX(-2px);
  }
}

.consent__box {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  margin-top: 1px;
  border-radius: 6px;
  border: 1.5px solid var(--line-strong);
  background: var(--surface);
  color: #fff8ee;
  flex-shrink: 0;
  transition: all 0.18s ease;
}

.consent__box.is-on {
  background: var(--rose);
  border-color: var(--rose);
}

.consent p {
  flex: 1;
  font-size: 11px;
  line-height: 1.65;
  color: var(--ink-3);
}

.consent b {
  color: var(--ink);
  font-weight: 600;
}

.consent__link {
  display: inline;
  color: var(--rose-deep);
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 2px;
  white-space: nowrap;
}


.photo-actions {
  display: grid;
  grid-template-columns: minmax(0, 1.14fr) minmax(0, 0.86fr);
  gap: 10px;
  margin-top: 14px;
}

.photo-actions__main {
  min-height: 50px;
}

.photo-actions .btn {
  min-height: 50px;
  padding: 0 12px;
  gap: 6px;
  font-size: 14px;
}

.photo-secondary {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin-top: 12px;
}

.photo-secondary > span {
  width: 1px;
  height: 10px;
  background: var(--line-strong);
}

.photo-textbtn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 2px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--honey-deep);
  white-space: nowrap;
}

.photo-textbtn--skip {
  color: var(--ink-3);
  font-weight: 500;
}


.tips {
  margin-top: 22px;
}

.tips__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.tips__secure {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 10px;
  color: var(--muted);
  white-space: nowrap;
}

.tips__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.tip {
  padding: 11px 10px 12px;
  border-radius: 18px;
  background: rgba(255, 253, 249, 0.82);
  border: 1px solid var(--line);
}

.tip__icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 10px;
  background: var(--honey-soft);
  color: var(--honey-deep);
  margin-bottom: 8px;
}

.tip b {
  display: block;
  font-family: var(--font-serif);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}

.tip p {
  margin-top: 4px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--muted);

}


.photo-next {
  margin-top: 20px;
}

.photo-next .btn {
  gap: 8px;
}

.photo-next__arrow {
  display: inline-block;
  transform: translateY(-0.5px);
  font-family: var(--font-num);
  font-size: 17px;
}

.photo-next p {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  margin-top: 9px;
  font-size: 10px;
  color: var(--faint);
  white-space: nowrap;
}


.privacy {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.privacy__item {
  padding: 12px 13px;
  border-radius: 16px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.privacy__item b {
  display: block;
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  margin-bottom: 4px;
}

.privacy__item p {
  font-size: 11.8px;
  line-height: 1.72;
  color: var(--ink-3);
}
</style>

