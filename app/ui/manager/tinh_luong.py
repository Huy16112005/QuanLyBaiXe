"""Man hinh duyet cong, xem va luu bang luong thang tam tinh."""
from datetime import date, datetime, timedelta
from PyQt6.QtCore import QDate, QDateTime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSpinBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QTabWidget, QAbstractItemView, QDialog, QDialogButtonBox,
    QFormLayout, QDateEdit, QDateTimeEdit, QCheckBox, QComboBox,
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

        self.nut_luu = QPushButton("Lưu / cập nhật bảng lương tạm tính")
        self.nut_luu.clicked.connect(self.mo_luu_bang_luong)
        cot.addWidget(self.nut_luu)

        self.tong_quan = QLabel("")
        self.tong_quan.setWordWrap(True)
        cot.addWidget(self.tong_quan)

        self.tabs = QTabWidget()
        cot.addWidget(self.tabs, 1)
        self.bang_luong = QTableWidget(0, 6)
        self.bang_luong.setHorizontalHeaderLabels([
            "Mã NV", "Họ tên", "Ca ngày (đủ/tổng)",
            "Ca đêm (đủ/tổng)", "Ca chưa tính", "Lương dự kiến",
        ])
        self.bang_cham_cong = QTableWidget(0, 9)
        self.bang_cham_cong.setHorizontalHeaderLabels([
            "Ngày", "Nhân viên", "Ca", "Vị trí", "Giờ đăng nhập",
            "Giờ đăng xuất", "Đủ ca", "Đơn giá", "Tiền tính",
        ])
        self.bang_cham_cong.setToolTip(
            "Nhấp đúp vào một dòng để xem và xác nhận công."
        )
        self.bang_cham_cong.cellDoubleClicked.connect(
            lambda hang, _cot: self.mo_xac_nhan(hang)
        )
        for bang in (self.bang_luong, self.bang_cham_cong):
            bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            bang.horizontalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.ResizeToContents
            )
            bang.horizontalHeader().setStretchLastSection(True)
        self.tabs.addTab(self.bang_luong, "Tổng hợp theo nhân viên")

        # Bo loc chi dat trong tab Chi tiet phan cong.
        # Hai tab tong hop / bang luong van xem theo thang o phia tren.
        self.trang_cham_cong = QWidget()
        cot_cham_cong = QVBoxLayout(self.trang_cham_cong)
        cot_cham_cong.setContentsMargins(6, 8, 6, 6)
        hang_loc = QHBoxLayout()
        hang_loc.addWidget(QLabel("Hiển thị"))
        self.kieu_loc = QComboBox()
        self.kieu_loc.addItem("Theo ngày", "ngay")
        self.kieu_loc.addItem("Theo tuần", "tuan")
        self.kieu_loc.addItem("Cả tháng", "thang")
        self.kieu_loc.setCurrentIndex(1)
        hang_loc.addWidget(self.kieu_loc)

        hang_loc.addWidget(QLabel("Ngày / tuần"))
        self.ngay_loc = QDateEdit()
        self.ngay_loc.setCalendarPopup(True)
        self.ngay_loc.setDisplayFormat("dd/MM/yyyy")
        self.ngay_loc.setDate(QDate.currentDate())
        hang_loc.addWidget(self.ngay_loc)

        hang_loc.addWidget(QLabel("Trạng thái"))
        self.trang_thai_loc = QComboBox()
        self.trang_thai_loc.addItem("Chờ xác nhận", "cho")
        self.trang_thai_loc.addItem("Đã xác nhận", "da")
        self.trang_thai_loc.addItem("Tất cả", "tat_ca")
        hang_loc.addWidget(self.trang_thai_loc)
        hang_loc.addStretch()
        cot_cham_cong.addLayout(hang_loc)

        self.ghi_chu_loc = QLabel("")
        cot_cham_cong.addWidget(self.ghi_chu_loc)
        cot_cham_cong.addWidget(self.bang_cham_cong, 1)
        self.tabs.addTab(self.trang_cham_cong, "Chi tiết phân công")

        self.toan_bo_phan_cong = []
        self.du_lieu_cham_cong = []
        self.kieu_loc.currentIndexChanged.connect(self.ap_dung_loc_cham_cong)
        self.ngay_loc.dateChanged.connect(self.ap_dung_loc_cham_cong)
        self.trang_thai_loc.currentIndexChanged.connect(self.ap_dung_loc_cham_cong)

        self.bang_da_luu = QTableWidget(0, 6)
        self.bang_da_luu.setHorizontalHeaderLabels([
            "Mã bảng lương", "Mã NV", "Họ tên",
            "Tháng", "Số ca ngày/đêm", "Tổng lương",
        ])
        self.bang_da_luu.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.bang_da_luu.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self.bang_da_luu.horizontalHeader().setStretchLastSection(True)
        self.tabs.addTab(self.bang_da_luu, "Bảng lương đã lưu")
        self.tai_du_lieu()

    def mo_luu_bang_luong(self):
        thang, nam = self.thang.value(), self.nam.value()
        tra_loi = QMessageBox.question(
            self, "Lưu bảng lương tạm tính",
            f"Lưu/cập nhật bảng lương tháng {thang:02d}/{nam} "
            "từ các ca đã được xác nhận đủ?\n\n"
            "Nếu đã lưu trước đó, số ca và số tiền của tháng này "
            "sẽ được tính lại; mã bảng lương được giữ nguyên.\n"
            "Đây chưa phải chốt lương cuối tháng.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if tra_loi != QMessageBox.StandardButton.Yes:
            return
        try:
            ket_qua = self.dich_vu.luu_bang_luong_thang(nam, thang)
        except Exception as exc:
            QMessageBox.warning(self, "Không lưu được bảng lương", str(exc))
            return

        self.tai_du_lieu()
        self.tabs.setCurrentWidget(self.bang_da_luu)
        QMessageBox.information(
            self, "Đã lưu bảng lương tạm tính",
            f"Tháng {ket_qua['thang']}\n"
            f"Thêm mới: {ket_qua['so_them']} nhân viên\n"
            f"Cập nhật: {ket_qua['so_cap_nhat']} nhân viên.",
        )

    def mo_xac_nhan(self, hang=None):
        if hang is None:
            hang = self.bang_cham_cong.currentRow()
        if hang < 0 or hang >= len(self.du_lieu_cham_cong):
            QMessageBox.information(
                self, "Chưa chọn ca", "Chọn một dòng trong tab Chi tiết phân công."
            )
            self.tabs.setCurrentWidget(self.trang_cham_cong)
            return

        pc = self.du_lieu_cham_cong[hang]
        bat_dau = datetime.combine(pc["Ngay"], pc["GioBatDau"])
        ket_thuc = datetime.combine(pc["Ngay"], pc["GioKetThuc"])
        if ket_thuc <= bat_dau:
            ket_thuc += timedelta(days=1)

        dialog = QDialog(self)
        dialog.setWindowTitle(
            f"Xác nhận công - {pc['HoTen']} - {pc['TenCa']}"
        )
        form = QFormLayout(dialog)
        form.addRow("Ngày phân công", QLabel(pc["Ngay"].strftime("%d/%m/%Y")))
        form.addRow("Vị trí", QLabel(pc["TenViTri"] or pc["MaViTri"]))

        vao = QDateTimeEdit(dialog)
        vao.setCalendarPopup(True)
        vao.setDisplayFormat("dd/MM/yyyy HH:mm")
        vao.setDateTime(QDateTime(pc["GioDangNhap"] or bat_dau))

        ra = QDateTimeEdit(dialog)
        ra.setCalendarPopup(True)
        ra.setDisplayFormat("dd/MM/yyyy HH:mm")
        ra.setDateTime(QDateTime(pc["GioDangXuat"] or ket_thuc))
        form.addRow("Bắt đầu thực tế", vao)
        form.addRow("Kết thúc thực tế", ra)

        du_ca = QCheckBox("Xác nhận nhân viên đã làm đủ ca", dialog)
        du_ca.setChecked(bool(pc["DuCa"]))
        form.addRow("Kết quả", du_ca)

        nut = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel,
            parent=dialog,
        )
        nut.accepted.connect(dialog.accept)
        nut.rejected.connect(dialog.reject)
        form.addRow(nut)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            self.dich_vu.xac_nhan_cong(
                pc["MaNV"], pc["MaCa"], pc["Ngay"],
                vao.dateTime().toPyDateTime(),
                ra.dateTime().toPyDateTime(),
                du_ca.isChecked(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Không thể xác nhận công", str(exc))
            return
        self.tai_du_lieu()

    def ap_dung_loc_cham_cong(self, *_):
        """Loc CHI TIET tu du lieu thang; khong doi so lieu luong."""
        kieu = self.kieu_loc.currentData()
        trang_thai = self.trang_thai_loc.currentData()
        ngay_duoc_chon = self.ngay_loc.date().toPyDate()
        if kieu == "tuan":
            bat_dau_tuan = ngay_duoc_chon - timedelta(
                days=ngay_duoc_chon.weekday()
            )
            ket_thuc_tuan = bat_dau_tuan + timedelta(days=6)

        hien_tai = datetime.now()
        du_lieu_loc = []
        for pc in self.toan_bo_phan_cong:
            ngay = pc["Ngay"]
            if kieu == "ngay" and ngay != ngay_duoc_chon:
                continue
            if kieu == "tuan" and not (bat_dau_tuan <= ngay <= ket_thuc_tuan):
                continue

            ket_thuc_ca = datetime.combine(ngay, pc["GioKetThuc"])
            if pc["GioKetThuc"] <= pc["GioBatDau"]:
                ket_thuc_ca += timedelta(days=1)
            da_ket_thuc = ket_thuc_ca <= hien_tai

            if trang_thai == "cho" and (pc["DuCa"] or not da_ket_thuc):
                continue
            if trang_thai == "da" and not pc["DuCa"]:
                continue
            du_lieu_loc.append(pc)

        # Chua xac nhan va da het ca len truoc, theo ngay cu den moi.
        def thu_tu(pc):
            ket_thuc = datetime.combine(pc["Ngay"], pc["GioKetThuc"])
            if pc["GioKetThuc"] <= pc["GioBatDau"]:
                ket_thuc += timedelta(days=1)
            nhom = (0 if not pc["DuCa"] and ket_thuc <= hien_tai
                    else 1 if pc["DuCa"] else 2)
            return (nhom, pc["Ngay"], pc["GioBatDau"], pc["HoTen"])
        du_lieu_loc.sort(key=thu_tu)

        # Anh xa hang phai trung danh sach da loc de nhap dup dung nguoi.
        self.du_lieu_cham_cong = du_lieu_loc
        self.bang_cham_cong.setRowCount(0)
        for pc in du_lieu_loc:
            self._them_dong(self.bang_cham_cong, [
                pc["Ngay"].strftime("%d/%m/%Y"),
                pc["HoTen"],
                pc["TenCa"],
                pc["TenViTri"] or pc["MaViTri"],
                _ngay_gio(pc["GioDangNhap"]),
                _ngay_gio(pc["GioDangXuat"]),
                "Có" if pc["DuCa"] else "Chưa",
                _tien(pc["DonGiaCa"]) if pc["DonGiaCa"] is not None
                    else "Chưa có giá",
                _tien(pc["TienCa"]),
            ])

        if kieu == "ngay":
            mo_ta = f"Ngày {ngay_duoc_chon:%d/%m/%Y}"
        elif kieu == "tuan":
            mo_ta = (f"Tuần {bat_dau_tuan:%d/%m/%Y} - "
                     f"{ket_thuc_tuan:%d/%m/%Y}")
        else:
            mo_ta = f"Tháng {self.thang.value():02d}/{self.nam.value()}"
        self.ngay_loc.setEnabled(kieu != "thang")
        self.ghi_chu_loc.setText(
            f"{mo_ta} | {len(du_lieu_loc)} phân công | "
            "Lọc trong tháng đang chọn ở phía trên"
        )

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
            da_luu = self.dich_vu.lay_bang_luong_da_luu(
                self.nam.value(), self.thang.value()
            )
        except Exception as exc:
            QMessageBox.warning(self, "Không thể tải chấm công", str(exc))
            return

        self.toan_bo_phan_cong = du_lieu["phan_cong"]
        # Neu doi thang/năm: chon ngay 1 cua thang moi cho bo loc chi tiet.
        if (self.ngay_loc.date().month() != self.thang.value()
                or self.ngay_loc.date().year() != self.nam.value()):
            self.ngay_loc.blockSignals(True)
            self.ngay_loc.setDate(
                QDate(self.nam.value(), self.thang.value(), 1)
            )
            self.ngay_loc.blockSignals(False)

        self.bang_luong.setRowCount(0)
        self.bang_da_luu.setRowCount(0)
        for nv in du_lieu["nhan_vien"]:
            self._them_dong(self.bang_luong, [
                nv["MaNV"], nv["HoTen"],
                f"{nv['SoCaNgay']}/{nv['TongCaNgay']}",
                f"{nv['SoCaDem']}/{nv['TongCaDem']}",
                nv["SoCaChuaDu"], _tien(nv["TongLuongDuKien"]),
            ])
        self.ap_dung_loc_cham_cong()
        for bl in da_luu:
            self._them_dong(self.bang_da_luu, [
                bl["MaBL"], bl["MaNV"], bl["HoTen"], bl["Thang"],
                f"{bl['SoCaNgay']} / {bl['SoCaDem']}",
                _tien(bl["TongLuong"]),
            ])

        self.tong_quan.setText(
            f"{len(du_lieu['phan_cong'])} phân công | "
            f"{len(du_lieu['nhan_vien'])} nhân viên | "
            f"Lương dự kiến: "
            f"{_tien(sum(nv['TongLuongDuKien'] for nv in du_lieu['nhan_vien']))}"
            f" | Đã lưu: {len(da_luu)} bảng lương"
        )
