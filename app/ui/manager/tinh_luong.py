"""Man hinh theo doi cham cong va tong luong du kien (chi doc)."""
from datetime import date

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSpinBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QTabWidget, QAbstractItemView,
)

from app.services.tinh_luong import DichVuTinhLuong


def _tien(so):
    return f"{so:,.0f} đ".replace(",", ".")


def _ngay_gio(gia_tri):
    return gia_tri.strftime("%d/%m/%Y %H:%M") if gia_tri else "—"


class GiaoDienTinhLuong(QWidget):
    def __init__(self, nguoi_dung):
        super().__init__()
        self.dich_vu = DichVuTinhLuong(nguoi_dung)
        cot = QVBoxLayout(self)
        cot.setContentsMargins(16, 18, 16, 18)
        cot.setSpacing(12)

        tieu_de = QLabel("CHẤM CÔNG & TÍNH LƯƠNG")
        tieu_de.setStyleSheet("font-size: 22px; font-weight: 700; color: #20354D")
        cot.addWidget(tieu_de)

        mo_ta = QLabel(
            "Thống kê từ PHAN_CONG và DON_GIA_CA. "
            "Chỉ những ca đánh dấu đủ ca, có giờ đăng nhập/đăng xuất hợp lệ "
            "mới được tính vào lương dự kiến. Chưa ghi vào BANG_LUONG."
        )
        mo_ta.setWordWrap(True)
        cot.addWidget(mo_ta)

        hang = QHBoxLayout()
        hang.addWidget(QLabel("Tháng"))
        self.thang = QSpinBox()
        self.thang.setRange(1, 12)
        self.thang.setValue(date.today().month)
        hang.addWidget(self.thang)
        hang.addWidget(QLabel("Năm"))
        self.nam = QSpinBox()
        self.nam.setRange(2020, 2200)
        self.nam.setValue(date.today().year)
        hang.addWidget(self.nam)
        nut = QPushButton("Tra cứu")
        nut.clicked.connect(self.tai_du_lieu)
        hang.addWidget(nut)
        hang.addStretch()
        cot.addLayout(hang)

        self.tong_quan = QLabel("")
        self.tong_quan.setWordWrap(True)
        cot.addWidget(self.tong_quan)

        self.tabs = QTabWidget()
        cot.addWidget(self.tabs, 1)
        self.bang_luong = QTableWidget(0, 6)
        self.bang_luong.setHorizontalHeaderLabels([
            "Mã NV", "Họ tên", "Ca ngày", "Ca đêm",
            "Ca chưa đủ", "Lương dự kiến",
        ])
        self.bang_cham_cong = QTableWidget(0, 9)
        self.bang_cham_cong.setHorizontalHeaderLabels([
            "Ngày", "Nhân viên", "Ca", "Vị trí", "Giờ đăng nhập",
            "Giờ đăng xuất", "Đủ ca", "Đơn giá", "Tiền tính",
        ])
        for bang in (self.bang_luong, self.bang_cham_cong):
            bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            bang.horizontalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.ResizeToContents
            )
            bang.horizontalHeader().setStretchLastSection(True)
        self.tabs.addTab(self.bang_luong, "Tổng hợp theo nhân viên")
        self.tabs.addTab(self.bang_cham_cong, "Chi tiết phân công")
        self.tai_du_lieu()

    @staticmethod
    def _them_dong(bang, gia_tri):
        vi_tri = bang.rowCount()
        bang.insertRow(vi_tri)
        for i, gia_tri_cot in enumerate(gia_tri):
            bang.setItem(vi_tri, i, QTableWidgetItem(str(gia_tri_cot)))

    def tai_du_lieu(self):
        try:
            du_lieu = self.dich_vu.thong_ke_thang(
                self.nam.value(), self.thang.value()
            )
        except Exception as exc:
            QMessageBox.warning(self, "Không thể tải chấm công", str(exc))
            return

        self.bang_luong.setRowCount(0)
        self.bang_cham_cong.setRowCount(0)
        for nv in du_lieu["nhan_vien"]:
            self._them_dong(self.bang_luong, [
                nv["MaNV"], nv["HoTen"], nv["SoCaNgay"],
                nv["SoCaDem"], nv["SoCaChuaDu"],
                _tien(nv["TongLuongDuKien"]),
            ])
        for pc in du_lieu["phan_cong"]:
            self._them_dong(self.bang_cham_cong, [
                pc["Ngay"].strftime("%d/%m/%Y"),
                pc["HoTen"],
                pc["TenCa"],
                pc["TenViTri"] or pc["MaViTri"],
                _ngay_gio(pc["GioDangNhap"]),
                _ngay_gio(pc["GioDangXuat"]),
                "Có" if pc["DuCa"] else "Chưa",
                _tien(pc["DonGiaCa"]) if pc["DonGiaCa"] is not None else "Chưa có giá",
                _tien(pc["TienCa"]),
            ])
        self.tong_quan.setText(
            f"{len(du_lieu['phan_cong'])} phân công | "
            f"{len(du_lieu['nhan_vien'])} nhân viên | "
            f"Lương dự kiến: "
            f"{_tien(sum(nv['TongLuongDuKien'] for nv in du_lieu['nhan_vien']))}"
        )
