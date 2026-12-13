
"""Giao diện quản lý nhân viên, trạng thái làm việc và mật khẩu."""

import re

from PyQt6.QtCore import QDate, QRegularExpression
from PyQt6.QtGui import QColor, QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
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

from app.services.quan_ly_nhan_vien import QuanLyNhanVienService
from app.services.quan_ly_ca_lam import QuanLyCaLamService
from app.services.dong_bo_google_forms import dong_bo_nhan_vien
from app.services.xac_thuc import kiem_tra_mat_khau_moi


TRANG_THAI = [
    ("Đang làm", "DangLam"),
    ("Tạm nghỉ", "TamNghi"),
    ("Nghỉ việc", "NghiViec"),
]

TEN_TRANG_THAI = {
    ma: ten for ten, ma in TRANG_THAI
}

TEN_TRANG_THAI_TK = {
    "HoatDong": "Hoạt động",
    "BiKhoa": "Bị khóa",
    "Khoa": "Bị khóa",
    "NgungHoatDong": "Ngừng hoạt động",
}

# Dùng chung cho toàn bộ nút thao tác.
STYLE_NUT = """
    QPushButton {
        background-color: #EAF8F9;
        color: #006F79;
        border: 1px solid #B8DFE3;
        border-radius: 7px;
        padding: 6px 12px;
        font-weight: 600;
        font-size: 12px;
    }

    QPushButton:hover {
        background-color: #D5F0F2;
    }

    QPushButton:pressed {
        background-color: #BFE7EA;
    }
"""


class HopThoaiNhanVien(QDialog):
    def __init__(
        self,
        nv=None,
        ten_du_kien="",
        parent=None,
    ):
        super().__init__(parent)

        self.nv = nv

        self.setWindowTitle(
            "Sửa thông tin nhân viên"
            if nv else "Thêm nhân viên"
        )
        self.setMinimumWidth(555)

        self.tao_giao_dien(ten_du_kien)

        if nv:
            self.hien_thi_nhan_vien(nv)

    def tao_giao_dien(self, ten_du_kien):
        cot = QVBoxLayout(self)
        cot.setContentsMargins(22, 20, 22, 18)
        cot.setSpacing(18)

        form = QFormLayout()
        form.setSpacing(12)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow
        )

        self.o_ho_ten = QLineEdit()
        self.o_ho_ten.setPlaceholderText(
            "Nhập họ và tên"
        )

        self.o_sdt = QLineEdit()
        self.o_sdt.setPlaceholderText(
            "10 chữ số, bắt đầu bằng 0"
        )
        self.o_sdt.setMaxLength(10)
        self.o_sdt.setValidator(
            QRegularExpressionValidator(
                QRegularExpression(r"[0-9]{0,10}"),
                self.o_sdt,
            )
        )

        self.o_cccd = QLineEdit()
        self.o_cccd.setPlaceholderText("12 chữ số")
        self.o_cccd.setMaxLength(12)
        self.o_cccd.setValidator(
            QRegularExpressionValidator(
                QRegularExpression(r"[0-9]{0,12}"),
                self.o_cccd,
            )
        )

        self.o_email = QLineEdit()
        self.o_email.setPlaceholderText(
            "Ví dụ: nhanvien@gmail.com"
        )

        self.o_ngay_sinh = QLineEdit()
        self.o_ngay_sinh.setInputMask(
            "00/00/0000;_"
        )

        self.o_ngay_vao = QDateEdit()
        self.o_ngay_vao.setCalendarPopup(True)
        self.o_ngay_vao.setDisplayFormat(
            "dd/MM/yyyy"
        )
        self.o_ngay_vao.setDate(
            QDate.currentDate()
        )

        for o in (
            self.o_ho_ten,
            self.o_sdt,
            self.o_cccd,
            self.o_email,
            self.o_ngay_sinh,
            self.o_ngay_vao,
        ):
            o.setMinimumWidth(295)
            o.setMinimumHeight(30)

        form.addRow(
            "Họ tên *:", self.o_ho_ten
        )
        form.addRow(
            "Số điện thoại *:", self.o_sdt
        )
        form.addRow(
            "CCCD *:", self.o_cccd
        )
        form.addRow(
            "Email *:", self.o_email
        )
        form.addRow(
            "Ngày sinh *:", self.o_ngay_sinh
        )
        form.addRow(
            "Ngày vào làm *:", self.o_ngay_vao
        )

        if self.nv is None:
            self.o_ten_dang_nhap = QLineEdit(
                ten_du_kien
            )
            self.o_ten_dang_nhap.setReadOnly(True)
            self.o_ten_dang_nhap.setMinimumHeight(30)

            self.o_ten_dang_nhap.setStyleSheet("""
                QLineEdit {
                    background: #F1F5F9;
                    color: #64748B;
                    border: 1px solid #D7E1EA;
                    border-radius: 5px;
                    padding: 5px;
                }
            """)

            self.o_ten_dang_nhap.setToolTip(
                "Tên dự kiến; mã chính thức "
                "được xác nhận khi lưu."
            )

            form.addRow(
                "Tên đăng nhập:",
                self.o_ten_dang_nhap,
            )

        else:
            self.o_trang_thai = QComboBox()
            self.o_trang_thai.setMinimumHeight(30)

            for ten, ma in TRANG_THAI:
                self.o_trang_thai.addItem(
                    ten, ma
                )

            form.addRow(
                "Trạng thái:",
                self.o_trang_thai,
            )

        cot.addLayout(form)

        nut = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )

        nut.button(
            QDialogButtonBox.StandardButton.Save
        ).setText("Lưu")

        nut.button(
            QDialogButtonBox.StandardButton.Cancel
        ).setText("Hủy")

        nut.accepted.connect(self.xac_nhan)
        nut.rejected.connect(self.reject)

        cot.addWidget(nut)
        self.o_ho_ten.setFocus()

    def hien_thi_nhan_vien(self, nv):
        self.o_ho_ten.setText(
            nv.get("HoTen") or ""
        )
        self.o_sdt.setText(
            nv.get("SDT") or ""
        )
        self.o_cccd.setText(
            nv.get("CCCD") or ""
        )
        self.o_email.setText(
            nv.get("Email") or ""
        )

        ngay_sinh = nv.get("NgaySinh")

        if ngay_sinh:
            self.o_ngay_sinh.setText(
                ngay_sinh.strftime("%d/%m/%Y")
            )

        ngay_vao = nv.get("NgayVaoLam")

        if ngay_vao:
            self.o_ngay_vao.setDate(
                QDate(
                    ngay_vao.year,
                    ngay_vao.month,
                    ngay_vao.day,
                )
            )

        vi_tri = self.o_trang_thai.findData(
            nv.get("TrangThaiLamViec")
        )

        if vi_tri >= 0:
            self.o_trang_thai.setCurrentIndex(
                vi_tri
            )

    def lay_du_lieu(self):
        ngay_sinh = QDate.fromString(
            self.o_ngay_sinh.text(),
            "dd/MM/yyyy",
        )

        return {
            "HoTen": self.o_ho_ten.text().strip(),
            "SDT": self.o_sdt.text().strip(),
            "CCCD": self.o_cccd.text().strip(),
            "Email": self.o_email.text().strip(),
            "NgaySinh": ngay_sinh.toPyDate(),
            "NgayVaoLam": (
                self.o_ngay_vao.date().toPyDate()
            ),
            "TrangThaiLamViec": (
                self.o_trang_thai.currentData()
                if self.nv else "DangLam"
            ),
        }

    def xac_nhan(self):
        def bao_loi(tieu_de, noi_dung, o):
            QMessageBox.warning(
                self, tieu_de, noi_dung
            )
            o.setFocus()

        if not self.o_ho_ten.text().strip():
            bao_loi(
                "Thiếu thông tin",
                "Vui lòng nhập họ tên.",
                self.o_ho_ten,
            )
            return

        sdt = self.o_sdt.text().strip()

        if not re.fullmatch(r"0[0-9]{9}", sdt):
            bao_loi(
                "Số điện thoại",
                "Số điện thoại phải đúng 10 chữ số "
                "và bắt đầu bằng 0.",
                self.o_sdt,
            )
            return

        if not re.fullmatch(
            r"[0-9]{12}",
            self.o_cccd.text().strip(),
        ):
            bao_loi(
                "CCCD",
                "CCCD phải đúng 12 chữ số.",
                self.o_cccd,
            )
            return

        if not re.fullmatch(
            r"[^\s@]+@[^\s@]+\.[^\s@]+",
            self.o_email.text().strip(),
        ):
            bao_loi(
                "Email",
                "Vui lòng nhập email hợp lệ.",
                self.o_email,
            )
            return

        ngay_sinh = QDate.fromString(
            self.o_ngay_sinh.text(),
            "dd/MM/yyyy",
        )

        if (
            not ngay_sinh.isValid()
            or ngay_sinh >= QDate.currentDate()
        ):
            bao_loi(
                "Ngày sinh",
                "Nhập ngày sinh hợp lệ "
                "theo dd/mm/yyyy.",
                self.o_ngay_sinh,
            )
            return

        if self.o_ngay_vao.date() < ngay_sinh:
            bao_loi(
                "Ngày vào làm",
                "Ngày vào làm không thể "
                "trước ngày sinh.",
                self.o_ngay_vao,
            )
            return

        self.accept()


class HopThoaiDatLaiMatKhau(QDialog):
    """Nhap mat khau moi truoc khi ghi vao co so du lieu."""

    def __init__(self, nv, service, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Đặt lại mật khẩu")
        self.setMinimumWidth(480)
        self.service = service
        self.mat_khau = None
        cot = QVBoxLayout(self)
        form = QFormLayout()
        form.addRow("Mã nhân viên:", QLabel(nv["MaNV"]))
        form.addRow("Tên đăng nhập:", QLabel(nv["TenDangNhap"]))

        self.o_mat_khau = QLineEdit(self.service._sinh_mat_khau())
        self.o_mat_khau.setEchoMode(QLineEdit.EchoMode.Normal)
        form.addRow("Mật khẩu mới:", self.o_mat_khau)
        cot.addLayout(form)

        nhan = QLabel("Có thể chỉnh mật khẩu mới. Mật khẩu cũ chỉ hết hiệu lực sau khi xác nhận. Tối thiểu 8 ký tự.")
        nhan.setWordWrap(True)
        cot.addWidget(nhan)

        hang = QHBoxLayout()
        nut_tao = QPushButton("Tạo ngẫu nhiên")
        nut_tao.clicked.connect(self.tao_ngau_nhien)
        hang.addWidget(nut_tao)
        hang.addStretch()
        nut_huy = QPushButton("Hủy")
        nut_huy.clicked.connect(self.reject)
        hang.addWidget(nut_huy)
        nut_luu = QPushButton("Xác nhận đặt lại")
        nut_luu.clicked.connect(self.xac_nhan)
        hang.addWidget(nut_luu)
        cot.addLayout(hang)
        self.o_mat_khau.setFocus()
        self.o_mat_khau.selectAll()

    def tao_ngau_nhien(self):
        self.o_mat_khau.setText(self.service._sinh_mat_khau())
        self.o_mat_khau.setFocus()
        self.o_mat_khau.selectAll()

    def xac_nhan(self):
        mat_khau = self.o_mat_khau.text()
        try:
            kiem_tra_mat_khau_moi(mat_khau)
        except ValueError as exc:
            QMessageBox.warning(self, "Mật khẩu không hợp lệ", str(exc))
            return
        self.mat_khau = mat_khau
        self.o_mat_khau.clear()
        self.accept()

    def reject(self):
        self.mat_khau = None
        self.o_mat_khau.clear()
        super().reject()


class HopThoaiTaiKhoanMoi(QDialog):
    """Hiển thị mật khẩu lúc cấp hoặc đặt lại."""

    def __init__(
        self,
        ket_qua,
        parent=None,
    ):
        super().__init__(parent)

        self.setWindowTitle(
            "Thông tin tài khoản"
        )
        self.setMinimumWidth(480)

        cot = QVBoxLayout(self)
        form = QFormLayout()

        self.o_ten = QLineEdit(
            ket_qua["TenDangNhap"]
        )
        self.o_ten.setReadOnly(True)

        self.o_mat_khau = QLineEdit(
            ket_qua["MatKhauBanDau"]
        )
        self.o_mat_khau.setReadOnly(True)

        form.addRow(
            "Mã nhân viên:",
            QLabel(ket_qua["MaNV"]),
        )
        form.addRow(
            "Tên đăng nhập:",
            self.o_ten,
        )
        form.addRow(
            "Mật khẩu mới:",
            self.o_mat_khau,
        )

        cot.addLayout(form)

        hang = QHBoxLayout()

        nut_copy = QPushButton(
            "Sao chép mật khẩu"
        )
        nut_copy.clicked.connect(
            lambda: QApplication.clipboard().setText(
                self.o_mat_khau.text()
            )
        )

        nut_dong = QPushButton(
            "Đã lưu thông tin"
        )
        nut_dong.clicked.connect(
            self.accept
        )

        hang.addWidget(nut_copy)
        hang.addStretch()
        hang.addWidget(nut_dong)
        cot.addLayout(hang)

    def done(self, ket_qua):
        clipboard = QApplication.clipboard()

        if (
            clipboard.text()
            == self.o_mat_khau.text()
        ):
            clipboard.clear()

        self.o_mat_khau.clear()
        super().done(ket_qua)


class GiaoDienQuanLyNhanVien(QWidget):
    def __init__(self, nguoi_dung=None):
        super().__init__()

        self.service = QuanLyNhanVienService(
            nguoi_dung
        )
        self.danh_sach = []
        self.trang = 1
        self.tong_trang = 1
        self.kich_thuoc_trang = 25
        self.bo_loc = ("", "DangLam")

        self.tao_giao_dien()
        self.tai_du_lieu()

    def tao_giao_dien(self):
        cot = QVBoxLayout(self)
        cot.setContentsMargins(0, 0, 0, 0)
        cot.setSpacing(12)

        tieu_de = QLabel(
            "QUẢN LÝ NHÂN VIÊN"
        )
        tieu_de.setStyleSheet(
            "font-size: 21px;"
            "font-weight: 700;"
            "color: #20354A;"
        )
        cot.addWidget(tieu_de)

        mo_ta = QLabel(
            "Theo dõi hồ sơ, liên hệ, tình trạng "
            "làm việc và tài khoản của nhân viên."
        )
        mo_ta.setStyleSheet(
            "color: #6A8198;"
            "font-size: 14px;"
        )
        cot.addWidget(mo_ta)

        # ===== TÌM KIẾM =====
        hang_tim = QHBoxLayout()

        self.o_tim_kiem = QLineEdit()
        self.o_tim_kiem.setPlaceholderText(
            "Tìm mã NV, họ tên, SĐT "
            "hoặc tên đăng nhập..."
        )
        self.o_tim_kiem.returnPressed.connect(
            self.tim_kiem
        )
        hang_tim.addWidget(
            self.o_tim_kiem, 1
        )
        
        
        self.loc_trang_thai = QComboBox()

        self.loc_trang_thai.addItem(
            "Tất cả trạng thái", ""
        )
        self.loc_trang_thai.addItem(
            "Đang làm", "DangLam"
        )
        self.loc_trang_thai.addItem(
            "Tạm nghỉ", "TamNghi"
        )
        self.loc_trang_thai.addItem(
            "Nghỉ việc", "NghiViec"
        )

        # Mặc định chỉ xem người đang làm.
        self.loc_trang_thai.setCurrentIndex(1)
        self.loc_trang_thai.setMinimumWidth(155)
        self.loc_trang_thai.setMinimumHeight(32)

        self.loc_trang_thai.currentIndexChanged.connect(
            self.tim_kiem
        )

        hang_tim.addWidget(self.loc_trang_thai)


        nut_tim = QPushButton("Tìm")
        nut_tim.clicked.connect(
            self.tim_kiem
        )

        nut_lam_moi = QPushButton(
            "Làm mới"
        )
        nut_lam_moi.clicked.connect(
            self.lam_moi
        )

        for nut in (nut_tim, nut_lam_moi):
            nut.setMinimumHeight(32)
            nut.setStyleSheet(STYLE_NUT)
            hang_tim.addWidget(nut)

        cot.addLayout(hang_tim)

        # ===== THAO TÁC NHÂN VIÊN =====
        hang_nut = QHBoxLayout()
        hang_nut.setSpacing(9)

        self.nut_them = QPushButton(
            "Thêm nhân viên"
        )
        self.nut_sua = QPushButton(
            "Sửa thông tin"
        )
        self.nut_trang_thai = QPushButton(
            "Đổi trạng thái"
        )
        self.nut_dat_lai = QPushButton(
            "Đặt lại mật khẩu"
        )

        self.nut_them.clicked.connect(
            self.them_nhan_vien
        )
        self.nut_sua.clicked.connect(
            self.sua_nhan_vien
        )
        self.nut_trang_thai.clicked.connect(
            self.doi_trang_thai
        )
        self.nut_dat_lai.clicked.connect(
            self.dat_lai_mat_khau
        )

        for nut in (
            self.nut_them,
            self.nut_sua,
            self.nut_trang_thai,
            self.nut_dat_lai,
        ):
            nut.setMinimumHeight(34)
            nut.setMinimumWidth(145)
            nut.setStyleSheet(STYLE_NUT)
            hang_nut.addWidget(nut)

        hang_nut.addStretch()
        cot.addLayout(hang_nut)

        nut_dong_bo = QPushButton("Đồng bộ nhân viên lên Google Forms")
        nut_dong_bo.setStyleSheet(STYLE_NUT)
        nut_dong_bo.setMinimumHeight(34)
        nut_dong_bo.clicked.connect(self.dong_bo_google_forms)
        cot.addWidget(nut_dong_bo)

        # ===== BẢNG NHÂN VIÊN =====
        self.nhan_tong = QLabel("")
        self.nhan_tong.setStyleSheet(
            "font-weight: 600;"
            "color: #20354A;"
        )
        cot.addWidget(
            self.nhan_tong
        )

        self.bang = QTableWidget()
        self.bang.setColumnCount(8)

        self.bang.setHorizontalHeaderLabels([
            "Mã NV",
            "Họ tên",
            "Số điện thoại",
            "Email",
            "Ngày vào làm",
            "Trạng thái làm việc",
            "Tên đăng nhập",
            "Tài khoản",
        ])

        self.bang.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.bang.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.bang.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.bang.verticalHeader().setVisible(
            False
        )
        self.bang.setAlternatingRowColors(True)
        self.bang.setWordWrap(False)

        self.bang.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.bang.cellDoubleClicked.connect(
            lambda *_: self.sua_nhan_vien()
        )

        cot.addWidget(
            self.bang, 1
        )

        hang_trang = QHBoxLayout()
        self.nhan_ket_qua = QLabel("Hiển thị 0–0 / 0 nhân viên")
        hang_trang.addWidget(self.nhan_ket_qua)
        hang_trang.addStretch()
        self.nut_truoc = QPushButton("‹ Trước")
        self.nut_sau = QPushButton("Sau ›")
        self.nhan_trang = QLabel("1/1")
        for nut in (self.nut_truoc, self.nut_sau):
            nut.setStyleSheet(STYLE_NUT + "QPushButton:disabled {color:#A3B4BD; background:#F0F5F6;}")
            nut.setMinimumHeight(32)
        self.nut_truoc.clicked.connect(lambda: self.doi_trang(-1))
        self.nut_sau.clicked.connect(lambda: self.doi_trang(1))
        hang_trang.addWidget(self.nut_truoc)
        hang_trang.addWidget(self.nhan_trang)
        hang_trang.addWidget(self.nut_sau)
        cot.addLayout(hang_trang)

    def dong_bo_google_forms(self):
        try:
            ds = QuanLyCaLamService(self.service.nguoi_dung).lay_danh_muc()["nhan_vien"]
            if QMessageBox.question(
                self, "Đồng bộ Google Forms",
                f"Cập nhật họ tên và mã của {len(ds)} nhân viên đang làm việc "
                "lên biểu mẫu đăng ký? Không gửi thông tin liên hệ hoặc mật khẩu."
            ) != QMessageBox.StandardButton.Yes:
                return
            dem = dong_bo_nhan_vien(ds)
            QMessageBox.information(self, "Thành công", f"Đã đồng bộ {dem} nhân viên.")
        except Exception as e:
            QMessageBox.warning(self, "Không đồng bộ được", str(e))

    def tim_kiem(self, *_):
        self.bo_loc = (
            self.o_tim_kiem.text(),
            self.loc_trang_thai.currentData(),
        )
        self.trang = 1
        self.tai_du_lieu()

    def doi_trang(self, buoc):
        trang_cu = self.trang
        self.trang = max(1, min(self.tong_trang, self.trang + buoc))
        if not self.tai_du_lieu():
            self.trang = trang_cu

    def tai_du_lieu(self):
        try:
            tu_khoa, trang_thai = self.bo_loc
            danh_sach_goc = self.service.lay_danh_sach_nhan_vien(tu_khoa)

            danh_sach_loc = [
                nv for nv in danh_sach_goc
                if (
                    not trang_thai
                    or nv.get("TrangThaiLamViec")
                       == trang_thai
                )
            ]


            tong = self.service.dem_nhan_vien()
            tong_loc = len(danh_sach_loc)
            self.tong_trang = max(1, (tong_loc + self.kich_thuoc_trang - 1) // self.kich_thuoc_trang)
            self.trang = min(max(1, self.trang), self.tong_trang)
            bo = (self.trang - 1) * self.kich_thuoc_trang
            self.danh_sach = danh_sach_loc[bo:bo + self.kich_thuoc_trang]
            self.bang.setRowCount(len(self.danh_sach))
            dau = bo + 1 if self.danh_sach else 0
            cuoi = bo + len(self.danh_sach) if self.danh_sach else 0
            self.nhan_ket_qua.setText(f"Hiển thị {dau}–{cuoi} / {tong_loc} nhân viên")
            self.nhan_trang.setText(f"{self.trang}/{self.tong_trang}")
            self.nut_truoc.setEnabled(self.trang > 1)
            self.nut_sau.setEnabled(self.trang < self.tong_trang)

            for hang, nv in enumerate(
                self.danh_sach
            ):
                ngay = nv.get(
                    "NgayVaoLam"
                )
                tt = (
                    nv.get("TrangThaiLamViec")
                    or ""
                )
                tai_khoan = (
                    nv.get("TenDangNhap")
                    or ""
                )
                tt_tk = (
                    nv.get("TrangThaiTaiKhoan")
                    or ""
                )

                if not tai_khoan:
                    hien_thi_tk = "Chưa có"
                else:
                    hien_thi_tk = (
                        TEN_TRANG_THAI_TK.get(
                            tt_tk,
                            tt_tk or "Chưa rõ",
                        )
                    )

                gia_tri = [
                    nv.get("MaNV") or "",
                    nv.get("HoTen") or "",
                    nv.get("SDT") or "",
                    nv.get("Email") or "",
                    (
                        ngay.strftime("%d/%m/%Y")
                        if ngay else ""
                    ),
                    TEN_TRANG_THAI.get(
                        tt, tt
                    ),
                    tai_khoan,
                    hien_thi_tk,
                ]

                for cot_so, noi_dung in enumerate(
                    gia_tri
                ):
                    o = QTableWidgetItem(
                        str(noi_dung)
                    )

                    if cot_so in (5, 7):
                        if noi_dung in (
                            "Đang làm",
                            "Hoạt động",
                        ):
                            o.setForeground(
                                QColor("#087F69")
                            )
                        elif noi_dung in (
                            "Nghỉ việc",
                            "Bị khóa",
                            "Ngừng hoạt động",
                        ):
                            o.setForeground(
                                QColor("#B45309")
                            )

                    self.bang.setItem(
                        hang, cot_so, o
                    )

            self.nhan_tong.setText(
                f"Tổng nhân viên: {tong}  |  "
                f"Kết quả lọc: {tong_loc}"
            )

            self.bang.clearSelection()
            return True

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể tải nhân viên",
                str(exc),
            )
            return False

    
    def lam_moi(self):
        self.o_tim_kiem.clear()

        self.loc_trang_thai.blockSignals(True)
        self.loc_trang_thai.setCurrentIndex(1)
        self.loc_trang_thai.blockSignals(False)

        self.tim_kiem()

    def nhan_vien_chon(self):
        hang = self.bang.currentRow()

        if (
            hang < 0
            or hang >= len(self.danh_sach)
            or not self.bang.selectionModel().hasSelection()
        ):
            QMessageBox.information(
                self,
                "Chọn nhân viên",
                "Vui lòng chọn một nhân viên "
                "trong bảng.",
            )
            return None

        return self.danh_sach[hang]

    def them_nhan_vien(self):
        try:
            ten_du_kien = (
                self.service.du_kien_ten_dang_nhap()
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể thêm nhân viên",
                str(exc),
            )
            return

        hop_thoai = HopThoaiNhanVien(
            ten_du_kien=ten_du_kien,
            parent=self,
        )

        if (
            hop_thoai.exec()
            != QDialog.DialogCode.Accepted
        ):
            return

        try:
            ket_qua = (
                self.service.them_nhan_vien(
                    hop_thoai.lay_du_lieu()
                )
            )

            self.lam_moi()

            HopThoaiTaiKhoanMoi(
                ket_qua, self
            ).exec()

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể thêm nhân viên",
                str(exc),
            )

    def sua_nhan_vien(self):
        nv = self.nhan_vien_chon()

        if not nv:
            return

        hop_thoai = HopThoaiNhanVien(
            nv=nv,
            parent=self,
        )

        if (
            hop_thoai.exec()
            != QDialog.DialogCode.Accepted
        ):
            return

        try:
            self.service.cap_nhat_nhan_vien(
                nv["MaNV"],
                hop_thoai.lay_du_lieu(),
            )
            self.tai_du_lieu()

            QMessageBox.information(
                self,
                "Thành công",
                "Đã cập nhật hồ sơ nhân viên.",
            )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể cập nhật",
                str(exc),
            )

    def doi_trang_thai(self):
        nv = self.nhan_vien_chon()

        if not nv:
            return

        cac_ten = [
            ten for ten, _ in TRANG_THAI
        ]

        vi_tri = next(
            (
                i
                for i, (_, ma) in enumerate(
                    TRANG_THAI
                )
                if ma == nv.get(
                    "TrangThaiLamViec"
                )
            ),
            0,
        )

        ten, dong_y = QInputDialog.getItem(
            self,
            "Đổi trạng thái",
            f"Trạng thái của {nv['HoTen']}:",
            cac_ten,
            vi_tri,
            False,
        )

        if not dong_y:
            return

        ma_moi = dict(
            TRANG_THAI
        )[ten]

        if (
            ma_moi
            == nv.get("TrangThaiLamViec")
        ):
            return

        hoi = QMessageBox.question(
            self,
            "Xác nhận thay đổi",
            (
                f"Đổi trạng thái của "
                f"{nv['HoTen']} thành {ten}?\n\n"
                "Khi Tạm nghỉ hoặc Nghỉ việc, "
                "nhân viên không thể đăng nhập."
            ),
        )

        if (
            hoi
            != QMessageBox.StandardButton.Yes
        ):
            return

        try:
            self.service.cap_nhat_trang_thai(
                nv["MaNV"],
                ma_moi,
            )
            self.tai_du_lieu()

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể đổi trạng thái",
                str(exc),
            )

    def dat_lai_mat_khau(self):
        nv = self.nhan_vien_chon()

        if not nv:
            return

        if not nv.get("TenDangNhap"):
            QMessageBox.information(
                self,
                "Chưa có tài khoản",
                "Nhân viên chưa có tài khoản. "
                "Các nhân viên mới sẽ được "
                "cấp tài khoản tự động.",
            )
            return

        if nv.get("VaiTro") != "NhanVien":
            QMessageBox.warning(
                self,
                "Không đủ quyền",
                "Không đặt lại mật khẩu quản lý "
                "tại đây.",
            )
            return

        if (
            nv.get("TrangThaiLamViec")
            != "DangLam"
        ):
            QMessageBox.warning(
                self,
                "Không thể đặt lại mật khẩu",
                "Chỉ đặt lại mật khẩu cho "
                "nhân viên đang làm.",
            )
            return

        hop_thoai = HopThoaiDatLaiMatKhau(nv, self.service, self)
        if hop_thoai.exec() != QDialog.DialogCode.Accepted:
            return

        mat_khau_moi = hop_thoai.mat_khau
        hop_thoai.mat_khau = None

        try:
            ket_qua = (
                self.service.dat_lai_mat_khau(
                    nv["MaNV"], mat_khau_moi
                )
            )

            HopThoaiTaiKhoanMoi(
                ket_qua, self
            ).exec()

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể đặt lại mật khẩu",
                str(exc),
            )
