# -*- coding: utf-8 -*-
"""
Module xử lý OCR và nhận diện thông tin hóa đơn, bill tính tiền, phiếu thu chi
bằng Google Gemini Vision AI kết hợp Fast-Track PDF Parser.
"""

import os
import sys
import json
import base64
import io
import re
import time
import threading
from PIL import Image

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
CONFIG_FILE = os.path.join(CURRENT_DIR, "config.json")

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"gemini_api_key": os.environ.get("GEMINI_API_KEY", "")}

def save_config(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[ocr_engine] Lỗi lưu config: {e}")

_pdfium_lock = threading.Lock()

def pdf_to_images(pdf_bytes_or_path):
    """Chuyển đổi các trang trong PDF thành danh sách PIL Images (Thread-Safe Mutex Guard)."""
    with _pdfium_lock:
        images = []
        try:
            import pypdfium2 as pdfium
            pdf = pdfium.PdfDocument(pdf_bytes_or_path)
            for page in pdf:
                pil_img = page.render(scale=2).to_pil()
                images.append(pil_img)
            try:
                pdf.close()
            except Exception:
                pass
        except Exception as e:
            err_msg = str(e).lower()
            if "password" in err_msg or "encrypted" in err_msg:
                raise ValueError("File PDF có mật khẩu bảo vệ! Vui lòng mở khóa trước khi quét.")
            raise
        return images

def load_file_as_images(file_path_or_bytes, filename=""):
    """Đọc file ảnh hoặc file PDF thành danh sách PIL Images."""
    try:
        is_pdf = filename.lower().endswith(".pdf") or (isinstance(file_path_or_bytes, str) and file_path_or_bytes.lower().endswith(".pdf"))
        if is_pdf:
            return pdf_to_images(file_path_or_bytes)
        else:
            if isinstance(file_path_or_bytes, (bytes, bytearray)):
                img = Image.open(io.BytesIO(file_path_or_bytes))
            else:
                img = Image.open(file_path_or_bytes)
            if img.mode != "RGB":
                img = img.convert("RGB")
            return [img]
    except ValueError:
        raise
    except Exception as e:
        print(f"[ocr_engine] Lỗi khi đọc file ảnh {filename}: {e}")
        return []

INVOICE_PROMPT = """
Bạn là chuyên gia kế toán và bóc tách dữ liệu hóa đơn, bill tính tiền, phiếu xuất kho, biên lai thu chi tiếng Việt chuyên nghiệp hàng đầu.
Hãy phân tích hình ảnh chứng từ này (hóa đơn VAT, phiếu thanh toán, bill siêu thị, phiếu thu chi, hóa đơn bán lẻ) và trích xuất toàn bộ thông tin chi tiết thành định dạng JSON chuẩn.

Yêu cầu cụ thể:
1. Đọc chính xác Đơn vị bán / Nhà cung cấp (seller_name):
   - Đọc hoặc suy luận có ĐẦY ĐỦ DẤU TIẾNG VIỆT CHUẨN XÁC theo ngữ cảnh (Ví dụ: "Công ty TNHH Vòng Tay Bè Bạn", "Siêu Thị WinMart+", "Bách Hóa Xanh", "Cửa hàng Phúc Long Coffee & Tea", "Petrolimex Cửa Hàng Xăng Dầu Số 12").
   - Đọc số điện thoại (seller_phone), địa chỉ (seller_address), mã số thuế (seller_tax_code) nếu có.
2. Đọc chính xác Đơn vị mua / Khách hàng (buyer_name) và Địa chỉ mua (buyer_address) nếu có.
3. Đọc chính xác Số hóa đơn / Số phiếu (invoice_number): ví dụ "HD042677", "0012345", "POS-9812"...
4. Đọc chính xác Ngày giờ lập phiếu (invoice_date): định dạng ngày tháng (ví dụ: "22/11/2026" hoặc "22/11/2026 14:30").
5. Bóc tách từng dòng mặt hàng trong bảng hoặc danh sách món (items):
   - item_no: số thứ tự (int)
   - item_name: tên đầy đủ của hàng hóa, dịch vụ, món ăn thức uống
   - unit: đơn vị tính (Cái, Chai, Lon, Ly, Hộp, Gói, Phần, Kg, Lít...)
   - quantity: số lượng (float/int)
   - unit_price: đơn giá (float/int)
   - discount: chiết khấu/giảm giá của dòng này (nếu có)
   - amount: thành tiền chưa thuế của dòng (float/int). QUY TẮC BẮT BUỘC: Nếu ở chân hóa đơn có trường Chiết khấu / Giảm giá (discount), thì 'amount' của từng dòng PHẢI là thành tiền trước chiết khấu (quantity * unit_price), để tổng các dòng cộng lại bằng subtotal (tiền hàng trước CK).
   - vat_rate: phần trăm thuế VAT (float, ví dụ 8, 10, 5, nếu không ghi thì để 0)
   - vat_amount: tiền thuế VAT của dòng hàng hóa này (float)
   - total_line_amount: thành tiền ĐÃ CÓ THUẾ GTGT của dòng này (float)
6. QUY TẮC BẮT BUỘC VỀ ĐỊNH DẠNG TIỀN TỆ VIỆT NAM (VND) VÀ DẤU PHÂN CÁCH:
   - Tiền Việt Nam (VND) KHÔNG CÓ XU LẺ hay tiền hào lẻ dưới 1 đồng.
   - Dấu chấm (.) hoặc dấu phẩy (,) ngăn cách giữa các cụm 3 chữ số trên hóa đơn (như "50.000", "200.000", "14.815", "8.333", "840.000") là DẤU PHÂN CÁCH HÀNG NGHÌN, TUYỆT ĐỐI KHÔNG ĐƯỢC COI LÀ SỐ THẬP PHÂN!
   - BẠN BẮT BUỘC PHẢI TRẢ VỀ SỐ NGUYÊN ĐẦY ĐỦ:
     + "50.000" -> 50000 (TUYỆT ĐỐI KHÔNG xuất 50 hay 50.0)
     + "200.000" -> 200000 (TUYỆT ĐỐI KHÔNG xuất 200 hay 200.0)
     + "840.000" -> 840000 (TUYỆT ĐỐI KHÔNG xuất 840)
   - Đối soát với dòng "Số tiền bằng chữ" (nếu có): Nếu chữ ghi "Tám trăm bốn mươi nghìn đồng", total_payment chắc chắn là 840000!
7. Đọc chính xác 4 chỉ số tài chính ở chân chứng từ:
   - subtotal: Tiền hàng trước thuế.
   - discount: Tổng tiền chiết khấu / giảm giá / voucher khuyến mãi (nếu có).
   - vat_total: Tổng tiền thuế VAT.
   - total_payment: Tổng tiền thanh toán thực tế khách phải trả (= subtotal - discount + vat_total).
8. Chỉ trả về DUY NHẤT một chuỗi JSON hợp lệ, KHÔNG kèm markdown code block (không dùng ```json ... ```), theo đúng cấu trúc:

{
  "seller_name": "Tên đơn vị bán / Siêu thị / Cửa hàng",
  "seller_tax_code": "Mã số thuế bên bán",
  "seller_address": "Địa chỉ",
  "seller_phone": "Số điện thoại",
  "buyer_name": "Tên khách hàng / bên mua",
  "buyer_address": "Địa chỉ bên mua",
  "invoice_number": "Số hóa đơn hoặc mã phiếu",
  "invoice_date": "DD/MM/YYYY",
  "items": [
    {
      "item_no": 1,
      "item_name": "Tên món / sản phẩm",
      "unit": "Ly",
      "quantity": 2.0,
      "unit_price": 45000.0,
      "discount": 0.0,
      "amount": 90000.0,
      "vat_rate": 8.0,
      "vat_amount": 7200.0,
      "total_line_amount": 97200.0
    }
  ],
  "subtotal": 90000.0,
  "discount": 0.0,
  "vat_total": 7200.0,
  "total_payment": 97200.0,
  "note": "Ghi chú thêm nếu có"
}
"""

def normalize_vietnamese_invoice_numbers(data: dict) -> dict:
    """
    Tự động chuẩn hóa toàn diện các trường số học của hóa đơn Việt Nam:
    1. Khử triệt để nhầm lẫn dấu chấm (.) hoặc dấu phẩy (,) hàng nghìn thành số thập phân.
    2. Tự động phục hồi tỉ lệ 1:1000 nếu các số bị chia nhỏ (50.000 -> 50, 840.000 -> 840).
    3. Đảm bảo toàn bộ unit_price, amount, subtotal, vat_total, total_payment là số nguyên VND chuẩn xác.
    """
    if not isinstance(data, dict):
        return data

    def _parse_val(val, is_qty=False):
        if val is None or val == "":
            return 0.0
        if isinstance(val, (int, float)):
            return float(val)
        s = str(val).strip()
        if not s:
            return 0.0
        s = re.sub(r"[^\d.,\-]", "", s)
        if not s:
            return 0.0
        if "." in s and "," in s:
            last_dot = s.rfind(".")
            last_comma = s.rfind(",")
            if last_dot > last_comma:
                s = s.replace(",", "")
            else:
                s = s.replace(".", "").replace(",", ".")
            try:
                return float(s)
            except Exception:
                return 0.0
        match_3 = re.search(r"[,.](\d{3})(?:[,.](\d{3}))*$", s)
        if match_3 and not is_qty:
            s = re.sub(r"[,.]", "", s)
            try:
                return float(s)
            except Exception:
                return 0.0
        s = s.replace(",", ".")
        try:
            return float(s)
        except Exception:
            return 0.0

    items = data.get("items", [])
    for it in items:
        it["quantity"] = _parse_val(it.get("quantity"), is_qty=True) or 1.0
        it["unit_price"] = _parse_val(it.get("unit_price"))
        it["amount"] = _parse_val(it.get("amount"))
        it["discount"] = _parse_val(it.get("discount"))
        it["vat_rate"] = _parse_val(it.get("vat_rate"), is_qty=True)
        it["vat_amount"] = _parse_val(it.get("vat_amount"))
        it["total_line_amount"] = _parse_val(it.get("total_line_amount"))

        amt = float(it["amount"] or 0)
        v_amt = float(it["vat_amount"] or 0)
        v_rate = float(it["vat_rate"] or 0)
        tot_line = float(it["total_line_amount"] or 0)

        if tot_line == 0:
            if v_amt > 0:
                tot_line = round(amt + v_amt)
            elif v_rate > 0:
                v_amt = round(amt * (v_rate / 100.0))
                it["vat_amount"] = v_amt
                tot_line = round(amt + v_amt)
            else:
                tot_line = amt
            it["total_line_amount"] = tot_line
        elif v_amt == 0 and tot_line > amt:
            v_amt = round(tot_line - amt)
            it["vat_amount"] = v_amt

    subtotal = _parse_val(data.get("subtotal"))
    discount = _parse_val(data.get("discount"))
    vat_total = _parse_val(data.get("vat_total") or data.get("vat_amount"))
    total_payment = _parse_val(data.get("total_payment") or data.get("total_amount"))

    # PHÁT HIỆN LỖI TEO NHỎ TOÀN BỘ HÓA ĐƠN DO NHẦM DẤU PHÂN CÁCH NGHÌN THÀNH SỐ THẬP PHÂN
    invoice_scaled_down = False
    if (0 < total_payment < 2000) or (total_payment == 0 and 0 < subtotal < 2000):
        invoice_scaled_down = True
    elif items and any(0 < float(it.get("amount") or 0) < 1000 for it in items) and (total_payment < 2000 and subtotal < 2000):
        invoice_scaled_down = True

    if invoice_scaled_down:
        subtotal = round(subtotal * 1000)
        discount = round(discount * 1000)
        vat_total = round(vat_total * 1000)
        total_payment = round(total_payment * 1000)
        for it in items:
            it["unit_price"] = round(float(it.get("unit_price") or 0) * 1000)
            it["amount"] = round(float(it.get("amount") or 0) * 1000)
            if it.get("discount"):
                it["discount"] = round(float(it.get("discount") or 0) * 1000)
            if it.get("vat_amount"):
                it["vat_amount"] = round(float(it.get("vat_amount") or 0) * 1000)
            if it.get("total_line_amount"):
                it["total_line_amount"] = round(float(it.get("total_line_amount") or 0) * 1000)
    else:
        for it in items:
            p = float(it.get("unit_price") or 0)
            a = float(it.get("amount") or 0)
            q = float(it.get("quantity") or 1)
            if 0 < p < 1000 and (round(p * 1000) == round(p, 3) * 1000) and (abs(p - round(p)) > 0.001):
                p = round(p * 1000)
                it["unit_price"] = p
            if 0 < a < 1000 and (round(a * 1000) == round(a, 3) * 1000) and (abs(a - round(a)) > 0.001):
                a = round(a * 1000)
                it["amount"] = a
            if 0 < a < 1000 and (q * p >= 1000) and abs((q * p) - (a * 1000)) <= 20:
                it["amount"] = round(a * 1000)
            elif 0 < p < 1000 and a >= 1000 and q > 0 and abs((p * 1000 * q) - a) <= 20:
                it["unit_price"] = round(p * 1000)

    # Phân bổ VAT tự động nếu hóa đơn có thuế ở chân trang nhưng các dòng chưa có VAT
    if subtotal > 0 and (vat_total > 0 or total_payment > subtotal):
        if vat_total == 0 and total_payment > subtotal:
            vat_total = round(total_payment - (subtotal - discount))
        net_goods = subtotal - discount
        if net_goods > 0 and vat_total > 0:
            calc_rate = round((vat_total / net_goods) * 100.0)
            lines_without_vat = [it for it in items if float(it.get("vat_amount") or 0) == 0]
            if len(lines_without_vat) == len(items) and len(items) > 0:
                running_vat = 0.0
                for it in items:
                    it_amt = float(it.get("amount") or 0)
                    it["vat_rate"] = calc_rate
                    v = round(it_amt * (calc_rate / 100.0))
                    it["vat_amount"] = v
                    it["total_line_amount"] = it_amt + v
                    running_vat += v
                diff_vat = round(vat_total - running_vat)
                if diff_vat != 0 and items:
                    max_item = max(items, key=lambda x: float(x.get("amount") or 0))
                    max_item["vat_amount"] += diff_vat
                    max_item["total_line_amount"] += diff_vat

    for it in items:
        amt_val = float(it.get("amount") or 0)
        vr_val = float(it.get("vat_rate") or 0)
        va_val = float(it.get("vat_amount") or 0)
        if vr_val > 0 and va_val == 0 and amt_val > 0:
            va_val = round(amt_val * (vr_val / 100.0))
            it["vat_amount"] = va_val
            it["total_line_amount"] = amt_val + va_val

    data["subtotal"] = round(subtotal)
    data["discount"] = round(discount)
    data["vat_total"] = round(vat_total)
    data["total_payment"] = round(total_payment)
    data["items"] = items

    return data

def audit_and_correct_invoice_math(data: dict) -> dict:
    """Tự động kiểm định và hiệu chỉnh số học (Math Self-Audit) cho hóa đơn."""
    if not isinstance(data, dict):
        return data

    data = normalize_vietnamese_invoice_numbers(data)

    inv_date = data.get("invoice_date")
    if inv_date and isinstance(inv_date, str):
        inv_date = inv_date.strip()
        m_ymd = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", inv_date)
        if m_ymd:
            y, m, d = m_ymd.group(1), m_ymd.group(2).zfill(2), m_ymd.group(3).zfill(2)
            data["invoice_date"] = f"{d}/{m}/{y}"
        else:
            m_dmy = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", inv_date)
            if m_dmy:
                d, m, y = m_dmy.group(1).zfill(2), m_dmy.group(2).zfill(2), m_dmy.group(3)
                data["invoice_date"] = f"{d}/{m}/{y}"

    items = data.get("items", [])
    discrepancies = []
    calc_subtotal = 0.0

    for idx, it in enumerate(items, 1):
        try:
            qty = float(it.get("quantity") or 1.0)
            price = float(it.get("unit_price") or 0.0)
            disc = float(it.get("discount") or 0.0)
            amt = float(it.get("amount") or 0.0)
        except Exception:
            qty, price, disc, amt = 1.0, 0.0, 0.0, 0.0

        expected_amt = round(qty * price - disc)

        if amt == 0 and expected_amt > 0:
            it["amount"] = expected_amt
            amt = expected_amt
        elif amt > 0 and expected_amt > 0 and abs(amt - expected_amt) > 5.0:
            discrepancies.append({
                "item_no": it.get("item_no", idx),
                "item_name": it.get("item_name", ""),
                "scanned_amount": amt,
                "expected_amount": expected_amt,
                "diff": round(amt - expected_amt)
            })

        calc_subtotal += amt

    calc_subtotal = round(calc_subtotal)

    subtotal = float(data.get("subtotal") or 0)
    discount = float(data.get("discount") or 0)
    vat_total = float(data.get("vat_total") or 0)
    total_payment = float(data.get("total_payment") or 0)

    # Chống lỗi trừ chiết khấu 2 lần
    sum_gross = sum(round(float(it.get("quantity") or 1.0) * float(it.get("unit_price") or 0)) for it in items)
    if discount > 0:
        if calc_subtotal > 0 and abs((calc_subtotal - discount) - subtotal) <= 10.0:
            subtotal = calc_subtotal
            data["subtotal"] = subtotal
        elif sum_gross > calc_subtotal and abs((sum_gross - discount) - calc_subtotal) <= 10.0:
            for it in items:
                q = float(it.get("quantity") or 1.0)
                p = float(it.get("unit_price") or 0)
                it["amount"] = round(q * p)
            calc_subtotal = round(sum_gross)
            if subtotal == 0 or abs(subtotal - calc_subtotal) <= 10.0:
                subtotal = calc_subtotal
                data["subtotal"] = subtotal

    if subtotal == 0:
        data["subtotal"] = calc_subtotal
        subtotal = calc_subtotal

    expected_total = round(subtotal - discount + vat_total)

    if total_payment == 0:
        total_payment = expected_total
        data["total_payment"] = total_payment

    if vat_total == 0 and total_payment > (subtotal - discount):
        data["vat_total"] = round(total_payment - (subtotal - discount))
        vat_total = data["vat_total"]

    total_diff = round(abs(total_payment - (subtotal - discount + vat_total)))

    data["subtotal"] = round(subtotal)
    data["vat_total"] = round(vat_total)
    data["discount"] = round(discount)
    data["total_payment"] = round(total_payment)

    data["math_audit"] = {
        "is_valid": len(discrepancies) == 0 and total_diff <= 5.0,
        "calc_subtotal": calc_subtotal,
        "calc_total": expected_total,
        "total_discrepancy": total_diff,
        "line_discrepancies": discrepancies
    }

    return data

def auto_classify_category(text_or_item_name: str, seller_name: str = "") -> dict:
    """
    Tự động phân loại danh mục thu chi thông minh của QuanLyThuChi:
    - cat_food: Ăn uống (cơm, bún, phở, cà phê, trà sữa, bánh, nhà hàng, siêu thị thực phẩm...)
    - cat_shopping: Mua sắm (quần áo, giày dép, mỹ phẩm, bách hóa, phụ kiện...)
    - cat_fuel: Đi lại & Xăng xe (xăng, dầu, gửi xe, sửa xe, rửa xe, vé tàu xe, Grab, taxi...)
    - cat_utilities: Tiền dịch vụ & Điện nước (điện, nước, internet, rác, điện thoại, viễn thông...)
    - cat_house: Nhà cửa & Gia dụng (nội thất, chổi lau, bột giặt, bóng đèn, điện máy...)
    - cat_health: Y tế & Thuốc men (thuốc, nhà thuốc Long Châu, bệnh viện, khám bệnh...)
    - cat_entertainment: Giải trí & Vui chơi (xem phim, karaoke, du lịch, game...)
    - cat_education: Giáo dục & Sách vở (sách, học phí, vở, dụng cụ học tập...)
    - cat_other: Chi tiêu khác.
    """
    s = f"{text_or_item_name} {seller_name}".lower()

    if any(k in s for k in ["xăng", "dầu diezen", "petrolimex", "pvoil", "vé xe", "gửi xe", "rửa xe", "thay nhớt", "grab", "taxi", "be", "cước vận chuyển", "phí cầu đường", "bot"]):
        return {"id": "cat_fuel", "name": "Đi lại & Xăng xe", "icon": "fa-gas-pump"}

    if any(k in s for k in ["thuốc", "dược", "pharmacity", "long châu", "an khang", "khám bệnh", "bác sĩ", "nha khoa", "bệnh viện", "y tế", "khẩu trang", "băng gạc"]):
        return {"id": "cat_health", "name": "Y tế & Sức khỏe", "icon": "fa-heart-pulse"}

    if any(k in s for k in ["điện lực", "tiền điện", "tiền nước", "cấp nước", "internet", "viettel", "vnpt", "fpt", "truyền hình", "rác", "viễn thông", "nạp tiền đt"]):
        return {"id": "cat_utilities", "name": "Hóa đơn & Dịch vụ", "icon": "fa-bolt"}

    if any(k in s for k in ["cơm", "bún", "phở", "mì", "bánh", "lẩu", "nướng", "cà phê", "cafe", "trà sữa", "nước ngọt", "bia", "rượu", "thịt", "cá", "rau", "trái cây", "quán ăn", "nhà hàng", "kfc", "lotteria", "highlands", "phúc long"]):
        return {"id": "cat_food", "name": "Ăn uống", "icon": "fa-utensils"}

    if any(k in s for k in ["bột giặt", "nước xả", "nước rửa chén", "chổi", "nồi", "chảo", "nội thất", "bàn ghế", "sửa nhà", "đồ gia dụng", "quạt", "bóng đèn", "điện máy"]):
        return {"id": "cat_house", "name": "Nhà cửa & Gia dụng", "icon": "fa-house"}

    if any(k in s for k in ["sách", "vở", "bút", "học phí", "khóa học", "giáo trình", "tiếng anh"]):
        return {"id": "cat_education", "name": "Giáo dục & Học tập", "icon": "fa-graduation-cap"}

    if any(k in s for k in ["phim", "cinema", "cgv", "bhd", "lotte cinema", "karaoke", "du lịch", "khách sạn", "resort", "vé tham quan"]):
        return {"id": "cat_entertainment", "name": "Giải trí & Du lịch", "icon": "fa-film"}

    if any(k in s for k in ["áo", "quần", "váy", "giày", "dép", "mỹ phẩm", "son", "kem", "túi xách", "đồng hồ", "siêu thị", "winmart", "co.opmart", "bách hóa xanh", "circle k", "ministop", "shopee", "lazada", "tiki"]):
        return {"id": "cat_shopping", "name": "Mua sắm", "icon": "fa-bag-shopping"}

    return {"id": "cat_other", "name": "Chi tiêu khác", "icon": "fa-receipt"}

def _clean_fast_num(val):
    if not val:
        return 0.0
    s = str(val).strip().replace(" ", "").replace(",", ".")
    parts = s.split(".")
    if len(parts) > 2:
        s = "".join(parts)
    elif len(parts) == 2:
        if len(parts[1]) == 3:
            s = parts[0] + parts[1]
    try:
        return float(s)
    except Exception:
        return 0.0

def fast_deterministic_pdf_extract(file_bytes_or_path):
    """
    NÒNG 0: Động cơ bóc tách Hóa Đơn Điện Tử (HĐĐT) chuẩn Việt Nam siêu tốc (< 0.3s).
    Trích xuất trực tiếp 100% cấu trúc bảng biểu và text số từ tệp PDF gốc,
    đối soát toán học tuyệt đối và loại bỏ hoàn toàn độ trễ mạng của AI.
    """
    t0 = time.time()
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(file_bytes_or_path)
        total_pages = len(doc)
        pages_text = []
        for i in range(total_pages):
            page = doc[i]
            tp = page.get_textpage()
            t = tp.get_text_range()
            if t and t.strip():
                pages_text.append(f"--- TRANG {i+1}/{total_pages} ---\n{t.strip()}")
            try:
                tp.close()
                page.close()
            except Exception:
                pass
        try:
            doc.close()
        except Exception:
            pass
        full_text = "\n\n".join(pages_text).strip()
    except Exception:
        return None

    if not full_text or len(full_text) < 60:
        return None

    lines = [l.strip() for l in full_text.splitlines() if l.strip()]

    # 1. Số hóa đơn
    inv_num = ""
    m_inv = re.search(r'(?:Số\s*(?:\([^)]*\))?|Invoice\s*No\.?)\s*[:.]?\s*([0-9\s]{5,20})', full_text, re.IGNORECASE)
    if m_inv:
        raw_digits = re.sub(r'\s+', '', m_inv.group(1))
        if 5 <= len(raw_digits) <= 10:
            inv_num = raw_digits.zfill(8)
    if not inv_num:
        for l in lines[:25]:
            if re.fullmatch(r'\d{6,8}', l):
                inv_num = l.zfill(8)
                break

    # 2. Ngày hóa đơn
    inv_date = ""
    m_date = re.search(r'Ngày\s*(?:\(date\))?\s*(\d{1,2})\s*tháng\s*(?:\(month\))?\s*(\d{1,2})\s*năm\s*(?:\(year\))?\s*(\d{4})', full_text, re.IGNORECASE)
    if m_date:
        d, m, y = m_date.groups()
        inv_date = f"{int(d):02d}/{int(m):02d}/{y}"

    # 3. Thông tin bên bán
    seller_name = ""
    m_seller = re.search(r'(?:Tên\s*người\s*bán|Đơn\s*vị\s*bán\s*hàng|Người\s*bán)\s*(?:\([^)]*\))?\s*[:.]?\s*([^\n\r]+)', full_text, re.IGNORECASE)
    if m_seller:
        candidate = m_seller.group(1).strip()
        if len(candidate) > 4 and not candidate.lower().startswith(('hàng', 'dịch vụ')):
            seller_name = candidate
    if not seller_name:
        for l in lines[:15]:
            if re.match(r'^(?:CÔNG\s*TY|CHI\s*NHÁNH|DOANH\s*NGHIỆP|HỘ\s*KINH\s*DOANH|HỢP\s*TÁC\s*XÃ|SIÊU\s*THỊ)', l, re.IGNORECASE):
                seller_name = l
                break

    seller_tax = ""
    m_msts = re.findall(r'(?:Mã\s*số\s*thuế|MST|Tax\s*code)\s*[:.]?\s*([0-9\s\-]{10,16})', full_text, re.IGNORECASE)
    if m_msts:
        seller_tax = re.sub(r'[\s]', '', m_msts[0])

    seller_addr = ""
    m_s_addr = re.search(r'(?:Địa\s*chỉ|Address)\s*[:.]?\s*([^\n\r]+)', full_text, re.IGNORECASE)
    if m_s_addr:
        seller_addr = m_s_addr.group(1).strip()

    seller_phone = ""
    m_phone = re.search(r'(?:Điện\s*thoại|Tel|SĐT)\s*[:.]?\s*([\d.\s\-]{8,15})', full_text, re.IGNORECASE)
    if m_phone:
        seller_phone = re.sub(r'[\s.\-]', '', m_phone.group(1).strip())

    buyer_name = ""
    m_buyer = re.search(r'(?:Tên\s*đơn\s*vị|Tên\s*khách\s*hàng|Buyer|Đơn\s*vị\s*mua)\s*(?:\([^)]*\))?\s*[:.]?\s*([^\n\r]+)', full_text, re.IGNORECASE)
    if m_buyer:
        buyer_name = m_buyer.group(1).strip()

    # 4. Bóc tách bảng hàng hóa bằng pdfplumber
    items = []
    try:
        import pdfplumber
        pdf_obj = io.BytesIO(file_bytes_or_path) if isinstance(file_bytes_or_path, (bytes, bytearray)) else file_bytes_or_path
        with pdfplumber.open(pdf_obj) as pdf_pl:
            for page in pdf_pl.pages:
                tables = page.extract_tables()
                for tbl in tables:
                    if not tbl or len(tbl) < 2:
                        continue
                    hdr_idx = -1
                    idx_name = -1
                    idx_unit = -1
                    idx_qty = -1
                    idx_price = -1
                    idx_amt = -1
                    idx_vat_rate = -1
                    idx_vat_amt = -1
                    idx_total = -1

                    for r_idx, row in enumerate(tbl[:5]):
                        row_str = " ".join(str(c or "").lower().replace("\n", " ") for c in row)
                        if any(k in row_str for k in ["tên hàng", "hàng hóa", "dịch vụ", "mặt hàng"]) and any(k in row_str for k in ["số lượng", "thành tiền", "đơn giá"]):
                            hdr_idx = r_idx
                            for c_idx, cell in enumerate(row):
                                h = str(cell or "").lower().replace("\n", " ")
                                if any(k in h for k in ["tên hàng", "hàng hóa", "dịch vụ", "mặt hàng"]): idx_name = c_idx
                                elif any(k in h for k in ["đơn vị", "đvt"]): idx_unit = c_idx
                                elif any(k in h for k in ["số lượng", "sl"]): idx_qty = c_idx
                                elif any(k in h for k in ["đơn giá", "giá"]): idx_price = c_idx
                                elif any(k in h for k in ["thành tiền"]):
                                    if idx_amt == -1: idx_amt = c_idx
                                    elif idx_total == -1 and any(k in h for k in ["sau", "có thuế", "total"]): idx_total = c_idx
                                elif any(k in h for k in ["thuế suất", "ts"]): idx_vat_rate = c_idx
                                elif any(k in h for k in ["tiền thuế"]): idx_vat_amt = c_idx
                            break

                    if hdr_idx != -1 and idx_name != -1 and idx_amt != -1:
                        for row in tbl[hdr_idx + 1:]:
                            if not row or not any(row): continue
                            name_raw = str(row[idx_name] or "").strip()
                            if not name_raw or any(k in name_raw.lower() for k in ["cộng", "tổng", "total", "thuế suất", "số tiền viết"]):
                                continue

                            amt_val = _clean_fast_num(row[idx_amt])
                            qty_val = _clean_fast_num(row[idx_qty]) if idx_qty != -1 else 1.0
                            if amt_val > 0 or qty_val > 0:
                                price_val = _clean_fast_num(row[idx_price]) if idx_price != -1 else (amt_val / qty_val if qty_val > 0 else amt_val)
                                unit_val = str(row[idx_unit] or "").strip() if idx_unit != -1 else ""
                                v_rate = _clean_fast_num(str(row[idx_vat_rate] or "").replace("%", "")) if idx_vat_rate != -1 else 0.0
                                v_amt = _clean_fast_num(row[idx_vat_amt]) if idx_vat_amt != -1 else round(amt_val * v_rate / 100.0)
                                tot_line = _clean_fast_num(row[idx_total]) if idx_total != -1 else round(amt_val + v_amt)

                                clean_name = re.sub(r'^\d{8,14}\s+', '', name_raw.replace("\n", " ")).strip()
                                cat_info = auto_classify_category(clean_name, seller_name)

                                items.append({
                                    "item_no": len(items) + 1,
                                    "item_name": clean_name,
                                    "unit": unit_val.replace("\n", ""),
                                    "quantity": qty_val or 1.0,
                                    "unit_price": round(price_val),
                                    "amount": round(amt_val),
                                    "vat_rate": v_rate,
                                    "vat_amount": round(v_amt),
                                    "total_line_amount": round(tot_line),
                                    "category_id": cat_info["id"],
                                    "category_name": cat_info["name"]
                                })
    except Exception:
        return None

    if not items:
        return None

    calc_subtotal = sum(it["amount"] for it in items)
    calc_vat = sum(it["vat_amount"] for it in items)
    calc_total = sum(it["total_line_amount"] for it in items)

    elapsed = time.time() - t0
    overall_cat = auto_classify_category(items[0]["item_name"] if items else "", seller_name)

    result = {
        "success": True,
        "extraction_method": "fast_deterministic_pdf",
        "elapsed_seconds": round(elapsed, 3),
        "invoice_number": inv_num,
        "invoice_date": inv_date,
        "seller_name": seller_name,
        "seller_tax_code": seller_tax,
        "seller_address": seller_addr,
        "seller_phone": seller_phone,
        "buyer_name": buyer_name,
        "subtotal": round(calc_subtotal),
        "vat_total": round(calc_vat),
        "discount": 0,
        "total_payment": round(calc_total),
        "suggested_category_id": overall_cat["id"],
        "suggested_category_name": overall_cat["name"],
        "items": items
    }

    result = audit_and_correct_invoice_math(result)
    return result

def extract_text_from_pdf(pdf_path_or_bytes):
    """Trích xuất text layer từ PDF (pypdfium2 siêu tốc, fallback pdfplumber)."""
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(pdf_path_or_bytes)
        pages_text = []
        for i, page in enumerate(doc):
            tp = page.get_textpage()
            t = tp.get_text_range()
            if t and t.strip():
                pages_text.append(f"--- TRANG {i+1} ---\n{t.strip()}")
            try:
                tp.close()
                page.close()
            except Exception:
                pass
        try:
            doc.close()
        except Exception:
            pass
        combined = "\n\n".join(pages_text).strip()
        if combined and len(combined) > 40:
            return combined
    except Exception:
        pass

    try:
        import pdfplumber
        pdf_input = io.BytesIO(pdf_path_or_bytes) if isinstance(pdf_path_or_bytes, (bytes, bytearray)) else pdf_path_or_bytes
        with pdfplumber.open(pdf_input) as doc:
            pages_text = [p.extract_text() for p in doc.pages if p.extract_text()]
            combined = "\n\n".join(pages_text).strip()
            if combined and len(combined) > 40:
                return combined
    except Exception:
        pass

    return ""

def extract_invoice_with_gemini(pil_images, api_key=None, rotation=0, pdf_path=None):
    """
    Cơ chế bóc tách hóa đơn HYBRID toàn diện:
    - Nòng 0: Deterministic Fast-Track PDF Parser (< 0.3s)
    - Nòng 1: Hybrid PDF Vector Text Gemini AI
    - Nòng 2: Multimodal Gemini Vision AI (ảnh điện thoại, scan, clipboard)
    - Math Self-Audit: Kiểm định số học tuyệt đối.
    - Category Classifier: Tự động phân loại danh mục thu chi.
    """
    if not api_key:
        cfg = load_config()
        api_key = cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")

    if not api_key:
        raise ValueError("Chưa cấu hình Google Gemini API Key! Vui lòng nhập API Key trên giao diện hoặc cài đặt.")

    # 1. Thử Nòng 0 Fast-Track nếu là PDF
    if pdf_path and rotation == 0:
        try:
            fast_res = fast_deterministic_pdf_extract(pdf_path)
            if fast_res and fast_res.get("items") and len(fast_res["items"]) > 0:
                print(f"[ocr_engine] Nòng 0 Fast-Track thành công trong {fast_res.get('elapsed_seconds', 0)}s: {len(fast_res['items'])} món")
                return fast_res
        except Exception as e_fast:
            print(f"[ocr_engine] Nòng 0 Fast-Track fallback: {e_fast}")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    models_to_try = [
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        "gemini-3.8-flash",
        "gemini-3.1-flash-lite",
        "gemini-flash-latest",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash"
    ]
    try:
        discovered = []
        for m in client.models.list():
            m_id = str(getattr(m, "name", "")).replace("models/", "")
            if m_id.startswith("gemini-") and any(x in m_id for x in ("flash-lite", "flash")) and not any(x in m_id for x in ("tts", "live", "image", "audio", "transcribe", "omni")):
                if m_id not in models_to_try:
                    discovered.append(m_id)
        models_to_try.extend(discovered)
    except Exception:
        pass

    # 2. Thử Nòng 1 Hybrid Vector Text nếu là PDF có text
    pdf_text = ""
    if pdf_path:
        pdf_text = extract_text_from_pdf(pdf_path)

    has_vector_text = (
        bool(pdf_text and len(pdf_text) > 80)
        and any(k in pdf_text.lower() for k in ["hóa đơn", "hoa don", "số", "công ty", "tổng", "tiền", "vnd", "thanh toán"])
        and (rotation == 0)
    )

    if has_vector_text:
        text_prompt = INVOICE_PROMPT + "\n\nĐÂY LÀ TOÀN BỘ NỘI DUNG VĂN BẢN VÀ BẢNG BIỂU ĐƯỢC TRÍCH XUẤT NGUYÊN GỐC TỪ FILE PDF HÓA ĐƠN ĐIỆN TỬ (BẢO TOÀN NGUYÊN BẢN 100% CÁC CON SỐ, DẤU PHÂN CÁCH VÀ KÝ TỰ):\n" + pdf_text
        for model_name in models_to_try:
            try:
                gen_config = types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.0
                )
                response = client.models.generate_content(
                    model=model_name,
                    contents=[text_prompt],
                    config=gen_config
                )
                raw_text = response.text.strip()
                raw_text = re.sub(r"^```json\s*", "", raw_text, flags=re.IGNORECASE)
                raw_text = re.sub(r"^```\s*", "", raw_text)
                raw_text = re.sub(r"```$", "", raw_text).strip()

                data = json.loads(raw_text)
                data = audit_and_correct_invoice_math(data)

                # Gán danh mục tự động
                seller_name = data.get("seller_name", "")
                overall_cat = auto_classify_category(seller_name, seller_name)
                data["suggested_category_id"] = overall_cat["id"]
                data["suggested_category_name"] = overall_cat["name"]

                for it in data.get("items", []):
                    c_info = auto_classify_category(it.get("item_name", ""), seller_name)
                    it["category_id"] = c_info["id"]
                    it["category_name"] = c_info["name"]

                data["extraction_method"] = "hybrid_pdf_vector_text"
                data["success"] = True
                return data
            except Exception as e:
                print(f"[ocr_engine] Hybrid Text Mode {model_name} lỗi: {e}")
                time.sleep(0.3)
                continue

    # 3. Nòng 2 Multimodal Vision AI (ảnh chụp, PDF scan, clipboard)
    vision_contents = [INVOICE_PROMPT]
    for img in pil_images:
        processed_img = img.copy()
        if rotation and rotation % 360 != 0:
            processed_img = processed_img.rotate(-rotation, expand=True)

        max_size = 2048
        if max(processed_img.size) > max_size:
            processed_img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
        vision_contents.append(processed_img)

    last_err = None
    for model_name in models_to_try:
        try:
            gen_config = types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1
            )
            response = client.models.generate_content(
                model=model_name,
                contents=vision_contents,
                config=gen_config
            )
            raw_text = response.text.strip()
            raw_text = re.sub(r"^```json\s*", "", raw_text, flags=re.IGNORECASE)
            raw_text = re.sub(r"^```\s*", "", raw_text)
            raw_text = re.sub(r"```$", "", raw_text).strip()

            data = json.loads(raw_text)
            data = audit_and_correct_invoice_math(data)

            seller_name = data.get("seller_name", "")
            overall_cat = auto_classify_category(seller_name, seller_name)
            data["suggested_category_id"] = overall_cat["id"]
            data["suggested_category_name"] = overall_cat["name"]

            for it in data.get("items", []):
                c_info = auto_classify_category(it.get("item_name", ""), seller_name)
                it["category_id"] = c_info["id"]
                it["category_name"] = c_info["name"]

            data["extraction_method"] = "gemini_vision"
            data["success"] = True
            return data
        except Exception as e:
            last_err = e
            time.sleep(0.4)
            continue

    raise Exception(f"Lỗi khi nhận diện hóa đơn: {last_err}")
