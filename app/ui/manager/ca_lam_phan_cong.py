
"""Giao diện Ca làm & phân công nhân viên."""

from datetime import date, datetime, timedelta

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QGridLayout,
)

from app.services.quan_ly_ca_lam import (
    QuanLyCaLamService,
)


def ngay_qt(ngay):
    return QDate(
        ngay.year, ngay.month, ngay.day
    )


def nut(
    ten,
    chinh=False,
    nguy_hiem=False,
):
    n = QPushButton(ten)
    n.setMinimumHeight(34)
    n.setCursor(
        Qt.CursorShape.PointingHandCursor
    )

    mau = "#008A95" if chinh else "white"
    chu = (
        "white" if chinh
        else "#BB3030" if nguy_hiem
        else "#26465D"
    )
    vien = (
        "#008A95" if chinh
        else "#CCD8DE"
    )
    hover = (
        "#007581" if chinh
        else "#EDF6F7"
    )

    n.setStyleSheet(f"""
        QPushButton {{
            background: {mau};
            color: {chu};
            border: 1px solid {vien};
            border-radius: 7px;
            padding: 0px 12px;
            font-size: 13px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background: {hover};
        }}
        QPushButton:disabled {{
            background: #EFF2F4;
            color: #A4AFB5;
            border-color: #DFE6EA;
        }}
    """)

    return n


def o_bang(chu):
    o = QTableWidgetItem(str(chu))
    o.setFlags(
        o.flags()
        & ~Qt.ItemFlag.ItemIsEditable
    )
    return o


# ==========================================
# HỘP THOẠI THÊM / SỬA PHÂN CÔNG
# ==========================================
class HopThoaiPhanCong(QDialog):
    def __init__(
        self,
        service,
        danh_muc,
        ngay,
        ma_ca,
        ma_vi_tri,
        ban_ghi=None,
        khoa_ngay_ca=False,
        parent=None,
    ):
        super().__init__(parent)

        self.service = service
        self.ban_ghi = ban_ghi

        self.setWindowTitle(
            "Sửa phân công"
            if ban_ghi
            else "Thêm nhân viên"
        )
        self.setMinimumWidth(420)

        bo = QVBoxLayout(self)
        bo.setContentsMargins(
            20, 20, 20, 20
        )
        bo.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(12)

        # Ngày làm
        self.o_ngay = QDateEdit()
        self.o_ngay.setDisplayFormat(
            "dd/MM/yyyy"
        )
        self.o_ngay.setCalendarPopup(True)
        self.o_ngay.setDate(
            ngay_qt(ngay)
        )
        self.o_ngay.setMinimumHeight(33)

        form.addRow(
            "Ngày làm:",
            self.o_ngay,
        )

        # Ca làm
        self.o_ca = QComboBox()

        for ca in danh_muc["ca"]:
            bat = ca["GioBatDau"].strftime(
                "%H:%M"
            )
            ket = ca["GioKetThuc"].strftime(
                "%H:%M"
            )

            self.o_ca.addItem(
                f'{ca["TenCa"]} ({bat}–{ket})',
                ca["MaCa"],
            )

        self.o_ca.setCurrentIndex(
            self.o_ca.findData(ma_ca)
        )
        self.o_ca.setMinimumHeight(33)

        form.addRow(
            "Ca làm:",
            self.o_ca,
        )

        # Nhân viên
        self.o_nv = QComboBox()

        for nv in danh_muc["nhan_vien"]:
            self.o_nv.addItem(
                f'{nv["MaNV"]} – {nv["HoTen"]}',
                nv["MaNV"],
            )

        if ban_ghi:
            ma_nv = ban_ghi["MaNV"]
            idx = self.o_nv.findData(
                ma_nv
            )

            if idx < 0:
                self.o_nv.addItem(
                    f'{ma_nv} – {ban_ghi["HoTen"]}',
                    ma_nv,
                )
                idx = self.o_nv.count() - 1

            self.o_nv.setCurrentIndex(idx)
            self.o_nv.setEnabled(False)

        self.o_nv.setMinimumHeight(33)

        form.addRow(
            "Nhân viên:",
            self.o_nv,
        )

        # Vị trí
        self.o_vt = QComboBox()

        for vt in danh_muc["vi_tri"]:
            self.o_vt.addItem(
                vt["TenViTri"],
                vt["MaViTri"],
            )

        self.o_vt.setCurrentIndex(
            self.o_vt.findData(ma_vi_tri)
        )
        self.o_vt.setMinimumHeight(33)

        form.addRow(
            "Vị trí:",
            self.o_vt,
        )

        bo.addLayout(form)

        if khoa_ngay_ca:
            self.o_ngay.setEnabled(False)
            self.o_ca.setEnabled(False)
            self.o_vt.setEnabled(False)

        # Nút lưu / hủy
        hang = QHBoxLayout()
        hang.addStretch()

        huy = nut("Hủy")
        huy.clicked.connect(self.reject)
        hang.addWidget(huy)

        luu = nut(
            "Lưu phân công",
            chinh=True,
        )
        luu.clicked.connect(self.luu)
        hang.addWidget(luu)

        bo.addLayout(hang)

    def luu(self):
        ma_nv = self.o_nv.currentData()
        ma_ca = self.o_ca.currentData()
        ma_vt = self.o_vt.currentData()
        ngay = self.o_ngay.date().toPyDate()

        if not all((
            ma_nv,
            ma_ca,
            ma_vt,
        )):
            QMessageBox.warning(
                self,
                "Thiếu dữ liệu",
                "Hãy chọn đầy đủ thông tin.",
            )
            return

        try:
            if self.ban_ghi:
                self.service.sua(
                    self.ban_ghi["MaNV"],
                    self.ban_ghi["MaCa"],
                    self.ban_ghi["Ngay"],
                    ma_ca,
                    ngay,
                    ma_vt,
                )
            else:
                self.service.them(
                    ma_nv,
                    ma_ca,
                    ngay,
                    ma_vt,
                )

        except Exception as e:
            QMessageBox.warning(
                self,
                "Không lưu được",
                str(e),
            )
            return

        self.accept()


# ==========================================
# TRANG QUẢN LÝ CA LÀM
# ==========================================
class GiaoDienCaLamPhanCong(QWidget):
    def __init__(
        self,
        nguoi_dung,
        parent=None,
    ):
        super().__init__(parent)

        self.service = QuanLyCaLamService(
            nguoi_dung
        )

        self.danh_muc = {
            "ca": [],
            "vi_tri": [],
            "nhan_vien": [],
        }

        self.lich_hien_thi = []
        self.trang = 1

        self.tao_giao_dien()
        self.lam_moi()

    def tao_giao_dien(self):
        goc = QVBoxLayout(self)
        goc.setContentsMargins(
            0, 0, 0, 0
        )

        cuon = QScrollArea()
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(
            QFrame.Shape.NoFrame
        )
        cuon.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        goc.addWidget(cuon)

        than = QWidget()
        cuon.setWidget(than)

        cot = QVBoxLayout(than)
        cot.setContentsMargins(
            18, 16, 18, 18
        )
        cot.setSpacing(13)

        # ===== TIÊU ĐỀ =====
        tieu_de = QLabel(
            "CA LÀM & PHÂN CÔNG"
        )
        tieu_de.setStyleSheet(
            "font-size: 21px;"
            "font-weight: 700;"
            "color: #20354D;"
        )
        cot.addWidget(tieu_de)

        # ===== 3 CA LÀM =====
        self.hang_ca = QHBoxLayout()
        self.hang_ca.setSpacing(10)
        cot.addLayout(self.hang_ca)

        # ===== NGÀY VÀ CA ĐANG XEM =====
        hang = QHBoxLayout()

        hang.addWidget(
            QLabel("Ngày làm:")
        )

        self.o_ngay = QDateEdit()
        self.o_ngay.setCalendarPopup(True)
        self.o_ngay.setDisplayFormat(
            "dd/MM/yyyy"
        )

        # Mặc định là thứ Hai tuần tới.
        hom_nay = date.today()

        thu_hai_sau = (
            hom_nay
            + timedelta(
                days=7 - hom_nay.weekday()
            )
        )

        self.o_ngay.setDate(
            ngay_qt(thu_hai_sau)
        )

        hang.addWidget(self.o_ngay)

        hang.addWidget(
            QLabel("Ca:")
        )

        self.o_ca = QComboBox()
        self.o_ca.setMinimumWidth(165)
        hang.addWidget(self.o_ca)

        hang.addStretch()

        lam_moi = nut("Làm mới")
        lam_moi.clicked.connect(
            self.lam_moi
        )
        hang.addWidget(lam_moi)

        cot.addLayout(hang)

        # ===== THÔNG TIN PHÂN CÔNG =====
        self.nhan_ca = QLabel(
            "Chưa có phân công."
        )
        self.nhan_ca.setStyleSheet(
            "background: #EAF8F9;"
            "border: 1px solid #CCE9EB;"
            "border-radius: 7px;"
            "padding: 9px;"
            "color: #20505B;"
        )
        cot.addWidget(self.nhan_ca)

        # ===== 8 VỊ TRÍ =====
        
        # ===== CÁC THẺ VỊ TRÍ TRỰC =====
        self.vung_vi_tri = QWidget()

        self.luoi_vi_tri = QGridLayout(
            self.vung_vi_tri
        )
        self.luoi_vi_tri.setContentsMargins(
            0, 0, 0, 0
        )
        self.luoi_vi_tri.setHorizontalSpacing(12)
        self.luoi_vi_tri.setVerticalSpacing(12)

        self.luoi_vi_tri.setColumnStretch(0, 1)
        self.luoi_vi_tri.setColumnStretch(1, 1)

        cot.addWidget(self.vung_vi_tri)


        # ===== LỊCH PHÂN CÔNG TUẦN =====
        tieu_de_lich = QLabel(
            "LỊCH PHÂN CÔNG THEO TUẦN"
        )
        tieu_de_lich.setStyleSheet(
            "font-size: 14px;"
            "font-weight: 700;"
            "color: #20354D;"
        )
        cot.addWidget(tieu_de_lich)

        # Bộ lọc
        loc = QHBoxLayout()

        loc.addWidget(
            QLabel("Tuần chứa ngày:")
        )

        self.o_tuan = QDateEdit()
        self.o_tuan.setCalendarPopup(True)
        self.o_tuan.setDisplayFormat(
            "dd/MM/yyyy"
        )
        self.o_tuan.setDate(
            self.o_ngay.date()
        )
        loc.addWidget(self.o_tuan)

        self.o_loc_ca = QComboBox()
        self.o_loc_ca.addItem(
            "Tất cả ca", ""
        )
        loc.addWidget(self.o_loc_ca)

        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText(
            "Tìm mã/tên nhân viên hoặc vị trí..."
        )
        self.o_tim.returnPressed.connect(
            self.tim_kiem
        )
        loc.addWidget(
            self.o_tim, 1
        )

        tra_cuu = nut("Tra cứu")
        tra_cuu.clicked.connect(
            self.tim_kiem
        )
        loc.addWidget(tra_cuu)

        cot.addLayout(loc)

        # Bảng lịch tuần
        self.bang_lich = QTableWidget(
            0, 4
        )

        self.bang_lich.setHorizontalHeaderLabels([
            "Ngày / Ca",
            "Nhân viên",
            "Vị trí",
            "Mã NV",
        ])

        self.bang_lich.verticalHeader().hide()
        self.bang_lich.setAlternatingRowColors(
            True
        )

        self.bang_lich.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.bang_lich.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.bang_lich.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        hd = self.bang_lich.horizontalHeader()

        hd.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        hd.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.Stretch,
        )
        hd.setSectionResizeMode(
            2,
            QHeaderView.ResizeMode.Stretch,
        )
        hd.setSectionResizeMode(
            3,
            QHeaderView.ResizeMode.ResizeToContents,
        )

        self.bang_lich.setMinimumHeight(245)
        self.bang_lich.itemSelectionChanged.connect(
            self.cap_nhat_nut
        )

        cot.addWidget(self.bang_lich)

        # ===== NÚT SỬA, XÓA, PHÂN TRANG =====
        duoi = QHBoxLayout()

        self.nhan_tong = QLabel(
            "0 phân công"
        )
        duoi.addWidget(self.nhan_tong)
        duoi.addStretch()

        self.nut_sua = nut("Sửa")
        self.nut_sua.clicked.connect(
            self.sua
        )
        duoi.addWidget(self.nut_sua)

        self.nut_xoa = nut(
            "Xóa",
            nguy_hiem=True,
        )
        self.nut_xoa.clicked.connect(
            self.xoa
        )
        duoi.addWidget(self.nut_xoa)

        self.nut_truoc = nut("Trước")
        self.nut_truoc.clicked.connect(
            lambda: self.chuyen_trang(-1)
        )
        duoi.addWidget(self.nut_truoc)

        self.nhan_trang = QLabel("1 / 1")
        duoi.addWidget(self.nhan_trang)

        self.nut_sau = nut("Sau")
        self.nut_sau.clicked.connect(
            lambda: self.chuyen_trang(1)
        )
        duoi.addWidget(self.nut_sau)

        cot.addLayout(duoi)

        self.cap_nhat_nut()

        # ===== SỰ KIỆN =====
        self.o_ngay.dateChanged.connect(
            self.doi_ngay
        )
        self.o_ca.currentIndexChanged.connect(
            self.hien_thi_ca
        )

    # ==========================================
    # HIỂN THỊ THÔNG TIN 3 CA
    # ==========================================
    def _ve_the_ca(self):
        while self.hang_ca.count():
            p = self.hang_ca.takeAt(0)
            w = p.widget()

            if w:
                w.deleteLater()

        for ca in self.danh_muc["ca"]:
            khung = QFrame()
            khung.setStyleSheet("""
                QFrame {
                    background: #FFFFFF;
                    border: 1px solid #DFE8EC;
                    border-radius: 8px;
                }
                QLabel {
                    border: none;
                }
            """)

            bo = QVBoxLayout(khung)
            bo.setContentsMargins(
                12, 9, 12, 9
            )

            nhan = QLabel(
                ca["TenCa"]
            )
            nhan.setStyleSheet(
                "font-weight: 700;"
                "color: #24445C;"
            )
            bo.addWidget(nhan)

            gio = QLabel(
                f'{ca["GioBatDau"]:%H:%M}'
                f' – '
                f'{ca["GioKetThuc"]:%H:%M}'
            )
            gio.setStyleSheet(
                "font-size: 16px;"
                "font-weight: 700;"
                "color: #087F88;"
            )
            bo.addWidget(gio)

            luong = (
                f'{int(ca["DonGiaCa"]):,}'
                .replace(",", ".")
            )

            bo.addWidget(
                QLabel(f"{luong} đ/ca")
            )

            self.hang_ca.addWidget(
                khung, 1
            )

    # ==========================================
    # LÀM MỚI
    # ==========================================
    def lam_moi(self):
        try:
            ca_cu = self.o_ca.currentData()
            loc_cu = self.o_loc_ca.currentData()

            self.danh_muc = (
                self.service.lay_danh_muc()
            )

            self._ve_the_ca()

            self.o_ca.blockSignals(True)
            self.o_ca.clear()

            self.o_loc_ca.clear()
            self.o_loc_ca.addItem(
                "Tất cả ca", ""
            )

            for ca in self.danh_muc["ca"]:
                self.o_ca.addItem(
                    ca["TenCa"],
                    ca["MaCa"],
                )
                self.o_loc_ca.addItem(
                    ca["TenCa"],
                    ca["MaCa"],
                )

            i = self.o_ca.findData(ca_cu)

            if i >= 0:
                self.o_ca.setCurrentIndex(i)

            j = self.o_loc_ca.findData(loc_cu)

            if j >= 0:
                self.o_loc_ca.setCurrentIndex(j)

            self.o_ca.blockSignals(False)

            self.hien_thi_ca()
            self.tra_cuu()

        except Exception as e:
            QMessageBox.critical(
                self,
                "Không tải được phân công",
                str(e),
            )

    # ==========================================
    # CHỌN NGÀY
    # ==========================================
    def doi_ngay(self, *_):
        self.o_tuan.setDate(
            self.o_ngay.date()
        )
        self.hien_thi_ca()
        self.tim_kiem()

    # ==========================================
    # HIỂN THỊ NHÂN VIÊN TỪNG VỊ TRÍ


    def hien_thi_ca(self, *_):
        ngay = self.o_ngay.date().toPyDate()
        ma_ca = self.o_ca.currentData()

        if not ma_ca:
            return

        try:
            danh_sach = self.service.lay_theo_ca(
                ngay, ma_ca
            )

        except Exception as e:
            QMessageBox.warning(
                self,
                "Không tải được ca",
                str(e),
            )
            return

        self.nhan_ca.setText(
            f'{ngay:%d/%m/%Y}  |  '
            f'{self.o_ca.currentText()}  |  '
            f'{len(danh_sach)} nhân viên đã phân công'
        )

        # Nhóm nhân viên theo vị trí.
        nhom = {}

        for nv in danh_sach:
            nhom.setdefault(
                nv["MaViTri"], []
            ).append(nv)

        # Xóa các thẻ cũ trước khi tải lại.
        while self.luoi_vi_tri.count():
            item = self.luoi_vi_tri.takeAt(0)

            if item.widget():
                item.widget().deleteLater()

        # Chỉ cho sửa ca chưa bắt đầu.
        ca = next(
            (
                c for c in self.danh_muc["ca"]
                if c["MaCa"] == ma_ca
            ),
            None,
        )

        duoc_sua = bool(
            ca
            and datetime.combine(
                ngay, ca["GioBatDau"]
            ) > datetime.now()
        )

        # Tạo một thẻ cho mỗi vị trí.
        for i, vt in enumerate(
            self.danh_muc["vi_tri"]
        ):
            ma_vt = vt["MaViTri"]
            ds_nv = nhom.get(ma_vt, [])

            the = QFrame()
            the.setObjectName("theViTri")

            the.setStyleSheet("""
                QFrame#theViTri {
                    background: white;
                    border: 1px solid #DCE6EB;
                    border-radius: 10px;
                }

                QFrame#theViTri QLabel {
                    background: transparent;
                    border: none;
                }
            """)

            bo = QVBoxLayout(the)
            bo.setContentsMargins(
                14, 12, 14, 12
            )
            bo.setSpacing(9)

            # ===== TÊN VỊ TRÍ VÀ SỐ NHÂN VIÊN =====
            dau = QHBoxLayout()

            nhan_vi_tri = QLabel(
                vt["TenViTri"]
            )
            nhan_vi_tri.setWordWrap(True)
            nhan_vi_tri.setStyleSheet(
                "font-size: 14px;"
                "font-weight: 700;"
                "color: #20354D;"
            )

            dau.addWidget(nhan_vi_tri, 1)

            nhan_so_luong = QLabel(
                f"{len(ds_nv)} nhân viên"
            )
            nhan_so_luong.setStyleSheet(
                "color: #667788;"
                "font-size: 12px;"
            )

            dau.addWidget(nhan_so_luong)
            bo.addLayout(dau)

            # ===== DANH SÁCH NHÂN VIÊN =====
            if not ds_nv:
                nhan_trong = QLabel(
                    "Chưa phân công"
                )
                nhan_trong.setStyleSheet(
                    "color: #9AA8B0;"
                    "font-style: italic;"
                )
                bo.addWidget(nhan_trong)

            else:
                for nv in ds_nv:
                    hang_nv = QHBoxLayout()
                    hang_nv.setSpacing(6)

                    nhan_nv = QLabel(
                        f'{nv["MaNV"]} – {nv["HoTen"]}'
                    )
                    nhan_nv.setWordWrap(True)
                    nhan_nv.setStyleSheet(
                        "font-size: 13px;"
                        "color: #263C50;"
                    )

                    hang_nv.addWidget(nhan_nv, 1)

                    # Dữ liệu dùng khi sửa hoặc xóa.
                    ban_ghi = {
                        **nv,
                        "MaCa": ma_ca,
                        "Ngay": ngay,
                    }

                    # Nút sửa nhân viên.
                    nut_sua = nut("Sửa")
                    nut_sua.setFixedWidth(58)
                    nut_sua.setEnabled(duoc_sua)

                    nut_sua.clicked.connect(
                        lambda checked=False,
                        b=ban_ghi:
                        self.sua_tai_vi_tri(b)
                    )

                    hang_nv.addWidget(nut_sua)

                    # Nút xóa nhân viên.
                    nut_xoa = nut(
                        "×",
                        nguy_hiem=True,
                    )
                    nut_xoa.setFixedWidth(36)
                    nut_xoa.setEnabled(duoc_sua)
                    nut_xoa.setToolTip(
                        "Xóa phân công nhân viên này"
                    )

                    nut_xoa.clicked.connect(
                        lambda checked=False,
                        b=ban_ghi:
                        self.xoa_tai_vi_tri(b)
                    )

                    hang_nv.addWidget(nut_xoa)
                    bo.addLayout(hang_nv)

            # ===== NÚT THÊM NHÂN VIÊN =====
            nut_them = nut("+ Thêm nhân viên")
            nut_them.setEnabled(duoc_sua)

            if not duoc_sua:
                nut_them.setToolTip(
                    "Chỉ được thay đổi ca chưa bắt đầu"
                )

            nut_them.clicked.connect(
                lambda checked=False,
                vt_ma=ma_vt:
                self.them(vt_ma)
            )

            bo.addWidget(nut_them)
            bo.addStretch()

            # Hai thẻ trên một hàng.
            self.luoi_vi_tri.addWidget(
                the,
                i // 2,
                i % 2,
            )


    # ==========================================
    # THÊM NHÂN VIÊN VÀO VỊ TRÍ
    # ==========================================
    
    def sua_tai_vi_tri(self, ban_ghi):
        """Sửa phân công trực tiếp từ thẻ vị trí."""

        dlg = HopThoaiPhanCong(
            self.service,
            self.danh_muc,
            ban_ghi["Ngay"],
            ban_ghi["MaCa"],
            ban_ghi["MaViTri"],
            ban_ghi=ban_ghi,
            parent=self,
        )

        if (
            dlg.exec()
            == QDialog.DialogCode.Accepted
        ):
            self.hien_thi_ca()
            self.tra_cuu()

    def xoa_tai_vi_tri(self, ban_ghi):
        """Xóa nhân viên khỏi vị trí đang trực."""

        xac_nhan = QMessageBox.question(
            self,
            "Xóa phân công",
            f'Xóa {ban_ghi["HoTen"]} khỏi vị trí '
            f'{ban_ghi["TenViTri"]}\n'
            f'ngày {ban_ghi["Ngay"]:%d/%m/%Y}?',
        )

        if (
            xac_nhan
            != QMessageBox.StandardButton.Yes
        ):
            return

        try:
            self.service.xoa(
                ban_ghi["MaNV"],
                ban_ghi["MaCa"],
                ban_ghi["Ngay"],
            )

        except Exception as e:
            QMessageBox.warning(
                self,
                "Không xóa được",
                str(e),
            )
            return

        self.hien_thi_ca()
        self.tra_cuu()

    
    def them(self, ma_vi_tri):
        if not self.o_ca.currentData():
            return

        dlg = HopThoaiPhanCong(
            self.service,
            self.danh_muc,
            self.o_ngay.date().toPyDate(),
            self.o_ca.currentData(),
            ma_vi_tri,
            khoa_ngay_ca=True,
            parent=self,
        )

        if (
            dlg.exec()
            == QDialog.DialogCode.Accepted
        ):
            self.hien_thi_ca()
            self.tra_cuu()

    # ==========================================
    # TÌM KIẾM / PHÂN TRANG
    # ==========================================
    def tim_kiem(self):
        self.trang = 1
        self.tra_cuu()

    def tra_cuu(self):
        ngay = self.o_tuan.date().toPyDate()

        thu_hai = ngay - timedelta(
            days=ngay.weekday()
        )
        chu_nhat = thu_hai + timedelta(
            days=6
        )

        try:
            ket_qua = self.service.tra_cuu(
                thu_hai,
                chu_nhat,
                self.o_loc_ca.currentData() or "",
                self.o_tim.text(),
                self.trang,
            )

        except Exception as e:
            QMessageBox.warning(
                self,
                "Tra cứu thất bại",
                str(e),
            )
            return

        self.trang = ket_qua["trang"]
        self.lich_hien_thi = (
            ket_qua["danh_sach"]
        )

        self.bang_lich.setRowCount(
            len(self.lich_hien_thi)
        )

        for i, d in enumerate(
            self.lich_hien_thi
        ):
            cols = [
                f'{d["Ngay"]:%d/%m/%Y}'
                f' – {d["TenCa"]}',
                d["HoTen"],
                d["TenViTri"],
                d["MaNV"],
            ]

            for j, x in enumerate(cols):
                self.bang_lich.setItem(
                    i, j,
                    o_bang(x),
                )

        self.bang_lich.clearSelection()

        self.nhan_tong.setText(
            f'{thu_hai:%d/%m}'
            f'–{chu_nhat:%d/%m/%Y}'
            f'  |  {ket_qua["tong"]} phân công'
        )

        self.nhan_trang.setText(
            f'{self.trang}/'
            f'{ket_qua["tong_trang"]}'
        )

        self.nut_truoc.setEnabled(
            self.trang > 1
        )

        self.nut_sau.setEnabled(
            self.trang < ket_qua["tong_trang"]
        )

        self.cap_nhat_nut()

    def chuyen_trang(self, buoc):
        self.trang += buoc
        self.tra_cuu()

    # ==========================================
    # CHỌN DÒNG PHÂN CÔNG
    # ==========================================
    def _dang_chon(self):
        hang = self.bang_lich.currentRow()

        if (
            not self.bang_lich.selectedItems()
            or not (
                0 <= hang
                < len(self.lich_hien_thi)
            )
        ):
            return None

        return self.lich_hien_thi[hang]

    def cap_nhat_nut(self):
        co = self._dang_chon() is not None

        self.nut_sua.setEnabled(co)
        self.nut_xoa.setEnabled(co)

    # ==========================================
    # SỬA PHÂN CÔNG
    # ==========================================
    def sua(self):
        d = self._dang_chon()

        if not d:
            return

        dlg = HopThoaiPhanCong(
            self.service,
            self.danh_muc,
            d["Ngay"],
            d["MaCa"],
            d["MaViTri"],
            ban_ghi=d,
            parent=self,
        )

        if (
            dlg.exec()
            == QDialog.DialogCode.Accepted
        ):
            self.hien_thi_ca()
            self.tra_cuu()

    # ==========================================
    # XÓA PHÂN CÔNG
    # ==========================================
    def xoa(self):
        d = self._dang_chon()

        if not d:
            return

        xac_nhan = QMessageBox.question(
            self,
            "Xóa phân công",
            f'Xóa lịch {d["TenCa"]} '
            f'ngày {d["Ngay"]:%d/%m/%Y} '
            f'của {d["HoTen"]}?',
        )

        if (
            xac_nhan
            != QMessageBox.StandardButton.Yes
        ):
            return

        try:
            self.service.xoa(
                d["MaNV"],
                d["MaCa"],
                d["Ngay"],
            )

        except Exception as e:
            QMessageBox.warning(
                self,
                "Không xóa được",
                str(e),
            )
            return

        self.hien_thi_ca()
        self.tra_cuu()
