"""Quản lý tra cứu lượt gửi và thanh toán, chỉ xem (không thu tiền)."""

from html import escape
from pathlib import Path
from datetime import datetime
from decimal import Decimal

from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QTextDocument, QPageSize, QPageLayout, QPdfWriter
from PyQt6.QtCore import QMarginsF
from app.ui.manager.ca_lam_phan_cong import nut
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
        self.resize(620, 520)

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
        form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        form.setContentsMargins(12, 8, 12, 8)

        phi_mat_the = luot.get("PhiMatThe") or 0
        so_tien = luot.get("SoTien")
        phi_gui = Decimal(str(so_tien)) - Decimal(str(phi_mat_the)) if so_tien is not None else None

        da_ra = luot.get("TrangThai") == "DaRa"
        cac_truong = [
            ("Mã lượt gửi", luot.get("MaLuot")),
            ("Biển số", luot.get("BienSoVao")),
            ("Loại xe", luot.get("TenLoai") or luot.get("MaLoai")),
            ("Mã thẻ RFID", luot.get("MaRFID") or luot.get("MaThe")),
            ("Khu vực", luot.get("TenKhu")),
            ("Giờ vào", hien_ngay(luot.get("GioVao"))),
            ("Giờ ra", hien_ngay(luot.get("GioRa"))),
            ("Thời gian gửi", hien_thoi_luong(luot.get("GioVao"), luot.get("GioRa"))),
            ("Trạng thái", "Đã ra" if da_ra else "Đang gửi"),
            ("Nhân viên nhận xe", luot.get("NhanVienVao")),
        ]
        if luot.get("MaBBMT"):
            cac_truong.append(("Biên bản mất thẻ", luot["MaBBMT"]))
        if da_ra:
            cac_truong.extend([
                ("Nhân viên thu tiền", luot.get("NhanVienThu")),
                ("Phí gửi xe", hien_tien(phi_gui)),
            ])
            if luot.get("MaBBMT") or phi_mat_the:
                cac_truong.append(("Phí mất thẻ", hien_tien(phi_mat_the)))
            cac_truong.append(("Tổng tiền đã thanh toán", hien_tien(so_tien)))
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
        hang = QHBoxLayout()
        hang.addStretch()
        if luot.get("TrangThai") == "DaRa" and luot.get("SoTien") is not None:
            in_phieu = nut("Xuất phiếu thanh toán", chinh=True)
            in_phieu.clicked.connect(lambda: self.xuat_phieu(luot))
            hang.addWidget(in_phieu)
        hang.addWidget(nut_dong)
        cot.addLayout(hang)

    def xuat_phieu(self, luot):
        if luot.get("TrangThai") != "DaRa" or luot.get("SoTien") is None:
            return
        ma = "".join(c if c.isalnum() else "_" for c in str(luot["MaLuot"]))
        path, _ = QFileDialog.getSaveFileName(self, "Xuất phiếu thanh toán", f"Phieu_thanh_toan_{ma}.pdf", "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        try:
            tong = Decimal(str(luot["SoTien"]))
            mat = Decimal(str(luot.get("PhiMatThe") or 0))
            rows = [
                ("Mã lượt gửi", luot["MaLuot"]),
                ("Biển số", luot.get("BienSoVao")),
                ("Loại xe", luot.get("TenLoai")),
                ("Giờ vào", hien_ngay(luot.get("GioVao"))),
                ("Giờ ra", hien_ngay(luot.get("GioRa"))),
                ("Thời gian gửi", hien_thoi_luong(luot.get("GioVao"), luot.get("GioRa"))),
                ("Nhân viên thu tiền", luot.get("NhanVienThu")),
                ("Phí gửi xe", hien_tien(tong-mat)),
                ("Phí mất thẻ", hien_tien(mat)),
                ("TỔNG TIỀN ĐÃ THANH TOÁN", hien_tien(tong)),
            ]
            body = "".join(f"<tr><td style='padding:4px'>{escape(str(k))}</td><td style='padding:4px'>{escape(str(v if v is not None else '—'))}</td></tr>" for k,v in rows)
            doc = QTextDocument()
            doc.setHtml("<html><body style='font-family:Arial;font-size:10pt'><h3 align='center'>BÃI GIỮ XE QUA ĐÊM</h3><h2 align='center'>PHIẾU THANH TOÁN</h2><p align='center'>Bản trích xuất từ lịch sử giao dịch</p><hr><table width='100%' cellspacing='0'>" + body + "</table><hr><p align='center'>Cảm ơn quý khách!</p><p>Phiếu xác nhận khoản tiền đã thu, không phải hóa đơn thuế.</p></body></html>")
            pdf = QPdfWriter(path)
            pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A5))
            pdf.setPageMargins(QMarginsF(12,12,12,12), QPageLayout.Unit.Millimeter)
            pdf.setResolution(144)
            pdf.setTitle("Phiếu thanh toán gửi xe")
            doc.print(pdf)
            del pdf
            if not Path(path).is_file() or not Path(path).stat().st_size:
                raise RuntimeError("Không tạo được PDF.")
            QMessageBox.information(self, "Đã xuất phiếu", path)
        except Exception as exc:
            QMessageBox.warning(self, "Không xuất được phiếu", str(exc))


class GiaoDienLuotGuiThanhToan(QWidget):
    def __init__(self, nguoi_dung, parent=None):
        super().__init__(parent)
        self.nguoi_dung = nguoi_dung
        self.dich_vu = TraCuuLuotGuiService()
        self.du_lieu = []
        self.trang = 1
        self.tong_trang = 1
        self.ket_qua = {}
        self.bo_loc = {}
        self.tao_giao_dien()
        self.tai_du_lieu()

    def tao_giao_dien(self):
        cot = QVBoxLayout(self)
        cot.setContentsMargins(15, 15, 15, 15)
        cot.setSpacing(12)

        tieu_de = QLabel("LƯỢT GỬI & THANH TOÁN")
        tieu_de.setStyleSheet("font-size: 21px; font-weight: 700; color: #20354D;")
        cot.addWidget(tieu_de)
        mo_ta = QLabel("Tra cứu lịch sử xe vào/ra và số tiền đã thu. Chỉ xem, không thu tiền tại đây.")
        mo_ta.setStyleSheet("color: #6A7C8E;")
        mo_ta.setWordWrap(True)
        cot.addWidget(mo_ta)

        hang_tim = QHBoxLayout()
        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText("Tìm biển số hoặc mã lượt gửi...")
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
        self.o_loai_xe = QComboBox()
        for ten, ma in [("Tất cả xe", ""), ("Xe máy", "LX01"), ("Xe khách", "LX02"),
                        ("Xe tải", "LX03"), ("Xe container", "LX04")]:
            self.o_loai_xe.addItem(ten, ma)
        for o in (self.o_trang_thai, self.o_loai_xe):
            hang_loc.addWidget(o, 1)
            o.currentIndexChanged.connect(self.tai_du_lieu)
        cot.addLayout(hang_loc)

        hang_ngay = QHBoxLayout()
        self.chon_ngay = QCheckBox("Lọc thời gian")
        self.chon_ngay.toggled.connect(self.bat_tat_ngay)
        hang_ngay.addWidget(self.chon_ngay)
        self.o_kieu_ngay = QComboBox()
        self.o_kieu_ngay.addItem("Ngày vào", "vao")
        self.o_kieu_ngay.addItem("Ngày ra", "ra")
        self.o_kieu_ngay.setEnabled(False)
        hang_ngay.addWidget(self.o_kieu_ngay)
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
        self.o_kieu_ngay.currentIndexChanged.connect(self.tai_du_lieu)
        self.tu_ngay.dateChanged.connect(self.tai_du_lieu)
        self.den_ngay.dateChanged.connect(self.tai_du_lieu)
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
            "Khu vực", "Trạng thái", "Thanh toán", "Số tiền",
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
        self.nut_truoc = nut("‹ Trước")
        self.nut_truoc.clicked.connect(lambda: self.doi_trang(-1))
        hang_duoi.addWidget(self.nut_truoc)
        self.nhan_trang = QLabel("1/1")
        hang_duoi.addWidget(self.nhan_trang)
        self.nut_sau = nut("Sau ›")
        self.nut_sau.clicked.connect(lambda: self.doi_trang(1))
        hang_duoi.addWidget(self.nut_sau)
        self.nut_xuat = nut("Xuất Excel", chinh=True)
        self.nut_xuat.clicked.connect(self.xuat_excel)
        hang_duoi.addWidget(self.nut_xuat)
        self.nut_chi_tiet = QPushButton("Xem chi tiết")
        self.nut_chi_tiet.clicked.connect(self.mo_chi_tiet)
        hang_duoi.addWidget(self.nut_chi_tiet)
        cot.addLayout(hang_duoi)

    def bat_tat_ngay(self, bat):
        self.tu_ngay.setEnabled(bat)
        self.den_ngay.setEnabled(bat)
        self.o_kieu_ngay.setEnabled(bat)
        self.tai_du_lieu()

    def tai_du_lieu(self, *_):
        tu = self.tu_ngay.date().toPyDate() if self.chon_ngay.isChecked() else None
        den = self.den_ngay.date().toPyDate() if self.chon_ngay.isChecked() else None
        self.bo_loc = dict(tu_khoa=self.o_tim.text(), trang_thai=self.o_trang_thai.currentData() or "",
                           ma_loai=self.o_loai_xe.currentData() or "", tu_ngay=tu, den_ngay=den,
                           theo_ngay=self.o_kieu_ngay.currentData())
        self._tai_trang(1)

    def doi_trang(self, buoc):
        self._tai_trang(self.trang + buoc)

    def _tai_trang(self, trang):
        try:
            self.ket_qua = self.dich_vu.tim_kiem(self.nguoi_dung, **self.bo_loc, trang=trang)
            self.du_lieu = self.ket_qua["danh_sach"]
            self.trang = self.ket_qua["trang"]
            self.tong_trang = self.ket_qua["tong_trang"]
        except Exception as loi:
            self.du_lieu = []
            self.ket_qua = {}
            self.trang = self.tong_trang = 1
            self.hien_thi_du_lieu()
            QMessageBox.warning(self, "Không tra cứu được", str(loi))
            return
        self.hien_thi_du_lieu()

    def hien_thi_du_lieu(self):
        self.bang.setRowCount(0)
        for i, dong in enumerate(self.du_lieu):
            self.bang.insertRow(i)
            da_thu = dong.get("TrangThai") == "DaRa" and dong.get("SoTien") is not None
            trang_thai = "Đang gửi" if dong.get("TrangThai") == "DangGui" else "Đã ra"
            ttoan = "Đã thanh toán" if da_thu else "Chưa thanh toán"
            cot = [
                dong.get("BienSoVao") or "—",
                dong.get("TenLoai") or dong.get("MaLoai") or "—",
                hien_ngay(dong.get("GioVao")),
                hien_ngay(dong.get("GioRa")),
                dong.get("TenKhu") or "—",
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

        tong = self.ket_qua.get("tong", 0)
        self.nhan_thong_ke.setText(
            f"Tổng lượt gửi: {tong}   |   Đang gửi: {self.ket_qua.get('dang_gui', 0)}   |   Đã ra: {self.ket_qua.get('da_ra', 0)}"
        )
        dau = (self.trang-1)*self.dich_vu.GIOI_HAN+1 if self.du_lieu else 0
        cuoi = dau+len(self.du_lieu)-1 if self.du_lieu else 0
        self.nhan_gioi_han.setText(f"Hiển thị {dau}–{cuoi} / {tong} lượt")
        self.nhan_trang.setText(f"{self.trang}/{self.tong_trang}")
        self.nut_truoc.setEnabled(self.trang > 1)
        self.nut_sau.setEnabled(self.trang < self.tong_trang)
        self.nut_xuat.setEnabled(bool(tong))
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

    def xuat_excel(self):
        if not self.ket_qua.get("tong"):
            return
        path, _ = QFileDialog.getSaveFileName(self, "Xuất lịch sử lượt gửi", "Lich_su_luot_gui.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill
            from openpyxl.utils import get_column_letter
            rows = self.dich_vu.tim_kiem(self.nguoi_dung, **self.bo_loc, xuat=True)
            wb = Workbook()
            ws = wb.active
            ws.title = "Lượt gửi"
            ws.append(["Mã lượt", "Biển số", "Loại xe", "Khu vực", "Giờ vào", "Giờ ra", "Trạng thái", "Thanh toán", "Phí mất thẻ (VNĐ)", "Số tiền (VNĐ)"])
            for d in rows:
                paid = d.get("TrangThai") == "DaRa" and d.get("SoTien") is not None
                ws.append([None,None,None,None,d.get("GioVao"),d.get("GioRa"),
                           "Đã ra" if d.get("TrangThai") == "DaRa" else "Đang gửi",
                           "Đã thanh toán" if paid else "Chưa thanh toán",
                           d.get("PhiMatThe") if paid else None,d.get("SoTien") if paid else None])
                n=ws.max_row
                for j,v in enumerate([d.get("MaLuot"),d.get("BienSoVao"),d.get("TenLoai") or d.get("MaLoai"),d.get("TenKhu")],1):
                    cell=ws.cell(n,j,str(v or ""))
                    cell.data_type="s"
                for j in (5,6):
                    ws.cell(n,j).number_format="dd/mm/yyyy hh:mm"
                for j in (9,10):
                    ws.cell(n,j).number_format="#,##0"
            for c in ws[1]:
                c.fill=PatternFill("solid",fgColor="008A95")
                c.font=Font(bold=True,color="FFFFFF")
            for j,w in enumerate([26,16,20,24,24,24,16,22,24,22],1):
                ws.column_dimensions[get_column_letter(j)].width=w
            ws.freeze_panes="C2"
            ws.auto_filter.ref=ws.dimensions
            wb.save(path)
            QMessageBox.information(self,"Đã xuất",f"Đã xuất {len(rows)} lượt theo bộ lọc vào:\n{path}")
        except Exception as exc:
            QMessageBox.warning(self,"Không xuất được Excel",str(exc))
