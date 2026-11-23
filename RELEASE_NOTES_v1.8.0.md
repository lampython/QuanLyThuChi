# 🚀 NHẬT KÝ PHÁT HÀNH - PHIÊN BẢN v1.8.0

> **Ngày phát hành**: 22/11/2026  
> **Người chỉ đạo**: Sếp Lam  
> **Hệ thống**: Sổ Thu Chi Thông Minh (SmartFinance Pro)  
> **Điểm nhấn đột phá**: Tích hợp công nghệ Quét Hóa Đơn & Bill AI thế hệ mới từ QuickPick Vision

---

## 🧾 1. TÍNH NĂNG MỚI: QUÉT HÓA ĐƠN & BILL AI (QUICKPICK VISION)

Hệ thống Sổ Thu Chi chính thức được trang bị động cơ AI Vision bóc tách hóa đơn hàng đầu, kế thừa toàn bộ sức mạnh và trải nghiệm tương tác từ phần mềm QuickPick:

### 📸 A. Đa dạng phương thức nhập liệu 1-Chạm:
- **Kéo & Thả**: Kéo thả ảnh hóa đơn, bill tính tiền hoặc file PDF vào vùng thả bất kỳ lúc nào.
- **Chọn file từ thiết bị**: Hỗ trợ `.jpg`, `.jpeg`, `.png`, `.webp` và `.pdf` (tự động phân tích nhiều trang).
- **Chụp ảnh trực tiếp bằng Camera**: Hỗ trợ mở camera điện thoại hoặc webcam máy tính để chụp hóa đơn tức thì.
- **Dán trực tiếp từ Clipboard (`Ctrl + V`)**: Chụp màn hình Zalo, Facebook, ứng dụng ngân hàng rồi bấm `Ctrl + V` là quét ngay mà không cần lưu file trung gian.
- **Quét Bill Nhanh Trong Form Thêm Giao Dịch (`txModal`)**: Nút "Quét bill" nằm ngay cạnh ô AI Nhập Nhanh, bấm 1 chạm để tự động điền Số tiền, Tên nơi bán, Ngày tháng và tự động nạp toàn bộ danh mục món con vào `sub_items`!

### 🔍 B. Trình xem Split-View tương tác chuyên nghiệp:
- **Cột Trái (Image Preview Stage)**:
  - Xem trước hình ảnh / PDF gốc với phông nền tối tôn vinh chứng từ trắng.
  - Phóng to / thu nhỏ linh hoạt bằng nút bấm hoặc con lăn chuột (`Wheel Zoom`).
  - Kéo di chuyển ảnh tự do (`Pan / Drag`) để soi kỹ từng chi tiết con số.
  - Xoay ảnh 90° (`Rotate`) khi ảnh chụp từ điện thoại bị xoay ngang/ngược.
  - Chuyển trang mượt mà (`Page Navigation`) đối với file PDF nhiều trang.
  - Nút "Quét lại" theo góc xoay mới.
- **Cột Phải (Dữ liệu bóc tách được & Chỉnh sửa trực tiếp)**:
  - Đơn vị bán / Siêu thị / Nhà cung cấp (Tự động phục hồi tiếng Việt có dấu).
  - Ngày lập hóa đơn, Số hóa đơn, Mã số thuế.
  - Thẻ thống kê tài chính 4 chỉ số: Tổng thanh toán, Tiền hàng, Thuế VAT, Giảm giá.
  - Bảng danh sách chi tiết từng món: STT, Tên món / quy cách, ĐVT, Số lượng, Đơn giá, Thành tiền.
  - Khả năng tương tác thời gian thực: Click vào bất kỳ ô nào để sửa Tên, ĐVT, Số lượng, Đơn giá; tự động tính toán lại Tổng tiền; thêm dòng món mới hoặc xóa món thừa.

### 🧠 C. Động cơ Math Self-Audit & Phân loại danh mục tự động:
- **Chuẩn hóa tiền tệ Việt Nam (VND)**: Triệt tiêu hoàn toàn lỗi nhầm dấu chấm (.) và dấu phẩy (,) hàng nghìn thành số thập phân.
- **Chống lỗi teo nhỏ số tiền**: Tự động phục hồi tỉ lệ 1000 nếu hóa đơn bị chia nhỏ.
- **Chống trừ chiết khấu 2 lần (`Anti-Double Discount Anomaly`)**: Đảm bảo công thức `subtotal - discount + vat = total_payment` chuẩn xác 100%.
- **Tự động phân loại danh mục**: Tự động nhận diện ngành hàng (Ăn uống `cat_food`, Mua sắm `cat_shopping`, Xăng xe `cat_fuel`, Hóa đơn dịch vụ `cat_utilities`, Y tế `cat_health`, Nhà cửa `cat_house`, v.v.) cho cả hóa đơn và từng món hàng.

### 💾 D. Hành động lưu trữ & xuất báo cáo:
- **Lưu Vào Sổ Thu Chi**: Tạo 1 giao dịch tổng trong Sổ, toàn bộ danh sách mặt hàng được lưu trữ dưới dạng `sub_items` để tra cứu và phân tích chi tiêu sau này.
- **Tách Khoản Riêng**: Tùy chọn chia nhỏ từng món hàng thành các giao dịch riêng biệt nếu muốn theo dõi độc lập.
- **Xuất File Excel (.xlsx) Chuẩn Kế Toán**: Xuất bảng kê chi tiết hóa đơn ra file Excel có viền nét, màu sắc và định dạng số tiền VND trang nhã.

---

## ⚡ 2. KIẾN TRÚC BACKEND & OFFLINE-FIRST
- **Động cơ OCR Hybrid**:
  - *Nòng 0*: Fast-Track Deterministic PDF Parser trích xuất trực tiếp HĐĐT gốc qua `pypdfium2` & `pdfplumber` trong `< 0.3s`, không tốn quota AI.
  - *Nòng 1*: Hybrid Vector Text Gemini AI bóc tách siêu tốc.
  - *Nòng 2*: Multimodal Gemini Vision AI xử lý ảnh chụp và tài liệu scan.
- **Client-Side AI Fallback**: Hoạt động mượt mà cả khi chạy qua máy chủ Python local lẫn khi mở PWA trên điện thoại nhờ cơ chế gọi trực tiếp Gemini API trên trình duyệt.
