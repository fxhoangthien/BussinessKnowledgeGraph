---
code: CS00
name: Case Studies Index
domain: Case Studies
status: complete
level: All
prerequisites: []
related_modules: []
---

# 22 — Case Studies (Nghiên Cứu Tình Huống)

> Thư viện tình huống doanh nghiệp thực tế — chủ yếu Việt Nam — để **áp dụng** các framework trong handbook vào bối cảnh cụ thể, có số liệu, có kết quả, có bài học.

---

## Vì sao có domain này?

Framework không có case study là lý thuyết suông. Mỗi case study ở đây là một **bài kiểm tra thực tế**: framework nào đã được dùng, nó hoạt động ra sao trong điều kiện VN, và cái bẫy nào khiến nhiều doanh nghiệp áp dụng sai.

Mỗi case study được viết theo cùng một cấu trúc để dễ so sánh và dễ cho AI agent trích xuất:

```
1. Snapshot        ← Công ty, ngành, quy mô, timeline một dòng
2. Bối cảnh        ← Điều gì đang xảy ra trước khi câu chuyện bắt đầu
3. Thách thức      ← Vấn đề cốt lõi cần giải quyết
4. Chiến lược      ← Quyết định & framework được áp dụng
5. Thực thi        ← Cách triển khai, mốc thời gian
6. Kết quả         ← Số liệu định lượng (doanh thu, thị phần, margin...)
7. Bài học         ← Điều rút ra được — cả thành công lẫn thất bại
8. Liên kết module ← Module nào trong handbook giải thích cơ chế
9. Diagnostic      ← Câu hỏi để soi chiếu vào doanh nghiệp của bạn
```

---

## Điều hướng

Case study được index theo **3 trục** — cùng một case có thể xuất hiện ở nhiều trục.

### 📊 Theo ngành — [by-industry/](by-industry/)

| Case | Công ty | Chủ đề chính |
|------|---------|--------------|
| [FMCG — Vinamilk](by-industry/CS-fmcg-vinamilk.md) | Vinamilk | Giữ ngôi vương ngành sữa, chiến lược thị phần & xuất khẩu |
| [FMCG — Masan](by-industry/CS-fmcg-masan.md) | Masan Group | M&A xây hệ sinh thái tiêu dùng, tích hợp WinCommerce |
| [E-commerce — Cuộc chiến đốt tiền](by-industry/CS-ecommerce-shopee-tiki-lazada.md) | Shopee / Tiki / Lazada | Unit economics, GMV vs lợi nhuận, cuộc đua thị phần |
| [Fintech — MoMo](by-industry/CS-fintech-momo.md) | MoMo | Từ ví điện tử đến super app, hành trình gọi vốn Series E |
| [Technology — FPT](by-industry/CS-tech-fpt.md) | FPT Corporation | Từ công ty tin học nội địa đến IT services toàn cầu |
| [Manufacturing — Samsung VN](by-industry/CS-manufacturing-samsung-vn.md) | Samsung Vietnam | FDI, chuỗi cung ứng nội địa hóa, quản trị sản xuất quy mô lớn |
| [Logistics — GHN vs GHTK](by-industry/CS-logistics-ghn-ghtk.md) | GHN / GHTK | Cuộc đua last-mile, tự động hóa kho, đơn vị kinh tế giao hàng |

### 📈 Theo quy mô — [by-size/](by-size/)

| Case | Công ty | Chủ đề chính |
|------|---------|--------------|
| [Startup → Unicorn — VNG](by-size/CS-startup-vng.md) | VNG | Kỳ lân đầu tiên của VN, từ game đến nền tảng, hành trình IPO |
| [Large Enterprise — Vingroup](by-size/CS-large-vingroup.md) | Vingroup | Mô hình conglomerate, đặt cược VinFast, phân bổ vốn |
| [SME — Con đường tăng trưởng](by-size/CS-sme-growth.md) | SME điển hình VN | Từ hộ kinh doanh lên công ty, chuyên nghiệp hóa quản trị |

### 🎯 Theo chủ đề — [by-topic/](by-topic/)

| Case | Chủ đề | Bài học cốt lõi |
|------|--------|-----------------|
| [Chuyển đổi số](by-topic/CS-digital-transformation.md) | Digital Transformation | Techcombank, Thế Giới Di Động — số hóa từ lõi |
| [M&A tại Việt Nam](by-topic/CS-mergers-acquisitions.md) | M&A | Masan–VinCommerce, Thaco–HAGL Agrico, ThaiBev–Sabeco |
| [Turnaround & Tái cấu trúc](by-topic/CS-turnaround.md) | Turnaround | HAGL, các doanh nghiệp vượt khủng hoảng nợ |
| [Thất bại & Bài học](by-topic/CS-failures.md) | Failure Analysis | Startup VN đóng cửa, đốt tiền sai, mở rộng quá sớm |

---

## Cách dùng thư viện case study

| Bạn là | Dùng thế nào |
|--------|--------------|
| Người học | Đọc case sau khi học framework tương ứng — kiểm tra hiểu biết |
| Consultant | Trích analogous case cho client pitch, so sánh benchmark ngành |
| CEO / Founder | Học từ quyết định của công ty cùng ngành/quy mô |
| Giảng viên | Dùng làm bài tập tình huống — mỗi case có Diagnostic Questions |
| AI Agent | Trích structured facts (Snapshot + Kết quả) để so sánh định lượng |

---

## Nguyên tắc biên soạn

**Số liệu có nguồn.** Mọi con số (doanh thu, thị phần, funding) đều dẫn từ báo cáo tài chính công khai, báo chí chính thống, hoặc báo cáo ngành. Khi số liệu là ước tính, ghi rõ "ước tính".

**Trung thực với thất bại.** Case study không phải bài PR. Thất bại được phân tích thẳng thắn vì đó là nơi bài học đắt giá nhất.

**Gắn với framework.** Mỗi case chỉ rõ module nào trong handbook giải thích cơ chế đằng sau — case study là điểm áp dụng, không thay thế lý thuyết.

**VN làm trọng tâm.** Case quốc tế (Amazon, WeWork...) chỉ dùng khi minh họa nguyên lý chưa có case VN tương đương rõ ràng.

---

→ Về [Roadmap](../00-roadmap/README.md) · [Templates](../23-templates/) · [Glossary](../25-glossary/)
