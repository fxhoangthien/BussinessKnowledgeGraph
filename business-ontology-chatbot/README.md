# Business Ontology Chatbot

Chatbot Hybrid GraphRAG tiếng Việt cho **Business OS Handbook**: trả lời từ ontology của dự án (`schema/`) và toàn bộ module Markdown hoàn chỉnh (`docs/`), kết hợp truy vấn đồ thị (alias, láng giềng, tác động luật, lộ trình học) với tìm kiếm TF-IDF theo từng section, sinh câu trả lời bằng Gemini và tự động chuyển sang trích xuất khi Gemini không khả dụng.

Giao diện là một trang tĩnh duy nhất (`static/index.html`) — không framework, không CDN — hiển thị chat Markdown an toàn, thẻ thực thể, chip quan hệ, thẻ trích dẫn module/section kèm snippet và điểm số.

## Yêu cầu

- Python 3.10+ (đã kiểm chứng trên 3.11)
- Node.js (chỉ để chạy trình dựng đồ thị sẵn có ở gốc repo)
- Gemini API key (tùy chọn — không có key thì chatbot chạy ở chế độ trích xuất)

## Cài đặt

Từ thư mục `business-ontology-chatbot/`:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows PowerShell
# source .venv/bin/activate       # macOS / Linux

pip install -r requirements.txt
```

## Chuẩn bị dữ liệu (bắt buộc trước lần chạy đầu tiên)

### 1. Dựng đồ thị — chạy từ **gốc repo**, không phải thư mục app

Trình dựng đồ thị là công cụ Node có sẵn của repo và phải được chạy từ thư mục gốc `BussinessKnowledgeGraph/` (nó ghi ra `graph/nodes.json`, `graph/edges.json`, `graph/stats.json` cạnh `docs/` và `schema/`):

```powershell
cd ..            # về gốc repo nếu đang ở business-ontology-chatbot/
node tools/build-graph.mjs
```

Nếu thiếu các file này, server vẫn khởi động nhưng `/api/v1/health` báo `graph_loaded: false` và `/api/v1/chat` trả về 503 kèm gợi ý chạy lại lệnh trên.

### 2. Dựng chỉ mục TF-IDF cho module — chạy từ thư mục app

```powershell
cd business-ontology-chatbot
python scripts/index_modules.py --reset
```

Script quét `docs/**/README.md`, chỉ lấy các module có trạng thái hoàn chỉnh, cắt theo heading (`##`/`###`), và lưu chỉ mục vào `data/index/` (thư mục này nằm trong `.gitignore`). Kết quả hiện tại: **4.643 chunk từ 80 module hoàn chỉnh**.

### 3. Kiểm tra đồ thị

```powershell
python scripts/validate_graph.py
```

Script báo lỗi (exit 1) khi thiếu file đồ thị hoặc không có module hoàn chỉnh nào; các cạnh "dangling" (trỏ tới node không tồn tại) chỉ là **cảnh báo**, không chặn chạy. Xem mục [Cảnh báo dangling-edge hiện tại](#cảnh-báo-dangling-edge-hiện-tại).

## Cấu hình Gemini

Sao chép `.env.example` thành `.env` trong thư mục app và điền key:

```env
GEMINI_API_KEY=<key thật của bạn>
GEMINI_MODEL=gemini-flash-latest
LLM_BACKEND=gemini
```

Lưu ý:

- Key giữ nguyên giá trị placeholder (`replace-me`, `changeme`, chuỗi rỗng, key ngắn hơn 10 ký tự…) sẽ bị từ chối; app tự chuyển sang backend `extractive` và mỗi câu trả lời kèm ghi chú fallback.
- Đặt `LLM_BACKEND=extractive` để tắt hẳn Gemini kể cả khi có key.
- Đường dẫn dữ liệu, `top_k`, model mặc định nằm trong `config.yaml`; biến môi trường trong `.env` ghi đè phần LLM.

## Chạy server

```powershell
uvicorn app.main:app --reload --port 8000
```

Mở giao diện chat tại <http://127.0.0.1:8000/>.

## Demo panel (bằng chứng / đồ thị / modules)

UI chia hai cột: chat trái, panel phải với tab **Bằng chứng**, **Đồ thị**, **Modules**.
Bằng chứng lấy từ `POST /api/v1/chat`. Đồ thị/modules dùng:

- `GET /api/v1/graph?mode=subgraph|full&seed_ids=&depth=&types=&limit=`
- `GET /api/v1/modules?q=&limit=`
- `GET /api/v1/modules/{code}`

## API

### `GET /api/v1/health`

```powershell
curl.exe http://127.0.0.1:8000/api/v1/health
```

> Trên Windows PowerShell, `curl` là alias của `Invoke-WebRequest` và không nhận các cờ `-X`/`-H`/`-d` kiểu curl. Dùng `curl.exe` (kèm sẵn trong Windows 10/11) như dưới đây, hoặc thay bằng `Invoke-RestMethod`.

```json
{
  "ready": true,
  "graph_loaded": true,
  "index_ready": true,
  "llm_backend": "gemini",
  "node_count": 225,
  "edge_count": 1775,
  "chunk_count": 4643,
  "hints": []
}
```

Khi thiếu đồ thị hoặc chỉ mục, `ready` là `false` và `hints` chứa lệnh cần chạy lại.

### `POST /api/v1/chat`

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/chat `
  -H "Content-Type: application/json" `
  -d '{"message": "BLLĐ thay đổi ảnh hưởng module nào?", "top_k": 5}'
```

Hoặc dùng cú pháp PowerShell thuần:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v1/chat -Method Post `
  -ContentType 'application/json' `
  -Body '{"message": "BLLĐ thay đổi ảnh hưởng module nào?", "top_k": 5}'
```

Phản hồi (rút gọn):

```json
{
  "answer": "…câu trả lời Markdown có trích dẫn mã module/section…",
  "citations": [
    {
      "module_code": "HR02",
      "module_name": "…",
      "section": "…",
      "source_path": "docs/…/README.md",
      "score": 0.42,
      "snippet": "…"
    }
  ],
  "entities": [
    { "id": "LAW-BLLĐ-2019", "type": "Law", "label": "Bộ Luật Lao Động 2019", "aliases": ["BLLĐ 2019", "45/2019/QH14"] }
  ],
  "relations": [
    { "type": "regulated_by", "from_id": "MOD-HR02", "to_id": "LAW-BLLĐ-2019", "label": "… — regulated_by → …" }
  ],
  "source_title": "Business OS Handbook",
  "retrieval_backend": "hybrid_graph_tfidf",
  "llm_backend": "gemini",
  "fallback_note": null,
  "intent": "law_impact"
}
```

Câu hỏi ví dụ theo từng intent:

| Intent | Câu hỏi |
|--------|---------|
| `module_explain` | `HR02 dạy những gì?` |
| `law_impact` | `BLLĐ thay đổi ảnh hưởng module nào?` |
| `entity_lookup` | `SCOR được dạy ở đâu?` / `Vinamilk xuất hiện trong case nào?` |
| `learning_path` | `Lộ trình từ HR01 đến HR03?` |
| `open_qa` | Câu hỏi tự do về nội dung module hoàn chỉnh |

### `GET /api/v1/entities/{entity_id}`

```powershell
curl.exe http://127.0.0.1:8000/api/v1/entities/MOD-HR02
```

Trả về thẻ thực thể (`id`, `type`, `label`, `aliases`, `properties`); 404 dạng JSON nếu không tìm thấy, 503 nếu đồ thị chưa nạp.

## Kiểm thử

```powershell
python -m pytest            # toàn bộ suite
python -m pytest tests/test_static_ui.py -v   # riêng contract UI tĩnh
```

## Cảnh báo dangling-edge hiện tại

`python scripts/validate_graph.py` trên dữ liệu hiện tại báo **Graph valid: 225 nodes, 1775 edges, 80 complete modules (15 dangling-edge warnings)**. 15 cạnh sau trỏ tới mã module chưa tồn tại trong `graph/nodes.json` (lỗi nội dung nguồn ở `docs/`/`schema/`, không phải lỗi của app; các cạnh này được bỏ qua khi truy vấn):

```text
MOD-AC01  -> MOD-FN01
MOD-AC02  -> MOD-FN01
MOD-AC02  -> MOD-FN02
MOD-AC03  -> MOD-FN03
MOD-AC04  -> MOD-FN01
MOD-FIN04 -> MOD-LG03
MOD-AC05  -> MOD-LG03
MOD-LG03  -> MOD-TAX03
MOD-SC01  -> MOD-MF01
MOD-LAW03 -> MOD-MF06
MOD-BT01  -> MOD-M01
MOD-BT01  -> MOD-M02
MOD-BT01  -> MOD-L01
MOD-BT01  -> MOD-PR01
MOD-BT01  -> MOD-IN01
```

Đa số là tham chiếu tới mã cũ/chưa chuẩn hóa (ví dụ `MOD-FN01` thay vì `MOD-FIN01`, `MOD-M01`/`MOD-L01` là mã rút gọn). Muốn xóa cảnh báo, sửa tham chiếu trong nội dung nguồn rồi chạy lại `node tools/build-graph.mjs`.

## Giới hạn đã biết (v1)

- Chưa có Concept registry — quan hệ `defines` thưa; chatbot vẫn trả lời từ text module và các thực thể sẵn có.
- Không chat đa lượt, không streaming, không auth, không Neo4j/Chroma.
- Chỉ các module hoàn chỉnh được lập chỉ mục; module placeholder bị bỏ qua.
