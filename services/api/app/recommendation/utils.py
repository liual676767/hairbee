"""推荐域通用工具：文本清洗、哈希、向量运算、分块。"""
from __future__ import annotations

import hashlib
import html
import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable

_HTML_TAG_RE = re.compile(r"<[^>]{0,200}>")
_MULTI_SPACE_RE = re.compile(r"[ \t\u3000]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？!?；;])|\n+")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def utcnow_iso() -> str:
    return utcnow().isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_json(value: Any) -> str:
    import json

    return sha256_text(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def strip_html(text: str) -> str:
    if not text:
        return ""
    no_tags = _HTML_TAG_RE.sub(" ", str(text))
    return html.unescape(no_tags)


_FULLWIDTH_ASCII_CHARS = set("％＋－＝／＜＞＠＃＆＊．")


def _width_normalize(value: str) -> str:
    """全角数字/字母/部分符号 → 半角，但保留中文标点（：（）！？，；等），避免破坏中文排版。"""
    out: list[str] = []
    for ch in value:
        code = ord(ch)
        if ch == "\u3000":
            out.append(" ")
        elif (
            0xFF10 <= code <= 0xFF19  # ０-９
            or 0xFF21 <= code <= 0xFF3A  # Ａ-Ｚ
            or 0xFF41 <= code <= 0xFF5A  # ａ-ｚ
            or ch in _FULLWIDTH_ASCII_CHARS
        ):
            out.append(chr(code - 0xFEE0))
        else:
            out.append(ch)
    return "".join(out)


def normalize_text(text: Any) -> str:
    """去 HTML、全角数字字母转半角、压缩空白；保留中文标点与换行结构。"""
    if text is None:
        return ""
    value = strip_html(str(text))
    value = _width_normalize(value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = _MULTI_SPACE_RE.sub(" ", value)
    value = _MULTI_NEWLINE_RE.sub("\n\n", value)
    return value.strip()


def normalize_key(text: Any) -> str:
    """用于匹配比对的归一化键：小写、去空白与常见分隔符。"""
    value = normalize_text(text).lower()
    value = re.sub(r"[\s\-_/·、,，。.()（）\[\]【】]+", "", value)
    return value


def compact_text(text: Any) -> str:
    """单行化文本（用于 search_text / 解释展示）。"""
    return re.sub(r"\s+", " ", normalize_text(text)).strip()


def char_ngrams(text: str, n_min: int = 1, n_max: int = 3) -> list[str]:
    """字符 n-gram（中文无需分词；用于本地哈希向量与相似度）。"""
    cleaned = re.sub(r"[\s\u3000]+", "", (text or "").lower())
    cleaned = re.sub(r"[，。、；：！？,.;:!?（）()\[\]【】\"'“”‘’《》<>|/\\~`@#$%^&*_+=\-]+", "", cleaned)
    grams: list[str] = []
    length = len(cleaned)
    for n in range(n_min, min(n_max, length) + 1):
        for i in range(length - n + 1):
            grams.append(cleaned[i : i + n])
    return grams


def cosine(a: Iterable[float], b: Iterable[float]) -> float:
    va = list(a)
    vb = list(b)
    if not va or len(va) != len(vb):
        return 0.0
    dot = sum(x * y for x, y in zip(va, vb))
    na = math.sqrt(sum(x * x for x in va))
    nb = math.sqrt(sum(y * y for y in vb))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return dot / (na * nb)


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def vector_literal(vec: Iterable[float]) -> str:
    """pgvector 文本字面量：'[0.1,0.2,...]'，避免依赖 psycopg 注册扩展类型。"""
    return "[" + ",".join(f"{float(v):.7g}" for v in vec) + "]"


def to_cents(value: Any) -> int:
    """价格（元）→ 分；支持 59 / "59.00" / "¥59.9" / "59元"；无法解析抛 ValueError。"""
    if isinstance(value, bool) or value is None:
        raise ValueError("价格为空或类型无效")
    if isinstance(value, (int, float)):
        amount = float(value)
    else:
        text = normalize_text(value).replace("¥", "").replace("￥", "").replace("元", "").replace(",", "").strip()
        if not re.fullmatch(r"\d+(\.\d{1,2})?", text):
            raise ValueError(f"价格格式无效：{value!r}")
        amount = float(text)
    if amount < 0 or not math.isfinite(amount):
        raise ValueError(f"价格超出范围：{value!r}")
    return int(round(amount * 100))


def cents_to_yuan(cents: int | None) -> float | None:
    if cents is None:
        return None
    return round(cents / 100.0, 2)


def parse_list(value: Any) -> list[str]:
    """把 JSON 数组 / 逗号、顿号、分号分隔字符串 / 单个值统一转为去重后的字符串列表。"""
    if value is None:
        return []
    if isinstance(value, str):
        parts = re.split(r"[,，、;；\n]+", value)
        items = [normalize_text(p) for p in parts]
    elif isinstance(value, (list, tuple, set)):
        items = [normalize_text(v) for v in value]
    else:
        items = [normalize_text(value)]
    out: list[str] = []
    for item in items:
        if item and item not in out:
            out.append(item)
    return out


# ---------------------------------------------------------------------------
# 语义分块：按句子聚合，支持重叠，确定性输出
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TextChunk:
    index: int
    content: str
    char_count: int


def split_sentences(text: str) -> list[str]:
    text = normalize_text(text)
    if not text:
        return []
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    sentences: list[str] = []
    for line in lines:
        parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(line) if p and p.strip()]
        sentences.extend(parts or [line])
    return sentences


def _hard_split(text: str, max_chars: int, overlap: int) -> list[str]:
    step = max(1, max_chars - overlap)
    pieces: list[str] = []
    start = 0
    while start < len(text):
        piece = text[start : start + max_chars].strip()
        if piece:
            pieces.append(piece)
        if start + max_chars >= len(text):
            break
        start += step
    return pieces


def chunk_text(text: str, max_chars: int = 320, overlap: int = 60) -> list[TextChunk]:
    """句子感知分块：每块 <= max_chars（单句超长时硬切），相邻块保留 overlap 字符重叠。"""
    if max_chars <= 0:
        raise ValueError("max_chars 必须大于 0")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap 必须满足 0 <= overlap < max_chars")
    cleaned = normalize_text(text)
    if not cleaned:
        return []
    sentences = split_sentences(cleaned)
    chunks: list[str] = []
    buffer = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if buffer:
                chunks.append(buffer.strip())
                buffer = ""
            chunks.extend(_hard_split(sentence, max_chars, overlap))
            continue
        candidate = f"{buffer}{sentence}" if buffer else sentence
        if len(candidate) <= max_chars:
            buffer = candidate
        else:
            if buffer:
                chunks.append(buffer.strip())
                tail = buffer[-overlap:] if overlap > 0 else ""
                buffer = (tail + sentence).strip() if tail else sentence
                if len(buffer) > max_chars:
                    # 重叠导致超长时，放弃跨块重叠，保证块长约束
                    buffer = sentence
            else:
                buffer = sentence
    if buffer.strip():
        chunks.append(buffer.strip())
    # 去重（硬切重叠可能产生完全相同的尾块）并保持顺序
    seen: set[str] = set()
    unique: list[str] = []
    for content in chunks:
        if content and content not in seen:
            seen.add(content)
            unique.append(content)
    return [TextChunk(index=i, content=c, char_count=len(c)) for i, c in enumerate(unique)]
