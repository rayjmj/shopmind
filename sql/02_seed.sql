-- ShopMind 演示数据 DML（PostgreSQL）
-- 与 src/shopmind/data/demo.py 对齐；ON CONFLICT DO NOTHING / 仅补图片，可重复执行。
--
-- 用法：
--   psql "$DATABASE_URL" -f sql/02_seed.sql

BEGIN;

INSERT INTO users (id, name, role, email) VALUES
    ('u001', '张三', 'customer', 'zhangsan@example.com'),
    ('u002', '李四', 'customer', 'lisi@example.com'),
    ('a001', '分析员小王', 'analyst', 'analyst@example.com')
ON CONFLICT (id) DO NOTHING;

INSERT INTO products (id, title, brand, category, price, stock, attrs, description, image_url) VALUES
    ('P001', '氨基酸洁面乳 120ml', '素研', '美妆护肤', 89.00, 120,
     '{"功效":"控油","适用肤质":["油皮","混合"]}'::jsonb,
     '温和清洁，适合油皮和混合皮日常使用，泡沫细腻不紧绷。',
     'https://images.unsplash.com/photo-1556228720-195a672e8a03?auto=format&fit=crop&w=800&q=80'),
    ('P002', '水杨酸控油洁面 150ml', '素研', '美妆护肤', 119.00, 60,
     '{"功效":"控油祛痘","适用肤质":["油皮","痘肌"]}'::jsonb,
     '含 2% 水杨酸，帮助疏通毛孔，油痘肌适用。',
     'https://images.unsplash.com/photo-1571781926291-c477ebfd024b?auto=format&fit=crop&w=800&q=80'),
    ('P003', '清爽防晒乳 SPF50+', '日光纪', '美妆护肤', 159.00, 200,
     '{"功效":"防晒","适用肤质":["油皮","混合"],"防水":true}'::jsonb,
     '清爽不油腻的化学防晒，油皮友好，可防水防汗。',
     'https://images.unsplash.com/photo-1556228578-8c89e6adf883?auto=format&fit=crop&w=800&q=80'),
    ('P004', '物理防晒霜 SPF30', '日光纪', '美妆护肤', 129.00, 80,
     '{"功效":"防晒","适用肤质":["敏感肌"]}'::jsonb,
     '纯物理配方，敏感肌可用，轻微泛白。',
     'https://images.unsplash.com/photo-1522335789203-aabd1fc54bc9?auto=format&fit=crop&w=800&q=80'),
    ('P005', '玻尿酸保湿精华 30ml', '润本堂', '美妆护肤', 219.00, 45,
     '{"功效":"保湿","适用肤质":["干皮","混合"]}'::jsonb,
     '多重玻尿酸复配，干燥季节补水首选。',
     'https://images.unsplash.com/photo-1620916566398-39f1143ab7be?auto=format&fit=crop&w=800&q=80'),
    ('P006', '修护面霜 50g', '润本堂', '美妆护肤', 269.00, 30,
     '{"功效":"修护屏障","适用肤质":["干皮","敏感肌"]}'::jsonb,
     '含神经酰胺，夜间修护皮肤屏障。',
     'https://images.unsplash.com/photo-1608248543803-ba4f8c70ae0b?auto=format&fit=crop&w=800&q=80'),
    ('P007', '控油散粉 8g', '素研', '美妆护肤', 99.00, 150,
     '{"功效":"控油","适用肤质":["油皮","混合"]}'::jsonb,
     '细腻粉质，长效控油，适合油皮定妆。',
     'https://images.unsplash.com/photo-1512496015851-a90fb38ba796?auto=format&fit=crop&w=800&q=80'),
    ('P014', '轻量蓝牙机械键盘', '像素工坊', '数码', 329.00, 25,
     '{"连接方式":["蓝牙","有线"],"轴体":"茶轴"}'::jsonb,
     '支持蓝牙与有线双模，适合办公与轻度游戏。',
     'https://images.unsplash.com/photo-1587829741301-dc798b83add3?auto=format&fit=crop&w=800&q=80')
ON CONFLICT (id) DO UPDATE
    SET image_url = COALESCE(products.image_url, EXCLUDED.image_url);

INSERT INTO orders (id, user_id, status, total_amount, created_at) VALUES
    ('O1001', 'u001', 'delivered', 89.00, now() - interval '3 days'),
    ('O1002', 'u001', 'shipped', 607.00, now() - interval '5 days'),
    ('O1015', 'u002', 'delivered', 129.00, now() - interval '12 days')
ON CONFLICT (id) DO NOTHING;

INSERT INTO order_items (id, order_id, product_id, quantity, unit_price) VALUES
    ('O1001-1', 'O1001', 'P001', 1, 89.00),
    ('O1002-1', 'O1002', 'P003', 1, 159.00),
    ('O1002-2', 'O1002', 'P005', 2, 224.00),
    ('O1015-1', 'O1015', 'P004', 1, 129.00)
ON CONFLICT (id) DO NOTHING;

INSERT INTO shipments (id, order_id, carrier, tracking_no, status, updated_at) VALUES
    ('SOO1001', 'O1001', '顺丰速运', 'SF214832269481', '已签收', now() - interval '1 day'),
    ('SOO1002', 'O1002', '顺丰速运', 'SF763595448017', '运输中', now() - interval '1 day')
ON CONFLICT (id) DO NOTHING;

INSERT INTO tickets (id, user_id, order_id, type, reason, status, created_at) VALUES
    ('T1007', 'u001', 'O1002', 'refund', '商品与描述不符，申请退款', 'pending_approval', now() - interval '4 days'),
    ('T1015', 'u002', 'O1015', 'refund', '尺码不合适，已退货退款', 'approved', now() - interval '10 days')
ON CONFLICT (id) DO NOTHING;

COMMIT;
