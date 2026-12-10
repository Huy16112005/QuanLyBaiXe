
from PyQt6.QtCore import QEvent, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import (
    QWidget,
    QLineEdit,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QSizePolicy,
)

from qfluentwidgets import (
    SubtitleLabel,
    BodyLabel,
    LineEdit,
    PasswordLineEdit,
    PrimaryPushButton,
)

from app.services.xac_thuc import AuthService


class OMatKhau(PasswordLineEdit):
    """Giu giao dien mat khau, cho phep dan tren macOS va Windows."""

    @staticmethod
    def _la_lenh_dan(event):
        return event.matches(QKeySequence.StandardKey.Paste) or (
            event.key() == Qt.Key.Key_V
            and event.modifiers() in (
                Qt.KeyboardModifier.ControlModifier,
                Qt.KeyboardModifier.MetaModifier,
            )
        )

    def event(self, event):
        if event.type() == QEvent.Type.ShortcutOverride and self._la_lenh_dan(event):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if self._la_lenh_dan(event):
            QLineEdit.paste(self)
            event.accept()
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        # Dung menu goc Qt de thao tac Paste van co trong che do mat khau.
        QLineEdit.contextMenuEvent(self, event)


class CuaSoDangNhap(QWidget):
    dang_nhap_thanh_cong = pyqtSignal(dict)

    def __init__(self):
        super().__init__()

        self.auth_service = AuthService()
        self.nguoi_dung = None

        self.setWindowTitle("Đăng nhập - Quản lý bãi giữ xe")
        self.resize(900, 620)
        self.setMinimumSize(650, 480)
        self.setObjectName("cuaSoDangNhap")

        self.setStyleSheet("""
            QWidget#cuaSoDangNhap {
                background-color: #F2F5FA;
            }

            QFrame#khungDangNhap {
                background-color: white;
                border: 1px solid #E5EAF2;
                border-radius: 18px;
            }
        """)

        self.tao_giao_dien()

    def tao_giao_dien(self):
        # Bo cuc chinh
        bo_cuc_chinh = QVBoxLayout(self)
        bo_cuc_chinh.setContentsMargins(24, 24, 24, 24)

        hang_giua = QHBoxLayout()
        hang_giua.addStretch()

        # Khung dang nhap
        khung = QFrame()
        khung.setObjectName("khungDangNhap")
        khung.setFixedWidth(430)
        khung.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Maximum
        )

        bo_cuc_khung = QVBoxLayout(khung)
        bo_cuc_khung.setContentsMargins(42, 44, 42, 44)
        bo_cuc_khung.setSpacing(14)

        # Tieu de
        tieu_de = SubtitleLabel("QUẢN LÝ BÃI GIỮ XE")
        tieu_de.setAlignment(Qt.AlignmentFlag.AlignCenter)

        mo_ta = BodyLabel("Đăng nhập để tiếp tục sử dụng hệ thống")
        mo_ta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mo_ta.setStyleSheet("color: #64748B;")

        bo_cuc_khung.addWidget(tieu_de)
        bo_cuc_khung.addWidget(mo_ta)
        bo_cuc_khung.addSpacing(22)

        # Ten dang nhap
        nhan_ten = BodyLabel("Tên đăng nhập")
        self.o_ten_dang_nhap = LineEdit()
        self.o_ten_dang_nhap.setPlaceholderText(
            "Nhập tên đăng nhập"
        )
        self.o_ten_dang_nhap.setClearButtonEnabled(True)
        self.o_ten_dang_nhap.setMinimumHeight(40)

        bo_cuc_khung.addWidget(nhan_ten)
        bo_cuc_khung.addWidget(self.o_ten_dang_nhap)
        bo_cuc_khung.addSpacing(8)

        # Mat khau
        nhan_mat_khau = BodyLabel("Mật khẩu")
        self.o_mat_khau = OMatKhau()
        self.o_mat_khau.setPlaceholderText("Nhập mật khẩu")
        self.o_mat_khau.setMinimumHeight(40)

        bo_cuc_khung.addWidget(nhan_mat_khau)
        bo_cuc_khung.addWidget(self.o_mat_khau)
        bo_cuc_khung.addSpacing(8)

        # Thong bao dang nhap
        self.thong_bao = BodyLabel("")
        self.thong_bao.setWordWrap(True)
        self.thong_bao.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        bo_cuc_khung.addWidget(self.thong_bao)

        # Nut dang nhap
        self.nut_dang_nhap = PrimaryPushButton("Đăng nhập")
        self.nut_dang_nhap.setMinimumHeight(42)

        bo_cuc_khung.addWidget(self.nut_dang_nhap)
        bo_cuc_khung.addSpacing(8)

        chan_trang = BodyLabel(
            "Hệ thống quản lý bãi giữ xe qua đêm"
        )
        chan_trang.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chan_trang.setStyleSheet("color: #94A3B8;")

        bo_cuc_khung.addWidget(chan_trang)

        # Can giua khung tren man hinh
        hang_giua.addWidget(khung)
        hang_giua.addStretch()

        bo_cuc_chinh.addStretch()
        bo_cuc_chinh.addLayout(hang_giua)
        bo_cuc_chinh.addStretch()

        # Gan su kien
        self.nut_dang_nhap.clicked.connect(
            self.xu_ly_dang_nhap
        )
        self.o_ten_dang_nhap.returnPressed.connect(
            self.xu_ly_dang_nhap
        )
        self.o_mat_khau.returnPressed.connect(
            self.xu_ly_dang_nhap
        )

        self.o_ten_dang_nhap.setFocus()

    def hien_thi_thong_bao(self, noi_dung, thanh_cong=False):
        mau = "#15803D" if thanh_cong else "#DC2626"
        self.thong_bao.setStyleSheet(f"color: {mau};")
        self.thong_bao.setText(noi_dung)

    def xu_ly_dang_nhap(self):
        ten_dang_nhap = self.o_ten_dang_nhap.text().strip()
        mat_khau = self.o_mat_khau.text()

        if not ten_dang_nhap or not mat_khau:
            self.hien_thi_thong_bao(
                "Vui lòng nhập tên đăng nhập và mật khẩu."
            )
            return

        self.nut_dang_nhap.setEnabled(False)
        self.thong_bao.clear()

        try:
            nguoi_dung = self.auth_service.dang_nhap(
                ten_dang_nhap,
                mat_khau
            )

        except Exception:
            self.hien_thi_thong_bao(
                "Không thể kết nối hoặc xác thực tài khoản."
            )
            return

        finally:
            self.nut_dang_nhap.setEnabled(True)

        if nguoi_dung is None:
            self.o_mat_khau.clear()
            self.o_mat_khau.setFocus()

            self.hien_thi_thong_bao(
                "Tên đăng nhập hoặc mật khẩu không đúng, "
                "hoặc tài khoản không được phép truy cập."
            )
            return

        self.nguoi_dung = nguoi_dung

        self.hien_thi_thong_bao(
            f"Đăng nhập thành công! "
            f"Xin chào {nguoi_dung['HoTen']}.",
            thanh_cong=True
        )

        # Gui thong tin cho main.py xu ly sau
        self.dang_nhap_thanh_cong.emit(nguoi_dung)
