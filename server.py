# -*- coding: utf-8 -*-
"""
Máy chủ Sổ Thu Chi Thông Minh v1.8.0
Tích hợp API Quét Hóa Đơn / Bill AI (QuickPick Vision)
Hỗ trợ Static File PWA Offline-First & REST API Quét Hóa Đơn
"""

import os
import sys
import json
import base64
import io
import time
from datetime import datetime
from flask import Flask, send_from_directory, request, jsonify, send_file
from flask_cors import CORS
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backend import ocr_engine
from backend import excel_generator

PORT = 5188
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, static_folder=DIRECTORY, static_url_path="")
CORS(app)

app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB
app.config["TEMPLATES_AUTO_RELOAD"] = True

# Disable caching for development
@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# -------------------------------------------------------------
# 1. PHỤC VỤ STATIC FILES CHO PWA
# -------------------------------------------------------------
@app.route("/")
def index():
    return send_from_directory(DIRECTORY, "index.html")

@app.route("/<path:path>")
def static_proxy(path):
    full_path = os.path.join(DIRECTORY, path)
    if os.path.isfile(full_path):
        return send_from_directory(DIRECTORY, path)
    return send_from_directory(DIRECTORY, "index.html")

# -------------------------------------------------------------
# 2. REST API: TRẠNG THÁI HỆ THỐNG
# -------------------------------------------------------------
@app.route("/api/status", methods=["GET"])
def api_status():
    cfg = ocr_engine.load_config()
    has_key = bool(cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY"))
    return jsonify({
        "success": True,
        "name": "SmartFinance Pro",
        "version": "1.8.0",
        "ocr_engine": "QuickPick Vision AI + Fast-Track PDF Parser",
        "has_gemini_key": has_key,
        "port": PORT
    })

# -------------------------------------------------------------
# 3. REST API: CẤU HÌNH GEMINI API KEY
# -------------------------------------------------------------
@app.route("/api/config", methods=["GET", "POST"])
def api_config():
    if request.method == "POST":
        data = request.get_json() or {}
        new_key = data.get("gemini_api_key", "").strip()
        cfg = ocr_engine.load_config()
        if new_key:
            cfg["gemini_api_key"] = new_key
            ocr_engine.save_config(cfg)
            return jsonify({"success": True, "message": "Đã lưu Google Gemini API Key thành công!"})
        else:
            cfg["gemini_api_key"] = ""
            ocr_engine.save_config(cfg)
            return jsonify({"success": True, "message": "Đã gỡ bỏ API Key."})

    cfg = ocr_engine.load_config()
    masked_key = ""
    raw_key = cfg.get("gemini_api_key", "")
    if raw_key:
        masked_key = raw_key[:6] + "..." + raw_key[-4:] if len(raw_key) > 10 else "******"
    return jsonify({
        "success": True,
        "has_key": bool(raw_key),
        "masked_key": masked_key
    })

# -------------------------------------------------------------
# 4. REST API: QUÉT HÓA ĐƠN / BILL AI
# -------------------------------------------------------------
@app.route("/api/scan_invoice", methods=["POST"])
def api_scan_invoice():
    """
    Tiếp nhận file ảnh / PDF từ multipart/form-data hoặc base64 JSON.
    Xử lý OCR qua ocr_engine và trả về cấu trúc hóa đơn chi tiết kèm thumbnail.
    """
    files = request.files.getlist("files")
    if not files and "file" in request.files:
        files = [request.files["file"]]

    rotation = int(request.form.get("rotation", 0))
    api_key_override = request.form.get("api_key", "").strip() or None

    file_bytes_list = []
    filenames = []

    if files:
        for f in files:
            if f and f.filename:
                file_bytes_list.append(f.read())
                filenames.append(f.filename)
    else:
        # Hỗ trợ nhận dữ liệu base64 từ JSON
        json_data = request.get_json(silent=True) or {}
        base64_str = json_data.get("image_base64", "") or json_data.get("file_base64", "")
        rotation = int(json_data.get("rotation", rotation))
        api_key_override = json_data.get("api_key", "").strip() or api_key_override

        if base64_str:
            if "," in base64_str:
                base64_str = base64_str.split(",", 1)[1]
            try:
                raw_bytes = base64.b64decode(base64_str)
                file_bytes_list.append(raw_bytes)
                filenames.append(json_data.get("filename", "clipboard_invoice.jpg"))
            except Exception as e:
                return jsonify({"success": False, "error": f"Lỗi giải mã base64: {e}"}), 400

    if not file_bytes_list:
        return jsonify({"success": False, "error": "Vui lòng chọn hoặc dán file ảnh/PDF hóa đơn cần quét!"}), 400

    try:
        all_pil_images = []
        pdf_bytes_for_fast_track = None

        for b_data, f_name in zip(file_bytes_list, filenames):
            is_pdf = f_name.lower().endswith(".pdf")
            if is_pdf and pdf_bytes_for_fast_track is None:
                pdf_bytes_for_fast_track = b_data

            imgs = ocr_engine.load_file_as_images(b_data, f_name)
            all_pil_images.extend(imgs)

        if not all_pil_images:
            return jsonify({"success": False, "error": "Không thể giải mã dữ liệu hình ảnh hoặc PDF!"}), 400

        # Tạo thumbnails phục vụ xem trước Split-View
        image_thumbnails = []
        for idx, img in enumerate(all_pil_images):
            thumb = img.copy()
            if rotation and rotation % 360 != 0:
                thumb = thumb.rotate(-rotation, expand=True)

            # Thumbnail vừa phải cho UI mượt mà
            thumb.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            thumb.save(buf, format="JPEG", quality=85)
            b64_thumb = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")
            image_thumbnails.append({
                "page": idx + 1,
                "thumbnail": b64_thumb
            })

        # Gọi động cơ OCR Hybrid
        result = ocr_engine.extract_invoice_with_gemini(
            pil_images=all_pil_images,
            api_key=api_key_override,
            rotation=rotation,
            pdf_path=pdf_bytes_for_fast_track
        )

        result["images"] = image_thumbnails
        result["total_pages"] = len(all_pil_images)

        return jsonify({
            "success": True,
            "data": result
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

# -------------------------------------------------------------
# 5. REST API: XUẤT HÓA ĐƠN THÀNH EXCEL
# -------------------------------------------------------------
@app.route("/api/export_invoice_excel", methods=["POST"])
def api_export_invoice_excel():
    try:
        data = request.get_json() or {}
        invoice_data = data.get("invoice_data") or data
        excel_buf = excel_generator.generate_invoice_excel(invoice_data)

        inv_num = invoice_data.get("invoice_number", "HoaDon")
        inv_date = invoice_data.get("invoice_date", datetime.now().strftime("%d-%m-%Y")).replace("/", "-")
        filename = f"HoaDon_{inv_num}_{inv_date}.xlsx"

        return send_file(
            excel_buf,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        return jsonify({"success": False, "error": f"Lỗi xuất Excel: {e}"}), 500

if __name__ == '__main__':
    os.chdir(DIRECTORY)
    print(f"=================================================================")
    print(f"  SỔ THU CHI THÔNG MINH v1.8.0 - QUICKPICK VISION AI READY")
    print(f"  May chu dang chay tai: http://127.0.0.1:{PORT}")
    print(f"=================================================================")
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)
