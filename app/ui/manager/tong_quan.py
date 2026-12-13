
"""Tổng quan bãi xe: lọc loại xe, xem chi tiết và tiền tạm tính từng lượt."""
from app.services.dong_bo_suc_chua import (
    LuongDongBoSucChua,
)
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from html import escape
import time

from PyQt6.QtCore import Qt, QTimer
from app.ui.manager.ca_lam_phan_cong import nut
from PyQt6.QtWidgets import (
    QDialog, QLineEdit, QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.services.tong_quan_bai import TongQuanBaiService
from app.services.chi_tiet_luot_gui import ChiTietLuotGuiService


TEN_LOAI_XE = {
    "LX01": "Xe máy",
    "LX02": "Xe khách",
    "LX03": "Xe tải",
    "LX04": "Xe container",
}



def dinh_dang_ngay(gia_tri, co_giay=False):
    if gia_tri is None:
        return "—"

    return gia_tri.strftime(
        "%d/%m/%Y %H:%M:%S"
        if co_giay
        else "%d/%m/%Y %H:%M"
    )


def dinh_dang_thoi_luong(gio_vao, gio_hien_tai):
    if gio_vao is None or gio_hien_tai is None:
        return "—"

    so_giay = max(
        0,
        int((gio_hien_tai - gio_vao).total_seconds()),
    )

    ngay, so_giay = divmod(so_giay, 86400)
    gio, so_giay = divmod(so_giay, 3600)
    phut, giay = divmod(so_giay, 60)

    return (
        f"{ngay} ngày {gio} giờ "
        f"{phut} phút {giay} giây"
    )


def dinh_dang_tien_tam_tinh(gia_tri):
    if gia_tri is None:
        return "Chưa tính được"

    try:
        so_tien = Decimal(str(gia_tri))

        if not so_tien.is_finite():
            return "Chưa tính được"

        return (
            f"{so_tien:,.0f}".replace(",", ".")
            + " đ"
        )

    except (InvalidOperation, ValueError, TypeError):
        return "Chưa tính được"


class TheSucChua(QFrame):
    def __init__(
        self,
        ma_loai,
        khi_bam,
        parent=None,
    ):
        super().__init__(parent)

        self.ma_loai = ma_loai
        self.khi_bam = khi_bam

        self.setObjectName("theSucChua")
        self.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.setMinimumHeight(113)

        cot = QVBoxLayout(self)
        cot.setContentsMargins(17, 13, 17, 13)
        cot.setSpacing(5)

        nhan_ten = QLabel(
            TEN_LOAI_XE[ma_loai].upper()
        )
        nhan_ten.setStyleSheet(
            "font-size: 12px;"
            "font-weight: 700;"
            "color: #647F99;"
        )

        self.nhan_so_cho = QLabel("—")
        self.nhan_so_cho.setStyleSheet(
            "font-size: 28px;"
            "font-weight: 750;"
            "color: #00866D;"
        )

        self.nhan_da_chiem = QLabel(
            "Đang sử dụng: — chỗ"
        )
        self.nhan_da_chiem.setStyleSheet(
            "font-size: 12px;"
            "color: #6A8098;"
        )

        for nhan in (
            nhan_ten,
            self.nhan_so_cho,
            self.nhan_da_chiem,
        ):
            nhan.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents,
                True,
            )
            cot.addWidget(nhan)

        self.danh_dau(False)

    def danh_dau(self, duoc_chon):
        mau_vien = (
            "#009DA8"
            if duoc_chon
            else "#D4E4F1"
        )

        self.setStyleSheet(f"""
            QFrame#theSucChua {{
                background: #FFFFFF;
                border: 2px solid {mau_vien};
                border-radius: 11px;
            }}

            QFrame#theSucChua:hover {{
                background: #F3FBFB;
            }}
        """)

    def mousePressEvent(self, event):
        if (
            event.button()
            == Qt.MouseButton.LeftButton
        ):
            self.khi_bam(self.ma_loai)

        super().mousePressEvent(event)


class HopThoaiChiTietLuotGui(QDialog):
    """Chỉ xem chi tiết lượt gửi, không xử lý nghiệp vụ."""

    def __init__(
        self,
        nguoi_dung,
        ma_luot,
        lay_gio,
        parent=None,
    ):
        super().__init__(parent)

        self.luot = (
            ChiTietLuotGuiService().lay_chi_tiet(
                nguoi_dung,
                ma_luot,
            )
        )

        self.lay_gio = lay_gio

        self.setWindowTitle("Chi tiết lượt gửi")
        self.resize(640, 350)
        self.setMinimumSize(570, 300)

        cot = QVBoxLayout(self)
        cot.setContentsMargins(20, 17, 20, 17)
        cot.setSpacing(12)

        bien_so = escape(
            str(
                self.luot.get("BienSoVao")
                or "—"
            )
        )

        tieu_de = QLabel(
            f"CHI TIẾT LƯỢT GỬI · {bien_so}"
        )
        tieu_de.setTextFormat(
            Qt.TextFormat.RichText
        )
        tieu_de.setStyleSheet(
            "font-size: 19px;"
            "font-weight: 700;"
            "color: #20354A;"
        )
        cot.addWidget(tieu_de)

        # ===== THÔNG TIN LƯỢT GỬI =====
        luoi = QGridLayout()
        luoi.setHorizontalSpacing(25)
        luoi.setVerticalSpacing(10)

        
        cac_truong = [
            (
                "Mã lượt gửi",
                self.luot.get("MaLuot"),
            ),
            (
                "Biển số",
                self.luot.get("BienSoVao"),
            ),
            (
                "Loại xe",
                TEN_LOAI_XE.get(
                    self.luot.get("MaLoai"),
                    "—",
                ),
            ),
            (
                "Mã RFID",
                self.luot.get("MaRFID"),
            ),
            (
                "Khu vực",
                self.luot.get("TenKhu"),
            ),
            (
                "Giờ vào",
                dinh_dang_ngay(
                    self.luot.get("GioVao"),
                    True,
                ),
            ),
            (
                "Nhân viên tiếp nhận",
                self.luot.get("HoTenNhanVien")
                or self.luot.get("MaNV"),
            ),
            (
                "Trạng thái",
                "Đang gửi",
            ),
        ]


        for i, (ten, gia_tri) in enumerate(
            cac_truong
        ):
            gia_tri = escape(
                str(
                    gia_tri
                    if gia_tri is not None
                    else "—"
                )
            )

            nhan = QLabel(
                f'<span style="color:#6B8199">'
                f"{escape(ten)}:</span> "
                f"<b>{gia_tri}</b>"
            )

            nhan.setTextFormat(
                Qt.TextFormat.RichText
            )
            nhan.setWordWrap(True)
            nhan.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )

            luoi.addWidget(
                nhan,
                i // 2,
                i % 2,
            )

        cot.addLayout(luoi)

        # ===== THỜI GIAN ĐANG GỬI =====
        self.nhan_thoi_gian = QLabel()
        self.nhan_thoi_gian.setStyleSheet("""
            background: #EAF7F7;
            color: #007D84;
            border-radius: 8px;
            padding: 12px;
            font-size: 15px;
            font-weight: 700;
        """)

        cot.addWidget(
            self.nhan_thoi_gian
        )

        cot.addStretch()

        # ===== NÚT ĐÓNG =====
        hang_nut = QHBoxLayout()
        hang_nut.addStretch()

        nut_dong = QPushButton("Đóng")
        nut_dong.setStyleSheet("""
            QPushButton {
                background: #E5F5F6;
                color: #006F79;
                border: 1px solid #B9E0E3;
                border-radius: 7px;
                padding: 8px 22px;
                font-weight: 600;
            }
        """)

        nut_dong.clicked.connect(
            self.accept
        )

        hang_nut.addWidget(nut_dong)
        cot.addLayout(hang_nut)

        # Cập nhật thời gian mỗi giây
        self.hen_gio = QTimer(self)
        self.hen_gio.setInterval(1000)
        self.hen_gio.timeout.connect(
            self.cap_nhat_dong_ho
        )
        self.hen_gio.start()

        self.cap_nhat_dong_ho()

    def cap_nhat_dong_ho(self):
        self.nhan_thoi_gian.setText(
            "Thời gian đang gửi: "
            + dinh_dang_thoi_luong(
                self.luot.get("GioVao"),
                self.lay_gio(),
            )
        )


class GiaoDienTongQuan(QWidget):
    """Tổng quan: lọc xe đang gửi và xem chi tiết theo lượt."""

    def __init__(self, nguoi_dung):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.dich_vu = TongQuanBaiService()

        self.loai_dang_loc = None
        self.trang = 1
        self.tong_trang = 1
        self.kich_thuoc_trang = 25
        self.tat_ca_xe = []
        self.xe_hien_thi = []

        self.gio_moc = None
        self.monotonic_moc = None

        self.cac_the = {}

        self.tao_giao_dien()

        # Đồng hồ tăng mỗi giây
        self.hen_gio = QTimer(self)
        self.hen_gio.setInterval(1000)
        self.hen_gio.timeout.connect(
            self.cap_nhat_thoi_gian
        )

        # Tải lại dữ liệu mỗi 30 giây
        self.hen_tai_du_lieu = QTimer(self)
        self.hen_tai_du_lieu.setInterval(30000)
        self.hen_tai_du_lieu.timeout.connect(
            lambda: self.tai_du_lieu(
                hien_loi=False
            )
        )

        # Đồng bộ theo sự kiện thay đổi chỗ đỗ từ PostgreSQL.
        self.luong_dong_bo = LuongDongBoSucChua(self)
        self.luong_dong_bo.cho_dau_thay_doi.connect(
            lambda: self.tai_du_lieu(hien_loi=False)
        )

    def tao_giao_dien(self):
        # Cuộn toàn bộ nội dung Tổng quan, không cuộn thanh menu quản lý.
        goc = QVBoxLayout(self)
        goc.setContentsMargins(0, 0, 0, 0)
        self.khu_cuon = QScrollArea(self)
        self.khu_cuon.setWidgetResizable(True)
        self.khu_cuon.setFrameShape(QFrame.Shape.NoFrame)
        goc.addWidget(self.khu_cuon)
        noi_dung = QWidget()
        self.khu_cuon.setWidget(noi_dung)
        cot = QVBoxLayout(noi_dung)
        cot.setContentsMargins(12, 12, 12, 8)
        cot.setSpacing(13)
        cot.setAlignment(Qt.AlignmentFlag.AlignTop)

        # ===== TIÊU ĐỀ =====
        dau = QHBoxLayout()

        tieu_de = QLabel(
            "TỔNG QUAN BÃI GIỮ XE"
        )
        tieu_de.setStyleSheet(
            "font-size: 23px;"
            "font-weight: 750;"
            "color: #20354A;"
        )

        dau.addWidget(tieu_de)
        dau.addStretch()

        self.nut_lam_moi = QPushButton(
            "Làm mới"
        )
        self.nut_lam_moi.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #263445;
                border: 0;
                border-radius: 7px;
                padding: 8px 14px;
            }

            QPushButton:hover {
                background: #E3F4F5;
            }
        """)

        self.nut_lam_moi.clicked.connect(
            self.lam_moi
        )
        dau.addWidget(self.nut_lam_moi)

        cot.addLayout(dau)

        # ===== 4 THẺ SỨC CHỨA =====
        luoi = QGridLayout()
        luoi.setSpacing(13)

        for i, ma_loai in enumerate(
            TEN_LOAI_XE
        ):
            the = TheSucChua(
                ma_loai,
                self.chon_loai,
            )

            self.cac_the[ma_loai] = the

            luoi.addWidget(
                the,
                i // 2,
                i % 2,
            )

        cot.addLayout(luoi)

        # ===== THỐNG KÊ SỐ XE =====
        self.nhan_so_xe = QLabel(
            "Đang tải số xe..."
        )
        self.nhan_so_xe.setMinimumHeight(48)
        self.nhan_so_xe.setStyleSheet("""
            background: #EDF5FC;
            border: 1px solid #D7E7F4;
            border-radius: 8px;
            padding: 11px 17px;
            color: #20354A;
            font-size: 13px;
            font-weight: 700;
        """)

        cot.addWidget(self.nhan_so_xe)

        # ===== DANH SÁCH XE ĐANG GỬI =====
        tieu_de_bang = QLabel(
            "DANH SÁCH XE ĐANG GỬI"
        )
        tieu_de_bang.setStyleSheet(
            "color: #20354A;"
            "font-size: 14px;"
            "font-weight: 700;"
        )

        hang_loc = QHBoxLayout()
        hang_loc.addWidget(tieu_de_bang)
        hang_loc.addStretch()
        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText("Tìm biển số xe...")
        self.o_tim.setClearButtonEnabled(True)
        self.o_tim.setMinimumHeight(30)
        self.o_tim.textChanged.connect(self.loc_bien_so)
        hang_loc.addWidget(self.o_tim, 1)
        self.o_loai = QComboBox()
        self.o_loai.addItem("Tất cả loại xe", None)
        for ma, ten in TEN_LOAI_XE.items():
            self.o_loai.addItem(ten, ma)
        self.o_loai.setMinimumHeight(30)
        self.o_loai.currentIndexChanged.connect(lambda _: self.chon_loai(self.o_loai.currentData()))
        hang_loc.addWidget(self.o_loai)
        cot.addLayout(hang_loc)

        self.bang_xe = QTableWidget()

        self.bang_xe.setColumnCount(6)
        self.bang_xe.setHorizontalHeaderLabels([
            "Biển số",
            "Loại xe",
            "Khu vực",
            "Giờ vào",
            "Thời gian đang gửi",
            "Tiền tạm tính",
        ])

        self.bang_xe.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.bang_xe.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.bang_xe.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.bang_xe.setSortingEnabled(False)
        self.bang_xe.setAlternatingRowColors(True)
        self.bang_xe.setShowGrid(False)

        self.bang_xe.verticalHeader().setVisible(
            False
        )
        self.bang_xe.verticalHeader().setDefaultSectionSize(
            37
        )

        # ===== CĂN CHỈNH TIÊU ĐỀ CỘT =====
        header = self.bang_xe.horizontalHeader()

        # SỬA LỖI: không dùng "cot" làm biến vòng lặp.
        # "cot" đang là QVBoxLayout của giao diện.
        for chi_so_cot in range(5):
            self.bang_xe.horizontalHeaderItem(
                chi_so_cot
            ).setTextAlignment(
                Qt.AlignmentFlag.AlignCenter
                | Qt.AlignmentFlag.AlignVCenter
            )

        # Tiền tạm tính căn phải.
        self.bang_xe.horizontalHeaderItem(
            5
        ).setTextAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )

        # ===== ĐỘ RỘNG CÁC CỘT =====
        header.setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )

        do_rong_cot = (
            125,
            115,
            158,
            155,
            220,
            142,
        )

        for chi_so_cot, chieu_rong in enumerate(
            do_rong_cot
        ):
            self.bang_xe.setColumnWidth(
                chi_so_cot,
                chieu_rong,
            )

        header.setSectionResizeMode(
            4,
            QHeaderView.ResizeMode.Stretch,
        )

        # ===== KIỂU BẢNG =====
        self.bang_xe.setStyleSheet("""
            QTableWidget {
                background: #FFFFFF;
                border: 1px solid #D7E4EF;
                border-radius: 8px;
                alternate-background-color: #F3F8FC;
                selection-background-color: #D5F0F2;
                selection-color: #20354A;
            }

            QHeaderView::section {
                background: #E7F0F8;
                color: #536D82;
                padding: 9px 4px;
                border: 0;
                font-size: 12px;
                font-weight: 700;
            }
        """)

        self.bang_xe.cellDoubleClicked.connect(
            self.mo_chi_tiet
        )

        # Bảng vừa đủ số dòng, chỉ cuộn bên trong khi vượt chiều cao tối đa.
        self.bang_xe.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.nhan_bang_trong = QLabel("Không có xe phù hợp.")
        self.nhan_bang_trong.setStyleSheet(
            "background:#FFFFFF; color:#6D839A; border:1px solid #D7E4EF;"
            "border-radius:8px; padding:16px;"
        )
        self.nhan_bang_trong.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cot.addWidget(self.nhan_bang_trong)
        cot.addWidget(self.bang_xe)
        self.cap_nhat_chieu_cao_bang()
        hang_trang = QHBoxLayout()
        self.nhan_so_trang = QLabel("Hiển thị 0–0 / 0 xe")
        hang_trang.addWidget(self.nhan_so_trang)
        hang_trang.addStretch()
        self.nut_truoc = nut("‹ Trước")
        self.nut_truoc.clicked.connect(lambda: self.doi_trang(-1))
        hang_trang.addWidget(self.nut_truoc)
        self.nhan_trang = QLabel("1/1")
        hang_trang.addWidget(self.nhan_trang)
        self.nut_sau = nut("Sau ›")
        self.nut_sau.clicked.connect(lambda: self.doi_trang(1))
        hang_trang.addWidget(self.nut_sau)
        cot.addLayout(hang_trang)

        self.nhan_trang_thai = QLabel(
            "Nhấp đúp một xe để xem chi tiết lượt gửi."
        )
        self.nhan_trang_thai.setStyleSheet(
            "font-size: 11px;"
            "color: #6D839A;"
        )

        cot.addWidget(self.nhan_trang_thai)
        self.nhan_trang_thai.hide()

    def cap_nhat_chieu_cao_bang(self):
        if not hasattr(self, "nhan_bang_trong"):
            return
        bang = self.bang_xe
        co_xe = bang.rowCount() > 0
        bang.setVisible(co_xe)
        self.nhan_bang_trong.setVisible(not co_xe)
        if not co_xe:
            self.nhan_bang_trong.setText(
                "Không có xe phù hợp với bộ lọc."
                if self.tat_ca_xe else "Hiện không có xe đang gửi."
            )
            return
        header = bang.horizontalHeader()
        cao_tieu_de = max(header.height(), header.sizeHint().height())
        cao_dong = sum(bang.rowHeight(i) for i in range(bang.rowCount()))
        du_phong = 2 * bang.frameWidth() + 4
        if header.length() > bang.viewport().width():
            du_phong += bang.horizontalScrollBar().sizeHint().height()
        cao_noi_dung = cao_tieu_de + cao_dong + du_phong
        cao_toi_da = max(220, self.height() - 85)
        bang.setFixedHeight(min(cao_toi_da, cao_noi_dung))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.cap_nhat_chieu_cao_bang()

    def lay_gio_hien_tai(self):
        if (
            self.gio_moc is None
            or self.monotonic_moc is None
        ):
            return datetime.now()

        return (
            self.gio_moc
            + timedelta(
                seconds=(
                    time.monotonic()
                    - self.monotonic_moc
                )
            )
        )

    def tai_du_lieu(self, hien_loi=True):
        self.nut_lam_moi.setEnabled(False)

        try:
            kq = self.dich_vu.lay_tong_quan(
                self.nguoi_dung
            )

            thong_ke = kq["ThongKeTheoLoai"]
            cac_xe = kq["DanhSachXe"]
            thoi_diem = kq["ThoiDiemCapNhat"]

            self.tat_ca_xe = list(cac_xe)
            self.gio_moc = thoi_diem
            self.monotonic_moc = time.monotonic()

            thong_ke_theo_loai = {
                row["MaLoai"]: row
                for row in thong_ke
            }

            # ===== CẬP NHẬT 4 THẺ =====
            for ma_loai, the in self.cac_the.items():
                row = thong_ke_theo_loai.get(
                    ma_loai
                )

                if row is None:
                    the.nhan_so_cho.setText("—")
                    the.nhan_da_chiem.setText(
                        "Đang sử dụng: — chỗ"
                    )
                else:
                    the.nhan_so_cho.setText(
                        f"{row['ChoTrong']}/"
                        f"{row['TongCho']} chỗ trống"
                    )

                    the.nhan_da_chiem.setText(
                        f"Đang sử dụng: "
                        f"{row['ChoDaChiem']} chỗ"
                    )

            self.hien_thi_bang()

            self.nhan_trang_thai.setText(
                "Cập nhật lúc: "
                + dinh_dang_ngay(
                    thoi_diem,
                    True,
                )
                + " · Tiền tạm tính cập nhật mỗi 30 giây."
                + " Nhấp đúp xe để xem chi tiết."
            )

            return True

        except Exception as loi:
            self.nhan_trang_thai.setText(
                "Không thể tải dữ liệu Tổng quan: "
                + str(loi)
            )

            if hien_loi:
                QMessageBox.warning(
                    self,
                    "Lỗi tải Tổng quan",
                    str(loi),
                )

            return False

        finally:
            self.nut_lam_moi.setEnabled(True)

    def hien_thi_bang(self):
        # Đánh dấu loại xe đang lọc.
        for ma_loai, the in self.cac_the.items():
            the.danh_dau(
                ma_loai == self.loai_dang_loc
            )

        # Loc bien so bo qua dau cham, gach noi va khoang trang.
        def chuan(s):
            return "".join(c for c in str(s or "").upper() if c.isalnum())
        tu_khoa = chuan(self.o_tim.text())
        ds = [
            xe for xe in self.tat_ca_xe
            if (self.loai_dang_loc is None or xe["MaLoai"] == self.loai_dang_loc)
            and tu_khoa in chuan(xe.get("BienSoVao"))
        ]
        tong_loc = len(ds)
        self.tong_trang = max(1, (tong_loc + self.kich_thuoc_trang - 1)//self.kich_thuoc_trang)
        self.trang = max(1, min(self.trang, self.tong_trang))
        bo = (self.trang-1)*self.kich_thuoc_trang
        self.xe_hien_thi = ds[bo:bo+self.kich_thuoc_trang]
        self.nhan_so_xe.setText(f"Xe đang gửi: {len(self.tat_ca_xe)}" +
            (f" | Kết quả lọc: {tong_loc} xe" if self.loai_dang_loc or tu_khoa else ""))
        dau = bo+1 if tong_loc else 0
        cuoi = bo+len(self.xe_hien_thi) if tong_loc else 0
        self.nhan_so_trang.setText(f"Hiển thị {dau}–{cuoi} / {tong_loc} xe")
        self.nhan_trang.setText(f"{self.trang}/{self.tong_trang}")
        self.nut_truoc.setEnabled(self.trang > 1)
        self.nut_sau.setEnabled(self.trang < self.tong_trang)

        self.bang_xe.setRowCount(
            len(self.xe_hien_thi)
        )
        self.cap_nhat_chieu_cao_bang()

        gio_hien_tai = self.lay_gio_hien_tai()

        # ===== ĐỔ DỮ LIỆU VÀO BẢNG =====
        for hang, xe in enumerate(
            self.xe_hien_thi
        ):
            cac_gia_tri = [
                xe.get("BienSoVao") or "—",
                (
                    xe.get("TenLoai")
                    or TEN_LOAI_XE.get(
                        xe.get("MaLoai"),
                        "—",
                    )
                ),
                xe.get("TenKhu") or "—",
                dinh_dang_ngay(
                    xe.get("GioVao")
                ),
                dinh_dang_thoi_luong(
                    xe.get("GioVao"),
                    gio_hien_tai,
                ),
                dinh_dang_tien_tam_tinh(
                    xe.get("TienTamThu")
                ),
            ]

            for chi_so_cot, gia_tri in enumerate(
                cac_gia_tri
            ):
                item = QTableWidgetItem(
                    str(gia_tri)
                )

                # ===== CĂN DỮ LIỆU =====
                if chi_so_cot < 5:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                        | Qt.AlignmentFlag.AlignVCenter
                    )
                else:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight
                        | Qt.AlignmentFlag.AlignVCenter
                    )

                # Gắn mã lượt gửi vào ô biển số.
                if chi_so_cot == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        xe["MaLuot"],
                    )

                # Chú thích tiền tạm tính.
                if chi_so_cot == 5:
                    if xe.get("TienTamThu") is None:
                        item.setToolTip(
                            xe.get("LoiTinhPhi")
                            or "Chưa tính được tiền gửi."
                        )
                    else:
                        item.setToolTip(
                            "Số tiền dự kiến theo thời điểm "
                            "cập nhật, không phải tiền đã thu."
                        )

                self.bang_xe.setItem(
                    hang,
                    chi_so_cot,
                    item,
                )

        self.bang_xe.clearSelection()

    def chon_loai(self, ma_loai):
        self.loai_dang_loc = ma_loai
        self.o_loai.blockSignals(True)
        self.o_loai.setCurrentIndex(max(0, self.o_loai.findData(ma_loai)))
        self.o_loai.blockSignals(False)
        self.trang = 1
        self.hien_thi_bang()

    def loc_bien_so(self, *_):
        self.trang = 1
        self.hien_thi_bang()

    def doi_trang(self, buoc):
        self.trang += buoc
        self.hien_thi_bang()

    def lam_moi(self):
        # Lam moi thu cong: xoa tim kiem, bo loc va ve trang dau.
        self.o_tim.blockSignals(True)
        self.o_tim.clear()
        self.o_tim.blockSignals(False)
        self.chon_loai(None)
        self.tai_du_lieu()

    def cap_nhat_thoi_gian(self):
        now = self.lay_gio_hien_tai()

        for hang, xe in enumerate(
            self.xe_hien_thi
        ):
            item = self.bang_xe.item(
                hang,
                4,
            )

            if item is not None:
                item.setText(
                    dinh_dang_thoi_luong(
                        xe.get("GioVao"),
                        now,
                    )
                )

    def mo_chi_tiet(self, hang, _cot):
        item = self.bang_xe.item(
            hang,
            0,
        )

        if item is None:
            return

        ma_luot = item.data(
            Qt.ItemDataRole.UserRole
        )

        try:
            HopThoaiChiTietLuotGui(
                self.nguoi_dung,
                ma_luot,
                self.lay_gio_hien_tai,
                self,
            ).exec()

            self.tai_du_lieu()

        except Exception as loi:
            QMessageBox.warning(
                self,
                "Không mở được chi tiết",
                str(loi),
            )

    def showEvent(self, event):
        super().showEvent(event)

        self.tai_du_lieu(hien_loi=False)
        self.hen_gio.start()
        self.hen_tai_du_lieu.start()

        if not self.luong_dong_bo.isRunning():
            self.luong_dong_bo.start()

    def dung_dong_bo(self):
        """Dung luong nen va tra ve True chi khi da dung han."""
        self.hen_gio.stop()
        self.hen_tai_du_lieu.stop()
        if self.luong_dong_bo.isRunning():
            self.luong_dong_bo.requestInterruption()
            return self.luong_dong_bo.wait(10000)
        return True

    def hideEvent(self, event):
        # QWidget bi an khi cua so quan ly dong.
        self.dung_dong_bo()
        super().hideEvent(event)

    def closeEvent(self, event):
        if not self.dung_dong_bo():
            event.ignore()
            return
        super().closeEvent(event)
