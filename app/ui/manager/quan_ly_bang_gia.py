
"""Màn hình quản lý bảng giá giữ xe."""

from datetime import timedelta

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtGui import QColor, QBrush
from PyQt6.QtWidgets import (
    QAbstractItemView, QDateEdit, QHeaderView, QDialog,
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


class ONhapGia(QSpinBox):
    """Khong thay doi gia khi cuon man hinh hoac bam phim len/xuong."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)

    def wheelEvent(self, event):
        event.ignore()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            event.ignore()
            return
        super().keyPressEvent(event)


class GiaoDienQuanLyBangGia(QWidget):
    """Nhap gia rieng cua tung loai xe trong cung mot lan luu."""

    def __init__(self, nguoi_dung, parent=None):
        super().__init__(parent)
        self.nguoi_dung = nguoi_dung
        self.service = QuanLyBangGiaService()
        self.du_lieu = {"hom_nay": None, "loai": [], "gia": []}
        self.nhom = {}
        self.cac_ngay = []
        self.cac_o_gia = {}
        self.phien_ban_dang_sua = None
        self.tao_giao_dien()
        self.lam_moi()

    def _bang(self, hang, cot, headers):
        b = QTableWidget(hang, cot)
        b.setHorizontalHeaderLabels(headers)
        b.verticalHeader().hide()
        b.verticalHeader().setDefaultSectionSize(36)
        b.horizontalHeader().setFixedHeight(32)
        b.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        b.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        b.setAlternatingRowColors(True)
        b.setStyleSheet("""
            QTableWidget {background: white; alternate-background-color: #F5F8FA;
                border: 1px solid #DCE6EB; gridline-color: #E2E8EB;}
            QHeaderView::section {background: #E8EDF1; color: #20354D;
                padding: 5px; font-weight: 600; border: 0;}
            QSpinBox {background: white; border: 1px solid #CCD6DC;
                border-radius: 4px; padding: 3px 6px; color: #20354D;}
            QTableWidget::item:selected {background: #D9EFF0; color: #20354D;}
        """)
        return b

    def tao_giao_dien(self):
        goc = QVBoxLayout(self)
        goc.setContentsMargins(0, 0, 0, 0)
        cuon = QScrollArea()
        self.cuon = cuon
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(QFrame.Shape.NoFrame)
        goc.addWidget(cuon)
        than = QWidget()
        cuon.setWidget(than)
        cot = QVBoxLayout(than)
        cot.setContentsMargins(18, 16, 18, 16)
        cot.setSpacing(10)

        hang = QHBoxLayout()
        tieu_de = QLabel("BẢNG GIÁ GIỮ XE")
        tieu_de.setStyleSheet("font-size: 21px; font-weight: 700; color: #20354D;")
        hang.addWidget(tieu_de)
        hang.addStretch()
        tai = QPushButton("Làm mới")
        dinh_dang_nut(tai)
        tai.clicked.connect(self.lam_moi)
        hang.addWidget(tai)
        cot.addLayout(hang)

        self.nhan_hieu_luc = QLabel()
        self.nhan_hieu_luc.setWordWrap(True)
        self.nhan_hieu_luc.setStyleSheet("background: #EAF8F9; border: 1px solid #CCE9EB; border-radius: 7px; padding: 9px; color: #20505B;")
        cot.addWidget(self.nhan_hieu_luc)

        self.bang_hien_hanh = self._bang(7, 1, ["Mức phí (VNĐ)"])
        self.bang_hien_hanh.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.bang_hien_hanh.setFixedHeight(32 + 7*36 + 4)
        cot.addWidget(self.bang_hien_hanh)

        self.nhan_nhap = QLabel("BẢNG GIÁ MỚI")
        self.nhan_nhap.setStyleSheet("font-weight: 700; color: #20354D;")
        cot.addWidget(self.nhan_nhap)
        self.bang_muc_gia = self._bang(7, 1, ["Mức phí (VNĐ)"])
        self.bang_muc_gia.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.bang_muc_gia.setFixedHeight(32 + 7*36 + 4)
        cot.addWidget(self.bang_muc_gia)

        hang = QHBoxLayout()
        self.nhan_ngay = QLabel("Ngày bắt đầu áp dụng:")
        hang.addWidget(self.nhan_ngay)
        self.o_ngay = QDateEdit()
        self.o_ngay.setCalendarPopup(True)
        self.o_ngay.setDisplayFormat("dd/MM/yyyy")
        self.o_ngay.setMinimumWidth(135)
        hang.addWidget(self.o_ngay)
        hang.addStretch()
        self.nut_luu = QPushButton("Lưu bảng giá")
        dinh_dang_nut(self.nut_luu, "chinh", 125)
        self.nut_luu.clicked.connect(self.luu_bang_gia)
        hang.addWidget(self.nut_luu)
        self.nut_huy = QPushButton("Hủy")
        dinh_dang_nut(self.nut_huy)
        self.nut_huy.clicked.connect(self.huy_chinh_sua)
        self.nut_huy.hide()
        hang.addWidget(self.nut_huy)
        cot.addLayout(hang)

        lich_su = QLabel("LỊCH SỬ BẢNG GIÁ")
        lich_su.setStyleSheet("font-size: 14px; font-weight: 700; color: #20354D;")
        cot.addWidget(lich_su)
        self.bang_lich_su = self._bang(0, 4, ["Ngày áp dụng", "Loại xe", "Tình trạng", "Thao tác"])
        self.bang_lich_su.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.bang_lich_su.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.bang_lich_su.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.bang_lich_su.verticalHeader().setDefaultSectionSize(43)
        self.bang_lich_su.setMinimumHeight(190)
        cot.addWidget(self.bang_lich_su, 1)

    def showEvent(self, event):
        super().showEvent(event)
        self.lam_moi()

    def _ten(self, loai):
        return next((x["TenLoai"] for x in self.du_lieu["loai"] if x["MaLoai"] == loai), str(loai))

    def _gia(self, ngay, loai):
        m = self.nhom.get(ngay, {}).get(loai)
        if not m:
            return None
        return ([m["gia"].get(b) for b in CAC_BAC_PHUT],
                next(iter(m["phi"])) if len(m["phi"]) == 1 else None)

    @staticmethod
    def _du(gia):
        return gia is not None and all(x is not None for x in gia[0]) and gia[1] is not None

    def _ngay_hien_hanh(self, loai):
        return next((d for d in self.cac_ngay if d <= self.du_lieu["hom_nay"] and loai in self.nhom[d]), None)

    def lam_moi(self):
        try:
            self.du_lieu = self.service.lay_du_lieu(self.nguoi_dung)
            self.nhom = {}
            for d in self.du_lieu["gia"]:
                m = self.nhom.setdefault(d["NgayApDung"], {}).setdefault(d["MaLoai"], {"gia": {}, "phi": set()})
                m["gia"][int(d["SoPhutToiDa"])] = int(d["DonGia"])
                m["phi"].add(int(d["PhiMatThe"]))
            self.cac_ngay = sorted(self.nhom, reverse=True)
            self.phien_ban_dang_sua = None
            self.hien_thi()
        except Exception as exc:
            self.nut_luu.setEnabled(False)
            QMessageBox.critical(self, "Không tải được bảng giá", str(exc))

    def hien_thi(self):
        loai = self.du_lieu["loai"]
        labels = ["Mức phí (VNĐ)"] + [x["TenLoai"] for x in loai]
        for b in (self.bang_hien_hanh, self.bang_muc_gia):
            b.clearContents()
            b.setColumnCount(len(labels))
            b.setHorizontalHeaderLabels(labels)
            for i, ten in enumerate((*NHAN_BAC, "Phí mất thẻ")):
                b.setItem(i, 0, o_bang(ten))
        hien_hanh = []
        self.cac_o_gia = {}
        for j, l in enumerate(loai, 1):
            ma = l["MaLoai"]
            ngay = self._ngay_hien_hanh(ma)
            hien_hanh.append(f'{l["TenLoai"]}: {ngay:%d/%m/%Y}' if ngay else f'{l["TenLoai"]}: chưa có giá')
            g = self._gia(ngay, ma)
            ds = g[0] + [g[1]] if g else [None]*7
            for i, v in enumerate(ds):
                self.bang_hien_hanh.setItem(i, j, o_bang(tien(v), True))
            gan_nhat = next((d for d in self.cac_ngay if ma in self.nhom[d]), None)
            mau = self._gia(gan_nhat, ma)
            ds = mau[0] + [mau[1]] if mau else [None]*7
            self.cac_o_gia[ma] = []
            for i, v in enumerate(ds):
                o = ONhapGia()
                o.setRange(0, 999_999_999)
                o.setSingleStep(1000)
                o.setGroupSeparatorShown(True)
                o.setAlignment(Qt.AlignmentFlag.AlignRight)
                o.setKeyboardTracking(False)
                o.setValue(v if v is not None else 0)
                self.bang_muc_gia.setCellWidget(i, j, o)
                self.cac_o_gia[ma].append(o)
        self.nhan_hieu_luc.setText("BẢNG GIÁ HIỆN HÀNH  |  " + "  ·  ".join(hien_hanh))
        self.nhan_nhap.setText("BẢNG GIÁ MỚI (nhập giá riêng cho từng loại xe)")
        self.nut_luu.setText("Lưu bảng giá")
        self.nut_luu.setEnabled(bool(loai))
        self.nut_huy.hide()
        self.nhan_ngay.setText("Ngày bắt đầu áp dụng:")
        ngay = self.du_lieu["hom_nay"] + timedelta(days=1)
        if self.cac_ngay:
            ngay = max(ngay, self.cac_ngay[0] + timedelta(days=1))
        q = QDate(ngay.year, ngay.month, ngay.day)
        self.o_ngay.setMinimumDate(q)
        self.o_ngay.setDate(q)
        self._ve_lich_su()

    def _ve_lich_su(self):
        b = self.bang_lich_su
        b.setRowCount(len(self.cac_ngay))
        hom_nay = self.du_lieu["hom_nay"]
        for i, ngay in enumerate(self.cac_ngay):
            ds = self.nhom[ngay]
            ten = ", ".join(self._ten(ma) for ma in ds)
            if ngay > hom_nay:
                trang_thai, mau = "Sắp áp dụng", "#1D4ED8"
            else:
                dem = sum(self._ngay_hien_hanh(ma) == ngay for ma in ds)
                if dem == len(ds):
                    trang_thai, mau = "Đang áp dụng", "#166534"
                elif dem:
                    trang_thai, mau = "Áp dụng một phần", "#166534"
                else:
                    trang_thai, mau = "Đã hết hiệu lực", "#64748B"
            b.setItem(i, 0, o_bang(ngay.strftime("%d/%m/%Y")))
            o = o_bang(ten)
            o.setToolTip(ten)
            b.setItem(i, 1, o)
            o = o_bang(trang_thai)
            o.setForeground(QBrush(QColor(mau)))
            b.setItem(i, 2, o)
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(4, 2, 4, 2)
            h.setSpacing(4)
            xem = QPushButton("Chi tiết")
            dinh_dang_nut(xem, "phu", 74)
            xem.clicked.connect(lambda checked=False, d=ngay: self.xem_chi_tiet(d))
            h.addWidget(xem)
            if ngay > hom_nay:
                sua = QPushButton("Chỉnh sửa")
                dinh_dang_nut(sua, "phu", 85)
                sua.clicked.connect(lambda checked=False, d=ngay: self.bat_dau_chinh_sua(d))
                h.addWidget(sua)
                xoa = QPushButton("Xóa")
                dinh_dang_nut(xoa, "nguy_hiem", 60)
                xoa.clicked.connect(lambda checked=False, d=ngay: self.xoa_phien_ban(d))
                h.addWidget(xoa)
            b.setCellWidget(i, 3, w)

    def xem_chi_tiet(self, ngay):
        ds = self.nhom[ngay]
        dlg = QDialog(self)
        dlg.setWindowTitle("Bảng giá áp dụng từ " + ngay.strftime("%d/%m/%Y"))
        dlg.resize(850, 390)
        cot = QVBoxLayout(dlg)
        b = self._bang(7, len(ds)+1, ["Mức phí (VNĐ)"] + [self._ten(ma) for ma in ds])
        for i, ten in enumerate((*NHAN_BAC, "Phí mất thẻ")):
            b.setItem(i, 0, o_bang(ten))
        for j, ma in enumerate(ds, 1):
            g = self._gia(ngay, ma)
            for i, v in enumerate(g[0]+[g[1]]):
                b.setItem(i, j, o_bang(tien(v), True))
        cot.addWidget(b)
        dong = QPushButton("Đóng")
        dinh_dang_nut(dong)
        dong.clicked.connect(dlg.accept)
        cot.addWidget(dong)
        dlg.exec()

    def _gia_goc(self, ngay):
        goc = {ma: self._gia(ngay, ma) for ma in self.nhom[ngay]}
        if not all(self._du(g) for g in goc.values()):
            raise ValueError("Bảng giá không đủ sáu bậc hoặc phí mất thẻ không đồng nhất.")
        return goc

    def bat_dau_chinh_sua(self, ngay):
        if ngay <= self.du_lieu["hom_nay"]:
            return
        try:
            goc = self._gia_goc(ngay)
            if not set(goc) <= set(self.cac_o_gia):
                raise ValueError("Có loại xe không còn trong danh mục.")
            self.phien_ban_dang_sua = (ngay, goc)
            for ma, ds in self.cac_o_gia.items():
                for o in ds:
                    o.setEnabled(ma in goc)
                if ma in goc:
                    for o, v in zip(ds, goc[ma][0]+[goc[ma][1]]):
                        o.setValue(v)
            mai = self.du_lieu["hom_nay"] + timedelta(days=1)
            self.o_ngay.setMinimumDate(QDate(mai.year, mai.month, mai.day))
            self.o_ngay.setDate(QDate(ngay.year, ngay.month, ngay.day))
            self.nhan_nhap.setText("CHỈNH SỬA BẢNG GIÁ " + ngay.strftime("%d/%m/%Y"))
            self.nhan_ngay.setText("Ngày áp dụng:")
            self.nut_luu.setText("Lưu thay đổi")
            self.nut_huy.show()
            self.bang_muc_gia.setFocus()
            self.cuon.ensureWidgetVisible(self.bang_muc_gia)
        except Exception as e:
            QMessageBox.warning(self, "Không sửa được", str(e))

    def huy_chinh_sua(self):
        self.phien_ban_dang_sua = None
        self.hien_thi()

    def xoa_phien_ban(self, ngay):
        if ngay <= self.du_lieu["hom_nay"]:
            return
        try:
            goc = self._gia_goc(ngay)
            ten = ", ".join(self._ten(ma) for ma in goc)
            if QMessageBox.question(self, "Xóa bảng giá chưa áp dụng",
                f"Xóa bảng giá ngày {ngay:%d/%m/%Y} của {ten}?\nCác bảng giá đã áp dụng không bị thay đổi.") != QMessageBox.StandardButton.Yes:
                return
            self.service.xoa_bang_gia_chung(self.nguoi_dung, ngay, goc)
            self.lam_moi()
            QMessageBox.information(self, "Thành công", "Đã xóa bảng giá chưa áp dụng.")
        except Exception as e:
            QMessageBox.warning(self, "Không xóa được", str(e))

    def luu_bang_gia(self):
        ngay = self.o_ngay.date().toPyDate()
        sua = self.phien_ban_dang_sua
        keys = sua[1] if sua else self.cac_o_gia
        bang = {ma: ([o.value() for o in self.cac_o_gia[ma][:6]], self.cac_o_gia[ma][6].value()) for ma in keys}
        if not bang:
            return
        try:
            for ma, (gia, phi) in bang.items():
                try:
                    self.service._du_lieu_gia(gia, phi)
                except Exception as e:
                    raise ValueError(f"{self._ten(ma)}: {e}") from e
            ten = ", ".join(self._ten(ma) for ma in bang)
            if QMessageBox.question(self, "Xác nhận bảng giá",
                f"{'Cập nhật' if sua else 'Tạo'} bảng giá cho {ten}?\nNgày áp dụng: {ngay:%d/%m/%Y}") != QMessageBox.StandardButton.Yes:
                return
            if sua:
                self.service.sua_bang_gia_chung(self.nguoi_dung, sua[0], ngay, bang, sua[1])
            else:
                self.service.them_bang_gia_chung(self.nguoi_dung, ngay, bang)
            self.lam_moi()
            QMessageBox.information(self, "Thành công", f"Đã lưu bảng giá cho {len(bang)} loại xe.")
        except Exception as e:
            QMessageBox.warning(self, "Không lưu được bảng giá", str(e))
