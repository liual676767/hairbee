import type { AnalysisReport } from "@/types";
import { signals, steps, known, source, date } from "./report";
import silk from "@/assets/silk.webp";

// Only pass approved display labels to the canvas. No URL, raw summary, notes or photos.
export async function paint(
  report: AnalysisReport,
  sample: boolean,
  privateMode: boolean,
) {
  const canvas = document.createElement("canvas");
  canvas.width = 1080;
  canvas.height = 1920;
  const ctx = canvas.getContext("2d")!;
  const image = new Image();
  image.src = silk;
  await image.decode();
  ctx.fillStyle = "#faf9f6";
  ctx.fillRect(0, 0, 1080, 1920);
  function text(
    value: string,
    y: number,
    size = 34,
    x = 78,
    color = "#352a24",
    font = "Georgia,SimSun,serif",
  ) {
    ctx.fillStyle = color;
    ctx.font = size + "px " + font;
    ctx.fillText(value, x, y, 1000 - x);
  }
  const bronze = "#86591f";
  text("HairBee", 109, 66);
  text("私人洗护报告    /    HAIR CARE", 96, 28, 575, bronze);
  const height = Math.min(image.height, image.width * 0.32);
  ctx.drawImage(
    image,
    0,
    (image.height - height) / 2,
    image.width,
    height,
    78,
    158,
    924,
    296,
  );
  text(known(report) ? report.profile.shortName : "日常洗护", 575, 82);
  text((sample ? "预设示例  ·  " : "") + source(report), 642, 32, 78, bronze);
  text(
    privateMode
      ? "隐私版   /   日常洗护参考"
      : date(report.createdAt) + "   /   规则分级",
    711,
    30,
  );
  signals(report).forEach((s, i) => {
    const y = 808 + 99 * i;
    text(s.name, y, 38);
    if (privateMode) text(s.focus, y, 30, 370);
    else {
      for (let j = 0; j < 4; j++) {
        ctx.fillStyle = j <= s.rank ? "#c99443" : "#e5ded2";
        ctx.fillRect(352 + 107 * j, y - 19, 94, 8);
      }
      text(s.level, y, 34, 800);
    }
    ctx.fillStyle = "#ded5c8";
    ctx.fillRect(78, y + 34, 924, 2);
  });
  ctx.fillStyle = "#f5ede1";
  ctx.fillRect(78, 1310, 924, 394);
  text("每日护理   /   THE RITUAL", 1385, 36, 120, bronze);
  steps.forEach((s, i) =>
    text("0" + (i + 1) + "   " + s, 1455 + i * 62, 31, 120),
  );
  text("建议 3–4 周后复测，保持相似的洗后间隔。", 1790, 34);
  text("仅供洗护参考，不能作为医疗诊断。", 1858, 27, 78, bronze);
  return canvas;
}

// One JPEG XObject on an A4 page. xref offsets count binary bytes.
export async function pdf(canvas: HTMLCanvasElement) {
  const jpeg = await encode(canvas, "image/jpeg");
  const chunks: BlobPart[] = [];
  let size = 0;
  const offsets: number[] = [];
  function write(s: string) {
    chunks.push(s);
    size += s.length;
  }
  function object(n: number, s: string) {
    offsets.push(size);
    write(n + " 0 obj\n" + s + "\nendobj\n");
  }
  write("%PDF-1.4\n");
  object(1, "<< /Type /Catalog /Pages 2 0 R >>");
  object(2, "<< /Type /Pages /Kids [3 0 R] /Count 1 >>");
  object(
    3,
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /XObject << /Im 4 0 R >> >> /Contents 5 0 R >>",
  );
  offsets.push(size);
  write(
    "4 0 obj\n<< /Type /XObject /Subtype /Image /Width 1080 /Height 1920 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length " +
      jpeg.size +
      " >>\nstream\n",
  );
  chunks.push(jpeg);
  size += jpeg.size;
  write("\nendstream\nendobj\n");
  const ops = "q 450 0 0 800 72 21 cm /Im Do Q\n";
  object(5, "<< /Length " + ops.length + " >>\nstream\n" + ops + "endstream");
  const xref = size;
  write("xref\n0 6\n0000000000 65535 f \n");
  offsets.forEach((n) => write(String(n).padStart(10, "0") + " 00000 n \n"));
  write("trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n" + xref + "\n%%EOF\n");
  return new Blob(chunks, { type: "application/pdf" });
}
export function encode(canvas: HTMLCanvasElement, type = "image/png") {
  return new Promise<Blob>((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject()), type, 0.95),
  );
}
