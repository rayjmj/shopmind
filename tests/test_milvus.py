"""Milvus 向量读写封装测试（使用假客户端，不依赖真实服务）。"""

from typing import Any

from agent_portfolio.services.vector_store import MilvusVectorStore


class FakeSchema:
    def __init__(self) -> None:
        self.fields: list[dict[str, Any]] = []

    def add_field(self, name: str, dtype: Any, **kwargs: Any) -> None:
        self.fields.append({"name": name, **kwargs})


class FakeIndexParams:
    def add_index(self, **kwargs: Any) -> None:
        self.index = kwargs


class FakeMilvus:
    def __init__(self) -> None:
        self.collections: set[str] = set()
        self.upserted: list[dict[str, Any]] = []
        self.deleted: list[str] = []

    def has_collection(self, name: str) -> bool:
        return name in self.collections

    def create_schema(self, **_kwargs: Any) -> FakeSchema:
        return FakeSchema()

    def prepare_index_params(self) -> FakeIndexParams:
        return FakeIndexParams()

    def create_collection(self, collection_name: str, **_kwargs: Any) -> None:
        self.collections.add(collection_name)

    def load_collection(self, _name: str) -> None:
        pass

    def flush(self, _name: str) -> None:
        pass

    def upsert(self, _name: str, records: list[dict[str, Any]]) -> dict[str, int]:
        self.upserted.extend(records)
        return {"upsert_count": len(records)}

    def search(self, **_kwargs: Any) -> list[list[dict[str, Any]]]:
        return [
            [
                {
                    "id": "1",
                    "distance": 0.9,
                    "entity": {"text": "hello", "source": "doc"},
                }
            ]
        ]

    def delete(self, _name: str, ids: list[str]) -> dict[str, int]:
        self.deleted.extend(ids)
        return {"delete_count": len(ids)}


def test_ensure_collection_is_idempotent():
    fake = FakeMilvus()
    store = MilvusVectorStore(fake, "knowledge")  # type: ignore[arg-type]

    store.ensure_collection(8)
    store.ensure_collection(8)

    assert fake.collections == {"knowledge"}


def test_upsert_search_and_delete():
    fake = FakeMilvus()
    store = MilvusVectorStore(fake, "knowledge")  # type: ignore[arg-type]
    store.ensure_collection(4)

    assert store.upsert([{"id": "1", "vector": [1, 0, 0, 0], "text": "hello"}]) == 1

    hits = store.search([1, 0, 0, 0], top_k=1)

    assert hits[0]["id"] == "1"
    assert hits[0]["score"] == 0.9
    assert hits[0]["text"] == "hello"
    assert hits[0]["metadata"]["source"] == "doc"
    assert store.delete(["1"]) == 1
