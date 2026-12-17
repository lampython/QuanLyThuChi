# CHANGELOG — Sổ Thu Chi Thông Minh

## 2026-12-17 (v1.9.0)
- Tự động dò danh sách model khả dụng từ Google Gemini (`/v1beta/models`) theo đúng API Key của từng người dùng, ưu tiên các model ổn định mới nhất (`gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-3.8-flash`...), tự lưu cache model chạy mượt và tự động nhảy model dự phòng hoặc model Google gợi ý khi gặp model ngừng hỗ trợ (`gemini-2.5-flash` cho user mới).

## 2026-12-17 (v1.8.9)
- Bổ sung dòng hiển thị phiên bản phần mềm (`v1.8.9`, đồng bộ động theo `CURRENT_APP_VERSION`) vào bên trong Menu Tài khoản (`#settingsMenuPopup`) và chân Modal Đăng nhập/Đăng ký (`#authModal`) để kiểm tra nhanh phiên bản đang chạy mà vẫn giữ sạch giao diện ngoài.

## 2026-12-17 (v1.8.8)
- Khắc phục lỗi chụp ảnh trên điện thoại tự thoát về màn hình chính: tích hợp Camera chụp hóa đơn trực tiếp ngay trong ứng dụng (`#inAppCameraModal` via `getUserMedia`) để không bị Android/PWA kill tab khi mở app Camera hệ thống.
- Tự động vẽ lại qua Canvas để xóa sạch siêu dữ liệu EXIF/vị trí & nén gọn ảnh hóa đơn về tối đa `1600px` (`JPEG 0.88`), thêm xác nhận đồng ý trước lần gửi đầu tiên tới Google Gemini, chặn SW tự reload giữa chừng khi đang thao tác Camera/Quét bill.
- Bổ sung trang `/privacy`, `/terms`, thông báo minh bạch API Key / Supabase / phân quyền / cam kết file Backup & Excel không chứa Key, kèm header bảo mật & CSP trong `_headers`.

## 2026-12-17 (v1.8.7)
- Nâng cấp thông báo thiếu API Key khi quét hóa đơn thành toast 2 dòng gọn gàng (`Chưa có API Key` + nút `Cài ngay` màu xanh nhỏ hơn bấm mở thẳng hộp nhập `API KEY`).
- Gỡ bỏ toàn bộ nhãn/chú thích `QuickPick` thừa trên giao diện Quét Hóa Đơn & Bill AI và mã nguồn.

## 2026-12-17 (v1.8.6)
- Tái cấu trúc Menu Tài khoản gọn đẹp, không thanh cuộn: `Share`, `Logs` (chỉ hiện khi đăng nhập), `Alert` (tự cài nhiều khung giờ nhắc chuông), `API KEY`, `Record Draft`, hàng đôi `Excel | Dán Note` (trên Mobile), hàng đôi `Backup | Restore`, `Install App`.
- Cập nhật nút Excel trên Header thành icon tải xuống + chữ `Excel`.
- Bổ sung xin quyền thông minh 1 lần (nếu đã cấp thì bỏ qua) cho: Thông báo chuông (`Alert`), Micro (khi dùng ghi âm), và Camera/Ảnh (`Quét Bill`).

## 2026-12-17 (v1.8.5)
- Làm gọn toàn bộ tooltip (`title` / `data-tooltip`) thành nhãn ngắn gọn 2–4 từ, bỏ thuật ngữ nội bộ và trang bị custom pill tooltip tự căn mép màn hình trên Desktop.

## 2026-12-17 (v1.8.4)
- Tắt hoàn toàn banner/dòng hiển thị phiên bản ra giao diện ngoài (`#updateAppBanner`, tiêu đề trang, menu).
- Chuyển sang cơ chế tự động cập nhật ngầm khi tải/tải lại trang (`sw.js` Network-First `no-cache` cho HTML/JS/CSS + `updateViaCache: 'none'` + `silentAutoUpdateOnLoad` kiểm tra `version.json` và tự làm mới sạch URL).
- Sửa lỗi trình duyệt tự điền Email tài khoản (`lqt.dant@gmail.com`) vào ô tìm kiếm `#searchInput` gây ẩn toàn bộ bảng giao dịch (`0 giao dịch`).
- Khử lỗi nhân đôi giao dịch khi đồng bộ Offline/Cloud do lệch đồng hồ (`t.local_timestamp > lastSyncTs` trên bản ghi `synced`) và lỗi không cập nhật/crash khi sửa, xóa, khôi phục JSON hoặc dán ghi chú hàng loạt.
- Loại bỏ lỗi console `404 /api/status` khi chạy bản tĩnh trên Netlify.

## 2026-12-16
- Bổ sung file neo còn thiếu (SYSTEM.md/VERSION/CHANGELOG.md tùy dự án) trong đợt xử lý cột “Việc xử lý tiếp” của sổ rà soát dự án, đối soát từ PROGRESS.md/README.md và báo cáo Pha 1/Pha 2 ngày 15/12/2026.
- Không sửa code nghiệp vụ, không ghi đè file có sẵn trong đợt này.

## Trước 2026-12-16
- Chưa có CHANGELOG.md ở thư mục gốc; lịch sử thay đổi trước đó chưa được đối soát vào file này.
