import type { PhotoMeta } from "@/types";

// Downsample before estimating luminance and high frequency detail.
// These metrics describe the whole frame, never its subject.
export async function inspect(file: File): Promise<PhotoMeta> {
  if (!file.size || file.size > 12 * 1024 ** 2)
    throw Error("文件为空或超过 12 MB，请重新选择。");
  const bytes = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  const tag = String.fromCharCode(...bytes);
  const type = tag.startsWith("\xff\xd8\xff")
    ? "jpeg"
    : tag.startsWith("\x89PNG\r\n\x1a\n")
      ? "png"
      : /^RIFF[\s\S]{4}WEBP/.test(tag)
        ? "webp"
        : "";
  if (!type || (file.type && file.type !== "image/" + type))
    throw Error("格式不符，请选择 JPEG、PNG 或 WebP 图片。");
  const dataUrl = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(Error("读取失败，请重新选择。"));
    reader.readAsDataURL(file);
  });
  const img = new Image();
  img.src = dataUrl;
  await img.decode().catch(() => {
    throw Error("图片无法解码，请换一张。");
  });
  const { naturalWidth: w, naturalHeight: h } = img;
  const canvas = document.createElement("canvas");
  const width = (canvas.width = Math.min(256, w));
  const height = (canvas.height = Math.min(256, h));
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw Error("无法检查图片，请更换浏览器或跳过。");
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, width, height);
  ctx.drawImage(img, 0, 0, width, height);
  const { data } = ctx.getImageData(0, 0, width, height);
  const luma = new Float32Array(width * height);
  let sum = 0,
    detail = 0,
    n = 0;
  for (let i = 0; i < luma.length; i++) {
    const j = i * 4;
    sum += luma[i] =
      0.2126 * data[j] + 0.7152 * data[j + 1] + 0.0722 * data[j + 2];
  }
  for (let y = 1; y < height - 1; y++)
    for (let x = 1; x < width - 1; x++) {
      const i = y * width + x;
      detail +=
        (4 * luma[i] -
          luma[i - 1] -
          luma[i + 1] -
          luma[i - width] -
          luma[i + width]) **
        2;
      n++;
    }
  const mean = sum / luma.length;
  const low = Math.min(w, h) < 480;
  const exposure = mean < 40 ? "偏暗" : mean > 218 ? "过亮" : "曝光适中";
  const soft = detail / Math.max(1, n) < 80;
  const quality = low || soft || mean < 40 || mean > 218 ? "fair" : "good";
  const sizeKB = Math.ceil(file.size / 1024);
  const qualityLabel = [
    type.toUpperCase(),
    sizeKB + " KB",
    w + " × " + h + (low ? " 分辨率低" : ""),
    exposure,
    soft ? "可能模糊" : "细节较清晰",
  ].join(" · ");
  return {
    name: file.name,
    dataUrl,
    isSample: false,
    quality,
    qualityLabel,
    sizeKB,
  };
}
