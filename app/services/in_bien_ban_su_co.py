"""Tao mau in bien ban su co xe mot trang A4 (PyQt6)."""

from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor, QFont, QPageLayout, QPageSize, QPainter,
    QPdfWriter, QPen,
)

from app.services.xu_ly_su_co import GOC_DU_AN


def xuat_pdf_bien_ban_su_co(ban_in):
    """Xuat mau de viet tay va ky; khong ghi du lieu vao database."""
    bat_buoc = (
        "MaBB", "MaLuot", "BienSoVao",
        "TenLoai", "HoTenNhanVien", "ThoiGianLap",
        "SoTienBoiThuong",
    )
    for ten in bat_buoc:
        if ban_in.get(ten) is None:
            raise ValueError(f"Thieu thong tin in bien ban: {ten}")

    thoi_gian = ban_in["ThoiGianLap"]
    if not isinstance(thoi_gian, datetime):
        raise ValueError("Thoi gian lap bien ban khong hop le.")

    ma_bb = str(ban_in["MaBB"])
    if not (ma_bb.startswith("BB") and len(ma_bb) == 20):
        raise ValueError("Ma bien ban khong hop le.")

    thu_muc = GOC_DU_AN / "data" / "bien_ban_su_co_ban_in"
    thu_muc.mkdir(parents=True, exist_ok=True)
    tep_pdf = thu_muc / f"{ma_bb}.pdf"

    pdf = QPdfWriter(str(tep_pdf))
    pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    pdf.setPageMargins(
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    )
    pdf.setResolution(144)
    pdf.setTitle("Bien ban xu ly su co xe")
    pdf.setCreator("He thong quan ly bai giu xe")

    painter = QPainter()
    if not painter.begin(pdf):
        raise RuntimeError("Khong the tao PDF bien ban.")

    ty_le = pdf.resolution() / 25.4

    def mm(v):
        return v * ty_le

    def chu(noi_dung, x, y, rong=170, co=11.5,
            dam=False, can=Qt.AlignmentFlag.AlignLeft):
        noi_dung = str(noi_dung)
        font = QFont("Times New Roman")
        font.setBold(dam)
        font.setPointSizeF(co)
        painter.setPen(QColor("#1D1D1D"))
        while co >= 9:
            font.setPointSizeF(co)
            painter.setFont(font)
            if painter.fontMetrics().horizontalAdvance(noi_dung) <= mm(rong):
                break
            co -= 0.25
        painter.drawText(
            QRectF(mm(x), mm(y), mm(rong), mm(8)),
            can | Qt.AlignmentFlag.AlignVCenter,
            noi_dung,
        )

    def dong_cham(y, x1=20, x2=190):
        pen = QPen(QColor("#444444"), mm(0.2))
        pen.setStyle(Qt.PenStyle.DotLine)
        painter.setPen(pen)
        painter.drawLine(
            QPointF(mm(x1), mm(y)),
            QPointF(mm(x2), mm(y)),
        )

    try:
        chu("BÃI GIỮ XE", 20, 19, 76, 12, True,
            Qt.AlignmentFlag.AlignHCenter)
        chu("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            104, 18, 86, 10.5, True,
            Qt.AlignmentFlag.AlignHCenter)
        chu("Độc lập - Tự do - Hạnh phúc",
            104, 26, 86, 11, True,
            Qt.AlignmentFlag.AlignHCenter)

        chu("BIÊN BẢN XỬ LÝ SỰ CỐ XE",
            20, 44, 170, 17.5, True,
            Qt.AlignmentFlag.AlignHCenter)
        chu(f"Số: {ma_bb}", 20, 54, 170, 11.5, False,
            Qt.AlignmentFlag.AlignHCenter)
        chu(f"Lập lúc: {thoi_gian:%H:%M} ngày {thoi_gian:%d/%m/%Y}",
            20, 67)
        chu("Tại: Bãi giữ xe.", 20, 76)

        chu("I. THÔNG TIN LƯỢT GỬI", 20, 91, 170, 12.5, True)
        chu(f"Mã lượt gửi: {ban_in['MaLuot']}", 20, 102)
        chu(f"Biển số: {ban_in['BienSoVao']}", 20, 113, 83)
        chu(f"Loại xe: {ban_in['TenLoai']}", 109, 113, 81)
        chu(f"Người lập biên bản: {ban_in['HoTenNhanVien']}", 20, 124)
        chu("Họ tên chủ xe/người trình báo:", 20, 136)
        dong_cham(148)
        chu("Số điện thoại/CCCD:", 20, 151)
        dong_cham(162)

        chu("II. NỘI DUNG SỰ CỐ, KẾT QUẢ KIỂM TRA",
            20, 172, 170, 12.5, True)
        for y in (190, 201, 212):
            dong_cham(y)

        chu("III. PHƯƠNG ÁN GIẢI QUYẾT VÀ BỒI THƯỜNG",
            20, 218, 170, 12.2, True)
        dong_cham(237)
        tien = f"{int(ban_in['SoTienBoiThuong']):,}".replace(",", ".")
        chu(f"Số tiền bồi thường: {tien} đồng", 20, 240, 170,
            11.8, True)

        chu("Hai bên đọc lại biên bản và ký xác nhận.",
            20, 249, 170, 10.5)
        chu("NGƯỜI LẬP BIÊN BẢN", 20, 262, 80, 11.3, True,
            Qt.AlignmentFlag.AlignHCenter)
        chu("CHỦ XE / NGƯỜI ĐẠI DIỆN",
            110, 262, 80, 10.8, True,
            Qt.AlignmentFlag.AlignHCenter)
        chu("(Ký, ghi rõ họ tên)", 20, 270, 80, 10, False,
            Qt.AlignmentFlag.AlignHCenter)
        chu("(Ký, ghi rõ họ tên)", 110, 270, 80, 10, False,
            Qt.AlignmentFlag.AlignHCenter)
        dong_cham(288, 42, 80)
        dong_cham(288, 131, 170)
    finally:
        painter.end()

    if not tep_pdf.is_file() or tep_pdf.stat().st_size == 0:
        raise RuntimeError("Khong the xuat PDF bien ban.")
    return tep_pdf
