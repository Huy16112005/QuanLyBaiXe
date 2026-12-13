
"""Cửa sổ quản lý: thanh điều hướng và các trang nghiệp vụ."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.ui.manager.tong_quan import GiaoDienTongQuan
from app.ui.manager.quan_ly_nhan_vien import GiaoDienQuanLyNhanVien


MENU_QUAN_LY = [
    ("tong_quan", "Tổng quan", "TQ"),
    ("luot_gui", "Lượt gửi & thanh toán", "LG"),
    ("nhan_vien", "Quản lý nhân viên", "NV"),
    ("ca_lam", "Ca làm & phân công", "CL"),
    ("cham_cong_luong", "Chấm công & tính lương", "TL"),
    ("bang_gia", "Bảng giá", "BG"),
    ("quan_ly_the", "Quản lý thẻ RFID", "QT"),
    ("the_rfid", "Xử lý mất thẻ RFID", "RF"),
    ("su_co", "Xử lý sự cố", "SC"),
    ("bao_cao", "Thống kê doanh thu & chi phí", "BC"),
]

MO_TA_CHUC_NANG = {
    "luot_gui": "Tra cứu xe vào, xe ra và phiếu thanh toán.",
    "ca_lam": "Thiết lập ca làm và phân công nhân viên.",
    "cham_cong_luong": "Theo dõi chấm công và tính lương nhân viên.",
    "bang_gia": "Quản lý bảng giá giữ xe theo loại xe.",
    "quan_ly_the": "Xem danh sách, thêm, khóa, mở khóa và tra cứu lịch sử sử dụng thẻ RFID.",
    "the_rfid": "Tra cứu, lập và in biên bản mất thẻ RFID.",
    "bao_cao": "Thống kê lượt gửi xe, doanh thu và chi phí.",
}


class GiaoDienQuanLy(QWidget):
    def __init__(self, nguoi_dung, xu_ly_dang_xuat):
        super().__init__()

        if nguoi_dung.get("VaiTro") != "QuanLy":
            raise PermissionError(
                "Tài khoản không có quyền quản lý."
            )

        self.nguoi_dung = nguoi_dung
        self.xu_ly_dang_xuat = xu_ly_dang_xuat

        self.cac_trang = {}
        self.cac_nut_menu = {}
        self.thu_gon = False

        self.setWindowTitle("QL - Quản lý bãi giữ xe")
        self.resize(1250, 800)
        self.setMinimumSize(760, 520)

        self.tao_giao_dien()
        self.chon_muc("tong_quan")

    def tao_giao_dien(self):
        bo_cuc_chinh = QVBoxLayout(self)
        bo_cuc_chinh.setContentsMargins(18, 16, 18, 16)
        bo_cuc_chinh.setSpacing(12)

        # ===== THANH THÔNG TIN PHÍA TRÊN =====
        hang_tren = QHBoxLayout()

        tieu_de = QLabel("QUẢN LÝ BÃI GIỮ XE")
        tieu_de.setStyleSheet(
            "font-size: 22px; font-weight: 700;"
        )

        hang_tren.addWidget(tieu_de)
        hang_tren.addStretch()

        hang_tren.addWidget(
            QLabel(
                f"{self.nguoi_dung['HoTen']}  |  "
                f"{self.nguoi_dung['VaiTro']}"
            )
        )

        bo_cuc_chinh.addLayout(hang_tren)

        # ===== THANH MENU VÀ VÙNG NỘI DUNG =====
        hang_noi_dung = QHBoxLayout()
        hang_noi_dung.setSpacing(12)

        self.thanh_ben = QFrame()
        self.thanh_ben.setObjectName("thanhBen")
        self.thanh_ben.setFixedWidth(235)

        self.thanh_ben.setStyleSheet("""
            QFrame#thanhBen {
                background: #EAF8F9;
                border: 1px solid #D4EAED;
                border-radius: 12px;
            }

            QLabel#nhanThuongHieu {
                color: #008B96;
                font-size: 16px;
                font-weight: 700;
                border: none;
            }

            QPushButton#nutThuGon {
                background: transparent;
                color: #008B96;
                border: none;
                border-radius: 8px;
                font-size: 20px;
            }

            QPushButton#nutThuGon:hover {
                background: #D5F0F2;
            }

            QPushButton#nutMenu,
            QPushButton#nutDangXuatQL {
                background: transparent;
                color: #234550;
                border: none;
                border-radius: 8px;
                text-align: left;
                padding-left: 12px;
                font-size: 13px;
            }

            QPushButton#nutMenu:hover,
            QPushButton#nutDangXuatQL:hover {
                background: #D5F0F2;
            }

            QPushButton#nutMenu:checked {
                background: #CDEFF2;
                color: #005F68;
                font-weight: 700;
            }

            QPushButton#nutMenu[compact="true"],
            QPushButton#nutDangXuatQL[compact="true"] {
                text-align: center;
                padding-left: 0px;
            }
        """)

        cot = QVBoxLayout(self.thanh_ben)
        cot.setContentsMargins(10, 14, 10, 12)
        cot.setSpacing(8)

        # ===== NÚT THU GỌN MENU =====
        hang_thuong_hieu = QHBoxLayout()

        self.nut_thu_gon = QPushButton("☰")
        self.nut_thu_gon.setObjectName("nutThuGon")
        self.nut_thu_gon.setFixedSize(38, 38)
        self.nut_thu_gon.setToolTip(
            "Thu gọn / mở rộng menu"
        )
        self.nut_thu_gon.clicked.connect(
            self.doi_trang_thai_thanh_ben
        )

        hang_thuong_hieu.addWidget(
            self.nut_thu_gon
        )

        self.nhan_thuong_hieu = QLabel(
            "BÃI GIỮ XE"
        )
        self.nhan_thuong_hieu.setObjectName(
            "nhanThuongHieu"
        )

        hang_thuong_hieu.addWidget(
            self.nhan_thuong_hieu
        )
        hang_thuong_hieu.addStretch()

        cot.addLayout(hang_thuong_hieu)

        # ===== DANH SÁCH MENU =====
        khu_cuon = QScrollArea()
        khu_cuon.setWidgetResizable(True)
        khu_cuon.setFrameShape(
            QFrame.Shape.NoFrame
        )

        khu_cuon.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        khu_cuon.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
        """)

        khung_menu = QWidget()
        khung_menu.setStyleSheet(
            "background: transparent;"
        )

        bo_cuc_menu = QVBoxLayout(khung_menu)
        bo_cuc_menu.setContentsMargins(
            0, 0, 0, 0
        )
        bo_cuc_menu.setSpacing(4)

        for ma_muc, ten_muc, viet_tat in MENU_QUAN_LY:
            # Qt dùng & cho phím tắt; && hiển thị dấu & nguyên văn.
            nut = QPushButton(ten_muc.replace("&", "&&"))
            nut.setObjectName("nutMenu")
            nut.setCheckable(True)
            nut.setMinimumHeight(38)

            nut.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            nut.setToolTip(ten_muc)
            nut.setProperty("compact", False)

            nut.clicked.connect(
                lambda checked=False, ma=ma_muc:
                self.chon_muc(ma)
            )

            self.cac_nut_menu[ma_muc] = (
                nut,
                ten_muc,
                viet_tat,
            )

            bo_cuc_menu.addWidget(nut)

        bo_cuc_menu.addStretch()

        khu_cuon.setWidget(khung_menu)
        cot.addWidget(khu_cuon, 1)

        # ===== ĐĂNG XUẤT =====
        self.nut_dang_xuat = QPushButton(
            "Đăng xuất"
        )
        self.nut_dang_xuat.setObjectName(
            "nutDangXuatQL"
        )
        self.nut_dang_xuat.setMinimumHeight(42)
        self.nut_dang_xuat.setToolTip("Đăng xuất")
        self.nut_dang_xuat.setProperty(
            "compact", False
        )
        self.nut_dang_xuat.clicked.connect(
            self.dang_xuat
        )

        cot.addWidget(self.nut_dang_xuat)

        # ===== CHUYỂN CÁC TRANG CHỨC NĂNG =====
        self.noi_dung = QStackedWidget()

        hang_noi_dung.addWidget(
            self.thanh_ben
        )
        hang_noi_dung.addWidget(
            self.noi_dung, 1
        )

        bo_cuc_chinh.addLayout(
            hang_noi_dung, 1
        )

    def doi_trang_thai_thanh_ben(self):
        """Thu gọn hoặc mở rộng menu."""

        self.thu_gon = not self.thu_gon

        self.thanh_ben.setFixedWidth(
            76 if self.thu_gon else 235
        )

        self.nhan_thuong_hieu.setVisible(
            not self.thu_gon
        )

        for nut, ten, viet_tat in self.cac_nut_menu.values():
            nut.setText(
                viet_tat if self.thu_gon else ten.replace("&", "&&")
            )

            nut.setProperty(
                "compact", self.thu_gon
            )

            nut.style().unpolish(nut)
            nut.style().polish(nut)

        self.nut_dang_xuat.setText(
            "↪" if self.thu_gon else "Đăng xuất"
        )

        self.nut_dang_xuat.setProperty(
            "compact", self.thu_gon
        )

        self.nut_dang_xuat.style().unpolish(
            self.nut_dang_xuat
        )
        self.nut_dang_xuat.style().polish(
            self.nut_dang_xuat
        )

    def tao_trang_chua_co(self, ma_muc):
        ten = next(
            (
                ten
                for ma, ten, _ in MENU_QUAN_LY
                if ma == ma_muc
            ),
            "Chức năng",
        )

        trang = QWidget()

        cot = QVBoxLayout(trang)
        cot.setContentsMargins(
            26, 24, 26, 24
        )
        cot.setSpacing(14)

        tieu_de = QLabel(ten.upper())
        tieu_de.setStyleSheet("""
            color: #20354D;
            font-size: 22px;
            font-weight: 700;
        """)
        cot.addWidget(tieu_de)

        mo_ta = QLabel(
            MO_TA_CHUC_NANG.get(ma_muc, "")
        )
        mo_ta.setWordWrap(True)
        mo_ta.setStyleSheet("""
            color: #64748B;
            font-size: 14px;
        """)
        cot.addWidget(mo_ta)

        cot.addWidget(
            QLabel(
                "Chức năng này chưa được triển khai."
            )
        )

        cot.addStretch()
        return trang

    def tao_trang(self, ma_muc):
        """Tạo màn hình khi người quản lý mở chức năng."""

        if ma_muc == "tong_quan":
            return GiaoDienTongQuan(
                nguoi_dung=self.nguoi_dung
            )

        if ma_muc == "luot_gui":
            from app.ui.manager.luot_gui_thanh_toan import (
                GiaoDienLuotGuiThanhToan,
            )

            return GiaoDienLuotGuiThanhToan(
                nguoi_dung=self.nguoi_dung
            )

        if ma_muc == "nhan_vien":
            return GiaoDienQuanLyNhanVien(
                nguoi_dung=self.nguoi_dung
            )

        # ===== QUẢN LÝ THẺ RFID =====
        if ma_muc == "quan_ly_the":
            from app.ui.manager.quan_ly_the_rfid import (
                GiaoDienQuanLyTheRFID,
            )

            return GiaoDienQuanLyTheRFID(
                nguoi_dung=self.nguoi_dung
            )

        # ===== XỬ LÝ MẤT THẺ RFID =====
        if ma_muc == "the_rfid":
            from app.ui.manager.xu_ly_mat_the import (
                GiaoDienXuLyMatThe,
            )

            trang = GiaoDienXuLyMatThe(
                nguoi_dung=self.nguoi_dung
            )

            khu_cuon = QScrollArea()
            khu_cuon.setWidgetResizable(True)
            khu_cuon.setFrameShape(
                QFrame.Shape.NoFrame
            )
            khu_cuon.setWidget(trang)

            return khu_cuon

        # ===== XỬ LÝ SỰ CỐ =====
        if ma_muc == "su_co":
            from app.ui.manager.xu_ly_su_co import (
                GiaoDienXuLySuCo,
            )

            trang = GiaoDienXuLySuCo(
                nguoi_dung=self.nguoi_dung
            )

            khu_cuon = QScrollArea()
            khu_cuon.setWidgetResizable(True)
            khu_cuon.setFrameShape(
                QFrame.Shape.NoFrame
            )
            khu_cuon.setWidget(trang)

            return khu_cuon

        if ma_muc == "bang_gia":
            from app.ui.manager.quan_ly_bang_gia import (
                GiaoDienQuanLyBangGia,
            )

            return GiaoDienQuanLyBangGia(
                nguoi_dung=self.nguoi_dung
            )
            
        
        if ma_muc == "cham_cong_luong":
            from app.ui.manager.tinh_luong import GiaoDienTinhLuong
            return GiaoDienTinhLuong(nguoi_dung=self.nguoi_dung)

        # ===== CA LÀM & PHÂN CÔNG =====
        if ma_muc == "ca_lam":
            from app.ui.manager.ca_lam_phan_cong import (
                GiaoDienCaLamPhanCong,
            )

            return GiaoDienCaLamPhanCong(
                nguoi_dung=self.nguoi_dung
            )


        if ma_muc == "bao_cao":
            from app.ui.manager.bao_cao_thong_ke import GiaoDienThongKeDoanhThu
            return GiaoDienThongKeDoanhThu(nguoi_dung=self.nguoi_dung)

        return self.tao_trang_chua_co(ma_muc)

    def chon_muc(self, ma_muc):
        """Chuyển trang theo mã chức năng."""

        if ma_muc not in self.cac_nut_menu:
            return

        if ma_muc not in self.cac_trang:
            try:
                trang = self.tao_trang(ma_muc)

            except Exception as exc:
                QMessageBox.critical(
                    self,
                    "Không thể mở chức năng",
                    str(exc),
                )
                return

            self.cac_trang[ma_muc] = trang
            self.noi_dung.addWidget(trang)

        self.noi_dung.setCurrentWidget(
            self.cac_trang[ma_muc]
        )

        for ma, (
            nut,
            _,
            _,
        ) in self.cac_nut_menu.items():
            nut.setChecked(ma == ma_muc)

    def dang_xuat(self):
        # Trang tong quan co QThread LISTEN PostgreSQL. Khong duoc
        # dong cua so quan ly khi thread nay van dang chay.
        for trang in self.cac_trang.values():
            dung = getattr(trang, "dung_dong_bo", None)
            if callable(dung) and dung() is False:
                QMessageBox.warning(
                    self,
                    "Chưa thể đăng xuất",
                    "Luồng đồng bộ chưa dừng. Vui lòng thử lại.",
                )
                return

        # Hien cua so dang nhap truoc khi dong cua so cu.
        self.xu_ly_dang_xuat()
        self.close()
