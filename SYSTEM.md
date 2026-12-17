# SYSTEM — Sổ Thu Chi Thông Minh (QuickPick Vision AI)

> Bổ sung ngày 16/12/2026 trong đợt xử lý cột “Việc xử lý tiếp” của sổ rà soát dự án. Nguồn đối soát: PROGRESS.md/README.md hiện có, danh sách thư mục gốc, sổ Excel rà soát 15/12/2026 và báo cáo Pha 1/Pha 2 ngày 15/12/2026. File này chỉ ghi nhận hiện trạng đã kiểm chứng, không suy đoán tính năng chưa có bằng chứng.

## Dự án làm gì
Quản lý thu chi, web + server.py (PROGRESS.md Pha 1, 15/12/2026).

## Điểm vào (entry)
index.html, server.py, Chay_App.bat

## Thành phần chính ở thư mục gốc
backend/, js/, css/, libs/, các file đặc tả JSON ở gốc

## Luồng tổng quát
```mermaid
flowchart LR
    A[Điểm vào] --> B[Xử lý nghiệp vụ]
    B --> C{Lỗi / blocker}
    B --> D[Đầu ra / dữ liệu]
```

## Blocker / rủi ro đã ghi nhận
Nhiều file đặc tả JSON, cần đối chiếu bản đang dùng thật và nơi lưu dữ liệu thật. Pha 2: py_compile/node --check pass.

## Bước tiếp theo đã chốt ở Pha 1/Pha 2
Chạy thử server cục bộ bằng dữ liệu mẫu, xác định nơi lưu dữ liệu.

## Quy chuẩn tiếp quản
Đọc PROGRESS.md → HANDOFF.md (nếu có) → SYSTEM.md → README.md, VERSION, CHANGELOG.md trước khi sửa code; chốt luồng và phạm vi file; kiểm chứng thật sau lần sửa cuối; cập nhật PROGRESS.md khi bàn giao.
