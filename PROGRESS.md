# PROGRESS — Sổ Thu Chi Thông Minh

- **Cập nhật gần nhất**: 2026-12-17 (v1.9.0 — Deploy live `https://thuchivn.netlify.app`)
- **Ưu tiên trong sổ**: P2 - xác minh còn sống hay lưu trữ
- **File neo hiện có**: README.md

## Đã hoàn thành
- [x] Rà soát thư mục và file neo ngày 15/12/2026, ghi vào sổ Excel rà soát dự án.
- [x] Sửa triệt để lỗi cập nhật phiên bản (`v1.8.4`), tắt banner hiển thị phiên bản ra ngoài, bật cơ chế tự cập nhật ngầm khi reload.
- [x] Chặn autofill email vào ô tìm kiếm `#searchInput`, sửa lỗi sync/CRUD/404 và kiểm thử E2E 10/10 trên `https://thuchivn.netlify.app`.
- [x] Làm gọn toàn bộ tooltip & bổ sung compact custom tooltip pill trên Desktop (`v1.8.5`).
- [x] Làm gọn Menu Tài khoản (Share, Logs, Alert đa khung giờ, API KEY, Record Draft, Backup/Restore, Install App, nút Excel), bổ sung xin quyền thông minh 1 lần cho Alert, Micro và Camera/Ảnh (`v1.8.6`).
- [x] Thông báo thiếu API Key 2 dòng kèm nút thao tác nhanh `Cài ngay` & loại bỏ hoàn toàn nhãn `QuickPick` (`v1.8.7`).
- [x] Sửa lỗi chụp ảnh mobile bị văng về màn hình chính: bổ sung Camera trực tiếp trong app (`#inAppCameraModal`), xóa EXIF/GPS & nén ảnh, xác nhận trước khi gửi AI, bổ sung `/privacy`, `/terms`, CSP/security headers & thông báo minh bạch (`v1.8.8`).
- [x] Hiển thị số phiên bản (`v1.8.9`) trong Menu Tài khoản và hộp Đăng nhập/Đăng ký (`#authModal`) (`v1.8.9`).
- [x] Nâng cấp bộ tự động dò & chuyển đổi model Gemini ổn định (`discoverGeminiModels` via `/v1beta/models` + tự nhảy sang `gemini-3.5-flash-lite` / `3.6` / `3.8`) cho cả Quét Hóa Đơn, Giọng nói và Python backend (`v1.9.0`).

## Đang thực hiện / Tiếp theo
- [ ] Pha 1: đọc SYSTEM.md/README.md (nếu có), chốt dự án làm gì, đang dừng ở đâu, blocker hiện tại; xác minh còn sống hay chuyển lưu trữ.
- [ ] Pha 2: chốt luồng xử lý (flowchart LR) và phạm vi file trước khi sửa code.
- [ ] Xác định lệnh build/test thật và chạy kiểm chứng sau lần sửa cuối.


## Pha 1 đã chốt (15/12/2026)
- **Dự án làm gì**: Quản lý thu chi, web + server.py
- **Entry**: index.html, server.py, Chay_App.bat
- **Blocker/rủi ro**: Nhiều file đặc tả JSON, đối chiếu bản đang dùng thật
- **Bước tiếp theo**: Chạy thử server cục bộ, kiểm tra dữ liệu thật lưu ở đâu
- **Kết luận**: Còn sống
