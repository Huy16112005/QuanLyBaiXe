
"""In biên bản mất thẻ giữ xe thành một trang PDF A4 bằng PyQt6."""

from datetime import datetime
from decimal import Decimal

from PyQt6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)

from app.services.xu_ly_mat_the import GOC_DU_AN


def dinh_dang_tien(gia_tri):
    return f"{Decimal(str(gia_tri)):,.0f}".replace(",", ".")


def xuat_pdf_bien_ban(ban_in):
    """Xuất biên bản PDF đúng một trang A4."""

    cac_truong = (
        "MaBBMT",
        "ThoiGianLap",
        "HoTenNhanVien",
        "BienSoVao",
        "TenLoai",
        "PhiMatThe",
    )

    for truong in cac_truong:
        if ban_in.get(truong) is None:
            raise ValueError(
                f"Thiếu dữ liệu in biên bản: {truong}"
            )

    thoi_gian = ban_in["ThoiGianLap"]

    if not isinstance(thoi_gian, datetime):
        raise ValueError(
            "Thời gian lập biên bản không hợp lệ."
        )

    ma_bb = str(ban_in["MaBBMT"])

    ma_tep = "".join(
        c if c.isascii() and c.isalnum() else "_"
        for c in ma_bb
    )

    thu_muc = (
        GOC_DU_AN
        / "data"
        / "bien_ban_mat_the_ban_in"
    )

    thu_muc.mkdir(parents=True, exist_ok=True)
    tep_pdf = thu_muc / f"{ma_tep}.pdf"

    # ===== CẤU HÌNH PDF A4 =====

    pdf = QPdfWriter(str(tep_pdf))
    pdf.setPageSize(
        QPageSize(QPageSize.PageSizeId.A4)
    )

    pdf.setPageMargins(
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    )

    pdf.setResolution(144)
    pdf.setTitle("Biên bản mất thẻ giữ xe")
    pdf.setCreator("Hệ thống quản lý bãi giữ xe")

    painter = QPainter()

    if not painter.begin(pdf):
        raise RuntimeError(
            "Không thể tạo bản PDF biên bản."
        )

    # Quy đổi milimét sang tọa độ vẽ của PDF.
    ti_le = pdf.resolution() / 25.4

    def mm(gia_tri):
        return gia_tri * ti_le

    # ===== HÀM VẼ CHỮ =====

    def ve_chu(
        chu,
        x,
        y,
        rong,
        co=12,
        dam=False,
        nghieng=False,
        can=Qt.AlignmentFlag.AlignLeft,
    ):
        """Vẽ một dòng chữ trong vùng xác định."""

        chu = str(chu)
        kich_co = float(co)

        while True:
            font = QFont("Times New Roman")
            font.setPointSizeF(kich_co)
            font.setBold(dam)
            font.setItalic(nghieng)

            painter.setFont(font)

            if (
                painter.fontMetrics().horizontalAdvance(chu)
                <= mm(rong - 1)
                or kich_co <= 9
            ):
                break

            kich_co -= 0.25

        painter.setPen(QColor("#1A1A1A"))

        painter.drawText(
            QRectF(
                mm(x),
                mm(y),
                mm(rong),
                mm(7.5),
            ),
            can | Qt.AlignmentFlag.AlignVCenter,
            chu,
        )

    # ===== HÀM VẼ DÒNG CHẤM =====

    def ve_dong_cham(x_dau, y, x_cuoi):
        if x_cuoi <= x_dau:
            return

        but = QPen(QColor("#494949"))
        but.setWidthF(mm(0.28))
        but.setStyle(Qt.PenStyle.DotLine)
        but.setCapStyle(Qt.PenCapStyle.RoundCap)

        painter.setPen(but)

        painter.drawLine(
            QPointF(mm(x_dau), mm(y)),
            QPointF(mm(x_cuoi), mm(y)),
        )

    def ve_truong_trong(
        nhan,
        x,
        y,
        x_ket_thuc,
        co=12,
    ):
        """Vẽ nhãn và dòng chấm để viết tay."""

        ve_chu(
            nhan,
            x,
            y,
            x_ket_thuc - x,
            co=co,
        )

        do_rong_nhan = (
            painter.fontMetrics().horizontalAdvance(nhan)
            / ti_le
        )

        ve_dong_cham(
            x + do_rong_nhan + 2,
            y + 6.2,
            x_ket_thuc,
        )

    try:
        # ==================================
        # PHẦN ĐẦU BIÊN BẢN
        # ==================================

        ve_chu(
            "BÃI GIỮ XE QUA ĐÊM",
            20, 21, 81,
            co=12,
            dam=True,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        ve_chu(
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            107, 19, 83,
            co=10.8,
            dam=True,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        ve_chu(
            "Độc lập - Tự do - Hạnh phúc",
            107, 26, 83,
            co=11,
            dam=True,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        painter.setPen(
            QPen(QColor("#333333"), mm(0.22))
        )

        painter.drawLine(
            QPointF(mm(127), mm(35)),
            QPointF(mm(170), mm(35)),
        )

        # ===== TÊN VÀ MÃ BIÊN BẢN =====

        ve_chu(
            "BIÊN BẢN MẤT THẺ GIỮ XE",
            20, 45, 170,
            co=18,
            dam=True,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        # Mã từ service đã chứa /BBMT.
        ve_chu(
            f"Số: {ma_bb}",
            20, 55, 170,
            co=11.5,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        # ===== THỜI GIAN, ĐỊA ĐIỂM =====

        ve_chu(
            "Hôm nay, vào lúc "
            f"{thoi_gian:%H} giờ "
            f"{thoi_gian:%M} phút, "
            f"ngày {thoi_gian:%d} "
            f"tháng {thoi_gian:%m} "
            f"năm {thoi_gian:%Y}.",
            20, 71, 170,
        )

        ve_chu(
            "Tại: Bãi giữ xe qua đêm.",
            20, 81, 170,
        )

        # ==================================
        # I. THÔNG TIN CÁC BÊN VÀ XE
        # ==================================

        ve_chu(
            "I. THÔNG TIN CÁC BÊN VÀ PHƯƠNG TIỆN",
            20, 96, 170,
            co=12.5,
            dam=True,
        )

        ve_chu(
            "Nhân viên lập biên bản: "
            f'{ban_in["HoTenNhanVien"]}',
            20, 108, 170,
        )

        ve_truong_trong(
            "Họ tên người báo mất thẻ:",
            20, 119, 190,
        )

        ve_truong_trong(
            "Số CCCD:",
            20, 130, 101,
        )

        ve_truong_trong(
            "Số điện thoại:",
            109, 130, 190,
        )

        ve_chu(
            f'Biển số xe: {ban_in["BienSoVao"]}',
            20, 141, 81,
        )

        ve_chu(
            f'Loại xe: {ban_in["TenLoai"]}',
            109, 141, 81,
        )

        ve_truong_trong(
            "Số giấy đăng ký xe:",
            20, 152, 190,
        )

        # ==================================
        # II. NỘI DUNG TRÌNH BÁO
        # ==================================

        ve_chu(
            "II. NỘI DUNG TRÌNH BÁO MẤT THẺ",
            20, 166, 170,
            co=12.5,
            dam=True,
        )

        # Bốn dòng chấm cho khách tự ghi.
        for y in (183, 194, 205, 216):
            ve_dong_cham(
                20, y, 190
            )

        # ==================================
        # PHÍ MẤT THẺ
        # ==================================

        ve_chu(
            "Phí mất thẻ: "
            f'{dinh_dang_tien(ban_in["PhiMatThe"])} đồng.',
            20, 226, 170,
            co=12,
            dam=True,
        )

        ve_chu(
            "Biên bản đã được đọc lại, "
            "các bên xác nhận nội dung "
            "và ký tên dưới đây.",
            20, 237, 170,
            co=11.5,
        )

        # ==================================
        # CHỮ KÝ HAI BÊN
        # ==================================

        ve_chu(
            "NHÂN VIÊN LẬP BIÊN BẢN",
            20, 250, 81,
            co=11.5,
            dam=True,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        ve_chu(
            "NGƯỜI BÁO MẤT THẺ",
            109, 250, 81,
            co=11.5,
            dam=True,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        ve_chu(
            "(Ký, ghi rõ họ tên)",
            20, 258, 81,
            co=11,
            nghieng=True,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        ve_chu(
            "(Ký, ghi rõ họ tên)",
            109, 258, 81,
            co=11,
            nghieng=True,
            can=Qt.AlignmentFlag.AlignHCenter,
        )

        # Dòng ký tên.
        ve_dong_cham(
            41, 282, 80
        )

        ve_dong_cham(
            130, 282, 169
        )

    finally:
        painter.end()

    if (
        not tep_pdf.is_file()
        or tep_pdf.stat().st_size == 0
    ):
        raise RuntimeError(
            "Không xuất được PDF biên bản."
        )

    return tep_pdf
