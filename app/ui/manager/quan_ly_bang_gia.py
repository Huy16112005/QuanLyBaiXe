
"""Màn hình quản lý bảng giá giữ xe."""

from datetime import timedelta

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtGui import QColor, QBrush
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QHeaderView,
    QHBoxLayout, QLabel, QMessageBox, QPushButton, QSpinBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QScrollArea, QFrame,
)

from app.services.quan_ly_bang_gia import (
    CAC_BAC_PHUT, QuanLyBangGiaService,
)

NHAN_BAC = (
    "Đến 1 giờ", "Đến 2 giờ", "Đến 4 giờ",
    "Đến 8 giờ", "Đến 12 giờ", "Đến 24 giờ",
)


def tien(gia):
    return "—" if gia is None else f"{int(gia):,}".replace(",", ".") + " đ"


def o_bang(noi_dung, can_phai=False):
    o = QTableWidgetItem(str(noi_dung))
    o.setFlags(o.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if can_phai:
        o.setTextAlignment(
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight
        )
    return o


def dinh_dang_nut(nut, loai="phu", chieu_rong=90):
    """Đồng bộ chiều cao, font chữ và góc bo các nút."""
    nut.setFixedHeight(34)
    nut.setMinimumWidth(chieu_rong)

    if loai == "chinh":
        mau_nen, mau_chu, mau_vien, mau_hover = (
            "#008F99", "#FFFFFF", "#008F99", "#007985"
        )
    elif loai == "nguy_hiem":
        mau_nen, mau_chu, mau_vien, mau_hover = (
            "#FFFFFF", "#B42318", "#E6C8C5", "#FFF1F0"
        )
    else:
        mau_nen, mau_chu, mau_vien, mau_hover = (
            "#FFFFFF", "#234057", "#CCD6DC", "#F0F6F8"
        )

    nut.setStyleSheet(f"""
        QPushButton {{
            background-color: {mau_nen};
            color: {mau_chu};
            border: 1px solid {mau_vien};
            border-radius: 7px;
            font-size: 13px;
            font-weight: 600;
            padding: 0 12px;
        }}
        QPushButton:hover {{
            background-color: {mau_hover};
        }}
        QPushButton:disabled {{
            background-color: #F2F4F5;
            color: #9AA8B0;
            border-color: #E2E8EB;
        }}
    """)


class GiaoDienQuanLyBangGia(QWidget):

    def __init__(self, nguoi_dung, parent=None):
        super().__init__(parent)

        self.nguoi_dung = nguoi_dung
        self.service = QuanLyBangGiaService()

        self.du_lieu = {
            "hom_nay": None,
            "loai": [],
            "gia": [],
        }

        self.cac_o_gia = []
        self.phien_ban_dang_sua = None
        self.nhom = {}
        self.cac_ngay = []

        self.tao_giao_dien()
        self.lam_moi()

    def tao_giao_dien(self):
        goc = QVBoxLayout(self)
        goc.setContentsMargins(0, 0, 0, 0)
        cuon = QScrollArea()
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(QFrame.Shape.NoFrame)
        cuon.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        goc.addWidget(cuon)
        than = QWidget()
        cuon.setWidget(than)
        cot = QVBoxLayout(than)
        cot.setContentsMargins(18, 16, 18, 16)
        cot.setSpacing(11)

        # ===== TIÊU ĐỀ =====
        tieu_de = QLabel("BẢNG GIÁ GIỮ XE")
        tieu_de.setStyleSheet(
            "font-size: 21px; font-weight: 700; color: #20354D;"
        )
        cot.addWidget(tieu_de)

        # ===== LOẠI XE VÀ LÀM MỚI =====
        hang = QHBoxLayout()
        hang.addWidget(QLabel("Loại xe:"))

        self.o_loai = QComboBox()
        self.o_loai.setMinimumWidth(190)
        self.o_loai.currentIndexChanged.connect(self.hien_thi)
        hang.addWidget(self.o_loai)

        hang.addStretch()

        nut_tai = QPushButton("Làm mới")
        dinh_dang_nut(nut_tai, "phu", 90)
        nut_tai.clicked.connect(self.lam_moi)
        hang.addWidget(nut_tai)

        cot.addLayout(hang)

        # ===== THÔNG TIN GIÁ HIỆN HÀNH =====
        self.nhan_hieu_luc = QLabel(
            "Chưa có dữ liệu bảng giá."
        )
        self.nhan_hieu_luc.setStyleSheet(
            "background: #EAF8F9;"
            "border: 1px solid #CCE9EB;"
            "border-radius: 7px;"
            "padding: 10px;"
            "font-size: 13px;"
            "color: #20505B;"
        )
        cot.addWidget(self.nhan_hieu_luc)

        # ===== BẢNG NHẬP 6 MỨC GIÁ =====
        bang = QTableWidget(7, 3)
        bang.setHorizontalHeaderLabels([
            "Mức phí",
            "Giá hiện hành",
            "Giá mới (VNĐ)",
        ])

        bang.verticalHeader().hide()
        bang.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        bang.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )

        for i in range(3):
            bang.horizontalHeader().setSectionResizeMode(
                i,
                QHeaderView.ResizeMode.Stretch,
            )

        bang.horizontalHeader().setFixedHeight(32)
        bang.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        bang.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        bang.setAlternatingRowColors(True)
        bang.setStyleSheet("""
            QTableWidget {background: white; alternate-background-color: #F5F8FA;
                border: 1px solid #DCE6EB; gridline-color: #E2E8EB;}
            QHeaderView::section {background: #E8EDF1; color: #20354D;
                padding: 5px; font-weight: 600; border: 0;}
            QSpinBox {background: white; border: 1px solid #CCD6DC;
                border-radius: 4px; padding: 3px 6px; color: #20354D;}
        """)

        for i, ten in enumerate(NHAN_BAC):
            bang.setItem(i, 0, o_bang(ten))
            bang.setItem(i, 1, o_bang("—", True))

            nhap = QSpinBox()
            nhap.setRange(0, 999_999_999)
            nhap.setSingleStep(1000)
            nhap.setGroupSeparatorShown(True)
            nhap.setSuffix(" đ")
            nhap.setAlignment(Qt.AlignmentFlag.AlignRight)
            nhap.setKeyboardTracking(False)

            bang.setCellWidget(i, 2, nhap)
            bang.setRowHeight(i, 36)

            self.cac_o_gia.append(nhap)

        # Phi mat the nam cung hang cot voi cac muc gia gui xe.
        bang.setItem(6, 0, o_bang("Phí mất thẻ"))
        self.nhan_phi_mat_the = o_bang("—", True)
        bang.setItem(6, 1, self.nhan_phi_mat_the)
        self.o_phi_mat_the = QSpinBox()
        self.o_phi_mat_the.setRange(0, 999_999_999)
        self.o_phi_mat_the.setSingleStep(1000)
        self.o_phi_mat_the.setGroupSeparatorShown(True)
        self.o_phi_mat_the.setSuffix(" đ")
        self.o_phi_mat_the.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.o_phi_mat_the.setKeyboardTracking(False)
        bang.setCellWidget(6, 2, self.o_phi_mat_the)
        bang.setRowHeight(6, 36)
        bang.setFixedHeight(32 + 7 * 36 + 2 * bang.frameWidth())
        self.bang_muc_gia = bang
        cot.addWidget(bang)

        # ===== NGÀY ÁP DỤNG + LƯU / HỦY =====
        hang_luu = QHBoxLayout()

        self.nhan_ngay = QLabel(
            "Ngày bắt đầu áp dụng giá mới:"
        )
        hang_luu.addWidget(self.nhan_ngay)

        self.o_ngay = QDateEdit()
        self.o_ngay.setCalendarPopup(True)
        self.o_ngay.setDisplayFormat("dd/MM/yyyy")
        self.o_ngay.setMinimumWidth(135)
        hang_luu.addWidget(self.o_ngay)

        hang_luu.addStretch()

        self.nut_luu = QPushButton("Lưu bảng giá")
        dinh_dang_nut(self.nut_luu, "chinh", 100)
        self.nut_luu.clicked.connect(self.luu_bang_gia)
        hang_luu.addWidget(self.nut_luu)

        self.nut_huy = QPushButton("Hủy")
        dinh_dang_nut(self.nut_huy, "phu", 90)
        self.nut_huy.clicked.connect(self.huy_chinh_sua)
        self.nut_huy.hide()
        hang_luu.addWidget(self.nut_huy)

        cot.addLayout(hang_luu)

        # ===== LỊCH SỬ BẢNG GIÁ =====
        hang_lich_su = QHBoxLayout()

        lich_su = QLabel(
            "LỊCH SỬ BẢNG GIÁ"
        )
        lich_su.setStyleSheet(
            "font-size: 14px;"
            "font-weight: 700;"
            "color: #20354D;"
        )

        hang_lich_su.addWidget(lich_su)
        hang_lich_su.addStretch()

        self.nut_sua = QPushButton("Chỉnh sửa")
        dinh_dang_nut(self.nut_sua, "phu", 100)
        self.nut_sua.clicked.connect(
            self.bat_dau_chinh_sua
        )
        self.nut_sua.setEnabled(False)
        self.nut_sua.setToolTip("Chọn bảng giá chưa có hiệu lực để chỉnh sửa")
        hang_lich_su.addWidget(self.nut_sua)

        self.nut_xoa = QPushButton("Xóa")
        dinh_dang_nut(
            self.nut_xoa, "nguy_hiem", 80
        )
        self.nut_xoa.clicked.connect(
            self.xoa_phien_ban
        )
        self.nut_xoa.setEnabled(False)
        self.nut_xoa.setToolTip("Chọn bảng giá chưa có hiệu lực để xóa")
        hang_lich_su.addWidget(self.nut_xoa)

        cot.addLayout(hang_lich_su)

        self.bang_lich_su = QTableWidget(0, 9)

        self.bang_lich_su.setHorizontalHeaderLabels([
            "Ngày áp dụng",
            "1 giờ",
            "2 giờ",
            "4 giờ",
            "8 giờ",
            "12 giờ",
            "24 giờ",
            "Mất thẻ",
            "Tình trạng",
        ])

        self.bang_lich_su.verticalHeader().hide()

        self.bang_lich_su.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.bang_lich_su.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.bang_lich_su.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.bang_lich_su.itemSelectionChanged.connect(
            self.cap_nhat_nut_lich_su
        )

        self.bang_lich_su.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.bang_lich_su.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.bang_lich_su.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)
        self.bang_lich_su.horizontalHeader().setFixedHeight(32)
        self.bang_lich_su.verticalHeader().setDefaultSectionSize(35)
        self.bang_lich_su.setAlternatingRowColors(True)
        self.bang_lich_su.setStyleSheet("""
            QTableWidget {background: white; alternate-background-color: #F5F8FA;
                border: 1px solid #DCE6EB; gridline-color: #E2E8EB;}
            QHeaderView::section {background: #E8EDF1; color: #20354D;
                padding: 5px; font-weight: 600; border: 0;}
            QTableWidget::item:selected {background: #D9EFF0; color: #20354D;}
        """)

        self.bang_lich_su.setMinimumHeight(170)
        cot.addWidget(self.bang_lich_su, 1)

    # ===== LÀM MỚI DỮ LIỆU =====
    def showEvent(self, event):
        super().showEvent(event)
        self.lam_moi()

    def lam_moi(self):
        try:
            da_chon = self.o_loai.currentData()

            self.du_lieu = self.service.lay_du_lieu(
                self.nguoi_dung
            )

            self.o_loai.blockSignals(True)
            self.o_loai.clear()

            for loai in self.du_lieu["loai"]:
                self.o_loai.addItem(
                    loai["TenLoai"],
                    loai["MaLoai"],
                )

            vi_tri = self.o_loai.findData(da_chon)

            if vi_tri >= 0:
                self.o_loai.setCurrentIndex(vi_tri)

            self.o_loai.blockSignals(False)
            self.hien_thi()

        except Exception as exc:
            QMessageBox.critical(
                self,
                "Không tải được bảng giá",
                str(exc),
            )

    # ===== HIỂN THỊ BẢNG GIÁ =====
    def hien_thi(self, *_):
        ma_loai = self.o_loai.currentData()

        if not ma_loai or not self.du_lieu.get("hom_nay"):
            return

        hom_nay = self.du_lieu["hom_nay"]

        self.phien_ban_dang_sua = None
        self.nut_luu.setText("Lưu bảng giá")
        self.nut_huy.hide()

        self.nhan_ngay.setText(
            "Ngày bắt đầu áp dụng giá mới:"
        )

        nhom = {}

        for dong in self.du_lieu["gia"]:
            if dong["MaLoai"] != ma_loai:
                continue

            ngay = dong["NgayApDung"]

            nhom.setdefault(
                ngay,
                {"gia": {}, "phi": set()},
            )

            nhom[ngay]["gia"][
                int(dong["SoPhutToiDa"])
            ] = int(dong["DonGia"])

            nhom[ngay]["phi"].add(
                int(dong["PhiMatThe"])
            )

        cac_ngay = sorted(nhom, reverse=True)

        self.nhom = nhom
        self.cac_ngay = cac_ngay

        ngay_hien_hanh = next(
            (d for d in cac_ngay if d <= hom_nay),
            None,
        )

        hieu_luc = nhom.get(
            ngay_hien_hanh,
            {"gia": {}, "phi": set()},
        )

        if ngay_hien_hanh:
            self.nhan_hieu_luc.setText(
                f"Bảng giá hiện hành: áp dụng từ "
                f"{ngay_hien_hanh:%d/%m/%Y}."
            )
        else:
            self.nhan_hieu_luc.setText(
                "Loại xe này chưa có bảng giá hiện hành."
            )

        tham_khao = (
            nhom[cac_ngay[0]]
            if cac_ngay else hieu_luc
        )

        for i, bac in enumerate(CAC_BAC_PHUT):
            self.bang_muc_gia.item(i, 1).setText(
                tien(hieu_luc["gia"].get(bac))
            )

            self.cac_o_gia[i].setValue(
                tham_khao["gia"].get(bac, 0)
            )

        self.nhan_phi_mat_the.setText(
            tien(next(iter(hieu_luc["phi"])))
            if len(hieu_luc["phi"]) == 1
            else "—"
        )

        self.o_phi_mat_the.setValue(
            next(iter(tham_khao["phi"]))
            if len(tham_khao["phi"]) == 1
            else 0
        )

        ngay_som_nhat = hom_nay + timedelta(days=1)

        if cac_ngay:
            ngay_som_nhat = max(
                ngay_som_nhat,
                cac_ngay[0] + timedelta(days=1),
            )

        qngay = QDate(
            ngay_som_nhat.year,
            ngay_som_nhat.month,
            ngay_som_nhat.day,
        )

        self.o_ngay.setMinimumDate(qngay)
        self.o_ngay.setDate(qngay)

        # ===== LỊCH SỬ =====
        self.bang_lich_su.blockSignals(True)
        self.bang_lich_su.clearSelection()
        self.bang_lich_su.setRowCount(len(cac_ngay))

        for i, ngay in enumerate(cac_ngay):
            muc = nhom[ngay]

            cot = [ngay.strftime("%d/%m/%Y")]

            cot.extend(
                tien(muc["gia"].get(bac))
                for bac in CAC_BAC_PHUT
            )

            cot.append(
                tien(next(iter(muc["phi"])))
                if len(muc["phi"]) == 1
                else "Không đồng nhất"
            )

            if ngay > hom_nay:
                trang_thai = "Sắp áp dụng"
            elif ngay == ngay_hien_hanh:
                trang_thai = "Đang áp dụng"
            else:
                trang_thai = "Đã hết hiệu lực"

            cot.append(trang_thai)

            for j, noi_dung in enumerate(cot):
                o = o_bang(noi_dung, 1 <= j <= 7)
                if j == 8:
                    mau = "#166534" if ngay == ngay_hien_hanh else "#1D4ED8" if ngay > hom_nay else "#64748B"
                    o.setForeground(QBrush(QColor(mau)))
                    font = o.font()
                    font.setBold(True)
                    o.setFont(font)
                    o.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.bang_lich_su.setItem(i, j, o)

        self.bang_lich_su.blockSignals(False)
        self.cap_nhat_nut_lich_su()

    # ===== PHIÊN BẢN ĐƯỢC CHỌN =====
    def lay_phien_ban_duoc_chon(self):
        if not self.bang_lich_su.selectedItems():
            return None

        hang = self.bang_lich_su.currentRow()

        if hang < 0 or hang >= len(self.cac_ngay):
            return None

        ngay = self.cac_ngay[hang]
        return ngay, self.nhom[ngay]

    def cap_nhat_nut_lich_su(self):
        phien_ban = self.lay_phien_ban_duoc_chon()
        hom_nay = self.du_lieu.get("hom_nay")

        co_quyen = bool(
            self.phien_ban_dang_sua is None
            and phien_ban
            and hom_nay
            and phien_ban[0] > hom_nay
        )

        self.nut_sua.setEnabled(co_quyen)
        self.nut_xoa.setEnabled(co_quyen)

    @staticmethod
    def gia_goc(phien_ban):
        ngay, muc = phien_ban

        gia = [
            muc["gia"].get(bac)
            for bac in CAC_BAC_PHUT
        ]

        if (
            any(x is None for x in gia)
            or len(muc["phi"]) != 1
        ):
            raise ValueError(
                "Phiên bản giá không có đủ sáu bậc "
                "hoặc phí mất thẻ không đồng nhất."
            )

        return (
            ngay,
            gia,
            next(iter(muc["phi"])),
        )

    # ===== BẮT ĐẦU CHỈNH SỬA =====
    def bat_dau_chinh_sua(self):
        phien_ban = self.lay_phien_ban_duoc_chon()

        if (
            not phien_ban
            or phien_ban[0] <= self.du_lieu["hom_nay"]
        ):
            return

        try:
            ngay_cu, gia_goc, phi_goc = self.gia_goc(
                phien_ban
            )
        except ValueError as loi:
            QMessageBox.warning(
                self,
                "Không sửa được",
                str(loi),
            )
            return

        self.phien_ban_dang_sua = {
            "ma_loai": self.o_loai.currentData(),
            "ngay_cu": ngay_cu,
            "gia_goc": gia_goc,
            "phi_goc": phi_goc,
        }

        for o, gia in zip(self.cac_o_gia, gia_goc):
            o.setValue(gia)

        self.o_phi_mat_the.setValue(phi_goc)

        hom_nay = (
            self.du_lieu["hom_nay"]
            + timedelta(days=1)
        )

        self.o_ngay.setMinimumDate(
            QDate(
                hom_nay.year,
                hom_nay.month,
                hom_nay.day,
            )
        )

        self.o_ngay.setDate(
            QDate(
                ngay_cu.year,
                ngay_cu.month,
                ngay_cu.day,
            )
        )

        self.nhan_ngay.setText(
            "Ngày áp dụng (có thể đổi):"
        )

        self.nut_luu.setText("Lưu thay đổi")
        self.nut_huy.show()

        # Ẩn Chỉnh sửa và Xóa khi đang chỉnh sửa
        self.cap_nhat_nut_lich_su()

    # ===== HỦY CHỈNH SỬA =====
    def huy_chinh_sua(self):
        self.hien_thi()

    # ===== XÓA BẢNG GIÁ SẮP ÁP DỤNG =====
    def xoa_phien_ban(self):
        phien_ban = self.lay_phien_ban_duoc_chon()

        if (
            not phien_ban
            or phien_ban[0] <= self.du_lieu["hom_nay"]
        ):
            return

        try:
            ngay_cu, gia_goc, phi_goc = self.gia_goc(
                phien_ban
            )
        except ValueError as loi:
            QMessageBox.warning(
                self,
                "Không xóa được",
                str(loi),
            )
            return

        ten_loai = self.o_loai.currentText()

        xac_nhan = QMessageBox.question(
            self,
            "Xóa bảng giá sắp áp dụng",
            f"Xóa bảng giá {ten_loai} dự kiến "
            f"áp dụng từ {ngay_cu:%d/%m/%Y}?\n"
            "Các giá đã áp dụng sẽ được giữ nguyên.",
        )

        if xac_nhan != QMessageBox.StandardButton.Yes:
            return

        try:
            self.service.xoa_bang_gia(
                self.nguoi_dung,
                self.o_loai.currentData(),
                ngay_cu,
                gia_goc,
                phi_goc,
            )

            QMessageBox.information(
                self,
                "Đã xóa",
                "Đã xóa bảng giá chưa áp dụng.",
            )

            self.lam_moi()

        except Exception as loi:
            QMessageBox.warning(
                self,
                "Không xóa được",
                str(loi),
            )
            self.lam_moi()

    # ===== LƯU BẢNG GIÁ =====
    def luu_bang_gia(self):
        ma_loai = self.o_loai.currentData()
        ten_loai = self.o_loai.currentText()

        ngay = self.o_ngay.date().toPyDate()

        gia = [
            o.value()
            for o in self.cac_o_gia
        ]

        mat_the = self.o_phi_mat_the.value()
        dang_sua = self.phien_ban_dang_sua

        if dang_sua:
            if dang_sua["ma_loai"] != ma_loai:
                QMessageBox.warning(
                    self,
                    "Thao tác không hợp lệ",
                    "Loại xe đã thay đổi. Bấm Làm mới.",
                )
                self.lam_moi()
                return

            thong_bao = (
                f"Lưu thay đổi bảng giá {ten_loai}, "
                f"từ ngày "
                f"{dang_sua['ngay_cu']:%d/%m/%Y} "
                f"sang ngày {ngay:%d/%m/%Y}?"
            )

        else:
            thong_bao = (
                f"Tạo bảng giá mới cho {ten_loai}, "
                f"áp dụng từ {ngay:%d/%m/%Y}?"
            )

        xac_nhan = QMessageBox.question(
            self,
            "Xác nhận bảng giá",
            thong_bao,
        )

        if xac_nhan != QMessageBox.StandardButton.Yes:
            return

        try:
            if dang_sua:
                self.service.sua_bang_gia(
                    self.nguoi_dung,
                    ma_loai,
                    dang_sua["ngay_cu"],
                    ngay,
                    gia,
                    mat_the,
                    dang_sua["gia_goc"],
                    dang_sua["phi_goc"],
                )

                QMessageBox.information(
                    self,
                    "Đã lưu",
                    "Đã cập nhật bảng giá sắp áp dụng.",
                )

            else:
                self.service.them_bang_gia(
                    self.nguoi_dung,
                    ma_loai,
                    ngay,
                    gia,
                    mat_the,
                )

                QMessageBox.information(
                    self,
                    "Đã lưu",
                    "Đã tạo bảng giá mới.",
                )

            self.lam_moi()

        except Exception as loi:
            QMessageBox.warning(
                self,
                "Không lưu được bảng giá",
                str(loi),
            )
            self.lam_moi()
