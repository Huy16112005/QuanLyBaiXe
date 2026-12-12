"""Cham cong theo lich thang va tinh luong theo ca co mat."""
import calendar
from datetime import date, datetime, timedelta
from PyQt6.QtCore import Qt, QDate, QSize
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QPen, QColor
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QTabWidget,
    QAbstractItemView, QDialog, QScrollArea, QFrame, QComboBox, QSizePolicy, QFileDialog,
)
from app.services.tinh_luong import DichVuTinhLuong
from app.ui.manager.ca_lam_phan_cong import nut


def _tien(so):
    return f"{so:,.0f} đ".replace(",", ".")


def _ket_thuc(ngay, ca):
    k = datetime.combine(ngay, ca["GioKetThuc"])
    return k + timedelta(days=1) if ca["GioKetThuc"] <= ca["GioBatDau"] else k


class GiaoDienTinhLuong(QWidget):
    def __init__(self, nguoi_dung):
        super().__init__()
        self.dich_vu = DichVuTinhLuong(nguoi_dung)
        self.thang = date.today().replace(day=1)
        self.du_lieu = None
        cot = QVBoxLayout(self)
        cot.setContentsMargins(16, 18, 16, 18)
        cot.setSpacing(10)
        title = QLabel("CHẤM CÔNG & TÍNH LƯƠNG")
        title.setStyleSheet("font-size: 21px; font-weight: 700; color: #20354D;")
        cot.addWidget(title)
        hang = QHBoxLayout()
        for ten, buoc in [("‹ Tháng trước", -1)]:
            b = nut(ten)
            b.clicked.connect(lambda _, n=buoc: self.doi_thang(n))
            hang.addWidget(b)
        hang.addStretch()
        self.nhan_thang = QLabel()
        self.nhan_thang.setStyleSheet("font-size: 18px; font-weight: 700; color: #20354D;")
        hang.addWidget(self.nhan_thang)
        hang.addStretch()
        b = nut("Tháng sau ›")
        b.clicked.connect(lambda: self.doi_thang(1))
        hang.addWidget(b)
        b = nut("Tháng này")
        b.clicked.connect(self.thang_nay)
        hang.addWidget(b)
        b = nut("Làm mới")
        b.clicked.connect(self.tai_du_lieu)
        hang.addWidget(b)
        cot.addLayout(hang)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setExpanding(True)
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #DCE6EB;
                background: #F7F9FA;
                border-radius: 7px;
                top: -1px;
            }
            QTabWidget::tab-bar {
                alignment: left;
            }
            QTabBar::tab {
                background: #FFFFFF;
                color: #26465D;
                border: 1px solid #CCD8DE;
                border-radius: 7px;
                min-width: 165px;
                min-height: 38px;
                padding: 0 18px;
                margin: 0 6px 7px 0;
                font-size: 14px;
                font-weight: 600;
            }
            QTabBar::tab:selected {
                background: #008A95;
                color: #FFFFFF;
                border-color: #008A95;
            }
            QTabBar::tab:!selected:hover {
                background: #E5F4F5;
                border-color: #008A95;
            }
        """)
        cot.addWidget(self.tabs, 1)
        trang = QWidget()
        layout = QVBoxLayout(trang)
        cuon = QScrollArea()
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(QFrame.Shape.NoFrame)
        than = QWidget()
        cuon.setWidget(than)
        bo = QVBoxLayout(than)
        self.luoi = QGridLayout()
        self.luoi.setSpacing(2)
        for i in range(7):
            self.luoi.setColumnStretch(i, 1)
        bo.addLayout(self.luoi)
        bo.addStretch()
        layout.addWidget(cuon)
        self.tabs.addTab(trang, "Chấm công")
        trang = QWidget()
        bo = QVBoxLayout(trang)
        hang = QHBoxLayout()
        self.tong_quan = QLabel()
        self.tong_quan.setWordWrap(True)
        hang.addWidget(self.tong_quan, 1)
        self.nut_xuat = nut("Xuất Excel", chinh=True)
        self.nut_xuat.clicked.connect(self.xuat_excel)
        hang.addWidget(self.nut_xuat)
        bo.addLayout(hang)
        self.bang_luong = self._bang(["Mã NV", "Họ tên", "Ca sáng", "Ca chiều", "Ca đêm", "Tổng lương"])
        bo.addWidget(self.bang_luong, 1)
        self.tabs.addTab(trang, "Tính lương")
        self.tabs.setIconSize(QSize(18, 18))
        self.tabs.currentChanged.connect(self._cap_nhat_bieu_tuong_tab)
        self._cap_nhat_bieu_tuong_tab(self.tabs.currentIndex())
        self.tai_du_lieu()

    def _cap_nhat_bieu_tuong_tab(self, selected):
        for i in range(2):
            pix = QPixmap(36, 36)
            pix.fill(Qt.GlobalColor.transparent)
            pix.setDevicePixelRatio(2.0)
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen = QPen(QColor("#FFFFFF" if i == selected else "#26465D"))
            pen.setWidthF(1.4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            if i == 0:
                p.drawRoundedRect(2, 4, 14, 12, 2, 2)
                p.drawLine(5, 2, 5, 6)
                p.drawLine(13, 2, 13, 6)
                p.drawLine(2, 8, 16, 8)
                p.drawLine(6, 12, 8, 14)
                p.drawLine(8, 14, 12, 10)
            else:
                p.drawRoundedRect(2, 4, 14, 12, 2, 2)
                p.drawLine(3, 4, 13, 2)
                p.drawRoundedRect(10, 8, 6, 5, 1, 1)
                p.drawPoint(12, 10)
            p.end()
            self.tabs.setTabIcon(i, QIcon(pix))

    def _bang(self, headers):
        b = QTableWidget(0, len(headers))
        b.setHorizontalHeaderLabels(headers)
        b.verticalHeader().hide()
        b.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        b.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        b.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        b.verticalHeader().setDefaultSectionSize(34)
        b.setAlternatingRowColors(True)
        return b

    def showEvent(self, event):
        super().showEvent(event)
        self.tai_du_lieu()

    def doi_thang(self, n):
        self.thang = QDate(self.thang.year, self.thang.month, 1).addMonths(n).toPyDate()
        self.tai_du_lieu()

    def thang_nay(self):
        self.thang = date.today().replace(day=1)
        self.tai_du_lieu()

    def tai_du_lieu(self):
        self.nhan_thang.setText(f"Tháng {self.thang.month:02d} năm {self.thang.year}")
        try:
            self.du_lieu = self.dich_vu.thong_ke_thang(self.thang.year, self.thang.month)
            if self.thang <= self.du_lieu["hien_tai"].date().replace(day=1):
                self.dich_vu.luu_bang_luong_thang(self.thang.year, self.thang.month)
                self.du_lieu = self.dich_vu.thong_ke_thang(self.thang.year, self.thang.month)
        except Exception as exc:
            self.du_lieu = None
            self.nut_xuat.setEnabled(False)
            self.bang_luong.setRowCount(0)
            self.ve_lich()
            QMessageBox.warning(self, "Không tải được chấm công", str(exc))
            return
        self.nut_xuat.setEnabled(bool(self.du_lieu['nhan_vien']))
        self.ve_lich()
        self._dien(self.bang_luong, [[x["MaNV"], x["HoTen"], x["SoCaSang"], x["SoCaChieu"], x["SoCaDem"], _tien(x["TongLuongDuKien"])] for x in self.du_lieu["nhan_vien"]])
        self.tong_quan.setText("Tổng lương theo công đã xác nhận: " + _tien(sum(x["TongLuongDuKien"] for x in self.du_lieu["nhan_vien"])))

    @staticmethod
    def _dien(b, rows):
        b.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, x in enumerate(row):
                b.setItem(i, j, QTableWidgetItem(str(x)))

    def ve_lich(self):
        while self.luoi.count():
            w = self.luoi.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        if not self.du_lieu:
            return
        now = self.du_lieu["hien_tai"]
        nhom = {}
        for x in self.du_lieu["phan_cong"]:
            nhom.setdefault((x["Ngay"], x["MaCa"]), []).append(x)
        for j, ten in enumerate(("T2", "T3", "T4", "T5", "T6", "T7", "CN")):
            l = QLabel(ten)
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l.setStyleSheet("background: #E8EDF1; padding: 6px; font-weight: 600;")
            self.luoi.addWidget(l, 0, j)
        for i, tuan in enumerate(calendar.Calendar().monthdatescalendar(self.thang.year, self.thang.month), 1):
            for j, ngay in enumerate(tuan):
                w = QFrame()
                w.setObjectName("oNgay")
                trong = ngay.month == self.thang.month
                vien = "#008A95" if ngay == now.date() else "#DCE6EB"
                w.setStyleSheet(f"QFrame#oNgay {{background: {'white' if trong else '#E8EDF1'}; border: 1px solid {vien};}}")
                bo = QVBoxLayout(w)
                bo.setContentsMargins(4, 3, 4, 4)
                bo.setSpacing(3)
                l = QLabel(str(ngay.day) if trong else "")
                l.setAlignment(Qt.AlignmentFlag.AlignCenter)
                l.setStyleSheet("font-weight: 600; border: 0;")
                bo.addWidget(l)
                if trong:
                    for ca in self.du_lieu["ca"]:
                        ds = nhom.get((ngay, ca["MaCa"]), [])
                        da = sum(bool(x["DaXacNhanCong"]) for x in ds)
                        mat = sum(bool(x["DaXacNhanCong"] and x["DuCa"]) for x in ds)
                        ten = ca["TenCa"].replace("Ca ", "", 1).capitalize()
                        if not ds:
                            text, bg, fg = f"{ten} · —", "#F1F3F5", "#52697C"
                        elif _ket_thuc(ngay, ca) > now:
                            text, bg, fg = f"{ten} · Chưa hết ca", "#F1F3F5", "#52697C"
                        elif da == len(ds):
                            text, bg, fg = f"✓ {ten} · {mat}/{len(ds)}", "#DDF3E4", "#166534"
                        else:
                            text, bg, fg = f"{ten} · {da}/{len(ds)}", "#FEF3C7", "#92400E"
                        b = QPushButton(text)
                        b.setMinimumHeight(36)
                        b.setMaximumHeight(42)
                        b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                        b.setStyleSheet(f"QPushButton {{background: {bg}; color: {fg}; border: 0; border-radius: 4px; font-size: 11px;}} QPushButton:hover {{border: 1px solid #008A95;}}")
                        b.setEnabled(bool(ds))
                        b.setToolTip(f"{len(ds)} phân công, {da} đã chấm công, {mat} có mặt")
                        b.clicked.connect(lambda checked=False, d=ngay, c=ca, x=ds: self.mo_ca(d, c, x))
                        bo.addWidget(b)
                else:
                    bo.addStretch()
                self.luoi.addWidget(w, i, j)

    def mo_ca(self, ngay, ca, ds):
        dlg = QDialog(self)
        dlg.setWindowTitle(f"{ca['TenCa']} – {ngay:%d/%m/%Y}")
        dlg.resize(850, 470)
        cot = QVBoxLayout(dlg)
        sua = _ket_thuc(ngay, ca) <= self.du_lieu["hien_tai"]
        cot.addWidget(QLabel(f"{ca['TenCa']} | {ngay:%d/%m/%Y} | {len(ds)} nhân viên"))
        if not sua:
            cot.addWidget(QLabel("Chỉ chấm công sau khi ca kết thúc."))
        b = self._bang(["Mã NV", "Họ tên", "Vị trí", "Chấm công"])
        b.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        ds = sorted(ds, key=lambda x: str(x["MaViTri"]))
        b.setRowCount(len(ds))
        o_chon = {}
        for i, x in enumerate(ds):
            for j, v in enumerate((x["MaNV"], x["HoTen"], x["TenViTri"] or x["MaViTri"])):
                b.setItem(i, j, QTableWidgetItem(str(v)))
            o = QComboBox()
            o.addItem("Chưa xác nhận", None)
            o.addItem("Có mặt", True)
            o.addItem("Vắng mặt", False)
            o.setCurrentIndex((1 if x["DuCa"] else 2) if x["DaXacNhanCong"] else 0)
            o.setEnabled(sua)
            b.setCellWidget(i, 3, o)
            o_chon[x["MaNV"]] = (x["MaViTri"], o)
        if sua:
            tat = nut("Có mặt tất cả")
            tat.clicked.connect(lambda: [o.setCurrentIndex(1) for _, o in o_chon.values()])
            cot.addWidget(tat)
        cot.addWidget(b)
        hang = QHBoxLayout()
        hang.addStretch()
        dong = nut("Đóng")
        dong.clicked.connect(dlg.reject)
        hang.addWidget(dong)
        if sua:
            luu = nut("Lưu chấm công", chinh=True)
            def ghi():
                if any(o.currentIndex() == 0 for _, o in o_chon.values()):
                    QMessageBox.warning(dlg, "Chưa đủ thông tin", "Chọn Có mặt hoặc Vắng mặt cho tất cả nhân viên.")
                    return
                try:
                    self.dich_vu.cham_cong_ca(ngay, ca["MaCa"], {ma: (vt, o.currentData()) for ma, (vt, o) in o_chon.items()})
                except Exception as exc:
                    QMessageBox.warning(dlg, "Không lưu được", str(exc))
                    return
                dlg.accept()
            luu.clicked.connect(ghi)
            hang.addWidget(luu)
        cot.addLayout(hang)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.tai_du_lieu()

    def xuat_excel(self):
        if not self.du_lieu:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Xuất bảng lương",
            f"Bang_luong_{self.thang:%Y_%m}.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.utils import get_column_letter
            data = self.dich_vu.thong_ke_thang(self.thang.year, self.thang.month)
            if any(x["DaXacNhanCong"] and x["DuCa"] and x["DonGiaCa"] is None for x in data["phan_cong"]):
                raise ValueError("Có ca thiếu đơn giá, không thể xuất bảng lương.")
            wb = Workbook()
            ws = wb.active
            ws.title = "Bảng lương"
            ws.merge_cells("A1:G1")
            ws["A1"] = f"BẢNG LƯƠNG THÁNG {self.thang:%m/%Y}"
            ws["A1"].font = Font(bold=True, size=16, color="20354D")
            ws["A1"].alignment = Alignment(horizontal="center")
            ws.merge_cells("A2:G2")
            ws["A2"] = "Tính theo công đã xác nhận; không phải chứng từ đã trả lương."
            ws.append(["STT", "Mã NV", "Họ tên", "Ca sáng", "Ca chiều", "Ca đêm", "Tổng lương (VNĐ)"])
            def ghi_text(sheet, row, col, value):
                cell = sheet.cell(row, col, str(value))
                cell.data_type = "s"
            for i, x in enumerate(data["nhan_vien"], 1):
                ws.append([i, None, None, x["SoCaSang"], x["SoCaChieu"], x["SoCaDem"], int(x["TongLuongDuKien"])])
                ghi_text(ws, ws.max_row, 2, x["MaNV"])
                ghi_text(ws, ws.max_row, 3, x["HoTen"])
                ws.cell(ws.max_row, 7).number_format = '#,##0'
            last = ws.max_row
            ws.append(["TỔNG CỘNG", None, None, *[sum(x[k] for x in data["nhan_vien"]) for k in ("SoCaSang","SoCaChieu","SoCaDem")], int(sum(x["TongLuongDuKien"] for x in data["nhan_vien"]))])
            ws.cell(ws.max_row, 7).number_format = '#,##0'
            for cell in ws[ws.max_row]:
                cell.font = Font(bold=True)
            ws.auto_filter.ref = f"A3:G{last}"
            ws.freeze_panes = "D4"
            detail = wb.create_sheet("Chi tiết chấm công")
            detail.append(["Ngày", "Mã NV", "Họ tên", "Ca", "Vị trí", "Trạng thái", "Đơn giá ca (VNĐ)", "Tiền công (VNĐ)"])
            for x in sorted(data["phan_cong"], key=lambda x:(x["Ngay"], x["GioBatDau"], str(x["MaViTri"]))):
                status = ("Có mặt" if x["DuCa"] else "Vắng mặt") if x["DaXacNhanCong"] else ("Chưa chấm công" if _ket_thuc(x["Ngay"], x)<=data["hien_tai"] else "Chưa hết ca")
                detail.append([x["Ngay"], None, None, None, None, status, x["DonGiaCa"], x["TienCa"]])
                n = detail.max_row
                for c,v in [(2,x["MaNV"]),(3,x["HoTen"]),(4,x["TenCa"]),(5,x["TenViTri"] or x["MaViTri"])]:
                    ghi_text(detail,n,c,v)
                detail.cell(n,1).number_format = "dd/mm/yyyy"
                for c in (7,8):
                    detail.cell(n,c).number_format = '#,##0'
            detail.freeze_panes = "D2"
            detail.auto_filter.ref = detail.dimensions
            for sheet, header, widths in [(ws,3,[12,14,30,13,13,13,23]),(detail,1,[16,14,30,15,30,21,22,22])]:
                for cell in sheet[header]:
                    cell.fill = PatternFill("solid", fgColor="008A95")
                    cell.font = Font(bold=True,color="FFFFFF")
                for i,w in enumerate(widths,1):
                    sheet.column_dimensions[get_column_letter(i)].width = w
            wb.save(path)
            QMessageBox.information(self, "Xuất thành công", path)
        except Exception as exc:
            QMessageBox.warning(self, "Không xuất được Excel", str(exc))
