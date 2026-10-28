
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QComboBox,
)

from qfluentwidgets import (
    SubtitleLabel,
    BodyLabel,
    PrimaryPushButton,
)

from app.ui.auth.dang_nhap import CuaSoDangNhap
from app.ui.employee.tiep_nhan_xe import GiaoDienTiepNhanXe
from app.ui.employee.xu_ly_xe_ra import GiaoDienXuLyXeRa

# Cau hinh 4 tram cua bai xe
CAU_HINH_TRAM = {
    "V1": {
        "ten": "Cổng vào - Xe máy",
        "huong": "Vao",
        "loai_xe": ["LX01"],
        "mo_ta": "Tiếp nhận xe máy, quét thẻ RFID và ghi nhận biển số.",
    },
    "V2": {
        "ten": "Cổng vào - Xe lớn",
        "huong": "Vao",
        "loai_xe": ["LX02", "LX03", "LX04"],
        "mo_ta": "Tiếp nhận xe khách, xe tải và xe container.",
    },
    "R1": {
        "ten": "Cổng ra - Xe máy",
        "huong": "Ra",
        "loai_xe": ["LX01"],
        "mo_ta": "Kiểm tra xe máy, đối chiếu biển số và thanh toán.",
    },
    "R2": {
        "ten": "Cổng ra - Xe lớn",
        "huong": "Ra",
        "loai_xe": ["LX02", "LX03", "LX04"],
        "mo_ta": "Kiểm tra xe lớn, đối chiếu biển số và thanh toán.",
    },
}


def doc_cau_hinh_ung_dung():
    duong_dan_env = Path(__file__).resolve().parent / ".env"
    load_dotenv(duong_dan_env)

    che_do = os.getenv("APP_MODE", "Demo").strip()
    ma_tram = os.getenv("TRAM_ID", "V1").strip()

    if che_do not in ("Demo", "ThucTe"):
        raise ValueError("APP_MODE chi nhan Demo hoac ThucTe.")

    if ma_tram not in CAU_HINH_TRAM:
        raise ValueError("TRAM_ID phai la V1, V2, R1 hoac R2.")

    return che_do, ma_tram


class CuaSoChinh(QWidget):
    def __init__(
        self,
        nguoi_dung,
        che_do,
        ma_tram_mac_dinh,
        xu_ly_dang_xuat,
    ):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.che_do = che_do
        self.ma_tram = ma_tram_mac_dinh
        self.xu_ly_dang_xuat = xu_ly_dang_xuat

        self.setWindowTitle("Quản lý bãi giữ xe qua đêm")
        self.resize(1100, 720)
        self.setMinimumSize(680, 480)

        self.tao_giao_dien()
        self.cap_nhat_tram()


    def tao_giao_dien(self):
        bo_cuc = QVBoxLayout(self)
        bo_cuc.setContentsMargins(24, 20, 24, 18)
        bo_cuc.setSpacing(12)

        # THANH TREN CUNG
        thanh_tren = QHBoxLayout()

        self.tieu_de_tram = SubtitleLabel("")
        thanh_tren.addWidget(self.tieu_de_tram)

        thanh_tren.addStretch()

        self.thong_tin_nguoi_dung = BodyLabel(
            f"{self.nguoi_dung['HoTen']}  |  "
            f"{self.nguoi_dung['VaiTro']}"
        )
        thanh_tren.addWidget(
            self.thong_tin_nguoi_dung
        )

        bo_cuc.addLayout(thanh_tren)

        # THANH CHON TRAM - CHI QUAN LY DEMO
        thanh_tram = QHBoxLayout()

        thanh_tram.addWidget(
            BodyLabel(f"Chế độ: {self.che_do}")
        )

        duoc_chuyen_tram = (
            self.che_do == "Demo"
            and self.nguoi_dung["VaiTro"] == "QuanLy"
        )

        if duoc_chuyen_tram:
            thanh_tram.addStretch()

            thanh_tram.addWidget(
                BodyLabel("Trạm mô phỏng:")
            )

            self.o_chon_tram = QComboBox()
            self.o_chon_tram.setMinimumWidth(260)

            for ma_tram, cau_hinh in CAU_HINH_TRAM.items():
                self.o_chon_tram.addItem(
                    f"{ma_tram} - {cau_hinh['ten']}",
                    ma_tram,
                )

            vi_tri = self.o_chon_tram.findData(
                self.ma_tram
            )
            self.o_chon_tram.setCurrentIndex(
                vi_tri
            )

            self.o_chon_tram.currentIndexChanged.connect(
                self.chuyen_tram
            )

            thanh_tram.addWidget(
                self.o_chon_tram
            )

        else:
            thanh_tram.addStretch()

            thanh_tram.addWidget(
                BodyLabel(
                    f"Trạm cố định: {self.ma_tram}"
                )
            )

        bo_cuc.addLayout(thanh_tram)

        # KHU VUC NGHIEP VU
        self.giao_dien_vao = GiaoDienTiepNhanXe(
            nguoi_dung=self.nguoi_dung,
            ma_tram=(
                self.ma_tram
                if self.ma_tram in ("V1", "V2")
                else "V1"
            ),
        )

        bo_cuc.addWidget(
            self.giao_dien_vao, 1
        )
        
        # Giao dien nghiep vu tram ra R1, R2
        self.giao_dien_ra = GiaoDienXuLyXeRa(
            nguoi_dung=self.nguoi_dung,
            ma_tram=(
                self.ma_tram
                if self.ma_tram in ("R1", "R2")
                else "R1"
            ),
        )

        bo_cuc.addWidget(
            self.giao_dien_ra, 1
        )

        # TAM THOI CHO GIAO DIEN XE RA
        self.huong_dan = BodyLabel("")
        self.huong_dan.setWordWrap(True)
        bo_cuc.addWidget(
            self.huong_dan, 1
        )

        # THANH DUOI CUNG
        hang_nut = QHBoxLayout()
        hang_nut.addStretch()

        self.nut_dang_xuat = PrimaryPushButton(
            "Đăng xuất"
        )
        self.nut_dang_xuat.setFixedWidth(130)
        self.nut_dang_xuat.clicked.connect(
            self.dang_xuat
        )

        hang_nut.addWidget(
            self.nut_dang_xuat
        )

        bo_cuc.addLayout(hang_nut)


    def chuyen_tram(self, *_):
        # Chi cho phep QuanLy doi tram trong che do Demo
        if (
            self.che_do != "Demo"
            or self.nguoi_dung["VaiTro"] != "QuanLy"
        ):
            return

        ma_tram_moi = self.o_chon_tram.currentData()

        if ma_tram_moi not in CAU_HINH_TRAM:
            return

        # Buoc nay chua co giao dich xe dang xu ly.
        # Ve sau phai chan doi tram khi co giao dich do dang.
        self.ma_tram = ma_tram_moi
        self.cap_nhat_tram()

    def cap_nhat_tram(self):
        cau_hinh = CAU_HINH_TRAM[self.ma_tram]

        self.setWindowTitle(
            f"{self.ma_tram} - {cau_hinh['ten']}"
        )

        self.tieu_de_tram.setText(
            f"TRẠM {self.ma_tram}  |  "
            f"{cau_hinh['ten'].upper()}"
        )

        # Khong con hien thi mo ta dai
        self.huong_dan.hide()

        if cau_hinh["huong"] == "Vao":
            self.giao_dien_ra.hide()

            self.giao_dien_vao.dat_tram(
                self.ma_tram
            )
            self.giao_dien_vao.show()

        else:
            self.giao_dien_vao.hide()

            self.giao_dien_ra.dat_tram(
                self.ma_tram
            )
            self.giao_dien_ra.show()

    def dang_xuat(self):
        # Mo lai dang nhap truoc khi dong cua so chinh
        self.xu_ly_dang_xuat()
        self.close()


class UngDung:
    def __init__(self):
        self.app = QApplication(sys.argv)

        self.che_do, self.ma_tram = doc_cau_hinh_ung_dung()

        self.cua_so_dang_nhap = CuaSoDangNhap()
        self.cua_so_chinh = None

        self.cua_so_dang_nhap.dang_nhap_thanh_cong.connect(
            self.mo_man_hinh_chinh
        )

    def mo_man_hinh_chinh(self, nguoi_dung):
        self.cua_so_chinh = CuaSoChinh(
            nguoi_dung=nguoi_dung,
            che_do=self.che_do,
            ma_tram_mac_dinh=self.ma_tram,
            xu_ly_dang_xuat=self.quay_lai_dang_nhap,
        )

        self.cua_so_chinh.show()
        self.cua_so_dang_nhap.hide()

    def quay_lai_dang_nhap(self):
        self.cua_so_dang_nhap.o_mat_khau.clear()
        self.cua_so_dang_nhap.thong_bao.clear()
        self.cua_so_dang_nhap.nguoi_dung = None
        self.cua_so_dang_nhap.show()
        self.cua_so_dang_nhap.activateWindow()

    def chay(self):
        self.cua_so_dang_nhap.show()
        return self.app.exec()


if __name__ == "__main__":
    ung_dung = UngDung()
    sys.exit(ung_dung.chay())
