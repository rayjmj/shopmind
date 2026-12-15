"""Markdown 结构感知切分器测试（不依赖任何外部服务）。"""

from __future__ import annotations

import hashlib
import re

from shopmind.services.chunking import chunk_markdown, embedding_text, extract_title

SAMPLE = """# 退换货规则

总则第一段，介绍七天无理由退货的适用范围。

## 七天无理由退货

签收后 7 天内，商品完好可申请无理由退货。定制商品、拆封化妆品除外。

## 质量问题

自签收起 15 天内可申请退货或换货，质量问题不受七天限制。
"""

LONG_SECTION = (
    "# 售后手册\n\n"
    "## 快递签收\n\n"
    "第一段说明签收前要检查外包装是否完好无损有没有破损或者被拆开过的痕迹。"
    "第二段说明如果发现异常应当拍照留证并在二十四小时内联系官方客服。"
    "第三段说明委托他人代收的视同本人签收需要自行核对商品的数量和外观。"
    "第四段说明生鲜类商品建议录制完整开箱视频方便后续快速申请退款。"
)


def test_extract_title_prefers_first_h1_and_falls_back_to_stem():
    assert extract_title(SAMPLE, fallback="x") == "退换货规则"
    assert extract_title("## 只有二级标题\n正文", fallback="my-doc") == "my-doc"


def test_chunks_carry_chapter_metadata_from_markdown_headings():
    chunks = chunk_markdown(SAMPLE, doc_id="docs/returns.md", max_chars=200, overlap_chars=0)
    assert [c.chapter for c in chunks] == ["正文", "七天无理由退货", "质量问题"]
    assert {c.title for c in chunks} == {"退换货规则"}
    assert all(c.doc_id == "docs/returns.md" for c in chunks)
    assert [c.chunk_index for c in chunks] == [0, 1, 2]
    joined = "\n".join(c.text for c in chunks)
    # 标题行本身不进入正文（H1 作为 title，H2 作为 chapter 元数据）
    assert "# " not in joined
    assert "七天无理由退货\n签收后" not in joined


def test_long_section_respects_max_chars_and_overlaps_between_neighbours():
    chunks = chunk_markdown(LONG_SECTION, doc_id="d.md", max_chars=80, overlap_chars=24)
    assert len(chunks) >= 2
    assert all(len(c.text) <= 80 for c in chunks)
    assert all(c.char_count == len(c.text) for c in chunks)
    assert {c.chapter for c in chunks} == {"快递签收"}
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))

    # 同一章节内的相邻块有尾部→头部重叠，且不超过 overlap_chars
    for prev, nxt in zip(chunks, chunks[1:], strict=False):
        best = 0
        for size in range(1, min(len(prev.text), len(nxt.text), 24) + 1):
            if prev.text.endswith(nxt.text[:size]):
                best = size
        assert best > 0, (prev.text[-20:], nxt.text[:20])
        assert nxt.text.startswith(prev.text[-best:])
        assert len(nxt.text) > best  # 新块必须带新内容


def test_long_paragraph_is_split_on_sentence_boundaries():
    markdown = "# 长文档\n\n" + "这是测试句子。" * 40
    chunks = chunk_markdown(markdown, doc_id="long.md", max_chars=50, overlap_chars=0)
    assert len(chunks) > 1
    assert all(len(c.text) <= 50 for c in chunks)
    # 除最后一块外，每块都以句末标点结束（说明没有在句子中间被硬切断）
    assert all(re.search(r"[。！？!?；;]$", c.text.strip()) for c in chunks[:-1])
    # 内容不丢失：所有句子都出现在正文中
    combined = "".join(c.text.replace("\n", "") for c in chunks)
    assert combined.count("这是测试句子。") == 40
    # 全是正文段落（无二级标题）时 chapter 记为 正文
    assert {c.chapter for c in chunks} == {"正文"}


def test_overlong_single_sentence_without_punctuation_is_hard_split():
    markdown = "# 无标点\n\n" + "字" * 130
    chunks = chunk_markdown(markdown, doc_id="hard.md", max_chars=40, overlap_chars=0)
    assert all(len(c.text) <= 40 for c in chunks)
    assert "".join(c.text for c in chunks) == "字" * 130


def test_chunk_ids_are_deterministic_and_depend_on_content():
    first = chunk_markdown(SAMPLE, doc_id="d.md", max_chars=60, overlap_chars=0)
    second = chunk_markdown(SAMPLE, doc_id="d.md", max_chars=60, overlap_chars=0)
    assert [c.id for c in first] == [c.id for c in second]

    changed = chunk_markdown(
        SAMPLE.replace("15 天", "30 天"), doc_id="d.md", max_chars=60, overlap_chars=0
    )
    assert [c.id for c in first] != [c.id for c in changed]
    for chunk in first:
        digest = hashlib.sha1(
            f"{chunk.doc_id}|{chunk.chunk_index}|{chunk.text}".encode()
        ).hexdigest()[:12]
        assert chunk.id == f"{chunk.doc_id}#{chunk.chunk_index}-{digest}"


def test_embedding_text_prepends_title_and_chapter_but_skips_plain_body():
    chunks = chunk_markdown(SAMPLE, doc_id="d.md", max_chars=200, overlap_chars=0)
    assert embedding_text(chunks[0]).startswith("退换货规则\n总则第一段")
    assert embedding_text(chunks[1]).startswith("退换货规则 > 七天无理由退货\n签收后")
    assert chunks[1].text in embedding_text(chunks[1])


def test_markdown_code_fence_headings_are_not_treated_as_chapters():
    markdown = "# 标题\n\n## 安装\n\n```bash\n# 这是注释\n**不是标题**\n```\n\n正文内容。"
    chunks = chunk_markdown(markdown, doc_id="code.md", max_chars=200, overlap_chars=0)
    assert [c.chapter for c in chunks] == ["安装"]
    assert "```bash" in chunks[0].text and "正文内容。" in chunks[0].text


def test_overlap_never_crosses_chapter_boundary():
    markdown = (
        "# 手册\n\n## 甲章\n\n" + "甲" * 30 + "\n\n## 乙章\n\n" + "乙" * 30
    )
    chunks = chunk_markdown(markdown, doc_id="cross.md", max_chars=40, overlap_chars=10)
    by_chapter = {}
    for chunk in chunks:
        by_chapter.setdefault(chunk.chapter, []).append(chunk)
    assert set(by_chapter) == {"甲章", "乙章"}
    assert all("甲" in c.text and "乙" not in c.text for c in by_chapter["甲章"])
    assert all("乙" in c.text and "甲" not in c.text for c in by_chapter["乙章"])
