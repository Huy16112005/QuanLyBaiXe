
"""Giao diện quản lý: lưu biên bản sự cố đã giải quyết."""

from pathlib import Path

from PyQt6.QtCore import Qt, QRegularExpression, QUrl, QDate
from PyQt6.QtGui import (
    QDesktopServices,
    QRegularExpressionValidator,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QComboBox,
    QListView,
    QStyleFactory,
    QDateEdit,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QVBoxLayout,
    QWidget,
)

from app.ui.shared.bien_so import gan_chuan_hoa_bien_so
from app.services.xu_ly_su_co import (
    XuLySuCoService,
    LoiXuLySuCo,
    GOC_DU_AN,
)
from app.services.in_bien_ban_su_co import xuat_pdf_bien_ban_su_co


NUT_CHINH = """
QPushButton {
    background: #009DA8;
    color: white;
    border: none;
    border-radius: 8px;
    font-weight: 700;
    padding: 7px 14px;
}
QPushButton:hover {
    background: #008893;
}
QPushButton:disabled {
    background: #CADCE0;
    color: #80949C;
}
"""

NUT_PHU = """
QPushButton {
    background: #EAF8F9;
    color: #006F79;
    border: 1px solid #B9DBE0;
    border-radius: 8px;
    font-weight: 600;
    padding: 7px 14px;
}
QPushButton:hover {
    background: #D7F0F2;
}
QPushButton:disabled {
    background: #EFF3F4;
    color: #9BA6AD;
}
"""


def hien_ngay(gia_tri, co_gio=True):
    if not gia_tri:
        return "—"

    if co_gio and hasattr(gia_tri, "hour"):
        dinh_dang = "%d/%m/%Y %H:%M"
    else:
        dinh_dang = "%d/%m/%Y"

    return gia_tri.strftime(dinh_dang)


def dinh_dang_tien(gia_tri):
    return (
        f"{int(gia_tri or 0):,}".replace(",", ".")
        + " đ"
    )


def tao_bang(tieu_de, cao=165):
    bang = QTableWidget()
    bang.setColumnCount(len(tieu_de))
    bang.setHorizontalHeaderLabels(tieu_de)
    bang.setMinimumHeight(cao)

    bang.verticalHeader().setVisible(False)
    bang.verticalHeader().setDefaultSectionSize(36)

    bang.setShowGrid(False)
    bang.setAlternatingRowColors(True)

    bang.setSelectionBehavior(
        QAbstractItemView.SelectionBehavior.SelectRows
    )
    bang.setSelectionMode(
        QAbstractItemView.SelectionMode.SingleSelection
    )
    bang.setEditTriggers(
        QAbstractItemView.EditTrigger.NoEditTriggers
    )

    bang.horizontalHeader().setSectionResizeMode(
        QHeaderView.ResizeMode.Stretch
    )

    for chi_so in range(len(tieu_de)):
        bang.horizontalHeaderItem(
            chi_so
        ).setTextAlignment(
            Qt.AlignmentFlag.AlignCenter
            | Qt.AlignmentFlag.AlignVCenter
        )

    return bang


class GiaoDienXuLySuCo(QWidget):
    def __init__(self, nguoi_dung):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.service = XuLySuCoService()

        self.cac_luot = []
        self.cac_su_co = []
        self.ma_luot_chon = None
        self.ban_in = None
        self.tep_bien_ban_chon = None
        self.trang_ho_so = 1
        self.tong_ho_so = 0
        self.so_ho_so_moi_trang = 20

        self.tao_giao_dien()
        self.tai_danh_sach_su_co()

    def tao_giao_dien(self):
        self.setObjectName("xuLySuCo")
        self.setStyleSheet("""
            QWidget#xuLySuCo { background: transparent; color: #20364B; }
            QLabel { color: #28465E; background: transparent; }
            QLineEdit, QComboBox, QDateEdit {
                background: white; border: 1px solid #CBDDE8;
                border-radius: 7px; padding: 7px 10px;
                min-height: 22px;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
                border: 1px solid #009DA8;
            }
            QPushButton {
                background: #F3FAFB; color: #167986;
                border: 1px solid #9DDCE1; border-radius: 8px;
                padding: 7px 14px; font-weight: 650;
            }
            QPushButton:hover { background: #E0F5F6; }
            QPushButton:disabled {
                background: #EBF0F2; color: #9BAAB2;
                border-color: #E0E7EB;
            }
            QGroupBox {
                border: 1px solid #B7E4E7; border-radius: 10px;
                margin-top: 12px; padding: 12px 12px 10px;
                font-weight: 700; color: #29485E;
            }
            QGroupBox::title {
                subcontrol-origin: margin; subcontrol-position: top left;
                left: 14px; padding: 0 8px;
            }
            QTableWidget {
                background: white; alternate-background-color: #F7FCFD;
                border: 1px solid #D5E5ED; border-radius: 7px;
                selection-background-color: #D7F2F3; selection-color: #20364B;
            }
            QHeaderView::section {
                background: #E5F1F8; border: none;
                padding: 8px 3px; font-weight: 700; color: #385A74;
            }
        """)

        ngoai = QVBoxLayout(self)
        ngoai.setContentsMargins(0, 0, 0, 0)

        cuon = QScrollArea()
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(
            QFrame.Shape.NoFrame
        )
        ngoai.addWidget(cuon)

        noi_dung = QWidget()
        cuon.setWidget(noi_dung)

        cot_chinh = QVBoxLayout(noi_dung)
        cot_chinh.setContentsMargins(0, 0, 0, 0)
        cot_chinh.setSpacing(14)

        # ===== TIÊU ĐỀ =====
        tieu_de = QLabel("XỬ LÝ SỰ CỐ")
        tieu_de.setStyleSheet(
            "font-size: 21px;"
            "font-weight: 750;"
            "color: #20364B;"
        )
        cot_chinh.addWidget(tieu_de)

        # ===== TRA CỨU XE VÀO / RA =====
        hang_tim = QHBoxLayout()

        self.o_bien_so = QLineEdit()
        gan_chuan_hoa_bien_so(self.o_bien_so)
        self.o_bien_so.setMinimumHeight(36)
        self.o_bien_so.setMaxLength(25)
        self.o_bien_so.setPlaceholderText(
            "Nhập biển số để kiểm tra xe vào / ra"
        )
        self.o_bien_so.returnPressed.connect(
            self.tra_cuu
        )
        hang_tim.addWidget(
            self.o_bien_so, 1
        )

        nut_tim = QPushButton("Tra cứu")
        nut_tim.setMinimumHeight(37)
        nut_tim.setStyleSheet(NUT_CHINH)
        nut_tim.clicked.connect(self.tra_cuu)
        hang_tim.addWidget(nut_tim)

        cot_chinh.addLayout(hang_tim)

        self.bang_luot = tao_bang(
            [
                "Mã lượt",
                "Biển số",
                "Loại xe",
                "Giờ vào",
                "Giờ ra",
                "Trạng thái",
                "Hồ sơ sự cố",
            ],
            170,
        )

        self.bang_luot.itemSelectionChanged.connect(
            self.chon_luot
        )
        cot_chinh.addWidget(self.bang_luot)

        self.nhan_luot = QLabel(
            "Chưa chọn lượt gửi."
        )
        self.nhan_luot.setStyleSheet(
            "font-weight: 600;"
            "color: #006F79;"
        )
        self.nhan_luot.setWordWrap(True)
        cot_chinh.addWidget(self.nhan_luot)

        # ===== BIỂU MẪU HOÀN TẤT SỰ CỐ =====
        self.khung = QGroupBox(
            "BIÊN BẢN XỬ LÝ SỰ CỐ"
        )
        cot_chinh.addWidget(self.khung)

        form = QVBoxLayout(self.khung)
        form.setContentsMargins(12, 18, 12, 12)
        form.setSpacing(11)

        huong_dan = QLabel(
            "In biên bản → hai bên ghi nội dung và ký → "
            "chọn tệp biên bản đã ký → nhấn Hoàn tất xử lý."
        )
        huong_dan.setWordWrap(True)
        form.addWidget(huong_dan)

        hang_tien = QHBoxLayout()
        hang_tien.addWidget(QLabel("Số tiền bồi thường (đ):"))
        self.o_tien = QLineEdit("0")
        self.o_tien.setMaximumWidth(170)
        self.o_tien.setMinimumHeight(35)
        self.o_tien.setMaxLength(12)
        self.o_tien.setValidator(
            QRegularExpressionValidator(
                QRegularExpression(r"[0-9]{0,12}"),
                self.o_tien,
            )
        )
        self.o_tien.textChanged.connect(self.khi_doi_tien)
        hang_tien.addWidget(self.o_tien)
        hang_tien.addStretch()
        form.addLayout(hang_tien)

        hang_in = QHBoxLayout()
        self.nut_in = QPushButton("In biên bản")
        self.nut_in.setMinimumHeight(37)
        self.nut_in.setStyleSheet(NUT_CHINH)
        self.nut_in.clicked.connect(self.in_bien_ban)
        hang_in.addWidget(self.nut_in)
        hang_in.addStretch()
        form.addLayout(hang_in)

        self.nhan_ban_in = QLabel("Chưa tạo bản in.")
        self.nhan_ban_in.setWordWrap(True)
        form.addWidget(self.nhan_ban_in)

        hang_tai = QHBoxLayout()
        self.nhan_tep = QLabel("Chưa tải ảnh/PDF biên bản đã ký.")
        self.nhan_tep.setWordWrap(True)
        hang_tai.addWidget(self.nhan_tep, 1)
        self.nut_tai = QPushButton("Tải biên bản đã ký")
        self.nut_tai.setMinimumHeight(37)
        self.nut_tai.setStyleSheet(NUT_PHU)
        self.nut_tai.clicked.connect(self.chon_tep)
        self.nut_tai.setEnabled(False)
        hang_tai.addWidget(self.nut_tai)
        form.addLayout(hang_tai)

        hang_hoan_tat = QHBoxLayout()
        self.nut_hoan_tat = QPushButton("Hoàn tất xử lý")
        self.nut_hoan_tat.setMinimumHeight(37)
        self.nut_hoan_tat.setStyleSheet(NUT_CHINH)
        self.nut_hoan_tat.setEnabled(False)
        self.nut_hoan_tat.clicked.connect(self.hoan_tat_xu_ly)
        hang_hoan_tat.addWidget(self.nut_hoan_tat)
        hang_hoan_tat.addStretch()
        form.addLayout(hang_hoan_tat)

        self.khung.setEnabled(False)

        # ===== HỒ SƠ ĐÃ LƯU =====
        hang_ds = QHBoxLayout()

        ten_ds = QLabel(
            "HỒ SƠ SỰ CỐ ĐÃ LƯU"
        )
        ten_ds.setStyleSheet(
            "font-size: 14px;"
            "font-weight: 700;"
            "color: #233247;"
        )
        hang_ds.addWidget(ten_ds)
        hang_ds.addStretch()

        nut_lam_moi = QPushButton(
            "Làm mới"
        )
        nut_lam_moi.setStyleSheet(NUT_PHU)
        nut_lam_moi.clicked.connect(
            self.lam_moi_danh_sach
        )
        hang_ds.addWidget(nut_lam_moi)

        cot_chinh.addLayout(hang_ds)

        # Tra cứu hồ sơ đã lưu, độc lập với ô tra cứu lượt gửi.
        hang_loc = QHBoxLayout()
        self.o_tim_ho_so = QLineEdit()
        gan_chuan_hoa_bien_so(self.o_tim_ho_so)
        self.o_tim_ho_so.setPlaceholderText(
            "Tìm hồ sơ theo biển số hoặc mã biên bản..."
        )
        self.o_tim_ho_so.returnPressed.connect(self.loc_ho_so)
        hang_loc.addWidget(self.o_tim_ho_so, 1)

        self.chon_khoang_ngay = QComboBox()
        self.chon_khoang_ngay.setObjectName("boLocHoSo")
        self.chon_khoang_ngay.setMinimumWidth(175)
        self.chon_khoang_ngay.setMinimumHeight(38)
        self.chon_khoang_ngay.setMaxVisibleItems(3)
        # Dùng popup Qt thay cho menu native macOS.
        self.chon_khoang_ngay.setStyle(QStyleFactory.create("Fusion"))
        danh_sach_khoang = QListView(self.chon_khoang_ngay)
        danh_sach_khoang.setStyle(QStyleFactory.create("Fusion"))
        danh_sach_khoang.setSpacing(2)
        danh_sach_khoang.setMinimumWidth(190)
        self.chon_khoang_ngay.setView(danh_sach_khoang)
        self.chon_khoang_ngay.setStyleSheet("""
            QComboBox#boLocHoSo {
                background: white;
                color: #264357;
                border: 1px solid #BED9E1;
                border-radius: 8px;
                padding: 7px 32px 7px 12px;
            }
            QComboBox#boLocHoSo:hover, QComboBox#boLocHoSo:focus {
                border-color: #009DA8;
            }
            QComboBox#boLocHoSo::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 30px;
                border: none;
            }
            QComboBox#boLocHoSo QAbstractItemView {
                background: white;
                color: #264357;
                border: 1px solid #BED9E1;
                border-radius: 8px;
                selection-background-color: #DDF5F6;
                selection-color: #007C87;
                outline: none;
            }
        """)
        danh_sach_khoang.setStyleSheet("""
            QListView {
                background: white;
                color: #264357;
                border: 1px solid #BED9E1;
                border-radius: 8px;
                padding: 4px;
                outline: none;
            }
            QListView::item {
                padding: 7px 10px;
                border-radius: 5px;
            }
            QListView::item:selected {
                background: #DDF5F6;
                color: #007C87;
            }
            QListView::item:hover {
                background: #EDF9FA;
            }
        """)
        for nhan, gia_tri in [
            ("Tất cả", "all"),
            ("Tháng này", "month"),
            ("Khoảng ngày", "custom"),
        ]:
            self.chon_khoang_ngay.addItem(nhan, gia_tri)
        self.chon_khoang_ngay.currentIndexChanged.connect(
            self.doi_khoang_ngay
        )
        hang_loc.addWidget(self.chon_khoang_ngay)

        nut_loc = QPushButton("Tra cứu")
        nut_loc.setStyleSheet(NUT_PHU)
        nut_loc.clicked.connect(self.loc_ho_so)
        hang_loc.addWidget(nut_loc)
        cot_chinh.addLayout(hang_loc)

        hang_ngay = QHBoxLayout()
        self.nhan_tu_ngay = QLabel("Từ ngày")
        self.o_tu_ngay = QDateEdit()
        self.o_tu_ngay.setCalendarPopup(True)
        self.o_tu_ngay.setDisplayFormat("dd/MM/yyyy")
        self.o_tu_ngay.setDate(QDate.currentDate().addDays(-30))
        self.nhan_den_ngay = QLabel("Đến")
        self.o_den_ngay = QDateEdit()
        self.o_den_ngay.setCalendarPopup(True)
        self.o_den_ngay.setDisplayFormat("dd/MM/yyyy")
        self.o_den_ngay.setDate(QDate.currentDate())
        for widget in (
            self.nhan_tu_ngay, self.o_tu_ngay,
            self.nhan_den_ngay, self.o_den_ngay
        ):
            hang_ngay.addWidget(widget)
            widget.setVisible(False)
        hang_ngay.addStretch()
        cot_chinh.addLayout(hang_ngay)

        self.bang_su_co = tao_bang(
            [
                "Mã biên bản",
                "Biển số",
                "Ngày lập",
                "Người lập",
                "Bồi thường",
            ],
            190,
        )

        self.bang_su_co.cellDoubleClicked.connect(
            lambda _hang, _cot: self.mo_bien_ban()
        )

        cot_chinh.addWidget(self.bang_su_co)

        hang_trang = QHBoxLayout()
        self.nhan_phan_trang = QLabel("Chưa có hồ sơ")
        hang_trang.addWidget(self.nhan_phan_trang)
        hang_trang.addStretch()
        self.nut_truoc = QPushButton("Trước")
        self.nut_truoc.setStyleSheet(NUT_PHU)
        self.nut_truoc.clicked.connect(
            lambda: self.chuyen_trang_ho_so(-1)
        )
        self.nut_sau = QPushButton("Sau")
        self.nut_sau.setStyleSheet(NUT_PHU)
        self.nut_sau.clicked.connect(
            lambda: self.chuyen_trang_ho_so(1)
        )
        hang_trang.addWidget(self.nut_truoc)
        hang_trang.addWidget(self.nut_sau)
        cot_chinh.addLayout(hang_trang)

    def _khoang_ngay_loc(self):
        che_do = self.chon_khoang_ngay.currentData()
        hom_nay = QDate.currentDate()
        if che_do == "month":
            return (
                QDate(hom_nay.year(), hom_nay.month(), 1).toPyDate(),
                hom_nay.toPyDate(),
            )
        if che_do == "custom":
            return self.o_tu_ngay.date().toPyDate(), self.o_den_ngay.date().toPyDate()
        return None, None

    def doi_khoang_ngay(self, *_):
        tuy_chon = self.chon_khoang_ngay.currentData() == "custom"
        for widget in (
            self.nhan_tu_ngay, self.o_tu_ngay,
            self.nhan_den_ngay, self.o_den_ngay
        ):
            widget.setVisible(tuy_chon)
        if not tuy_chon:
            self.loc_ho_so()

    def loc_ho_so(self):
        self.trang_ho_so = 1
        self.tai_danh_sach_su_co()

    def lam_moi_danh_sach(self):
        self.o_tim_ho_so.clear()
        self.chon_khoang_ngay.blockSignals(True)
        self.chon_khoang_ngay.setCurrentIndex(0)
        self.chon_khoang_ngay.blockSignals(False)
        for widget in (
            self.nhan_tu_ngay, self.o_tu_ngay,
            self.nhan_den_ngay, self.o_den_ngay
        ):
            widget.setVisible(False)
        self.loc_ho_so()

    def chuyen_trang_ho_so(self, buoc):
        trang_moi = self.trang_ho_so + buoc
        so_trang = max(
            1, (self.tong_ho_so + self.so_ho_so_moi_trang - 1)
            // self.so_ho_so_moi_trang
        )
        if 1 <= trang_moi <= so_trang:
            self.trang_ho_so = trang_moi
            self.tai_danh_sach_su_co()

    def _lam_moi_form(self):
        self.ban_in = None
        self.tep_bien_ban_chon = None
        self.o_tien.setText("0")
        self.nhan_ban_in.setText("Chưa tạo bản in.")
        self.nhan_tep.setText("Chưa chọn ảnh/PDF biên bản đã ký.")
        self.nut_tai.setEnabled(False)
        self.nut_hoan_tat.setEnabled(False)

    def khi_doi_tien(self, *_):
        # Số tiền trên PDF phải trùng với số lưu vào CSDL.
        if self.ban_in is not None:
            self.ban_in = None
            self.nhan_ban_in.setText(
                "Số tiền đã đổi. Hãy in lại biên bản trước khi tải."
            )
            self.nut_tai.setEnabled(False)
            self.tep_bien_ban_chon = None
            self.nhan_tep.setText("Chưa chọn ảnh/PDF biên bản đã ký.")
            self.nut_hoan_tat.setEnabled(False)

    def tra_cuu(self):
        self.ma_luot_chon = None
        self.cac_luot = []

        self.bang_luot.clearSelection()
        self.bang_luot.setRowCount(0)
        self.khung.setEnabled(False)

        self._lam_moi_form()

        self.nhan_luot.setText(
            "Chưa chọn lượt gửi."
        )

        try:
            self.cac_luot = (
                self.service.tra_cuu_xe_bao_su_co(
                    self.nguoi_dung,
                    self.o_bien_so.text(),
                )
            )

            self.bang_luot.setRowCount(
                len(self.cac_luot)
            )

            for i, luot in enumerate(
                self.cac_luot
            ):
                if (
                    luot["TrangThaiLuot"]
                    == "DangGui"
                ):
                    trang_thai = "Đang gửi"
                elif (
                    luot["TrangThaiLuot"]
                    == "DaRa"
                ):
                    trang_thai = "Đã ra"
                else:
                    trang_thai = str(
                        luot["TrangThaiLuot"]
                    )

                if luot["MaBB"]:
                    ho_so = f'{luot["SoHoSo"]} biên bản'
                else:
                    ho_so = "Chưa có"

                ds = [
                    luot["MaLuot"],
                    luot["BienSoVao"],
                    (
                        luot["TenLoai"]
                        or luot["MaLoai"]
                    ),
                    hien_ngay(luot["GioVao"]),
                    hien_ngay(luot["GioRa"]),
                    trang_thai,
                    ho_so,
                ]

                for j, gia_tri in enumerate(
                    ds
                ):
                    item = QTableWidgetItem(
                        str(gia_tri or "—")
                    )
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )
                    self.bang_luot.setItem(
                        i, j, item
                    )

            if not self.cac_luot:
                QMessageBox.information(
                    self,
                    "Không tìm thấy",
                    "Không có lượt gửi cho "
                    "biển số này.",
                )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể tra cứu",
                str(exc),
            )

    def chon_luot(self):
        self.ma_luot_chon = None
        self.khung.setEnabled(False)
        self._lam_moi_form()

        hang = self.bang_luot.currentRow()

        if (
            hang < 0
            or hang >= len(self.cac_luot)
            or not self.bang_luot.selectedItems()
        ):
            return

        luot = self.cac_luot[hang]

        if (
            luot["TrangThaiLuot"]
            != "DangGui"
        ):
            self.nhan_luot.setText(
                f'Lượt {luot["MaLuot"]}: '
                "Xe đã ra khỏi bãi. "
                "Chỉ được tra cứu lịch sử, "
                "không lập sự cố mới."
            )
            return

        self.ma_luot_chon = luot["MaLuot"]
        self.khung.setEnabled(True)

        self.nhan_luot.setText(
            f'Đã chọn: {luot["BienSoVao"]} '
            f'· lượt {luot["MaLuot"]} '
            "· xe đang ở bãi. "
            "Quản lý cần kiểm tra thực tế "
            "trước khi lưu."
        )

    def in_bien_ban(self):
        if not self.ma_luot_chon:
            return
        try:
            if self.ban_in is None:
                self.ban_in = self.service.tao_ban_in(
                    self.nguoi_dung,
                    self.ma_luot_chon,
                    self.o_tien.text() or "0",
                )
            tep = xuat_pdf_bien_ban_su_co(self.ban_in)
            self.nhan_ban_in.setText(
                f"Số: {self.ban_in['MaBB']} · Bồi thường: "
                f"{dinh_dang_tien(self.ban_in['SoTienBoiThuong'])}"
            )
            self.nut_tai.setEnabled(True)
            if not QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(tep))
            ):
                QMessageBox.information(
                    self, "Đã tạo PDF",
                    f"Biên bản lưu tại:\n{tep}\n"
                    "Hãy mở tệp để in.",
                )
        except Exception as exc:
            QMessageBox.warning(
                self, "Không thể in biên bản", str(exc)
            )

    def chon_tep(self):
        if self.ban_in is None:
            QMessageBox.warning(
                self, "Chưa in biên bản",
                "Hãy in biên bản trước khi tải bản đã ký.",
            )
            return

        duong_dan, _ = QFileDialog.getOpenFileName(
            self, "Chọn ảnh/PDF biên bản đã ký", "",
            "Biên bản đã ký (*.pdf *.jpg *.jpeg *.png)",
        )
        if not duong_dan:
            return

        try:
            tep = self.service._kiem_tra_tep(duong_dan).resolve()
            thu_muc_ban_in = (
                GOC_DU_AN / "data" / "bien_ban_su_co_ban_in"
            ).resolve()
            if tep.is_relative_to(thu_muc_ban_in):
                raise LoiXuLySuCo(
                    "Đây là mẫu PDF chưa ký. "
                    "Hãy chọn ảnh/PDF biên bản đã có chữ ký."
                )
        except Exception as exc:
            QMessageBox.warning(
                self, "Tệp không hợp lệ", str(exc)
            )
            return

        # Chỉ ghi nhớ đường dẫn đã chọn, chưa ghi vào PostgreSQL.
        self.tep_bien_ban_chon = tep
        self.nhan_tep.setText(
            f"Đã chọn: {tep.name} (chưa hoàn tất xử lý)"
        )
        self.nut_hoan_tat.setEnabled(True)

    def hoan_tat_xu_ly(self):
        if self.ban_in is None or self.tep_bien_ban_chon is None:
            QMessageBox.warning(
                self, "Chưa đủ thông tin",
                "Hãy in biên bản và chọn tệp đã ký trước.",
            )
            return

        self.nut_hoan_tat.setEnabled(False)
        try:
            ket_qua = self.service.luu_bien_ban_hoan_tat(
                nguoi_dung=self.nguoi_dung,
                ban_in=self.ban_in,
                tep_bien_ban=str(self.tep_bien_ban_chon),
            )
        except Exception as exc:
            self.nut_hoan_tat.setEnabled(True)
            QMessageBox.warning(
                self, "Không thể hoàn tất xử lý", str(exc)
            )
            return

        # Đã lưu thành công: xóa trạng thái form để tránh lưu lặp.
        self.ma_luot_chon = None
        self.khung.setEnabled(False)
        self._lam_moi_form()
        self.tai_danh_sach_su_co()
        self.tra_cuu()
        QMessageBox.information(
            self, "Hoàn tất xử lý",
            f"Đã lưu biên bản {ket_qua['MaBB']}.\n"
            f"Bồi thường: {dinh_dang_tien(ket_qua['SoTien'])}",
        )

    def tai_danh_sach_su_co(self):
        try:
            tu_ngay, den_ngay = self._khoang_ngay_loc()
            if tu_ngay and den_ngay and tu_ngay > den_ngay:
                QMessageBox.warning(
                    self, "Khoảng ngày không hợp lệ",
                    "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."
                )
                return

            du_lieu, tong = self.service.tim_ho_so_phan_trang(
                self.nguoi_dung,
                tu_khoa=self.o_tim_ho_so.text(),
                tu_ngay=tu_ngay,
                den_ngay=den_ngay,
                trang=self.trang_ho_so,
                moi_trang=self.so_ho_so_moi_trang,
            )
            self.cac_su_co = du_lieu
            self.tong_ho_so = tong
            self.bang_su_co.setRowCount(len(self.cac_su_co))

            for i, su_co in enumerate(self.cac_su_co):
                gia_tri = [
                    su_co["MaBB"],
                    su_co["BienSoVao"],
                    hien_ngay(su_co["NgayLap"], False),
                    su_co["NguoiLap"] or "—",
                    dinh_dang_tien(su_co["SoTienBoiThuong"]),
                ]
                for j, noi_dung in enumerate(gia_tri):
                    item = QTableWidgetItem(str(noi_dung or "—"))
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if j == 0:
                        item.setToolTip(str(su_co["MaLuot"]))
                    self.bang_su_co.setItem(i, j, item)

            so_trang = max(
                1, (tong + self.so_ho_so_moi_trang - 1)
                // self.so_ho_so_moi_trang
            )
            bat_dau = (
                (self.trang_ho_so - 1) * self.so_ho_so_moi_trang + 1
                if tong else 0
            )
            ket_thuc = min(
                self.trang_ho_so * self.so_ho_so_moi_trang, tong
            )
            self.nhan_phan_trang.setText(
                f"Hồ sơ {bat_dau}–{ket_thuc} / {tong}"
                f"  |  Trang {self.trang_ho_so}/{so_trang}"
            )
            self.nut_truoc.setEnabled(self.trang_ho_so > 1)
            self.nut_sau.setEnabled(self.trang_ho_so < so_trang)

        except Exception as exc:
            QMessageBox.warning(
                self, "Không tải được hồ sơ", str(exc)
            )

    def mo_bien_ban(self):
        hang = self.bang_su_co.currentRow()

        if not (
            0 <= hang < len(self.cac_su_co)
        ):
            return

        try:
            tep = (
                self.service.duong_dan_bien_ban(
                    self.cac_su_co[hang].get(
                        "DuongDanTep"
                    )
                )
            )

            mo_duoc = QDesktopServices.openUrl(
                QUrl.fromLocalFile(
                    str(tep)
                )
            )

            if not mo_duoc:
                raise LoiXuLySuCo(
                    "Không thể mở tệp bằng "
                    "ứng dụng mặc định."
                )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không mở được biên bản",
                str(exc),
            )
