"""混合检索单测：BM25、hashing embedding、RRF、Rerank 与政策仓库。"""

import asyncio

import pytest

from shopmind.core.config import settings
from shopmind.repositories.policies import (
    get_policy_retriever,
    reset_policy_retriever,
    search_policies_hybrid,
)
from shopmind.services.embeddings import cosine_similarity, hashing_embedding
from shopmind.services.retrieval import BM25Index, HybridRetriever, rrf_fuse, tokenize


def test_tokenize_mixes_words_cjk_unigrams_and_bigrams():
    tokens = tokenize("iPhone17 退货")
    assert "iphone17" in tokens
    assert "退货" in tokens and "退" in tokens and "货" in tokens


def test_bm25_ranks_exact_terms_first():
    index = BM25Index(
        {"a": "退货运费由商家承担", "b": "退款 1-3 个工作日原路退回", "c": "化妆品拆封过敏"}
    )
    hits = index.search("退货运费", top_k=3)
    assert hits[0][0] == "a"
    assert hits[0][1] > 0


def test_bm25_empty_or_unknown_query_returns_empty():
    index = BM25Index({"a": "退货"})
    assert index.search("zzzz", top_k=3) == []
    assert BM25Index({}).search("退货") == []


def test_hashing_embedding_is_deterministic_normalized_and_semantic_by_overlap():
    vec = hashing_embedding("退货运费谁承担")
    assert len(vec) == settings.embedding_dim
    assert hashing_embedding("退货运费谁承担") == vec
    assert abs(sum(item * item for item in vec) - 1.0) < 1e-6
    similar = cosine_similarity(
        hashing_embedding("退货 运费"), hashing_embedding("退货运费由谁承担")
    )
    unrelated = cosine_similarity(
        hashing_embedding("退货 运费"), hashing_embedding("化妆品拆封过敏")
    )
    assert similar > unrelated


def test_rrf_fuse_rewards_agreement_between_channels():
    fused = dict(rrf_fuse([["a", "b"], ["b", "a"]]))
    assert fused["a"] == fused["b"] == pytest.approx(1 / 61 + 1 / 62)
    assert list(dict(rrf_fuse([["a", "b"], ["b", "c"]]))) == ["b", "a", "c"]


def test_hybrid_retrieval_returns_scores_and_reranks():
    hits = asyncio.run(search_policies_hybrid("化妆品拆封了过敏还能退货吗"))
    assert hits[0]["id"] == "POL-002"
    retrieval = hits[0]["retrieval"]
    assert retrieval["retriever"] == "hybrid:bm25+dense+rrf+rerank"
    assert retrieval["rerank_score"] > 0
    assert retrieval["score"] > 0
    assert set(retrieval["channels"]) == {"sparse", "dense"}


@pytest.mark.parametrize(
    ("query", "expected_id"),
    [
        ("七天无理由退货的条件是什么", "POL-001"),
        ("退货运费由谁承担", "POL-003"),
        ("退款几个工作日到账", "POL-004"),
    ],
)
def test_hybrid_retrieval_handles_policy_queries(query, expected_id):
    hits = asyncio.run(search_policies_hybrid(query))
    assert hits and hits[0]["id"] == expected_id


def test_policy_retriever_is_singleton_and_resettable():
    first = get_policy_retriever()
    assert get_policy_retriever() is first
    reset_policy_retriever()
    assert get_policy_retriever() is not first


def test_hybrid_retriever_respects_top_k():
    docs = [
        {"id": str(i), "title": f"商品{i}", "content": "退货政策", "tags": ["退货"]}
        for i in range(6)
    ]
    retriever = HybridRetriever(docs)
    hits = asyncio.run(retriever.search("退货", top_k=2))
    assert len(hits) == 2
