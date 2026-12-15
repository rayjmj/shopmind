"""Markdown 知识文档的结构感知切分。

链路：Markdown 原文 → 按标题识别章节（保留「章 > 节」路径）→ 段落 / 句子单元
→ 贪心打包到约 max_chars 字 → 相邻块按 overlap_chars 做重叠（块内不跨章节）。

- 章节边界永远切开，避免把两条不同政策揉进一个 chunk；
- 超长段落先按句末标点（。！？；）切句，导语/清单/表格行各自为单元；
- 极长且无标点的单元硬切到 max_chars，保证任何 chunk 都不超过上限；
- chunk id 由 (doc_id, chunk_index, text) 确定性哈希得到，重复入库幂等。
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_SENTENCE_RE = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]?")
_FRONT_MATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    title: str
    chapter: str
    chunk_index: int
    text: str

    @property
    def char_count(self) -> int:
        return len(self.text)


@dataclass(frozen=True)
class _Section:
    chapter: str
    body: str


def _chunk_id(doc_id: str, index: int, text: str) -> str:
    digest = hashlib.sha1(f"{doc_id}|{index}|{text}".encode()).hexdigest()
    return f"{doc_id}#{index}-{digest[:12]}"


def _strip_front_matter(markdown: str) -> tuple[str | None, str]:
    """支持极简 front matter（只取 title），没有则原样返回。"""
    match = _FRONT_MATTER_RE.match(markdown)
    if not match:
        return None, markdown
    title: str | None = None
    for line in match.group(1).splitlines():
        if line.startswith("title:"):
            title = line.split(":", 1)[1].strip().strip("\"'") or None
    return title, markdown[match.end() :]


def extract_title(markdown: str, fallback: str = "") -> str:
    """取 front matter 的 title 或正文第一个 H1，再回退到 fallback。"""
    front_title, body = _strip_front_matter(markdown)
    if front_title:
        return front_title
    in_fence = False
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(stripped)
        if match and len(match.group(1)) == 1:
            return match.group(2).strip()
    return fallback


def _split_sections(markdown: str) -> tuple[str, list[_Section]]:
    """按标题切章节；第一个 H1 视为文档标题并移出正文。"""
    _, body = _strip_front_matter(markdown)
    title = ""
    title_consumed = False
    stack: list[tuple[int, str]] = []
    buffer: list[str] = []
    sections: list[_Section] = []
    in_fence = False

    def flush() -> None:
        text = "\n".join(buffer).strip()
        buffer.clear()
        if not text:
            return
        chapter = " > ".join(name for _, name in stack) or "正文"
        sections.append(_Section(chapter=chapter, body=text))

    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            buffer.append(line)
            continue
        match = None if in_fence else _HEADING_RE.match(stripped)
        if match:
            flush()
            level = len(match.group(1))
            name = match.group(2).strip()
            if level == 1 and not title_consumed:
                title = name
                title_consumed = True
                stack.clear()
                continue
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, name))
            continue
        buffer.append(line)
    flush()
    return title, sections


def _split_long(text: str, max_chars: int) -> list[str]:
    """把超长段落拆成 ≤ max_chars 的单元：先按句子，句子仍超长则硬切。"""
    pieces: list[str] = []
    for sentence in _SENTENCE_RE.findall(text):
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) <= max_chars:
            pieces.append(sentence)
            continue
        for start in range(0, len(sentence), max_chars):
            part = sentence[start : start + max_chars].strip()
            if part:
                pieces.append(part)
    return pieces


def _section_units(body: str, max_chars: int) -> list[str]:
    """段落为第一层单元；超长段落再按句子拆。"""
    units: list[str] = []
    for paragraph in re.split(r"\n\s*\n", body):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) <= max_chars:
            units.append(paragraph)
        else:
            units.extend(_split_long(paragraph, max_chars))
    return units


def _overlap_tail(text: str, overlap: int, max_chars: int, next_len: int) -> str:
    budget = min(overlap, max_chars - next_len - 1)
    if budget <= 0:
        return ""
    tail = text[-budget:].strip("\n ")
    return tail


def chunk_markdown(
    markdown: str,
    *,
    doc_id: str,
    title: str | None = None,
    max_chars: int | None = None,
    overlap_chars: int | None = None,
) -> list[Chunk]:
    from shopmind.core.config import settings

    max_chars = max_chars or settings.knowledge_max_chars
    overlap_chars = (
        settings.knowledge_overlap_chars if overlap_chars is None else overlap_chars
    )
    overlap = max(0, min(overlap_chars, max_chars // 2 - 1))

    heading_title, sections = _split_sections(markdown)
    doc_title = title or heading_title or doc_id
    chunks: list[Chunk] = []
    index = 0
    for section in sections:
        units = _section_units(section.body, max_chars)
        if not units:
            continue
        cursor = 0
        previous_tail = ""
        while cursor < len(units):
            parts: list[str] = [previous_tail] if previous_tail else []
            length = len(previous_tail)
            while cursor < len(units):
                unit = units[cursor]
                extra = len(unit) + (1 if parts else 0)
                if length + extra > max_chars:
                    break
                parts.append(unit)
                length += extra
                cursor += 1
            text = "\n".join(parts).strip()
            if not text:
                break
            chunks.append(
                Chunk(
                    id=_chunk_id(doc_id, index, text),
                    doc_id=doc_id,
                    title=doc_title,
                    chapter=section.chapter,
                    chunk_index=index,
                    text=text,
                )
            )
            index += 1
            if cursor >= len(units):
                break
            next_len = len(units[cursor])
            previous_tail = _overlap_tail(text, overlap, max_chars, next_len)
    return chunks


def embedding_text(chunk: Chunk, title: str | None = None) -> str:
    """送进 Embedding 的文本：标题 + 章节路径 + 正文（检索命中后展示/引用的是正文本身）。"""
    doc_title = title or chunk.title
    if chunk.chapter in ("", "正文"):
        return f"{doc_title}\n{chunk.text}"
    return f"{doc_title} > {chunk.chapter}\n{chunk.text}"


__all__ = ["Chunk", "chunk_markdown", "embedding_text", "extract_title"]
