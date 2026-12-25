import type { ProductPaletteKey } from "@/types";

export interface ProductPalette {
  bg1: string;
  bg2: string;
  halo: string;
  body1: string;
  body2: string;
  cap1: string;
  cap2: string;
  label: string;
  ink: string;
  accent: string;
}

/** 商品视觉插画的品牌色板（仅视觉 token，不含业务数据） */
export const productPalettes: Record<ProductPaletteKey, ProductPalette> = {
  blush: {
    bg1: "#FFE9E1",
    bg2: "#F5C7BA",
    halo: "#FFF6EF",
    body1: "#FFFAF5",
    body2: "#EAD1C4",
    cap1: "#E06A7A",
    cap2: "#C04A60",
    label: "#FFFDF9",
    ink: "#4B2A20",
    accent: "#D9576B",
  },
  sage: {
    bg1: "#ECF2E6",
    bg2: "#CFDFC9",
    halo: "#F8FAF2",
    body1: "#FCFBF4",
    body2: "#DAE6D3",
    cap1: "#CDA97E",
    cap2: "#9C7850",
    label: "#FFFDF6",
    ink: "#3B4636",
    accent: "#5F8A6B",
  },
  amber: {
    bg1: "#F8E9D2",
    bg2: "#EBCFA7",
    halo: "#FFF6E6",
    body1: "#F1B65C",
    body2: "#B9721E",
    cap1: "#3F2B1F",
    cap2: "#22150F",
    label: "#FDF6E7",
    ink: "#40271A",
    accent: "#B9721E",
  },
  oat: {
    bg1: "#F5ECDF",
    bg2: "#E4D0B7",
    halo: "#FFF9EF",
    body1: "#FFFBF3",
    body2: "#E8D9C4",
    cap1: "#C48B58",
    cap2: "#9C6537",
    label: "#FFFDF8",
    ink: "#4A3323",
    accent: "#B97845",
  },
  honey: {
    bg1: "#FBEDC9",
    bg2: "#F0D186",
    halo: "#FFF7DD",
    body1: "#F8D472",
    body2: "#D9992F",
    cap1: "#3D2A1E",
    cap2: "#23150E",
    label: "#FFF9E9",
    ink: "#3E2917",
    accent: "#C98B2C",
  },
  ivory: {
    bg1: "#F5EFEA",
    bg2: "#E6D8CE",
    halo: "#FFFAF5",
    body1: "#FFFDF9",
    body2: "#E9DDD4",
    cap1: "#EE9078",
    cap2: "#CE6A52",
    label: "#FFF8F1",
    ink: "#4A2B22",
    accent: "#DD775F",
  },
};
