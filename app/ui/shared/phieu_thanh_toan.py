"""Mẫu PDF phiếu thanh toán dùng chung cho quản lý và cổng ra."""
from html import escape
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from PyQt6.QtCore import QMarginsF
from PyQt6.QtGui import QTextDocument, QPageSize, QPageLayout, QPdfWriter
from PyQt6.QtWidgets import QFileDialog, QMessageBox


def hien_ngay(gia_tri):
    if isinstance(gia_tri, datetime):
        return gia_tri.strftime("%d/%m/%Y %H:%M")
    return str(gia_tri) if gia_tri else "—"


def hien_tien(gia_tri):
    if gia_tri is None:
        return "—"
    return f"{Decimal(str(gia_tri)):,.0f}".replace(",", ".") + " đ"


def hien_thoi_luong(gio_vao, gio_ra):
    if not isinstance(gio_vao, datetime):
        return "—"
    ket_thuc = gio_ra if isinstance(gio_ra, datetime) else datetime.now()
    phut = max(0, int((ket_thuc - gio_vao).total_seconds() // 60))
    ngay, phut = divmod(phut, 1440)
    gio, phut = divmod(phut, 60)
    if ngay:
        return f"{ngay} ngày {gio} giờ {phut} phút"
    return f"{gio} giờ {phut} phút"


def xuat_phieu_thanh_toan(parent, luot):
    if luot.get("TrangThai") != "DaRa" or luot.get("SoTien") is None:
        return
    ma = "".join(c if c.isalnum() else "_" for c in str(luot["MaLuot"]))
    path, _ = QFileDialog.getSaveFileName(parent, "Xuất phiếu thanh toán", f"Phieu_thanh_toan_{ma}.pdf", "PDF (*.pdf)")
    if not path:
        return
    if not path.lower().endswith(".pdf"):
        path += ".pdf"
    try:
        tong = Decimal(str(luot["SoTien"]))
        mat = Decimal(str(luot.get("PhiMatThe") or 0))
        rows = [
            ("Mã lượt gửi", luot["MaLuot"]),
            ("Biển số", luot.get("BienSoVao")),
            ("Loại xe", luot.get("TenLoai")),
            ("Giờ vào", hien_ngay(luot.get("GioVao"))),
            ("Giờ ra", hien_ngay(luot.get("GioRa"))),
            ("Thời gian gửi", hien_thoi_luong(luot.get("GioVao"), luot.get("GioRa"))),
            ("Nhân viên thu tiền", luot.get("NhanVienThu")),
            ("Phí gửi xe", hien_tien(tong-mat)),
            ("Phí mất thẻ", hien_tien(mat)),
            ("TỔNG TIỀN ĐÃ THANH TOÁN", hien_tien(tong)),
        ]
        body = "".join(f"<tr><td style='padding:4px'>{escape(str(k))}</td><td style='padding:4px'>{escape(str(v if v is not None else '—'))}</td></tr>" for k,v in rows)
        doc = QTextDocument()
        doc.setHtml("<html><body style='font-family:Arial;font-size:10pt'><h3 align='center'>BÃI GIỮ XE QUA ĐÊM</h3><h2 align='center'>PHIẾU THANH TOÁN</h2><p align='center'>Bản trích xuất từ lịch sử giao dịch</p><hr><table width='100%' cellspacing='0'>" + body + "</table><hr><p align='center'>Cảm ơn quý khách!</p><p>Phiếu xác nhận khoản tiền đã thu, không phải hóa đơn thuế.</p></body></html>")
        pdf = QPdfWriter(path)
        pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A5))
        pdf.setPageMargins(QMarginsF(12,12,12,12), QPageLayout.Unit.Millimeter)
        pdf.setResolution(144)
        pdf.setTitle("Phiếu thanh toán gửi xe")
        doc.print(pdf)
        del pdf
        if not Path(path).is_file() or not Path(path).stat().st_size:
            raise RuntimeError("Không tạo được PDF.")
        QMessageBox.information(parent, "Đã xuất phiếu", path)
    except Exception as exc:
        QMessageBox.warning(parent, "Không xuất được phiếu", str(exc))
