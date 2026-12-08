"""小规模演示数据，让 Agent 在没有数据库时也能跑通。"""

from datetime import UTC, datetime, timedelta

_NOW = datetime.now(UTC)


def _days_ago(days: int) -> str:
    return (_NOW - timedelta(days=days)).isoformat()

DEMO_PRODUCTS: list[dict] = [
    {
        "id": "P001",
        "title": "氨基酸洁面乳 120ml",
        "brand": "素研",
        "category": "美妆护肤",
        "price": 89.0,
        "stock": 120,
        "attrs": {"功效": "控油", "适用肤质": ["油皮", "混合"]},
        "description": "温和清洁，适合油皮和混合皮日常使用，泡沫细腻不紧绷。",
    },
    {
        "id": "P002",
        "title": "水杨酸控油洁面 150ml",
        "brand": "素研",
        "category": "美妆护肤",
        "price": 119.0,
        "stock": 60,
        "attrs": {"功效": "控油祛痘", "适用肤质": ["油皮", "痘肌"]},
        "description": "含 2% 水杨酸，帮助疏通毛孔，油痘肌适用。",
    },
    {
        "id": "P003",
        "title": "清爽防晒乳 SPF50+",
        "brand": "日光纪",
        "category": "美妆护肤",
        "price": 159.0,
        "stock": 200,
        "attrs": {"功效": "防晒", "适用肤质": ["油皮", "混合"], "防水": True},
        "description": "清爽不油腻的化学防晒，油皮友好，可防水防汗。",
    },
    {
        "id": "P004",
        "title": "物理防晒霜 SPF30",
        "brand": "日光纪",
        "category": "美妆护肤",
        "price": 129.0,
        "stock": 80,
        "attrs": {"功效": "防晒", "适用肤质": ["敏感肌"]},
        "description": "纯物理配方，敏感肌可用，轻微泛白。",
    },
    {
        "id": "P005",
        "title": "玻尿酸保湿精华 30ml",
        "brand": "润本堂",
        "category": "美妆护肤",
        "price": 219.0,
        "stock": 45,
        "attrs": {"功效": "保湿", "适用肤质": ["干皮", "混合"]},
        "description": "多重玻尿酸复配，干燥季节补水首选。",
    },
    {
        "id": "P006",
        "title": "修护面霜 50g",
        "brand": "润本堂",
        "category": "美妆护肤",
        "price": 269.0,
        "stock": 30,
        "attrs": {"功效": "修护屏障", "适用肤质": ["干皮", "敏感肌"]},
        "description": "含神经酰胺，夜间修护皮肤屏障。",
    },
    {
        "id": "P007",
        "title": "控油散粉 8g",
        "brand": "素研",
        "category": "美妆护肤",
        "price": 99.0,
        "stock": 150,
        "attrs": {"功效": "控油", "适用肤质": ["油皮", "混合"]},
        "description": "细腻粉质，长效控油，适合油皮定妆。",
    },
    {
        "id": "P014",
        "title": "轻量蓝牙机械键盘",
        "brand": "像素工坊",
        "category": "数码",
        "price": 329.0,
        "stock": 25,
        "attrs": {"连接方式": ["蓝牙", "有线"], "轴体": "茶轴"},
        "description": "支持蓝牙与有线双模，适合办公与轻度游戏。",
    },
]

# 商品图来自 Unsplash（固定图片 ID，按商品 ID 映射）。
# 前端 ProductVisual 会在图片加载失败时回退到分类色块 + 图标。
PRODUCT_IMAGES: dict[str, str] = {
    "P001": "https://images.unsplash.com/photo-1556228720-195a672e8a03?auto=format&fit=crop&w=800&q=80",
    "P002": "https://images.unsplash.com/photo-1571781926291-c477ebfd024b?auto=format&fit=crop&w=800&q=80",
    "P003": "https://images.unsplash.com/photo-1556228578-8c89e6adf883?auto=format&fit=crop&w=800&q=80",
    "P004": "https://images.unsplash.com/photo-1522335789203-aabd1fc54bc9?auto=format&fit=crop&w=800&q=80",
    "P005": "https://images.unsplash.com/photo-1620916566398-39f1143ab7be?auto=format&fit=crop&w=800&q=80",
    "P006": "https://images.unsplash.com/photo-1608248543803-ba4f8c70ae0b?auto=format&fit=crop&w=800&q=80",
    "P007": "https://images.unsplash.com/photo-1512496015851-a90fb38ba796?auto=format&fit=crop&w=800&q=80",
    "P014": "https://images.unsplash.com/photo-1587829741301-dc798b83add3?auto=format&fit=crop&w=800&q=80",
}

for _product in DEMO_PRODUCTS:
    _product.setdefault("image_url", PRODUCT_IMAGES.get(_product["id"]))

DEMO_ORDERS: list[dict] = [
    {
        "id": "O1001",
        "user_id": "u001",
        "status": "delivered",
        "total_amount": 89.0,
        "created_at": _days_ago(3),
        "items": [{"product_id": "P001", "quantity": 1, "unit_price": 89.0}],
    },
    {
        "id": "O1002",
        "user_id": "u001",
        "status": "shipped",
        "total_amount": 607.0,
        "created_at": _days_ago(5),
        "items": [
            {"product_id": "P003", "quantity": 1, "unit_price": 159.0},
            {"product_id": "P005", "quantity": 2, "unit_price": 224.0},
        ],
    },
    {
        "id": "O1015",
        "user_id": "u002",
        "status": "delivered",
        "total_amount": 129.0,
        "created_at": _days_ago(12),
        "items": [{"product_id": "P004", "quantity": 1, "unit_price": 129.0}],
    },
]

DEMO_SHIPMENTS: dict[str, dict] = {
    "O1001": {
        "carrier": "顺丰速运",
        "tracking_no": "SF214832269481",
        "status": "已签收",
    },
    "O1002": {
        "carrier": "顺丰速运",
        "tracking_no": "SF763595448017",
        "status": "运输中",
    },
}

DEMO_TICKETS: list[dict] = [
    {
        "id": "T1007",
        "user_id": "u001",
        "order_id": "O1002",
        "type": "refund",
        "reason": "商品与描述不符，申请退款",
        "status": "pending_approval",
        "created_at": _days_ago(4),
    },
    {
        "id": "T1015",
        "user_id": "u002",
        "order_id": "O1015",
        "type": "refund",
        "reason": "尺码不合适，已退货退款",
        "status": "approved",
        "created_at": _days_ago(10),
    },
]

DEMO_POLICIES: list[dict] = [
    {
        "id": "POL-001",
        "title": "七天无理由退货",
        "content": "签收后 7 天内，商品完好可申请无理由退货；定制商品、拆封化妆品等影响二次销售的商品除外。",
        "tags": ["退货", "无理由", "七天"],
    },
    {
        "id": "POL-002",
        "title": "化妆品拆封与过敏",
        "content": "化妆品拆封后原则上不支持无理由退货；若存在质量问题或过敏，请提供凭证，平台会协助处理。",
        "tags": ["化妆品", "拆封", "过敏", "退货"],
    },
    {
        "id": "POL-003",
        "title": "退货运费",
        "content": "质量问题由商家承担退货运费；非质量问题由消费者承担。",
        "tags": ["运费", "退货"],
    },
    {
        "id": "POL-004",
        "title": "退款时效",
        "content": "售后审核通过后，退款会在 1-3 个工作日内原路退回。",
        "tags": ["退款", "时效"],
    },
]
