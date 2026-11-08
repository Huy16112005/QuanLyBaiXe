"""Quản lý tra cứu lượt gửi và thanh toán, chỉ xem (không thu tiền)."""

import csv
from datetime import datetime
from decimal import Decimal

from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDateEdit, QDialog, QFileDialog,
    QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    QAbstractItemView,
)

from app.services.tra_cuu_luot_gui import TraCuuLuotGuiService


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


class HopThoaiLichSuLuotGui(QDialog):
    def __init__(self, luot, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Chi tiết lượt gửi & thanh toán")
        self.resize(720, 600)

        cot = QVBoxLayout(self)
        cot.setContentsMargins(18, 18, 18, 18)
        tieu_de = QLabel("CHI TIẾT LƯỢT GỬI · " + str(luot.get("BienSoVao") or "—"))
        tieu_de.setTextFormat(Qt.TextFormat.PlainText)
        tieu_de.setStyleSheet("font-size: 19px; font-weight: 700; color: #17475A;")
        cot.addWidget(tieu_de)

        cuon = QScrollArea()
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(QFrame.Shape.NoFrame)
        noi_dung = QWidget()
        form = QFormLayout(noi_dung)
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        ma_phieu = luot.get("MaPhieu")
        phi_mat_the = luot.get("PhiMatThe") or 0
        so_tien = luot.get("SoTien")
        phi_gui = Decimal(str(so_tien)) - Decimal(str(phi_mat_the)) if so_tien is not None else None

        cac_truong = [
            ("Mã lượt gửi", luot.get("MaLuot")),
            ("Biển số vào", luot.get("BienSoVao")),
            ("Biển số ra", luot.get("BienSoRa")),
            ("Loại xe", luot.get("TenLoai") or luot.get("MaLoai")),
            ("Mã thẻ RFID", luot.get("MaRFID") or luot.get("MaThe")),
            ("Chỗ đậu", luot.get("MaCho")),
            ("Khu vực", luot.get("TenKhu")),
            ("Giờ vào", hien_ngay(luot.get("GioVao"))),
            ("Giờ ra", hien_ngay(luot.get("GioRa"))),
            ("Thời gian gửi", hien_thoi_luong(luot.get("GioVao"), luot.get("GioRa"))),
            ("Trạng thái", "Đang gửi" if luot.get("TrangThai") == "DangGui" else "Đã ra"),
            ("Nhân viên nhận xe", luot.get("NhanVienVao")),
            ("Biên bản mất thẻ", luot.get("MaBBMT") or "Không có"),
            ("Mã phiếu thanh toán", ma_phieu or "Chưa có"),
            ("Thời gian thanh toán", hien_ngay(luot.get("GioThanhToan"))),
            ("Nhân viên thu tiền", luot.get("NhanVienThu")),
            ("Kết quả đối chiếu", luot.get("KetQuaDoiChieu")),
            ("Phí gửi xe", hien_tien(phi_gui)),
            ("Phí mất thẻ", hien_tien(phi_mat_the) if ma_phieu else "—"),
            ("Tổng tiền đã thu", hien_tien(so_tien)),
        ]
        for ten, gia_tri in cac_truong:
            nhan = QLabel(ten + ":")
            nhan.setStyleSheet("font-weight: 600; color: #52667B;")
            gia_tri = QLabel(str(gia_tri) if gia_tri is not None else "—")
            gia_tri.setTextFormat(Qt.TextFormat.PlainText)
            gia_tri.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            gia_tri.setWordWrap(True)
            form.addRow(nhan, gia_tri)

        cuon.setWidget(noi_dung)
        cot.addWidget(cuon)
        nut_dong = QPushButton("Đóng")
        nut_dong.clicked.connect(self.accept)
        cot.addWidget(nut_dong, alignment=Qt.AlignmentFlag.AlignRight)


class GiaoDienLuotGuiThanhToan(QWidget):
    def __init__(self, nguoi_dung, parent=None):
        super().__init__(parent)
        self.nguoi_dung = nguoi_dung
        self.dich_vu = TraCuuLuotGuiService()
        self.du_lieu = []
        self.tao_giao_dien()
        self.tai_du_lieu()

    def tao_giao_dien(self):
        cot = QVBoxLayout(self)
        cot.setContentsMargins(15, 15, 15, 15)
        cot.setSpacing(12)

        tieu_de = QLabel("LƯỢT GỬI & THANH TOÁN")
        tieu_de.setStyleSheet("font-size: 21px; font-weight: 700; color: #20354D;")
        cot.addWidget(tieu_de)
        mo_ta = QLabel("Tra cứu lịch sử xe vào/ra và phiếu thanh toán. Chỉ xem, không thu tiền tại đây.")
        mo_ta.setStyleSheet("color: #6A7C8E;")
        mo_ta.setWordWrap(True)
        cot.addWidget(mo_ta)

        hang_tim = QHBoxLayout()
        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText("Tìm biển số, mã lượt gửi hoặc mã phiếu...")
        self.o_tim.setClearButtonEnabled(True)
        self.o_tim.returnPressed.connect(self.tai_du_lieu)
        hang_tim.addWidget(self.o_tim, 1)
        self.nut_tim = QPushButton("Tra cứu")
        self.nut_tim.clicked.connect(self.tai_du_lieu)
        hang_tim.addWidget(self.nut_tim)
        cot.addLayout(hang_tim)

        hang_loc = QHBoxLayout()
        self.o_trang_thai = QComboBox()
        for ten, ma in [("Tất cả lượt gửi", ""), ("Đang gửi", "DangGui"), ("Đã ra", "DaRa")]:
            self.o_trang_thai.addItem(ten, ma)
        self.o_thanh_toan = QComboBox()
        for ten, ma in [("Tất cả thanh toán", ""), ("Đã thanh toán", "da_thu"), ("Chưa có phiếu", "chua_co_phieu")]:
            self.o_thanh_toan.addItem(ten, ma)
        self.o_loai_xe = QComboBox()
        for ten, ma in [("Tất cả xe", ""), ("Xe máy", "LX01"), ("Xe khách/buýt", "LX02"),
                        ("Xe tải", "LX03"), ("Xe container", "LX04")]:
            self.o_loai_xe.addItem(ten, ma)
        for o in (self.o_trang_thai, self.o_thanh_toan, self.o_loai_xe):
            hang_loc.addWidget(o, 1)
            o.currentIndexChanged.connect(self.tai_du_lieu)
        cot.addLayout(hang_loc)

        hang_ngay = QHBoxLayout()
        self.chon_ngay = QCheckBox("Lọc theo ngày vào")
        self.chon_ngay.toggled.connect(self.bat_tat_ngay)
        hang_ngay.addWidget(self.chon_ngay)
        self.tu_ngay = QDateEdit()
        self.tu_ngay.setCalendarPopup(True)
        self.tu_ngay.setDisplayFormat("dd/MM/yyyy")
        self.tu_ngay.setDate(QDate.currentDate().addDays(-30))
        self.den_ngay = QDateEdit()
        self.den_ngay.setCalendarPopup(True)
        self.den_ngay.setDisplayFormat("dd/MM/yyyy")
        self.den_ngay.setDate(QDate.currentDate())
        hang_ngay.addWidget(QLabel("Từ"))
        hang_ngay.addWidget(self.tu_ngay)
        hang_ngay.addWidget(QLabel("đến"))
        hang_ngay.addWidget(self.den_ngay)
        self.tu_ngay.setEnabled(False)
        self.den_ngay.setEnabled(False)
        hang_ngay.addStretch()
        self.nut_lam_moi = QPushButton("Làm mới")
        self.nut_lam_moi.clicked.connect(self.tai_du_lieu)
        hang_ngay.addWidget(self.nut_lam_moi)
        cot.addLayout(hang_ngay)

        self.nhan_thong_ke = QLabel("Đang tải dữ liệu...")
        self.nhan_thong_ke.setWordWrap(True)
        self.nhan_thong_ke.setStyleSheet("color: #16677A; font-weight: 600; padding: 10px; background: #E9F7F8; border-radius: 8px;")
        cot.addWidget(self.nhan_thong_ke)

        self.bang = QTableWidget(0, 8)
        self.bang.setHorizontalHeaderLabels([
            "Biển số", "Loại xe", "Giờ vào", "Giờ ra",
            "Khu vực / Chỗ", "Trạng thái", "Thanh toán", "Số tiền",
        ])
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setAlternatingRowColors(True)
        self.bang.setWordWrap(False)
        self.bang.verticalHeader().setVisible(False)
        self.bang.verticalHeader().setDefaultSectionSize(38)
        self.bang.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.bang.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.bang.cellDoubleClicked.connect(self.mo_chi_tiet)
        cot.addWidget(self.bang, 1)

        hang_duoi = QHBoxLayout()
        self.nhan_gioi_han = QLabel("Nhấp đúp một dòng để xem chi tiết.")
        self.nhan_gioi_han.setStyleSheet("color: #728295;")
        hang_duoi.addWidget(self.nhan_gioi_han, 1)
        self.nut_xuat = QPushButton("Xuất CSV")
        self.nut_xuat.clicked.connect(self.xuat_csv)
        hang_duoi.addWidget(self.nut_xuat)
        self.nut_chi_tiet = QPushButton("Xem chi tiết")
        self.nut_chi_tiet.clicked.connect(self.mo_chi_tiet)
        hang_duoi.addWidget(self.nut_chi_tiet)
        cot.addLayout(hang_duoi)

    def bat_tat_ngay(self, bat):
        self.tu_ngay.setEnabled(bat)
        self.den_ngay.setEnabled(bat)
        self.tai_du_lieu()

    def tai_du_lieu(self, *_):
        try:
            tu = self.tu_ngay.date().toPyDate() if self.chon_ngay.isChecked() else None
            den = self.den_ngay.date().toPyDate() if self.chon_ngay.isChecked() else None
            self.du_lieu = self.dich_vu.tim_kiem(
                self.nguoi_dung,
                tu_khoa=self.o_tim.text(),
                trang_thai=self.o_trang_thai.currentData() or "",
                thanh_toan=self.o_thanh_toan.currentData() or "",
                ma_loai=self.o_loai_xe.currentData() or "",
                tu_ngay=tu, den_ngay=den,
            )
        except Exception as loi:
            QMessageBox.warning(self, "Không tra cứu được", str(loi))
            return
        self.hien_thi_du_lieu()

    def hien_thi_du_lieu(self):
        self.bang.setRowCount(0)
        for i, dong in enumerate(self.du_lieu):
            self.bang.insertRow(i)
            da_thu = bool(dong.get("MaPhieu"))
            trang_thai = "Đang gửi" if dong.get("TrangThai") == "DangGui" else "Đã ra"
            ttoan = "Đã thanh toán" if da_thu else "Chưa có phiếu"
            cot = [
                dong.get("BienSoVao") or "—",
                dong.get("TenLoai") or dong.get("MaLoai") or "—",
                hien_ngay(dong.get("GioVao")),
                hien_ngay(dong.get("GioRa")),
                " / ".join(filter(None, [dong.get("TenKhu"), dong.get("MaCho")])) or "—",
                trang_thai, ttoan, hien_tien(dong.get("SoTien")),
            ]
            for j, gia_tri in enumerate(cot):
                muc = QTableWidgetItem(str(gia_tri))
                if j == 7:
                    muc.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if j == 5:
                    muc.setForeground(QColor("#08756E" if trang_thai == "Đã ra" else "#B86A0B"))
                if j == 6 and da_thu:
                    muc.setForeground(QColor("#08756E"))
                self.bang.setItem(i, j, muc)

        dang_gui = sum(1 for d in self.du_lieu if d.get("TrangThai") == "DangGui")
        da_ra = sum(1 for d in self.du_lieu if d.get("TrangThai") == "DaRa")
        da_thu = sum(1 for d in self.du_lieu if d.get("MaPhieu"))
        tong_tien = sum((Decimal(str(d.get("SoTien") or 0)) for d in self.du_lieu), Decimal("0"))
        self.nhan_thong_ke.setText(
            f"Đang hiển thị {len(self.du_lieu)} lượt   |   "
            f"Đang gửi: {dang_gui}   |   Đã ra: {da_ra}   |   "
            f"Có phiếu: {da_thu}   |   Tổng đã thu: {hien_tien(tong_tien)}"
        )
        self.nhan_gioi_han.setText(
            f"Chỉ hiển thị tối đa {self.dich_vu.GIOI_HAN} lượt mới nhất theo bộ lọc. "
            "Nhấp đúp dòng để xem chi tiết."
        )
        self.nut_xuat.setEnabled(bool(self.du_lieu))
        self.nut_chi_tiet.setEnabled(bool(self.du_lieu))

    def mo_chi_tiet(self, *_):
        hang = self.bang.currentRow()
        if hang < 0 or hang >= len(self.du_lieu):
            QMessageBox.information(self, "Chọn lượt gửi", "Vui lòng chọn một dòng để xem chi tiết.")
            return
        HopThoaiLichSuLuotGui(self.du_lieu[hang], self).exec()

    def showEvent(self, event):
        super().showEvent(event)
        # Cập nhật khi chuyển từ trang khác về lịch sử lượt gửi.
        self.tai_du_lieu()

    def xuat_csv(self):
        if not self.du_lieu:
            return
        duong_dan, _ = QFileDialog.getSaveFileName(
            self, "Xuất lịch sử lượt gửi", "lich_su_luot_gui.csv", "CSV (*.csv)"
        )
        if not duong_dan:
            return
        if not duong_dan.lower().endswith(".csv"):
            duong_dan += ".csv"
        try:
            with open(duong_dan, "w", encoding="utf-8-sig", newline="") as tep:
                writer = csv.writer(tep)
                writer.writerow(["Mã lượt", "Biển số vào", "Loại xe", "Chỗ đậu", "Khu vực",
                                 "Giờ vào", "Giờ ra", "Trạng thái", "Mã phiếu", "Phí mất thẻ", "Số tiền"])
                for d in self.du_lieu:
                    def an_toan(v):
                        s = str(v) if v is not None else ""
                        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s
                    writer.writerow([an_toan(d.get("MaLuot")), an_toan(d.get("BienSoVao")),
                                     an_toan(d.get("TenLoai") or d.get("MaLoai")), an_toan(d.get("MaCho")),
                                     an_toan(d.get("TenKhu")), hien_ngay(d.get("GioVao")),
                                     hien_ngay(d.get("GioRa")), an_toan(d.get("TrangThai")),
                                     an_toan(d.get("MaPhieu")), d.get("PhiMatThe") or 0,
                                     d.get("SoTien") or 0])
            QMessageBox.information(self, "Đã xuất", f"Đã lưu danh sách đang hiển thị vào:\n{duong_dan}")
        except OSError as loi:
            QMessageBox.warning(self, "Lỗi xuất CSV", str(loi))
