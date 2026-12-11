
"""Giao diện Ca làm & phân công nhân viên."""

import calendar
from datetime import date, datetime, timedelta

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QFrame,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QGridLayout,
)

from app.services.de_xuat_lich import de_xuat, _khoang, _xung_dot
from app.services.nguyen_vong_ca import (
    doc_nguyen_vong, tai_nguyen_vong, luu_nhieu_tuan, ca_dang_ky,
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
class LichThangPhanCong(QWidget):
    """Chon nhieu ca cua mot nhan vien tren lich thang."""

    MAU_CA = [
        ("#DDF3E4", "#166534"),
        ("#DDEBFC", "#1D4ED8"),
        ("#EAE2FA", "#6D28D9"),
    ]

    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.danh_muc = {"ca": [], "nhan_vien": [], "vi_tri": []}
        self.thang = date.today().replace(day=1)
        self.da_chon = {}
        self.da_luu = []
        self.hien_tai = datetime.now()
        self.da_tai = False
        self.nguyen_vong = {}
        self.lich_chung = []
        self.de_xuat_rows = []
        self.tuan_de_xuat = None
        self.toi_uu = False
        self.tao_giao_dien()
        self.tai_nguyen_vong_cuc_bo()

    def tao_giao_dien(self):
        cot = QVBoxLayout(self)
        cot.setContentsMargins(12, 12, 12, 12)
        cot.setSpacing(10)

        hang = QHBoxLayout()
        hang.addWidget(QLabel("Xem theo:"))
        self.o_che_do = QComboBox()
        self.o_che_do.addItem("Vị trí", "vi_tri")
        self.o_che_do.addItem("Nhân viên", "nhan_vien")
        hang.addWidget(self.o_che_do)
        self.nhan_nv = QLabel("Nhân viên:")
        hang.addWidget(self.nhan_nv)
        self.o_nv = QComboBox()
        self.o_nv.setMinimumHeight(33)
        hang.addWidget(self.o_nv, 1)
        self.nhan_vt = QLabel("Vị trí làm việc:")
        hang.addWidget(self.nhan_vt)
        self.o_vt = QComboBox()
        self.o_vt.setMinimumHeight(33)
        hang.addWidget(self.o_vt, 1)
        cot.addLayout(hang)

        hang_nv = QHBoxLayout()
        nhap = nut("Nhập nguyện vọng & xếp lịch", chinh=True)
        nhap.clicked.connect(self.nhap_nguyen_vong)
        hang_nv.addWidget(nhap)
        self.nut_de_xuat = nut("Đề xuất lại")
        self.nut_de_xuat.setToolTip("Chạy lại từ nguyện vọng đã nhập, không cần tải lại Excel.")
        self.nut_de_xuat.clicked.connect(self.tao_de_xuat)
        hang_nv.addWidget(self.nut_de_xuat)
        self.nhan_nguyen_vong = QLabel()
        self.nhan_nguyen_vong.setWordWrap(True)
        hang_nv.addWidget(self.nhan_nguyen_vong, 1)
        cot.addLayout(hang_nv)

        dieu_huong = QHBoxLayout()
        truoc = nut("‹ Tháng trước")
        truoc.clicked.connect(lambda: self.doi_thang(-1))
        dieu_huong.addWidget(truoc)
        dieu_huong.addStretch()
        self.nhan_thang = QLabel()
        self.nhan_thang.setStyleSheet(
            "font-size: 18px; font-weight: 700; color: #20354D;"
        )
        dieu_huong.addWidget(self.nhan_thang)
        dieu_huong.addStretch()
        sau = nut("Tháng sau ›")
        sau.clicked.connect(lambda: self.doi_thang(1))
        dieu_huong.addWidget(sau)
        hom_nay = nut("Tháng này")
        hom_nay.clicked.connect(self.ve_thang_nay)
        dieu_huong.addWidget(hom_nay)
        lam_moi = nut("Làm mới")
        lam_moi.clicked.connect(self.tai_lai_lich)
        dieu_huong.addWidget(lam_moi)
        cot.addLayout(dieu_huong)

        chu_thich = QLabel(
            "Xanh lá: sáng   |   Xanh dương: chiều   |   Tím: đêm"
            "   |   ✓ Đã lưu   |   ★ Đề xuất   |   Viền đỏ: còn thiếu (tuần đề xuất)"
            "   |   Xám: chưa phân công"
        )
        chu_thich.setWordWrap(True)
        chu_thich.setStyleSheet("color: #52697C;")
        cot.addWidget(chu_thich)

        self.nhan_loi = QLabel()
        self.nhan_loi.setWordWrap(True)
        self.nhan_loi.setStyleSheet("color: #B42318;")
        cot.addWidget(self.nhan_loi)

        self.luoi = QGridLayout()
        self.luoi.setSpacing(2)
        for i in range(7):
            self.luoi.setColumnStretch(i, 1)
        cot.addLayout(self.luoi)

        duoi = QHBoxLayout()
        self.nhan_tong = QLabel()
        self.nhan_tong.setWordWrap(True)
        duoi.addWidget(self.nhan_tong, 1)
        self.nut_bo = nut("Bỏ chọn")
        self.nut_bo.clicked.connect(self.bo_chon)
        duoi.addWidget(self.nut_bo)
        self.nut_luu = nut("Lưu phân công", chinh=True)
        self.nut_luu.clicked.connect(self.luu)
        duoi.addWidget(self.nut_luu)
        cot.addLayout(duoi)
        cot.addStretch()

        self.o_nv.currentIndexChanged.connect(self.doi_nhan_vien)
        self.o_vt.currentIndexChanged.connect(self.doi_vi_tri)
        self.o_che_do.currentIndexChanged.connect(self.doi_che_do)
        self.doi_che_do()

    def tai_nguyen_vong_cuc_bo(self):
        try:
            self.nguyen_vong = tai_nguyen_vong()
        except Exception as e:
            QMessageBox.warning(self, "Không tải được nguyện vọng", str(e))
        self.ve_lich()

    def nhap_nguyen_vong(self):
        if self.da_chon:
            QMessageBox.information(self, "Ca chưa lưu", "Hãy lưu hoặc bỏ chọn các ca thủ công trước.")
            return
        if self.de_xuat_rows:
            QMessageBox.information(self, "Lịch nháp", "Hãy lưu hoặc hủy đề xuất trước khi nhập dữ liệu mới.")
            return
        tep, _ = QFileDialog.getOpenFileName(
            self, "Chọn bảng phản hồi", "", "Bảng dữ liệu (*.csv *.xlsx)"
        )
        if not tep:
            return
        try:
            du_lieu, lap = doc_nguyen_vong(tep, self.danh_muc)
            tat_ca = {x["MaNV"] for x in self.danh_muc["nhan_vien"]}
            dong = []
            for khoa, ds in sorted(du_lieu.items()):
                tuan = date.fromisoformat(khoa)
                cuoi = tuan + timedelta(days=6)
                thieu = sorted(tat_ca - set(ds))
                dong.append(
                    f"Tuần {tuan:%d/%m/%Y} – {cuoi:%d/%m/%Y}: "
                    f"{len(ds)}/{len(tat_ca)} nhân viên.\n"
                    f"Chưa đăng ký: {', '.join(thieu) if thieu else 'Không có'}."
                )
            noi_dung = "\n\n".join(dong) + (
                f"\n\nPhản hồi lặp (giữ dòng cuối): {lap}."
                "\nLưu nguyện vọng và tự động đề xuất lịch cho tuần được chọn?"
                "\nNếu thiếu phản hồi, chỉ xếp người đã đăng ký; các ô thiếu sẽ được đánh dấu."
                "\nKhông thay đổi lịch phân công chính thức."
            )
            if QMessageBox.question(self, "Xác nhận nhập", noi_dung) != QMessageBox.StandardButton.Yes:
                return
            self.nguyen_vong = luu_nhieu_tuan(du_lieu)
            self.ve_lich()
            self.tao_de_xuat(cac_tuan=sorted(du_lieu))
        except Exception as e:
            QMessageBox.warning(self, "Không nhập được nguyện vọng", str(e))

    def cap_nhat_danh_muc(self, danh_muc):
        nv_cu = self.o_nv.currentData()
        vt_cu = self.o_vt.currentData()
        self.danh_muc = danh_muc
        for o, ds, khoa, ten in (
            (self.o_nv, danh_muc["nhan_vien"], "MaNV", "HoTen"),
            (self.o_vt, danh_muc["vi_tri"], "MaViTri", "TenViTri"),
        ):
            o.blockSignals(True)
            o.clear()
            if o is self.o_vt:
                o.addItem("Tất cả", "__all__")
            for d in ds:
                nhan = d[ten]
                if khoa == "MaNV":
                    nhan = f'{d[khoa]} – {nhan}'
                o.addItem(nhan, d[khoa])
            o.blockSignals(False)
        for o, cu in ((self.o_nv, nv_cu), (self.o_vt, vt_cu)):
            i = o.findData(cu)
            if i >= 0:
                o.blockSignals(True)
                o.setCurrentIndex(i)
                o.blockSignals(False)
        if self.o_nv.currentData() != nv_cu:
            self.da_chon.clear()
        self.tai_lai_lich()

    def tat_ca_vi_tri(self):
        return self.theo_vi_tri() and self.o_vt.currentData() == "__all__"

    def theo_vi_tri(self):
        return self.o_che_do.currentData() == "vi_tri"

    def doi_che_do(self, *_):
        self.da_chon.clear()
        theo_nv = not self.theo_vi_tri()
        self.nhan_nv.setVisible(theo_nv)
        self.o_nv.setVisible(theo_nv)
        self.nhan_vt.setVisible(True)
        self.o_vt.setVisible(True)
        # Mac dinh xem tat ca vi tri khi doi che do.
        self.o_vt.blockSignals(True)
        i = self.o_vt.findData("__all__")
        if i < 0:
            self.o_vt.insertItem(0, "Tất cả", "__all__")
        self.o_vt.setCurrentIndex(self.o_vt.findData("__all__"))
        self.o_vt.blockSignals(False)
        self.ve_lich()

    def doi_vi_tri(self, *_):
        self.da_chon.clear()
        self.ve_lich()

    def doi_nhan_vien(self, *_):
        self.da_chon.clear()
        self.ve_lich()

    def doi_thang(self, buoc):
        thang_moi = ngay_qt(self.thang).addMonths(buoc).toPyDate()
        self.chuyen_thang(thang_moi)

    def ve_thang_nay(self):
        self.chuyen_thang(date.today().replace(day=1))

    def chuyen_thang(self, thang):
        if thang == self.thang:
            return
        if self.da_chon:
            hoi = QMessageBox.question(
                self, "Chuyển tháng",
                "Các ca chưa lưu sẽ bị bỏ chọn. Tiếp tục?"
            )
            if hoi != QMessageBox.StandardButton.Yes:
                return
        self.thang = thang
        self.da_chon.clear()
        self.tai_lai_lich()

    def tai_lai_lich(self):
        self.da_tai = False
        self.lich_chung = []
        self.da_luu = []
        self.nhan_loi.clear()
        try:
            cuoi = self.thang.replace(day=calendar.monthrange(self.thang.year, self.thang.month)[1])
            kq = self.service.lay_lich_khoang(
                self.thang - timedelta(days=7), cuoi + timedelta(days=7)
            )
            self.lich_chung = kq["lich"]
            self.hien_tai = kq["hien_tai"]
            self.da_tai = True
        except Exception as e:
            self.nhan_loi.setText(f"Không tải được lịch: {e}")
        self.ve_lich()

    def tao_de_xuat(self, checked=False, *, cac_tuan=None):
        if self.da_chon:
            QMessageBox.information(self, "Ca chưa lưu", "Hãy lưu hoặc bỏ chọn các ca thủ công trước.")
            return
        if self.de_xuat_rows:
            QMessageBox.information(self, "Lịch nháp", "Hãy lưu hoặc hủy đề xuất hiện tại trước.")
            return
        cac_tuan = sorted(self.nguyen_vong) if cac_tuan is None else cac_tuan
        if not cac_tuan:
            QMessageBox.information(self, "Chưa có nguyện vọng", "Hãy nhập nguyện vọng trước.")
            return
        hom_nay = self.hien_tai.date()
        cac_tuan = [t for t in cac_tuan if date.fromisoformat(t) + timedelta(days=6) >= hom_nay]
        if not cac_tuan:
            QMessageBox.information(self, "Không có tuần phù hợp", "Nguyện vọng đã nhập đều thuộc tuần đã qua.")
            return
        nhan = [f"{date.fromisoformat(t):%d/%m/%Y} – {date.fromisoformat(t)+timedelta(days=6):%d/%m/%Y}" for t in cac_tuan]
        if len(cac_tuan) == 1:
            tuan = date.fromisoformat(cac_tuan[0])
        else:
            chon, ok = QInputDialog.getItem(self, "Chọn tuần", "Tuần cần đề xuất:", nhan, 0, False)
            if not ok:
                return
            tuan = date.fromisoformat(cac_tuan[nhan.index(chon)])
        try:
            danh_muc = self.service.lay_danh_muc()
            kq = self.service.lay_lich_khoang(tuan-timedelta(days=7), tuan+timedelta(days=13))
            rows, toi_uu = de_xuat(tuan, danh_muc, kq["lich"], kq["hien_tai"], self.nguyen_vong)
            self.de_xuat_rows = rows
            self.tuan_de_xuat = tuan
            self.toi_uu = toi_uu
            self.lich_de_xuat_goc = kq["lich"]
            self.thang = tuan.replace(day=1)
            self.o_che_do.setCurrentIndex(0)
            self.cap_nhat_danh_muc(danh_muc)
            self.o_vt.setCurrentIndex(self.o_vt.findData("__all__"))
            self.ve_lich()
        except Exception as e:
            QMessageBox.warning(self, "Không đề xuất được", str(e) + "\nNguyện vọng đã lưu vẫn còn; có thể chọn Đề xuất lại.")

    def _ten_nv(self, ma):
        for x in self.danh_muc["nhan_vien"] + self.lich_chung:
            if x.get("MaNV") == ma:
                return x.get("HoTen") or str(ma)
        return str(ma)

    def _hop_le_nhap(self, row, nv):
        ngay, ca = row["Ngay"], row["MaCa"]
        cas = {c["MaCa"]: c for c in self.danh_muc["ca"]}
        if nv not in row.get("UngVien", []):
            return False
        lich = [x for x in self.lich_de_xuat_goc if x["MaNV"] == nv]
        for x in self.de_xuat_rows:
            if x is not row and not x["DaLuu"] and x["MaNV"] == nv:
                lich.append({**cas[x["MaCa"]], "Ngay": x["Ngay"]})
        if sum(self.tuan_de_xuat <= x["Ngay"] <= self.tuan_de_xuat+timedelta(days=6) for x in lich) >= 6:
            return False
        return not any(x["Ngay"] == ngay or _xung_dot(_khoang(ngay, cas[ca]), _khoang(x["Ngay"], x)) for x in lich)

    def sua_de_xuat(self, row):
        if row["DaLuu"] or row["DaBatDau"]:
            return
        ds = [nv for nv in row["UngVien"] if self._hop_le_nhap(row, nv)]
        nhan = ["Chưa phân công"] + [f"{self._ten_nv(nv)} – {nv}" for nv in ds]
        i = ds.index(row["MaNV"])+1 if row["MaNV"] in ds else 0
        chon, ok = QInputDialog.getItem(self, "Điều chỉnh lịch đề xuất", "Chọn nhân viên đủ điều kiện:", nhan, i, False)
        if ok:
            j = nhan.index(chon)
            row["MaNV"] = ds[j-1] if j else None
            self.toi_uu = False
            self.ve_lich()

    def _chi_tiet_tat_ca(self, ngay, ma_ca):
        """Xem du ca va 8 vi tri, gom lich da luu va lich nhap."""
        ca = next((c for c in self.danh_muc["ca"] if c["MaCa"] == ma_ca), None)
        if ca is None:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f'{ngay:%d/%m/%Y} – {ca["TenCa"]}')
        dlg.setMinimumWidth(860)
        cot = QVBoxLayout(dlg)
        nhan = QLabel()
        cot.addWidget(nhan)
        bang = QTableWidget(0, 3)
        bang.setHorizontalHeaderLabels(["Vị trí làm việc", "Nhân viên", "Thao tác"])
        bang.verticalHeader().hide()
        bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for i in (0, 1):
            bang.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
        bang.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        bang.setMinimumHeight(365)
        cot.addWidget(bang)

        def tai():
            bang.setRowCount(0)
            du = 0
            tong = len(self.danh_muc["vi_tri"])
            for vt in self.danh_muc["vi_tri"]:
                ma_vt = vt["MaViTri"]
                cu = [x for x in self.lich_chung if (x["Ngay"], x["MaCa"], x["MaViTri"]) == (ngay, ma_ca, ma_vt)]
                row = next((x for x in self.de_xuat_rows if (x["Ngay"], x["MaCa"], x["MaViTri"]) == (ngay, ma_ca, ma_vt) and not x["DaLuu"]), None)
                nv = row["MaNV"] if row else None
                du += int(bool(cu or nv))
                i = bang.rowCount()
                bang.insertRow(i)
                bang.setItem(i, 0, o_bang(vt["TenViTri"]))
                ten = " / ".join(f'{x["HoTen"]} ({x["MaNV"]})' for x in cu) if cu else f'{self._ten_nv(nv)} ({nv})' if nv else "—"
                o_nv = o_bang(ten)
                bang.setItem(i, 1, o_nv)
                trang_thai = "✓ Đã lưu" if cu else "★ Đề xuất" if nv else "Thiếu nhân viên"
                if len(cu) > 1:
                    trang_thai = "Trùng vị trí"
                o_nv.setToolTip(trang_thai)
                if cu and not self.de_xuat_rows and datetime.combine(ngay, ca["GioBatDau"]) > self.hien_tai:
                    w = QWidget()
                    hang = QHBoxLayout(w)
                    hang.setContentsMargins(3, 1, 3, 1)
                    hang.setSpacing(4)
                    for ban_ghi in cu:
                        if ban_ghi.get("DaChamCong"):
                            continue
                        if len(cu) == 1:
                            n = nut("Đổi NV")
                            n.clicked.connect(lambda checked=False, x=ban_ghi: doi_nv(x))
                            hang.addWidget(n)
                        n = nut("Xóa" if len(cu) == 1 else "Xóa " + str(ban_ghi["MaNV"]), nguy_hiem=True)
                        n.clicked.connect(lambda checked=False, x=ban_ghi: xoa_nv(x))
                        hang.addWidget(n)
                    bang.setCellWidget(i, 2, w)
                elif row and not cu and not row["DaBatDau"]:
                    n = nut("Điều chỉnh" if nv else "Chọn người")
                    n.clicked.connect(lambda checked=False, x=row: sua(x))
                    bang.setCellWidget(i, 2, n)
                elif not cu and not self.de_xuat_rows and datetime.combine(ngay, ca["GioBatDau"]) > self.hien_tai:
                    n = nut("Thêm")
                    n.clicked.connect(lambda checked=False, v=ma_vt: them(v))
                    bang.setCellWidget(i, 2, n)
                bang.setRowHeight(i, 40)
            nhan.setText(f'{ngay:%d/%m/%Y} | {ca["TenCa"]} | Đủ {du}/{tong} vị trí | Thiếu {tong-du}')

        def doi_nv(ban_ghi):
            try:
                danh_muc = self.service.lay_danh_muc()
                kq = self.service.lay_lich_khoang(ngay-timedelta(days=7), ngay+timedelta(days=7))
                if self.service._thoi_diem(ngay, ca)[0] <= kq["hien_tai"]:
                    raise ValueError("Ca đã bắt đầu, không thể đổi nhân viên.")
                dau = ngay - timedelta(days=ngay.weekday())
                cuoi = dau + timedelta(days=6)
                ds = []
                for n in danh_muc["nhan_vien"]:
                    nv = n["MaNV"]
                    if nv == ban_ghi["MaNV"]:
                        continue
                    lich = [x for x in kq["lich"] if x["MaNV"] == nv]
                    if sum(dau <= x["Ngay"] <= cuoi for x in lich) >= 6:
                        continue
                    if any(x["Ngay"] == ngay or _xung_dot(_khoang(ngay, ca), _khoang(x["Ngay"], x)) for x in lich):
                        continue
                    dk = ca_dang_ky(self.nguyen_vong, nv, ngay)
                    co_dk = dk is not None and str(ma_ca) in dk
                    ds.append((n, co_dk, dk is not None))
                ds.sort(key=lambda x: (not x[1], x[0]["HoTen"], x[0]["MaNV"]))
                if not ds:
                    QMessageBox.information(dlg, "Không có người thay thế", "Không có nhân viên đáp ứng ràng buộc ca làm.")
                    return
                nhan = [f'{n["HoTen"]} – {n["MaNV"]}' + (" (Có đăng ký)" if co else " (Ngoài nguyện vọng)" if phan_hoi else " (Chưa đăng ký)") for n, co, phan_hoi in ds]
                chon, ok = QInputDialog.getItem(dlg, "Đổi nhân viên", f'Thay thế {ban_ghi["HoTen"]}:', nhan, 0, False)
                if not ok:
                    return
                n, co, phan_hoi = ds[nhan.index(chon)]
                noi_dung = f'Đổi {ban_ghi["HoTen"]} thành {n["HoTen"]} tại {ban_ghi["TenViTri"]}?'
                if not co:
                    noi_dung += "\nNhân viên không đăng ký ca này hoặc chưa gửi nguyện vọng. Hãy xác nhận họ có thể làm."
                if QMessageBox.question(dlg, "Xác nhận đổi nhân viên", noi_dung) != QMessageBox.StandardButton.Yes:
                    return
                self.service.doi_nhan_vien(ban_ghi["MaNV"], n["MaNV"], ngay, ma_ca, ban_ghi["MaViTri"])
            except Exception as e:
                QMessageBox.warning(dlg, "Không đổi được", str(e))
            self.tai_lai_lich()
            tai()

        def xoa_nv(ban_ghi):
            if QMessageBox.question(dlg, "Xóa phân công", f'Bỏ phân công {ban_ghi["HoTen"]} tại {ban_ghi["TenViTri"]}?') != QMessageBox.StandardButton.Yes:
                return
            try:
                self.service.xoa(ban_ghi["MaNV"], ma_ca, ngay, ban_ghi["MaViTri"])
            except Exception as e:
                QMessageBox.warning(dlg, "Không xóa được", str(e))
            self.tai_lai_lich()
            tai()

        def sua(row):
            self.sua_de_xuat(row)
            tai()

        def them(ma_vt):
            hop = HopThoaiPhanCong(self.service, self.danh_muc, ngay, ma_ca, ma_vt, khoa_ngay_ca=True, parent=dlg)
            if hop.exec() == QDialog.DialogCode.Accepted:
                self.tai_lai_lich()
                tai()

        dong = nut("Đóng")
        dong.clicked.connect(dlg.accept)
        cot.addWidget(dong)
        tai()
        dlg.exec()

    def chon_o_vi_tri(self, ngay, ma_ca):
        vt = self.o_vt.currentData()
        row = next((x for x in self.de_xuat_rows if (x["Ngay"], x["MaCa"], x["MaViTri"]) == (ngay, ma_ca, vt)), None)
        if row:
            self.sua_de_xuat(row)
            return
        if self.de_xuat_rows:
            QMessageBox.information(self, "Lịch nháp", "Hãy lưu hoặc hủy đề xuất trước khi phân công ngoài tuần.")
            return
        ds_cu = [x for x in self.lich_chung if (x["Ngay"], x["MaCa"], x["MaViTri"]) == (ngay, ma_ca, vt)]
        if ds_cu:
            self._chi_tiet_tat_ca(ngay, ma_ca)
            return
        dlg = HopThoaiPhanCong(self.service, self.danh_muc, ngay, ma_ca, vt, khoa_ngay_ca=True, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.tai_lai_lich()

    def luu_toan_bo(self):
        rows = [x for x in self.de_xuat_rows if not x["DaLuu"] and x["MaNV"]]
        thieu = sum(not x["MaNV"] for x in self.de_xuat_rows)
        if not rows:
            return
        if QMessageBox.question(self, "Xác nhận lịch", f"Lưu {len(rows)} ca mới? Còn {thieu} vị trí trống. Lịch đã lưu không bị thay đổi.") != QMessageBox.StandardButton.Yes:
            return
        try:
            dem = self.service.luu_de_xuat(self.tuan_de_xuat, rows)
        except Exception as e:
            QMessageBox.warning(self, "Không lưu được lịch", str(e))
            self.tai_lai_lich()
            return
        self.de_xuat_rows = []
        self.tuan_de_xuat = None
        self.tai_lai_lich()
        QMessageBox.information(self, "Thành công", f"Đã lưu {dem} ca.")

    def _ly_do(self, ngay, ca, bo_qua_ngay=False):
        if not self.da_tai:
            return "Chưa tải được lịch nhân viên"
        if datetime.combine(ngay, ca["GioBatDau"]) <= self.hien_tai:
            return "Ca đã bắt đầu"
        if any(x["Ngay"] == ngay for x in self.da_luu):
            return "Nhân viên đã có phân công trong ngày"
        lich = list(self.da_luu)
        for d, ma_ca in self.da_chon.items():
            if bo_qua_ngay and d == ngay:
                continue
            c = next((x for x in self.danh_muc["ca"] if x["MaCa"] == ma_ca), None)
            if c:
                lich.append({**c, "Ngay": d})
        dau = ngay - timedelta(days=ngay.weekday())
        cuoi = dau + timedelta(days=6)
        if sum(dau <= x["Ngay"] <= cuoi for x in lich) >= 6:
            return "Tối đa 6 ca mỗi tuần"
        bat, ket = self.service._thoi_diem(ngay, ca)
        for x in lich:
            if x["Ngay"] == ngay:
                return "Tối đa 1 ca mỗi ngày"
            d, k = self.service._thoi_diem(x["Ngay"], x)
            if bat < k + timedelta(hours=8) and d < ket + timedelta(hours=8):
                return "Cần nghỉ ít nhất 8 giờ giữa hai ca"
        return ""

    def chon_ca(self, ngay, ma_ca):
        if self.de_xuat_rows:
            row = next((x for x in self.de_xuat_rows if x["Ngay"] == ngay and x["MaCa"] == ma_ca and x["MaNV"] == self.o_nv.currentData() and not x["DaLuu"] and (self.o_vt.currentData() == "__all__" or x["MaViTri"] == self.o_vt.currentData())), None)
            if row:
                self.sua_de_xuat(row)
            return
        if self.o_vt.currentData() in (None, "__all__"):
            QMessageBox.information(self, "Chọn vị trí", "Hãy chọn vị trí làm việc cụ thể trước khi thêm phân công.")
            return
        if self.da_chon.get(ngay) == ma_ca:
            del self.da_chon[ngay]
        else:
            ca = next(x for x in self.danh_muc["ca"] if x["MaCa"] == ma_ca)
            loi = self._ly_do(ngay, ca, True)
            if loi:
                QMessageBox.information(self, "Không thể chọn ca", loi)
                return
            self.da_chon[ngay] = ma_ca
        self.ve_lich()

    def bo_chon(self):
        if self.de_xuat_rows:
            if QMessageBox.question(self, "Hủy đề xuất", "Bỏ toàn bộ lịch nháp chưa lưu?") != QMessageBox.StandardButton.Yes:
                return
            self.de_xuat_rows = []
            self.tuan_de_xuat = None
        self.da_chon.clear()
        self.ve_lich()

    def ve_lich(self, *_):
        while self.luoi.count():
            item = self.luoi.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.nhan_thang.setText(f"Tháng {self.thang.month:02d} năm {self.thang.year}")
        for i, ten in enumerate(("T2", "T3", "T4", "T5", "T6", "T7", "CN")):
            nhan = QLabel(ten)
            nhan.setAlignment(Qt.AlignmentFlag.AlignCenter)
            nhan.setStyleSheet("background: #E8EDF1; padding: 6px; font-weight: 600;")
            self.luoi.addWidget(nhan, 0, i)

        ma_nv = self.o_nv.currentData()
        ma_vt = self.o_vt.currentData()
        self.da_luu = [x for x in self.lich_chung if x["MaNV"] == ma_nv]
        da_luu = {}
        for x in self.lich_chung:
            if (self.theo_vi_tri() and x["MaViTri"] == ma_vt) or (not self.theo_vi_tri() and x["MaNV"] == ma_nv and (ma_vt == "__all__" or x["MaViTri"] == ma_vt)):
                da_luu.setdefault((x["Ngay"], x["MaCa"]), []).append(x)
        nhap = {}
        for x in self.de_xuat_rows:
            if x["DaLuu"]:
                continue
            if (self.theo_vi_tri() and x["MaViTri"] == ma_vt) or (not self.theo_vi_tri() and x["MaNV"] == ma_nv and (ma_vt == "__all__" or x["MaViTri"] == ma_vt)):
                nhap[(x["Ngay"], x["MaCa"])] = x
        cac_vt = {x["MaViTri"] for x in self.danh_muc["vi_tri"]}
        tong_vt = len(cac_vt)
        chung = {}
        for x in self.lich_chung:
            if x["MaViTri"] in cac_vt:
                chung.setdefault((x["Ngay"], x["MaCa"]), {}).setdefault(x["MaViTri"], []).append(x)
        nhap_chung = {}
        for x in self.de_xuat_rows:
            if not x["DaLuu"] and x["MaViTri"] in cac_vt:
                nhap_chung.setdefault((x["Ngay"], x["MaCa"]), {})[x["MaViTri"]] = x
        tuan = calendar.Calendar(firstweekday=0).monthdatescalendar(
            self.thang.year, self.thang.month
        )
        for hang, ds in enumerate(tuan, 1):
            for cot, ngay in enumerate(ds):
                khung = QFrame()
                khung.setObjectName("oNgayLich")
                trong_thang = ngay.month == self.thang.month
                nen = "#FFFFFF" if trong_thang else "#E8EDF1"
                vien = "#008A95" if ngay == self.hien_tai.date() else "#DCE6EB"
                khung.setStyleSheet(
                    f"QFrame#oNgayLich {{background: {nen}; border: 1px solid {vien};}}"
                )
                bo = QVBoxLayout(khung)
                bo.setContentsMargins(4, 3, 4, 4)
                bo.setSpacing(3)
                nhan = QLabel(str(ngay.day) if trong_thang else "")
                nhan.setAlignment(Qt.AlignmentFlag.AlignCenter)
                nhan.setStyleSheet("font-weight: 600; border: 0;")
                bo.addWidget(nhan)
                if trong_thang:
                    for i, ca in enumerate(self.danh_muc["ca"]):
                        ma_ca = ca["MaCa"]
                        mau, chu = self.MAU_CA[i % len(self.MAU_CA)]
                        ten = ca["TenCa"].replace("Ca ", "", 1)
                        if self.tat_ca_vi_tri():
                            cu_chung = chung.get((ngay, ma_ca), {})
                            moi_chung = nhap_chung.get((ngay, ma_ca), {})
                            vt_moi = {v for v, x in moi_chung.items() if x["MaNV"] and v not in cu_chung}
                            du = len(set(cu_chung) | vt_moi)
                            trong_tuan = self.tuan_de_xuat is not None and self.tuan_de_xuat <= ngay <= self.tuan_de_xuat + timedelta(days=6)
                            thieu = du < tong_vt
                            trung = any(len(ds) > 1 for ds in cu_chung.values())
                            dau = "★ " if vt_moi else "✓ " if du else ""
                            noi_dung = f"{dau}{ten.capitalize()} · {du}/{tong_vt}" if tong_vt else ten
                            b = QPushButton(noi_dung)
                            b.setMinimumHeight(36)
                            b.setMaximumHeight(42)
                            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                            b.setEnabled(self.da_tai and bool(tong_vt))
                            bg = mau if du else "#F1F3F5"
                            fg = chu if du else "#52697C"
                            vien_ca = "1px solid #C24141" if trung or (trong_tuan and thieu) else "0"
                            b.setStyleSheet(
                                f"QPushButton {{background: {bg}; color: {fg}; border: {vien_ca}; "
                                "border-radius: 4px; font-size: 11px; padding: 2px;}"
                                "QPushButton:hover {border: 1px solid #008A95;}"
                            )
                            b.setToolTip(f"Đã lưu {len(cu_chung)} vị trí; đề xuất thêm {len(vt_moi)}; còn thiếu {tong_vt-du}. Nhấn để xem từng vị trí.")
                            b.clicked.connect(lambda checked=False, d=ngay, m=ma_ca: self._chi_tiet_tat_ca(d, m))
                            bo.addWidget(b)
                            continue
                        cu = da_luu.get((ngay, ma_ca), [])
                        row = nhap.get((ngay, ma_ca))
                        de_xuat_nv = row["MaNV"] if row else None
                        chon = not self.theo_vi_tri() and self.da_chon.get(ngay) == ma_ca
                        ly_do = self._ly_do(ngay, ca, True) if not self.theo_vi_tri() else ""
                        dk = ca_dang_ky(self.nguyen_vong, ma_nv, ngay) if not self.theo_vi_tri() else None
                        co_dk = dk is not None and str(ma_ca) in dk
                        ten_vt = {v["MaViTri"]: v["TenViTri"] for v in self.danh_muc["vi_tri"]}
                        if cu:
                            noi_dung = "✓ " + " / ".join(x["HoTen"] if self.theo_vi_tri() else x["TenViTri"] for x in cu)
                        elif de_xuat_nv:
                            noi_dung = "★ " + (self._ten_nv(de_xuat_nv) if self.theo_vi_tri() else ten_vt.get(row["MaViTri"], row["MaViTri"]))
                        elif chon:
                            noi_dung = ten_vt.get(ma_vt, ma_vt)
                        else:
                            noi_dung = ten
                        b = QPushButton(noi_dung)
                        b.setMinimumHeight(36)
                        b.setMaximumHeight(42)
                        b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                        gio_ca = f'{ca["GioBatDau"]:%H:%M} – {ca["GioKetThuc"]:%H:%M}'
                        chi_tiet = [f'{ca["TenCa"]} ({gio_ca})']
                        if cu:
                            chi_tiet += [f'Đã lưu: {x["HoTen"]} – {x["MaNV"]} – {x["TenViTri"]}' for x in cu]
                        elif de_xuat_nv:
                            vt_ten = next((v["TenViTri"] for v in self.danh_muc["vi_tri"] if v["MaViTri"] == row["MaViTri"]), "")
                            chi_tiet.append(f'Đề xuất: {self._ten_nv(de_xuat_nv)} – {de_xuat_nv} – {vt_ten}')
                        elif row:
                            chi_tiet.append("Còn thiếu nhân viên")
                        elif ly_do:
                            chi_tiet.append(ly_do)
                        if dk is not None:
                            chi_tiet.append("Có đăng ký" if co_dk else "Không đăng ký ca này")
                        b.setToolTip("\n".join(chi_tiet))
                        co_nguoi = bool(cu or de_xuat_nv or chon)
                        bg = mau if co_nguoi else "#F1F3F5"
                        fg = chu if co_nguoi else "#52697C"
                        vien_ca = "1px solid #C24141" if row and not de_xuat_nv else f"1px solid {chu}" if co_dk else "0"
                        bat_dau = datetime.combine(ngay, ca["GioBatDau"]) <= self.hien_tai
                        if self.theo_vi_tri():
                            duoc = self.da_tai and bool(ma_vt) and (bool(cu) or (not bat_dau and (not self.de_xuat_rows or bool(row))))
                            b.clicked.connect(lambda checked=False, d=ngay, m=ma_ca: self.chon_o_vi_tri(d,m))
                        else:
                            duoc = self.da_tai and bool(cu or (de_xuat_nv if self.de_xuat_rows else chon or not ly_do))
                            if cu:
                                b.clicked.connect(lambda checked=False, d=ngay, m=ma_ca: self._chi_tiet_tat_ca(d,m))
                            else:
                                b.clicked.connect(lambda checked=False, d=ngay, m=ma_ca: self.chon_ca(d,m))
                        b.setEnabled(duoc)
                        b.setStyleSheet(
                            f"QPushButton {{background: {bg}; color: {fg}; border: {vien_ca}; "
                            "border-radius: 4px; font-size: 11px; padding: 2px;}"
                            "QPushButton:hover {border: 1px solid #008A95;}"
                            f"QPushButton:disabled {{background: {bg}; color: {fg}; border: {vien_ca};}}"
                        )
                        bo.addWidget(b)
                else:
                    bo.addStretch()
                self.luoi.addWidget(khung, hang, cot)
        ma_nv = self.o_nv.currentData()
        so_tuan = sum(ma_nv in ds for ds in self.nguyen_vong.values())
        self.nhan_nguyen_vong.setText(
            f"Đã nhập {len(self.nguyen_vong)} tuần" if self.theo_vi_tri() or self.tat_ca_vi_tri() else
            f"Nhân viên đã có phản hồi ở {so_tuan} tuần (dữ liệu cục bộ)."
        )
        if self.de_xuat_rows:
            da_co = sum(bool(x["MaNV"]) for x in self.de_xuat_rows)
            moi = sum(bool(x["MaNV"]) and not x["DaLuu"] for x in self.de_xuat_rows)
            thieu = len(self.de_xuat_rows) - da_co
            self.nhan_tong.setText(
                f"Tuần {self.tuan_de_xuat:%d/%m} | Đủ {da_co}/{len(self.de_xuat_rows)} | Thiếu {thieu} | Mới {moi}"
                + (" | Tối ưu" if self.toi_uu else "")
            )
            self.nut_bo.setText("Hủy đề xuất")
            self.nut_luu.setText(f"Lưu toàn bộ lịch ({moi} ca)")
            self.nut_luu.setEnabled(bool(moi and self.da_tai))
            self.nut_de_xuat.setEnabled(False)
            return
        self.nut_de_xuat.setEnabled(True)
        self.nut_bo.setText("Bỏ chọn")
        gio = 0
        for ngay, ma_ca in self.da_chon.items():
            ca = next((x for x in self.danh_muc["ca"] if x["MaCa"] == ma_ca), None)
            if ca:
                d, k = self.service._thoi_diem(ngay, ca)
                gio += (k-d).total_seconds()/3600
        self.nhan_tong.setText(
            f"Tất cả vị trí: {sum(len(v) for k,v in chung.items() if k[0].month == self.thang.month)} lượt đã lưu trong tháng" if self.tat_ca_vi_tri() else
            f"Vị trí đã có {sum(len(v) for k,v in da_luu.items() if k[0].month == self.thang.month)} lượt trong tháng" if self.theo_vi_tri() else
            f"{sum(len(v) for k,v in da_luu.items() if k[0].month == self.thang.month)} ca đã lưu trong tháng  |  "
            f"{len(self.da_chon)} ca đã chọn  |  {gio:g} giờ chọn thêm"
        )
        self.nut_luu.setText(f"Lưu phân công ({len(self.da_chon)} ca)")
        self.nut_luu.setEnabled(bool(
            not self.theo_vi_tri() and self.da_tai and self.da_chon and self.o_nv.currentData()
            and self.o_vt.currentData() and self.o_vt.currentData() != "__all__"
        ))

    def luu(self):
        if self.de_xuat_rows:
            self.luu_toan_bo()
            return
        if not self.da_chon:
            return
        if self.o_vt.currentData() in (None, "__all__"):
            QMessageBox.information(self, "Chọn vị trí", "Hãy chọn vị trí làm việc cụ thể trước khi lưu.")
            return
        ngoai_dk = []
        for ngay, ma_ca in self.da_chon.items():
            dk = ca_dang_ky(self.nguyen_vong, self.o_nv.currentData(), ngay)
            if dk is not None and str(ma_ca) not in dk:
                ngoai_dk.append(ngay.strftime("%d/%m/%Y"))
        if ngoai_dk and QMessageBox.question(
            self, "Ngoài nguyện vọng",
            "Các ngày ngoài nguyện vọng: " + ", ".join(ngoai_dk) +
            ". Vẫn lưu phân công?"
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            dem = self.service.them_nhieu(
                self.o_nv.currentData(), self.o_vt.currentData(),
                list(self.da_chon.items())
            )
        except Exception as e:
            QMessageBox.warning(self, "Không lưu được", str(e))
            self.tai_lai_lich()
            return
        self.da_chon.clear()
        self.tai_lai_lich()
        QMessageBox.information(self, "Thành công", f"Đã lưu {dem} ca phân công.")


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

        self.lich_thang = LichThangPhanCong(self.service)
        cot.addWidget(self.lich_thang)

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
            self.danh_muc = self.service.lay_danh_muc()
            self._ve_the_ca()
            self.lich_thang.cap_nhat_danh_muc(self.danh_muc)
        except Exception as e:
            QMessageBox.critical(self, "Không tải được phân công", str(e))
