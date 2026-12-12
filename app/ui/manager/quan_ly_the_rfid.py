"""Trang riêng: danh sách, đăng ký, khóa/mở khóa, lịch sử thẻ RFID."""


from PyQt6.QtCore import Qt, QDate

from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QHeaderView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


from app.services.quan_ly_the_rfid import QuanLyTheRFIDService

TEN_TRANG_THAI = {
    "Trong": "Có sẵn",
    "DangSuDung": "Đang sử dụng",
    "BiKhoa": "Đã khóa",
    "Mat": "Đã mất",
}


def dinh_dang_gio(gia_tri):
    return gia_tri.strftime("%d/%m/%Y %H:%M") if gia_tri else "—"


def tao_nut(ten, kieu="phu"):
    nut = QPushButton(ten)
    nut.setFixedHeight(34)
    nut.setCursor(Qt.CursorShape.PointingHandCursor)
    nen, chu, vien = {
        "chinh": ("#008F99", "white", "#008F99"),
        "phu": ("white", "#234057", "#CCD6DC"),
        "canh_bao": ("white", "#B42318", "#E6C8C5"),
    }[kieu]
    nut.setStyleSheet(f"""
        QPushButton {{background: {nen}; color: {chu}; border:1px solid {vien};
                     border-radius:7px; padding:0 12px; font-size:13px; font-weight:600;}}
        QPushButton:hover {{background: #ECF6F7; color:#234057;}}
        QPushButton:disabled {{background:#F3F4F6; color:#9CA3AF; border-color:#E5E7EB;}}
    """)
    return nut


class CuaSoLichSuTheRFID(QDialog):
    """Tra cứu lịch sử thẻ với tìm kiếm và phân trang."""

    def __init__(self, service, the, parent=None):
        super().__init__(parent)

        self.service = service
        self.ma_the = the["MaThe"]
        self.ma_rfid = the["MaRFID"]

        self.trang_hien_tai = 1

        self.tao_giao_dien()
        self.tai_du_lieu()

    def tao_giao_dien(self):
        self.setWindowTitle(
            f"Lịch sử thẻ RFID: {self.ma_rfid}"
        )
        self.resize(950, 570)
        self.setMinimumSize(760, 460)

        cot = QVBoxLayout(self)
        cot.setContentsMargins(18, 18, 18, 18)
        cot.setSpacing(12)

        # ===== TIÊU ĐỀ =====
        tieu_de = QLabel("LỊCH SỬ SỬ DỤNG THẺ RFID")
        tieu_de.setStyleSheet(
            "font-size: 17px;"
            "font-weight: 700;"
            "color: #20354D;"
        )
        cot.addWidget(tieu_de)

        nhan_ma = QLabel(f"Mã RFID: {self.ma_rfid}")
        nhan_ma.setStyleSheet(
            "color: #64748B; font-size: 13px;"
        )
        cot.addWidget(nhan_ma)

        # ===== TÌM KIẾM VÀ TRẠNG THÁI =====
        hang_tim = QHBoxLayout()
        hang_tim.setSpacing(10)

        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText(
            "Tìm biển số hoặc mã lượt gửi..."
        )
        self.o_tim.setClearButtonEnabled(True)
        self.o_tim.setMinimumHeight(34)
        self.o_tim.returnPressed.connect(self.tim_kiem)

        hang_tim.addWidget(self.o_tim, 1)

        self.o_trang_thai = QComboBox()
        self.o_trang_thai.setMinimumWidth(160)
        self.o_trang_thai.setMinimumHeight(34)

        self.o_trang_thai.addItem(
            "Tất cả trạng thái", ""
        )
        self.o_trang_thai.addItem(
            "Đang gửi", "DangGui"
        )
        self.o_trang_thai.addItem(
            "Đã ra", "DaRa"
        )

        hang_tim.addWidget(self.o_trang_thai)

        self.nut_tim = tao_nut("Tra cứu", "chinh")
        self.nut_tim.clicked.connect(self.tim_kiem)
        hang_tim.addWidget(self.nut_tim)

        cot.addLayout(hang_tim)

        # ===== BỘ LỌC KHOẢNG NGÀY =====
        hang_ngay = QHBoxLayout()
        hang_ngay.setSpacing(10)

        self.chon_tu_ngay = QCheckBox("Từ ngày")
        hang_ngay.addWidget(self.chon_tu_ngay)

        self.o_tu_ngay = QDateEdit(QDate.currentDate())
        self.o_tu_ngay.setDisplayFormat("dd/MM/yyyy")
        self.o_tu_ngay.setCalendarPopup(True)
        self.o_tu_ngay.setMinimumWidth(120)
        self.o_tu_ngay.setMinimumHeight(34)
        self.o_tu_ngay.setEnabled(False)

        self.chon_tu_ngay.toggled.connect(
            self.o_tu_ngay.setEnabled
        )

        hang_ngay.addWidget(self.o_tu_ngay)

        self.chon_den_ngay = QCheckBox("Đến ngày")
        hang_ngay.addWidget(self.chon_den_ngay)

        self.o_den_ngay = QDateEdit(QDate.currentDate())
        self.o_den_ngay.setDisplayFormat("dd/MM/yyyy")
        self.o_den_ngay.setCalendarPopup(True)
        self.o_den_ngay.setMinimumWidth(120)
        self.o_den_ngay.setMinimumHeight(34)
        self.o_den_ngay.setEnabled(False)

        self.chon_den_ngay.toggled.connect(
            self.o_den_ngay.setEnabled
        )

        hang_ngay.addWidget(self.o_den_ngay)
        hang_ngay.addStretch()

        self.nut_xoa_loc = tao_nut("Xóa lọc")
        self.nut_xoa_loc.clicked.connect(self.xoa_bo_loc)
        hang_ngay.addWidget(self.nut_xoa_loc)

        cot.addLayout(hang_ngay)

        # ===== BẢNG LỊCH SỬ =====
        self.bang = QTableWidget(0, 5)

        self.bang.setHorizontalHeaderLabels([
            "Mã lượt",
            "Biển số",
            "Giờ vào",
            "Giờ ra",
            "Trạng thái",
        ])

        self.bang.verticalHeader().hide()
        self.bang.verticalHeader().setDefaultSectionSize(36)

        self.bang.setAlternatingRowColors(True)

        self.bang.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.bang.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.bang.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.bang.setSortingEnabled(False)

        dau_bang = self.bang.horizontalHeader()

        dau_bang.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        dau_bang.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )

        cot.addWidget(self.bang, 1)

        # ===== THỐNG KÊ VÀ PHÂN TRANG =====
        hang_duoi = QHBoxLayout()
        hang_duoi.setSpacing(10)

        self.nhan_ket_qua = QLabel("Đang tải...")
        self.nhan_ket_qua.setStyleSheet(
            "color: #526678; font-size: 12px;"
        )
        hang_duoi.addWidget(self.nhan_ket_qua)

        hang_duoi.addStretch()

        self.nut_truoc = tao_nut("Trước")
        self.nut_truoc.clicked.connect(
            lambda: self.chuyen_trang(-1)
        )
        hang_duoi.addWidget(self.nut_truoc)

        self.nhan_trang = QLabel("Trang 1 / 1")
        self.nhan_trang.setMinimumWidth(85)
        self.nhan_trang.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        hang_duoi.addWidget(self.nhan_trang)

        self.nut_sau = tao_nut("Sau")
        self.nut_sau.clicked.connect(
            lambda: self.chuyen_trang(1)
        )
        hang_duoi.addWidget(self.nut_sau)

        self.nut_dong = tao_nut("Đóng")
        self.nut_dong.clicked.connect(self.accept)
        hang_duoi.addWidget(self.nut_dong)

        cot.addLayout(hang_duoi)

    # ===== TÌM KIẾM =====
    def tim_kiem(self, *_):
        self.trang_hien_tai = 1
        self.tai_du_lieu()

    # ===== XÓA BỘ LỌC =====
    def xoa_bo_loc(self):
        self.o_tim.clear()
        self.o_trang_thai.setCurrentIndex(0)

        self.chon_tu_ngay.setChecked(False)
        self.chon_den_ngay.setChecked(False)

        self.o_tu_ngay.setDate(QDate.currentDate())
        self.o_den_ngay.setDate(QDate.currentDate())

        self.trang_hien_tai = 1
        self.tai_du_lieu()

    # ===== CHUYỂN TRANG =====
    def chuyen_trang(self, buoc):
        self.trang_hien_tai += buoc
        self.tai_du_lieu()

    # ===== NẠP DỮ LIỆU TỪ POSTGRESQL =====
    def tai_du_lieu(self):
        tu_ngay = None
        den_ngay = None

        if self.chon_tu_ngay.isChecked():
            tu_ngay = self.o_tu_ngay.date().toPyDate()

        if self.chon_den_ngay.isChecked():
            den_ngay = self.o_den_ngay.date().toPyDate()

        if (
            tu_ngay is not None
            and den_ngay is not None
            and tu_ngay > den_ngay
        ):
            QMessageBox.warning(
                self,
                "Khoảng ngày không hợp lệ",
                "Ngày bắt đầu không được sau ngày kết thúc.",
            )
            return

        self.nut_tim.setEnabled(False)

        try:
            ket_qua = self.service.lay_lich_su(
                ma_the=self.ma_the,
                tu_khoa=self.o_tim.text(),
                trang_thai=(
                    self.o_trang_thai.currentData() or ""
                ),
                tu_ngay=tu_ngay,
                den_ngay=den_ngay,
                trang=self.trang_hien_tai,
            )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không tải được lịch sử",
                str(exc),
            )
            return

        finally:
            self.nut_tim.setEnabled(True)

        danh_sach = ket_qua["danh_sach"]
        tong_so = ket_qua["tong_so"]
        tong_trang = ket_qua["tong_trang"]

        self.trang_hien_tai = ket_qua["trang"]

        # ===== HIỂN THỊ BẢNG =====
        self.bang.setRowCount(len(danh_sach))

        for i, dong in enumerate(danh_sach):
            trang_thai = dong.get("TrangThai")

            if trang_thai == "DangGui":
                ten_trang_thai = "Đang gửi"
            elif trang_thai == "DaRa":
                ten_trang_thai = "Đã ra"
            else:
                ten_trang_thai = trang_thai or "—"

            gia_tri = [
                dong.get("MaLuot") or "—",
                dong.get("BienSoVao") or "—",
                dinh_dang_gio(dong.get("GioVao")),
                dinh_dang_gio(dong.get("GioRa")),
                ten_trang_thai,
            ]

            for j, noi_dung in enumerate(gia_tri):
                o = QTableWidgetItem(str(noi_dung))

                self.bang.setItem(i, j, o)

        self.bang.clearSelection()

        # ===== CẬP NHẬT PHÂN TRANG =====
        self.nhan_ket_qua.setText(
            f"Tìm thấy {tong_so} lượt  |  "
            f"Hiển thị {len(danh_sach)} lượt"
        )

        self.nhan_trang.setText(
            f"Trang {self.trang_hien_tai} / {tong_trang}"
        )

        self.nut_truoc.setEnabled(
            self.trang_hien_tai > 1
        )

        self.nut_sau.setEnabled(
            self.trang_hien_tai < tong_trang
        )



class GiaoDienQuanLyTheRFID(QWidget):
    def __init__(self, nguoi_dung, parent=None):
        super().__init__(parent)
        self.service = QuanLyTheRFIDService(nguoi_dung)
        self.du_lieu = []
        self.trang_hien_tai = 1
        self.tong_trang = 1
        self.bo_loc = ("", "")
        try:
            self.che_do_test = bool(self.service.la_csdl_thu_nghiem())
        except Exception:
            # Khong mo tinh nang test neu khong xac minh duoc CSDL.
            self.che_do_test = False
        self.tao_giao_dien()
        self.lam_moi()

    def tao_giao_dien(self):
        cot = QVBoxLayout(self)
        cot.setContentsMargins(18, 16, 18, 16)
        cot.setSpacing(12)
        nhan = QLabel("QUẢN LÝ THẺ RFID")
        nhan.setStyleSheet("font-size:21px; font-weight:700; color:#20354D;")
        cot.addWidget(nhan)

        hang_tim = QHBoxLayout()
        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText("Tìm mã RFID, mã thẻ hoặc biển số đang gửi...")
        self.o_tim.setClearButtonEnabled(True)
        self.o_tim.returnPressed.connect(self.tim_kiem)
        hang_tim.addWidget(self.o_tim, 1)
        self.o_trang_thai = QComboBox()
        for ten, ma in [
            ("Tất cả trạng thái", ""), ("Có sẵn", "Trong"),
            ("Đang sử dụng", "DangSuDung"), ("Đã khóa", "BiKhoa"),
            ("Đã mất", "Mat"),
        ]:
            self.o_trang_thai.addItem(ten, ma)
        self.o_trang_thai.currentIndexChanged.connect(self.tim_kiem)
        hang_tim.addWidget(self.o_trang_thai)
        self.nut_tim = tao_nut("Tra cứu")
        self.nut_tim.clicked.connect(self.tim_kiem)
        hang_tim.addWidget(self.nut_tim)
        cot.addLayout(hang_tim)

        self.nhan_thong_ke = QLabel("Đang tải thẻ RFID...")
        self.nhan_thong_ke.setStyleSheet(
            "background:#EAF8F9; color:#20505B; padding:10px; border-radius:7px;"
        )
        self.nhan_thong_ke.setWordWrap(True)
        cot.addWidget(self.nhan_thong_ke)

        self.bang = QTableWidget(0, 5)
        self.bang.setHorizontalHeaderLabels([
            "Mã thẻ", "Mã RFID", "Trạng thái", "Biển số đang gửi", "Số lượt đã dùng",
        ])
        self.bang.verticalHeader().setVisible(False)
        self.bang.verticalHeader().setDefaultSectionSize(38)
        self.bang.setAlternatingRowColors(True)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.bang.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.bang.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.bang.itemSelectionChanged.connect(self.cap_nhat_nut)
        self.bang.cellDoubleClicked.connect(self.xem_lich_su)
        cot.addWidget(self.bang, 1)

        hang_trang = QHBoxLayout()
        self.nhan_ket_qua = QLabel("Hiển thị 0–0 / 0 thẻ")
        hang_trang.addWidget(self.nhan_ket_qua)
        hang_trang.addStretch()
        self.nut_truoc = tao_nut("‹ Trước")
        self.nut_truoc.clicked.connect(lambda: self.chuyen_trang(-1))
        hang_trang.addWidget(self.nut_truoc)
        self.nhan_trang = QLabel("1 / 1")
        self.nhan_trang.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hang_trang.addWidget(self.nhan_trang)
        self.nut_sau = tao_nut("Sau ›")
        self.nut_sau.clicked.connect(lambda: self.chuyen_trang(1))
        hang_trang.addWidget(self.nut_sau)
        cot.addLayout(hang_trang)

        hang_nut = QHBoxLayout()
        self.nut_them = tao_nut("Thêm thẻ", "chinh")
        self.nut_them.clicked.connect(self.them_the)
        hang_nut.addWidget(self.nut_them)
        self.nut_khoa = tao_nut("Khóa thẻ", "canh_bao")
        self.nut_khoa.clicked.connect(self.doi_trang_thai)
        hang_nut.addWidget(self.nut_khoa)
        self.nut_khoi_phuc_test = tao_nut("Khôi phục thẻ (test)")
        self.nut_khoi_phuc_test.setToolTip(
            "Chỉ trên CSDL thử nghiệm: chuyển thẻ Đã mất thành Có sẵn. "
            "Không xóa biên bản hoặc lịch sử sử dụng."
        )
        self.nut_khoi_phuc_test.clicked.connect(self.khoi_phuc_the_mat_test)
        self.nut_khoi_phuc_test.setVisible(self.che_do_test)
        hang_nut.addWidget(self.nut_khoi_phuc_test)
        self.nut_lich_su = tao_nut("Lịch sử sử dụng")
        self.nut_lich_su.clicked.connect(self.xem_lich_su)
        hang_nut.addWidget(self.nut_lich_su)
        hang_nut.addStretch()
        self.nut_lam_moi = tao_nut("Làm mới")
        self.nut_lam_moi.clicked.connect(self.dat_lai_bo_loc)
        hang_nut.addWidget(self.nut_lam_moi)
        cot.addLayout(hang_nut)
        self.cap_nhat_nut()

    def tim_kiem(self, *_):
        self.bo_loc = (self.o_tim.text(), self.o_trang_thai.currentData() or "")
        self.trang_hien_tai = 1
        self.lam_moi()

    def dat_lai_bo_loc(self, *_):
        self.o_tim.blockSignals(True)
        self.o_trang_thai.blockSignals(True)
        self.o_tim.clear()
        self.o_trang_thai.setCurrentIndex(0)
        self.o_tim.blockSignals(False)
        self.o_trang_thai.blockSignals(False)
        self.tim_kiem()

    def chuyen_trang(self, buoc):
        self.trang_hien_tai = max(1, min(self.tong_trang, self.trang_hien_tai + buoc))
        self.lam_moi()

    def lam_moi(self, *_):
        try:
            du_lieu = self.service.lay_danh_sach(
                *self.bo_loc, trang=self.trang_hien_tai
            )
        except Exception as exc:
            QMessageBox.warning(self, "Không tải được thẻ RFID", str(exc))
            return
        self.du_lieu = du_lieu["danh_sach"]
        self.trang_hien_tai = du_lieu["trang"]
        self.tong_trang = du_lieu["tong_trang"]
        tong = du_lieu["tong_so"]
        bo = (self.trang_hien_tai-1)*du_lieu["kich_thuoc"]
        dau = bo+1 if self.du_lieu else 0
        cuoi = bo+len(self.du_lieu) if self.du_lieu else 0
        self.nhan_ket_qua.setText(f"Hiển thị {dau}–{cuoi} / {tong} thẻ")
        self.nhan_trang.setText(f"{self.trang_hien_tai} / {self.tong_trang}")
        self.nut_truoc.setEnabled(self.trang_hien_tai > 1)
        self.nut_sau.setEnabled(self.trang_hien_tai < self.tong_trang)
        dem = du_lieu["thong_ke"]
        self.nhan_thong_ke.setText(
            f'Tổng: {sum(dem.values())}   |   '
            f'Có sẵn: {dem.get("Trong", 0)}   |   '
            f'Đang sử dụng: {dem.get("DangSuDung", 0)}   |   '
            f'Đã khóa: {dem.get("BiKhoa", 0)}   |   '
            f'Đã mất: {dem.get("Mat", 0)}'
        )
        self.bang.blockSignals(True)
        self.bang.setRowCount(len(self.du_lieu))
        for i, d in enumerate(self.du_lieu):
            gia_tri = [
                d.get("MaThe") or "—", d.get("MaRFID") or "—",
                TEN_TRANG_THAI.get(d.get("TrangThai"), d.get("TrangThai", "—")),
                d.get("BienSoDangGui") or "—", str(d.get("SoLuotSuDung") or 0),
            ]
            for j, v in enumerate(gia_tri):
                o = QTableWidgetItem(str(v))
                if j == 4:
                    o.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.bang.setItem(i, j, o)
        self.bang.clearSelection()
        self.bang.blockSignals(False)
        self.cap_nhat_nut()

    def the_duoc_chon(self):
        hang = self.bang.currentRow()
        if not self.bang.selectedItems() or hang < 0 or hang >= len(self.du_lieu):
            return None
        return self.du_lieu[hang]

    def cap_nhat_nut(self):
        the = self.the_duoc_chon()
        trang_thai = the.get("TrangThai") if the else ""
        self.nut_khoa.setEnabled(trang_thai in ("Trong", "BiKhoa"))
        self.nut_khoa.setText("Mở khóa" if trang_thai == "BiKhoa" else "Khóa thẻ")
        self.nut_khoi_phuc_test.setEnabled(
            self.che_do_test and trang_thai == "Mat"
        )
        self.nut_lich_su.setEnabled(the is not None)

    def them_the(self):
        ma_rfid, chap_nhan = QInputDialog.getText(
            self, "Đăng ký thẻ RFID", "Nhập mã RFID đọc được trên thẻ:"
        )
        if not chap_nhan:
            return
        try:
            ma_the = self.service.them_the(ma_rfid)
            QMessageBox.information(self, "Đã thêm thẻ", f"Đã đăng ký thẻ mới: {ma_the}")
            self.lam_moi()
        except Exception as exc:
            QMessageBox.warning(self, "Không thêm được thẻ", str(exc))

    def doi_trang_thai(self):
        the = self.the_duoc_chon()
        if not the:
            return
        dang_khoa = the["TrangThai"] == "Trong"
        trang_thai_moi = "BiKhoa" if dang_khoa else "Trong"
        dong_tu = "Khóa" if dang_khoa else "Mở khóa"
        if QMessageBox.question(
            self, f"Xác nhận {dong_tu.lower()} thẻ",
            f"{dong_tu} thẻ {the['MaRFID']}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.service.doi_trang_thai(the["MaThe"], trang_thai_moi)
            self.lam_moi()
        except Exception as exc:
            QMessageBox.warning(self, "Không đổi được trạng thái", str(exc))
            self.lam_moi()


    def khoi_phuc_the_mat_test(self):
        """Khôi phục thẻ mất cho kiểm thử, không thay đổi hồ sơ đã lập."""
        the = self.the_duoc_chon()
        if not self.che_do_test or not the or the.get("TrangThai") != "Mat":
            return

        if QMessageBox.question(
            self,
            "Xác nhận khôi phục thẻ (test)",
            f"Khôi phục thẻ RFID {the['MaRFID']} từ Đã mất về Có sẵn?\n\n"
            "Chỉ thực hiện trên CSDL thử nghiệm. Lịch sử sử dụng và "
            "biên bản mất thẻ đã lưu sẽ được giữ nguyên.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return

        try:
            self.service.khoi_phuc_the_mat_de_test(the["MaThe"])
        except Exception as exc:
            QMessageBox.warning(
                self, "Không thể khôi phục thẻ", str(exc)
            )
            self.lam_moi()
            return

        self.lam_moi()
        QMessageBox.information(
            self, "Đã khôi phục thẻ (test)",
            f"Thẻ {the['MaRFID']} đã chuyển về Có sẵn. "
            "Lịch sử mất thẻ không bị xóa.",
        )

    def xem_lich_su(self, *_):
        the = self.the_duoc_chon()

        if not the:
            return

        cua_so = CuaSoLichSuTheRFID(
            service=self.service,
            the=the,
            parent=self,
        )

        cua_so.exec()


    def showEvent(self, event):
        super().showEvent(event)
        self.lam_moi()
