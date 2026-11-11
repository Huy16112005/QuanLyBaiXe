
"""Cửa sổ nhân viên tại các trạm V1, V2, R1, R2."""
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QMessageBox

from app.services.dong_bo_suc_chua import (
    LuongDongBoSucChua,
)
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    BodyLabel,
    PrimaryPushButton,
    SubtitleLabel,
)

from app.ui.employee.tiep_nhan_xe import (
    GiaoDienTiepNhanXe,
)

from app.ui.employee.xu_ly_xe_ra import (
    GiaoDienXuLyXeRa,
)


CAU_HINH_TRAM = {
    "V1": {
        "ten": "Cổng vào - Xe máy",
        "huong": "Vao",
    },
    "V2": {
        "ten": "Cổng vào - Xe lớn",
        "huong": "Vao",
    },
    "R1": {
        "ten": "Cổng ra - Xe máy",
        "huong": "Ra",
    },
    "R2": {
        "ten": "Cổng ra - Xe lớn",
        "huong": "Ra",
    },
}


class GiaoDienNhanVien(QWidget):
    def __init__(
        self,
        nguoi_dung,
        che_do,
        ma_tram,
        xu_ly_dang_xuat,
    ):
        super().__init__()

        if nguoi_dung.get("VaiTro") != "NhanVien":
            raise PermissionError(
                "Tài khoản không có quyền nhân viên."
            )

        if ma_tram not in CAU_HINH_TRAM:
            raise ValueError(
                "Trạm làm việc không hợp lệ."
            )

        self.nguoi_dung = nguoi_dung
        self.che_do = che_do
        self.ma_tram = ma_tram
        self.xu_ly_dang_xuat = xu_ly_dang_xuat

        self.giao_dien_vao = None
        self.giao_dien_ra = None

        self.resize(1150, 750)
        self.setMinimumSize(760, 520)

        self.tao_giao_dien()
        self.cap_nhat_tram()
        
        # Nhận cập nhật ngay khi chỗ đỗ thay đổi.
        self.luong_dong_bo = LuongDongBoSucChua(self)

        self.luong_dong_bo.cho_dau_thay_doi.connect(
            self.cap_nhat_suc_chua_tu_dong
        )

        self.luong_dong_bo.start()

        # Dự phòng khi mạng mất tín hiệu thông báo.
        self.hen_gio_suc_chua = QTimer(self)
        self.hen_gio_suc_chua.setInterval(15_000)

        self.hen_gio_suc_chua.timeout.connect(
            self.cap_nhat_suc_chua_tu_dong
        )

        self.hen_gio_suc_chua.start()

    def tao_giao_dien(self):
        cot = QVBoxLayout(self)
        cot.setContentsMargins(
            18, 16, 18, 16
        )
        cot.setSpacing(12)

        # ===== THANH THÔNG TIN =====
        hang_tren = QHBoxLayout()

        self.tieu_de = SubtitleLabel("")
        hang_tren.addWidget(self.tieu_de)
        hang_tren.addStretch()

        hang_tren.addWidget(
            BodyLabel(
                f"{self.nguoi_dung['HoTen']}  |  "
                f"{self.nguoi_dung['VaiTro']}"
            )
        )

        cot.addLayout(hang_tren)

        # ===== CHỌN TRẠM LÀM VIỆC =====
        hang_tram = QHBoxLayout()
        hang_tram.addStretch()

        if self.che_do == "Demo":
            hang_tram.addWidget(
                BodyLabel("Trạm làm việc:")
            )

            self.o_chon_tram = QComboBox()
            self.o_chon_tram.setMinimumWidth(270)

            for ma, thong_tin in CAU_HINH_TRAM.items():
                self.o_chon_tram.addItem(
                    f"{ma} - {thong_tin['ten']}",
                    ma,
                )

            self.o_chon_tram.setCurrentIndex(
                self.o_chon_tram.findData(
                    self.ma_tram
                )
            )

            self.o_chon_tram.currentIndexChanged.connect(
                self.chuyen_tram
            )

            hang_tram.addWidget(
                self.o_chon_tram
            )

        else:
            hang_tram.addWidget(
                BodyLabel(
                    f"Trạm làm việc: {self.ma_tram}"
                )
            )

        cot.addLayout(hang_tram)

        # ===== MÀN HÌNH NGHIỆP VỤ =====
        self.khu_nghiep_vu = QStackedWidget()
        cot.addWidget(
            self.khu_nghiep_vu, 1
        )

        # ===== ĐĂNG XUẤT =====
        hang_duoi = QHBoxLayout()
        hang_duoi.addStretch()

        nut_dang_xuat = PrimaryPushButton(
            "Đăng xuất"
        )
        nut_dang_xuat.setFixedWidth(130)
        nut_dang_xuat.clicked.connect(
            self.dang_xuat
        )

        hang_duoi.addWidget(
            nut_dang_xuat
        )

        cot.addLayout(hang_duoi)

    def chuyen_tram(self, *_):
        """Chỉ cho phép đổi trạm khi kiểm thử."""

        if self.che_do != "Demo":
            return

        ma_tram = self.o_chon_tram.currentData()

        if ma_tram not in CAU_HINH_TRAM:
            return

        self.ma_tram = ma_tram
        self.cap_nhat_tram()

    def cap_nhat_tram(self):
        """Hiển thị đúng nghiệp vụ trạm vào hoặc ra."""

        thong_tin = CAU_HINH_TRAM[
            self.ma_tram
        ]

        self.setWindowTitle(
            f"{self.ma_tram} - {thong_tin['ten']}"
        )

        self.tieu_de.setText(
            f"TRẠM {self.ma_tram}  |  "
            f"{thong_tin['ten'].upper()}"
        )

        if thong_tin["huong"] == "Vao":
            if self.giao_dien_vao is None:
                self.giao_dien_vao = (
                    GiaoDienTiepNhanXe(
                        nguoi_dung=self.nguoi_dung,
                        ma_tram=self.ma_tram,
                    )
                )

                self.khu_nghiep_vu.addWidget(
                    self.giao_dien_vao
                )

            else:
                self.giao_dien_vao.dat_tram(
                    self.ma_tram
                )

            self.khu_nghiep_vu.setCurrentWidget(
                self.giao_dien_vao
            )

        else:
            if self.giao_dien_ra is None:
                self.giao_dien_ra = (
                    GiaoDienXuLyXeRa(
                        nguoi_dung=self.nguoi_dung,
                        ma_tram=self.ma_tram,
                    )
                )

                self.khu_nghiep_vu.addWidget(
                    self.giao_dien_ra
                )

            else:
                self.giao_dien_ra.dat_tram(
                    self.ma_tram
                )

            self.khu_nghiep_vu.setCurrentWidget(
                self.giao_dien_ra
            )

    def dang_xuat(self):
        # Dung luong dong bo truoc khi dong cua so de tranh
        # 'QThread: Destroyed while thread is still running'.
        if not self._dung_dong_bo():
            QMessageBox.warning(
                self,
                "Chưa thể đăng xuất",
                "Luồng đồng bộ bãi xe chưa dừng. Vui lòng thử lại.",
            )
            return
        # Show login first: otherwise QApplication may exit when
        # the last visible application window is closed.
        self.xu_ly_dang_xuat()
        self.close()

    def _dung_dong_bo(self):
        if hasattr(self, "hen_gio_suc_chua"):
            self.hen_gio_suc_chua.stop()

        luong = getattr(self, "luong_dong_bo", None)
        if luong is not None and luong.isRunning():
            luong.requestInterruption()
            if not luong.wait(10000):
                return False

        # Trang cong vao co QThread AI rieng; dong cua so cha khong
        # tu dong goi closeEvent cua tat ca trang con.
        giao_dien_vao = getattr(self, "giao_dien_vao", None)
        if giao_dien_vao is not None:
            giao_dien_vao.dong_camera()
            luong_ai = getattr(giao_dien_vao, "luong_ai", None)
            if luong_ai is not None and luong_ai.isRunning():
                luong_ai.requestInterruption()
                luong_ai.quit()
                if not luong_ai.wait(12000):
                    return False
        return True

    def cap_nhat_suc_chua_tu_dong(self):
        """Tự cập nhật chỗ trống khi đang xem cổng vào."""

        if self.giao_dien_vao is None:
            return

        if (
            self.khu_nghiep_vu.currentWidget()
            is self.giao_dien_vao
        ):
            self.giao_dien_vao.lam_moi_cho_trong()


    def closeEvent(self, event):
        """Khong dong khi luong nen van con chay."""
        if not self._dung_dong_bo():
            event.ignore()
            return
        super().closeEvent(event)
