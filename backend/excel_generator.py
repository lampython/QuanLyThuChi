# -*- coding: utf-8 -*-
"""
Module xuất hóa đơn / bill thành file Excel (.xlsx) chuẩn kế toán đẹp mắt bằng openpyxl.
"""

import io
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

def generate_invoice_excel(invoice_data: dict) -> io.BytesIO:
    """
    Tạo file Excel chuyên nghiệp từ dữ liệu một hóa đơn hoặc danh sách mặt hàng.
    Trả về io.BytesIO buffer.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Chi Tiết Hóa Đơn"
    ws.views.sheetView[0].showGridLines = True

    # Styles
    font_title = Font(name="Segoe UI", size=15, bold=True, color="1E3A8A")
    font_sub = Font(name="Segoe UI", size=10, italic=True, color="64748B")
    font_meta_label = Font(name="Segoe UI", size=10, bold=True, color="334155")
    font_meta_val = Font(name="Segoe UI", size=10, color="0F172A")
    font_header = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    font_data = Font(name="Segoe UI", size=10, color="1E293B")
    font_total_label = Font(name="Segoe UI", size=11, bold=True, color="1E293B")
    font_total_val = Font(name="Segoe UI", size=12, bold=True, color="DC2626")

    fill_header = PatternFill(start_color="2563EB", end_color="2563EB", fill_type="solid")
    fill_zebra = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    fill_total = PatternFill(start_color="FEF2F2", end_color="FEF2F2", fill_type="solid")

    thin_side = Side(style="thin", color="E2E8F0")
    double_bottom = Side(style="double", color="334155")
    thin_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    total_border = Border(top=thin_side, bottom=double_bottom, left=thin_side, right=thin_side)

    # 1. Header Tiêu đề
    ws.merge_cells("A1:G1")
    t_cell = ws["A1"]
    t_cell.value = "BẢNG KÊ CHI TIẾT HÓA ĐƠN / PHIẾU THANH TOÁN"
    t_cell.font = font_title
    t_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 34

    ws.merge_cells("A2:G2")
    sub_cell = ws["A2"]
    sub_cell.value = "Hệ Thống Sổ Thu Chi Thông Minh - QuickPick Vision AI"
    sub_cell.font = font_sub
    sub_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 20

    # 2. Metadata thông tin hóa đơn
    seller = invoice_data.get("seller_name", "Không xác định")
    inv_no = invoice_data.get("invoice_number", "---")
    inv_date = invoice_data.get("invoice_date", "---")
    tax_code = invoice_data.get("seller_tax_code", "---")
    address = invoice_data.get("seller_address", "---")

    meta_rows = [
        ("Đơn vị bán / Cửa hàng:", seller, "Số hóa đơn / Phiếu:", inv_no),
        ("Địa chỉ / Chi nhánh:", address, "Ngày lập hóa đơn:", inv_date),
        ("Mã số thuế:", tax_code, "Hình thức thanh toán:", "Tiền mặt / Chuyển khoản")
    ]

    curr_row = 4
    for r in meta_rows:
        ws.cell(curr_row, 1, r[0]).font = font_meta_label
        ws.cell(curr_row, 2, r[1]).font = font_meta_val
        ws.merge_cells(start_row=curr_row, start_column=2, end_row=curr_row, end_column=4)

        ws.cell(curr_row, 5, r[2]).font = font_meta_label
        ws.cell(curr_row, 6, r[3]).font = font_meta_val
        ws.merge_cells(start_row=curr_row, start_column=6, end_row=curr_row, end_column=7)
        ws.row_dimensions[curr_row].height = 22
        curr_row += 1

    curr_row += 1

    # 3. Bảng danh sách hàng hóa / món
    headers = ["STT", "Tên Hàng Hóa / Dịch Vụ", "ĐVT", "Số Lượng", "Đơn Giá (VNĐ)", "VAT", "Thành Tiền (VNĐ)"]
    ws.row_dimensions[curr_row].height = 26
    for c_idx, h in enumerate(headers, 1):
        c = ws.cell(curr_row, c_idx, h)
        c.font = font_header
        c.fill = fill_header
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = thin_border

    table_start_row = curr_row + 1
    items = invoice_data.get("items", [])

    for idx, it in enumerate(items, 1):
        r_num = table_start_row + idx - 1
        name = it.get("item_name") or it.get("name") or ""
        unit = it.get("unit", "")
        qty = float(it.get("quantity") or 1.0)
        price = float(it.get("unit_price") or 0.0)
        amt = float(it.get("total_line_amount") or it.get("amount") or (qty * price))
        vat_r = it.get("vat_rate", 0)
        vat_str = f"{vat_r}%" if vat_r else "0%"

        ws.cell(r_num, 1, idx).alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(r_num, 2, name).alignment = Alignment(horizontal="left", vertical="center")
        ws.cell(r_num, 3, unit).alignment = Alignment(horizontal="center", vertical="center")

        c_qty = ws.cell(r_num, 4, qty)
        c_qty.number_format = "#,##0.##"
        c_qty.alignment = Alignment(horizontal="right", vertical="center")

        c_price = ws.cell(r_num, 5, price)
        c_price.number_format = "#,##0"
        c_price.alignment = Alignment(horizontal="right", vertical="center")

        c_vat = ws.cell(r_num, 6, vat_str)
        c_vat.alignment = Alignment(horizontal="center", vertical="center")

        c_amt = ws.cell(r_num, 7, amt)
        c_amt.number_format = "#,##0"
        c_amt.alignment = Alignment(horizontal="right", vertical="center")

        ws.row_dimensions[r_num].height = 22
        for c_idx in range(1, 8):
            cell = ws.cell(r_num, c_idx)
            cell.font = font_data
            cell.border = thin_border
            if idx % 2 == 0:
                cell.fill = fill_zebra

    end_item_row = table_start_row + len(items)

    # 4. Chân bảng tổng kết
    subtotal = float(invoice_data.get("subtotal") or 0.0)
    vat_total = float(invoice_data.get("vat_total") or 0.0)
    discount = float(invoice_data.get("discount") or 0.0)
    total_pay = float(invoice_data.get("total_payment") or (subtotal - discount + vat_total))

    summary_rows = [
        ("Cộng tiền hàng chưa thuế:", subtotal),
        ("Chiết khấu / Giảm giá:", -discount if discount > 0 else 0),
        ("Tiền thuế GTGT (VAT):", vat_total),
        ("TỔNG TIỀN THANH TOÁN (VNĐ):", total_pay)
    ]

    for label, val in summary_rows:
        ws.merge_cells(start_row=end_item_row, start_column=1, end_row=end_item_row, end_column=6)
        c_lbl = ws.cell(end_item_row, 1, label)
        c_lbl.alignment = Alignment(horizontal="right", vertical="center")

        c_val = ws.cell(end_item_row, 7, val)
        c_val.number_format = "#,##0"
        c_val.alignment = Alignment(horizontal="right", vertical="center")

        is_final = "TỔNG TIỀN" in label
        c_lbl.font = font_total_val if is_final else font_total_label
        c_val.font = font_total_val if is_final else font_total_label

        for col in range(1, 8):
            cell = ws.cell(end_item_row, col)
            cell.border = total_border if is_final else thin_border
            if is_final:
                cell.fill = fill_total

        ws.row_dimensions[end_item_row].height = 26
        end_item_row += 1

    # Tự động căn chỉnh độ rộng cột
    col_widths = {1: 8, 2: 38, 3: 12, 4: 12, 5: 18, 6: 10, 7: 22}
    for col_idx, width in col_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer
