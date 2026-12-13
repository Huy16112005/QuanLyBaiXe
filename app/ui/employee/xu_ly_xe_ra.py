from app.ui.shared.bien_so import gan_chuan_hoa_bien_so

"""Giao diện xe ra: quét RFID hoặc tra cứu xe đã xử lý mất thẻ."""

from decimal import Decimal
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory
from uuid import uuid4

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QAbstractButton,
    QBoxLayout,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    LineEdit,
    PrimaryPushButton,
    PushButton,
)

from app.services.xu_ly_xe_ra import CheckoutService
from app.services.tra_cuu_luot_gui import TraCuuLuotGuiService
from app.ui.shared.phieu_thanh_toan import xuat_phieu_thanh_toan
from app.services.xe_ra_mat_the import XeRaMatTheService
from app.services.xem_bien_ban_mat_the import (
    XemBienBanMatTheService,
)


TEN_LOAI_XE = {
    "LX01": "Xe máy",
    "LX02": "Xe khách",
    "LX03": "Xe tải",
    "LX04": "Xe container",
}


def dinh_dang_tien(so_tien):
    gia_tri = Decimal(str(so_tien))
    return f"{gia_tri:,.0f}".replace(",", ".") + " đ"

def dinh_dang_thoi_gian_gui(tong_so_phut):
    tong_so_phut = max(0, int(tong_so_phut))
    gio, phut = divmod(tong_so_phut, 60)

    if phut == 0:
        return f"{gio} giờ"

    return f"{gio} giờ {phut} phút"

class GiaoDienXuLyXeRa(QWidget):

    def __init__(self, nguoi_dung, ma_tram="R1"):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.ma_tram = ma_tram

        self.dich_vu = CheckoutService()
        self.dich_vu_mat_the = XeRaMatTheService()
        self.dich_vu_xem_bien_ban = (
            XemBienBanMatTheService()
        )

        self.che_do_mat_the = False
        self.du_lieu_xe = None
        self.ma_luot_vua_thanh_toan = None
        self.thu_muc_xem_tam = None

        self.cac_hang_thong_tin = {}

        self.tao_giao_dien()
        self.dat_tram(ma_tram)

    # ==========================================
    # THÀNH PHẦN GIAO DIỆN
    # ==========================================

    @staticmethod
    def tao_nhan(noi_dung, co_chu=13, dam=False):
        nhan = QLabel(noi_dung)
        nhan.setStyleSheet(
            f"font-size: {co_chu}px;"
            f"font-weight: {700 if dam else 400};"
            "color: #263445;"
            "background: transparent;"
        )
        return nhan

    @staticmethod
    def tao_the():
        the = QFrame()
        the.setObjectName("theXeRa")

        the.setStyleSheet("""
            QFrame#theXeRa {
                background: white;
                border: 1px solid #DFE5EC;
                border-radius: 14px;
            }
        """)

        return the

    def tao_hang_thong_tin(self, cot, ma_truong, ten_truong):
        """Tạo một dòng thông tin trong khung lượt gửi."""

        hang = QWidget()
        hang.setStyleSheet(
            "background: transparent;"
        )

        bo_cuc = QHBoxLayout(hang)
        bo_cuc.setContentsMargins(0, 2, 0, 2)
        bo_cuc.setSpacing(10)

        nhan_ten = QLabel(ten_truong)
        nhan_ten.setStyleSheet("""
            color: #657385;
            font-size: 12px;
            background: transparent;
        """)

        nhan_gia_tri = QLabel("—")
        nhan_gia_tri.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )
        nhan_gia_tri.setWordWrap(True)
        nhan_gia_tri.setStyleSheet("""
            color: #253447;
            font-size: 12px;
            font-weight: 600;
            background: transparent;
        """)

        bo_cuc.addWidget(nhan_ten)
        bo_cuc.addStretch(1)
        bo_cuc.addWidget(nhan_gia_tri, 2)

        cot.addWidget(hang)

        self.cac_hang_thong_tin[ma_truong] = (
            hang,
            nhan_gia_tri,
        )

        hang.hide()

    # ==========================================
    # DỰNG GIAO DIỆN
    # ==========================================

    def tao_giao_dien(self):

        bo_cuc_goc = QVBoxLayout(self)
        bo_cuc_goc.setContentsMargins(0, 0, 0, 0)
        bo_cuc_goc.setSpacing(0)

        self.vung_cuon = QScrollArea()
        self.vung_cuon.setWidgetResizable(True)

        self.vung_cuon.setFrameShape(
            QFrame.Shape.NoFrame
        )

        self.vung_cuon.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.vung_cuon.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
        """)

        self.noi_dung_cuon = QWidget()

        self.bo_cuc_noi_dung = QBoxLayout(
            QBoxLayout.Direction.LeftToRight,
            self.noi_dung_cuon,
        )

        self.bo_cuc_noi_dung.setContentsMargins(
            0, 0, 0, 0
        )
        self.bo_cuc_noi_dung.setSpacing(16)

        self.vung_cuon.setWidget(
            self.noi_dung_cuon
        )

        bo_cuc_goc.addWidget(self.vung_cuon)

        # ======================================
        # BÊN TRÁI: CAMERA
        # ======================================

        the_camera = self.tao_the()

        cot_camera = QVBoxLayout(the_camera)
        cot_camera.setContentsMargins(
            18, 18, 18, 18
        )
        cot_camera.setSpacing(14)

        hang_camera = QHBoxLayout()

        hang_camera.addWidget(
            self.tao_nhan(
                "CAMERA BIỂN SỐ XE RA",
                15,
                True,
            )
        )
        hang_camera.addStretch()

        nhan_trang_thai = QLabel(
            "Chưa kết nối"
        )

        nhan_trang_thai.setStyleSheet("""
            color: #A86816;
            background: #FFF3D6;
            padding: 5px 10px;
            border-radius: 8px;
        """)

        hang_camera.addWidget(nhan_trang_thai)

        cot_camera.addLayout(hang_camera)

        self.khung_camera = QFrame()
        self.khung_camera.setObjectName("cameraRa")
        self.khung_camera.setMinimumHeight(240)

        self.khung_camera.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self.khung_camera.setStyleSheet("""
            QFrame#cameraRa {
                background: #202833;
                border-radius: 12px;
                border: none;
            }
        """)

        noi_dung_camera = QVBoxLayout(
            self.khung_camera
        )

        noi_dung_camera.addStretch()

        bieu_tuong = QLabel("◎")
        bieu_tuong.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        bieu_tuong.setStyleSheet("""
            color: #98A9BB;
            font-size: 60px;
            background: transparent;
        """)

        noi_dung_camera.addWidget(bieu_tuong)

        chu_camera = QLabel(
            "CAMERA CHƯA KẾT NỐI"
        )

        chu_camera.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        chu_camera.setStyleSheet("""
            color: #E2E8F0;
            font-size: 15px;
            font-weight: 600;
            background: transparent;
        """)

        noi_dung_camera.addWidget(chu_camera)

        ghi_chu_camera = QLabel(
            "Tạm thời xác nhận biển số thủ công"
        )

        ghi_chu_camera.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        ghi_chu_camera.setStyleSheet("""
            color: #9CAFC3;
            font-size: 12px;
            background: transparent;
        """)

        noi_dung_camera.addWidget(
            ghi_chu_camera
        )

        noi_dung_camera.addStretch()

        cot_camera.addWidget(
            self.khung_camera, 1
        )

        # Tạm thời không hiển thị nút chụp camera
        # vì chức năng chưa kết nối thiết bị.

        # ======================================
        # BÊN PHẢI: XE RA VÀ THANH TOÁN
        # ======================================

        the_thao_tac = self.tao_the()

        cot = QVBoxLayout(the_thao_tac)
        cot.setContentsMargins(20, 18, 20, 18)
        cot.setSpacing(12)

        cot.addWidget(
            self.tao_nhan(
                "XE RA & THANH TOÁN",
                16,
                True,
            )
        )

        self.nhan_tram = self.tao_nhan("", 12)
        cot.addWidget(self.nhan_tram)

        # ======================================
        # CHỌN PHƯƠNG THỨC XE RA
        # ======================================

        khung_che_do = QFrame()
        khung_che_do.setObjectName("khungCheDo")

        khung_che_do.setStyleSheet("""
            QFrame#khungCheDo {
                background: #F1F3F5;
                border: none;
                border-radius: 12px;
            }

            QPushButton#nutCheDo {
                background: transparent;
                border: none;
                border-radius: 10px;
                padding: 10px 5px;
                color: #657385;
                font-size: 13px;
            }

            QPushButton#nutCheDo:checked {
                background: white;
                color: #19384B;
                font-weight: 700;
            }

            QPushButton#nutCheDo:hover:!checked {
                background: #E5EBEF;
            }
        """)

        hang_che_do = QHBoxLayout(khung_che_do)
        hang_che_do.setContentsMargins(4, 4, 4, 4)
        hang_che_do.setSpacing(4)

        self.nut_che_do_rfid = QPushButton(
            "Quét thẻ RFID"
        )

        self.nut_che_do_mat_the = QPushButton(
            "Xe mất thẻ"
        )

        for nut in (
            self.nut_che_do_rfid,
            self.nut_che_do_mat_the,
        ):
            nut.setObjectName("nutCheDo")
            nut.setCheckable(True)
            nut.setMinimumHeight(38)
            nut.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            hang_che_do.addWidget(nut, 1)

        self.nhom_che_do = QButtonGroup(self)
        self.nhom_che_do.setExclusive(True)

        self.nhom_che_do.addButton(
            self.nut_che_do_rfid
        )
        self.nhom_che_do.addButton(
            self.nut_che_do_mat_the
        )

        self.nut_che_do_rfid.clicked.connect(
            lambda: self.doi_che_do_mat_the(False)
        )

        self.nut_che_do_mat_the.clicked.connect(
            lambda: self.doi_che_do_mat_the(True)
        )

        cot.addWidget(khung_che_do)

        # ======================================
        # Ô TRA CỨU + NÚT TRA CỨU
        # ======================================

        self.nhan_kieu_tra_cuu = self.tao_nhan(
            "Mã thẻ RFID",
            12,
            True,
        )

        cot.addWidget(
            self.nhan_kieu_tra_cuu
        )

        hang_tra_cuu = QHBoxLayout()
        hang_tra_cuu.setSpacing(9)

        # Giữ tên o_rfid để không ảnh hưởng cấu trúc cũ.
        self.o_rfid = LineEdit()
        gan_chuan_hoa_bien_so(
            self.o_rfid, khi_nao=lambda: self.che_do_mat_the
        )
        self.o_rfid.setMinimumHeight(43)

        self.o_rfid.setPlaceholderText(
            "Quét thẻ RFID"
        )
        self.o_rfid.setClearButtonEnabled(True)

        self.nut_tra_cuu = PushButton("Tra cứu")
        self.nut_tra_cuu.setMinimumHeight(43)
        self.nut_tra_cuu.setMinimumWidth(100)

        self.nut_tra_cuu.clicked.connect(
            self.tra_cuu_xe
        )

        self.o_rfid.returnPressed.connect(
            self.tra_cuu_xe
        )

        hang_tra_cuu.addWidget(
            self.o_rfid, 1
        )
        hang_tra_cuu.addWidget(
            self.nut_tra_cuu
        )

        cot.addLayout(hang_tra_cuu)

        # ======================================
        # THÔNG TIN LƯỢT GỬI
        # ======================================

        self.khung_thong_tin = QFrame()
        self.khung_thong_tin.setObjectName(
            "khungThongTin"
        )

        self.khung_thong_tin.setStyleSheet("""
            QFrame#khungThongTin {
                background: #F3F6FA;
                border: none;
                border-radius: 10px;
            }
        """)

        cot_thong_tin = QVBoxLayout(
            self.khung_thong_tin
        )

        cot_thong_tin.setContentsMargins(
            14, 13, 14, 13
        )
        cot_thong_tin.setSpacing(5)

        cot_thong_tin.addWidget(
            self.tao_nhan(
                "THÔNG TIN LƯỢT GỬI",
                12,
                True,
            )
        )

        self.nhan_chua_tra_cuu = QLabel(
            "Chưa tra cứu phương tiện"
        )

        self.nhan_chua_tra_cuu.setStyleSheet("""
            color: #8794A3;
            font-size: 12px;
            padding-top: 8px;
            background: transparent;
        """)

        cot_thong_tin.addWidget(
            self.nhan_chua_tra_cuu
        )

        self.tao_hang_thong_tin(
            cot_thong_tin,
            "bien_so",
            "Biển số",
        )

        self.tao_hang_thong_tin(
            cot_thong_tin,
            "loai_xe",
            "Loại xe",
        )

        self.tao_hang_thong_tin(
            cot_thong_tin,
            "gio_vao",
            "Giờ vào",
        )

        self.tao_hang_thong_tin(
            cot_thong_tin,
            "thoi_gian",
            "Thời gian gửi",
        )

        self.tao_hang_thong_tin(
            cot_thong_tin,
            "phi_gui",
            "Phí gửi xe",
        )

        self.tao_hang_thong_tin(
            cot_thong_tin,
            "phi_mat_the",
            "Phí mất thẻ",
        )

        # Liên kết xem biên bản nằm trong khung thông tin.
        
        self.nut_xem_bien_ban = QPushButton(
            "✓ ĐÃ CÓ BIÊN BẢN MẤT THẺ   ·   Xem biên bản"
        )

        self.nut_xem_bien_ban.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.nut_xem_bien_ban.setMinimumHeight(38)

        self.nut_xem_bien_ban.setToolTip(
            "Bấm để xem biên bản mất thẻ đã được quản lý lưu."
        )

        self.nut_xem_bien_ban.setStyleSheet("""
            QPushButton {
                color: #087345;
                background: #DCF6E7;
                border: 1px solid #8BD4AD;
                border-radius: 8px;
                padding: 8px 12px;
                text-align: left;
                font-size: 12px;
                font-weight: 700;
            }

            QPushButton:hover {
                background: #C2EFD6;
                border-color: #58BD87;
            }
        """)

        self.nut_xem_bien_ban.clicked.connect(
            self.xem_bien_ban_mat_the
        )

        self.nut_xem_bien_ban.hide()
        self.nut_xem_bien_ban.setEnabled(False)

        cot_thong_tin.addWidget(
            self.nut_xem_bien_ban
        )


        cot.addWidget(
            self.khung_thong_tin
        )

        # ======================================
        # XÁC NHẬN BIỂN SỐ XE THỰC TẾ
        # ======================================

        cot.addWidget(
            self.tao_nhan(
                "Biển số xe ra đã xác nhận",
                12,
                True,
            )
        )

        self.o_bien_so = LineEdit()
        gan_chuan_hoa_bien_so(self.o_bien_so)
        self.o_bien_so.setMinimumHeight(43)

        self.o_bien_so.setPlaceholderText(
            "Nhập biển số xe thực tế"
        )

        self.o_bien_so.setClearButtonEnabled(True)

        cot.addWidget(
            self.o_bien_so
        )

        # ======================================
        # TIỀN CẦN THU
        # ======================================

        hang_tien = QHBoxLayout()
        hang_tien.setSpacing(10)

        hang_tien.addWidget(
            self.tao_nhan(
                "TỔNG TIỀN",
                13,
                True,
            )
        )

        hang_tien.addStretch()

        self.nhan_so_tien = QLabel("—")

        self.nhan_so_tien.setStyleSheet("""
            color: #008D70;
            font-size: 25px;
            font-weight: 700;
            background: transparent;
        """)

        hang_tien.addWidget(
            self.nhan_so_tien
        )

        cot.addLayout(hang_tien)

        # ======================================
        # NÚT THANH TOÁN CHÍNH
        # ======================================

        self.nut_thanh_toan = PrimaryPushButton(
            "Đã thu tiền · Hoàn tất xe ra"
        )

        self.nut_thanh_toan.setMinimumHeight(47)
        self.nut_thanh_toan.setEnabled(False)

        self.nut_thanh_toan.clicked.connect(
            self.xac_nhan_thanh_toan
        )

        cot.addWidget(
            self.nut_thanh_toan
        )

        self.thong_bao = QLabel("")
        self.thong_bao.setWordWrap(True)
        self.thong_bao.setStyleSheet("""
            color: #526579;
            font-size: 12px;
            background: transparent;
        """)

        cot.addWidget(self.thong_bao)
        self.nut_xuat_phieu = PushButton("Xuất phiếu thanh toán")
        self.nut_xuat_phieu.setFixedHeight(32)
        self.nut_xuat_phieu.clicked.connect(self.xuat_phieu_vua_thanh_toan)
        self.nut_xuat_phieu.hide()
        cot.addWidget(self.nut_xuat_phieu, 0, Qt.AlignmentFlag.AlignLeft)
        cot.addStretch()

        # ======================================
        # GHÉP HAI KHU VỰC
        # ======================================

        self.bo_cuc_noi_dung.addWidget(
            the_camera, 6
        )

        self.bo_cuc_noi_dung.addWidget(
            the_thao_tac, 5
        )

        self.o_rfid.textChanged.connect(
            self.huy_ket_qua_tra_cuu
        )

    # ==========================================
    # TRẠNG THÁI VÀ CHUYỂN CHẾ ĐỘ
    # ==========================================

    def thong_bao_ket_qua(
        self,
        noi_dung,
        thanh_cong=False,
    ):
        mau = (
            "#087C67"
            if thanh_cong
            else "#C0392B"
        )

        self.thong_bao.setStyleSheet(
            f"color: {mau};"
            "font-size: 12px;"
            "font-weight: 600;"
            "background: transparent;"
        )

        self.ma_luot_vua_thanh_toan = None
        self.nut_xuat_phieu.hide()
        self.thong_bao.setText(noi_dung)

    def huy_ket_qua_tra_cuu(self, *_):
        """Xóa dữ liệu xe đã tra cứu khi đổi thông tin."""

        self.du_lieu_xe = None

        self.nhan_chua_tra_cuu.show()

        for hang, nhan_gia_tri in (
            self.cac_hang_thong_tin.values()
        ):
            nhan_gia_tri.setText("—")
            hang.hide()

        self.nhan_so_tien.setText("—")

        self.nut_thanh_toan.setEnabled(False)
        self.nut_xem_bien_ban.setEnabled(False)
        self.nut_xem_bien_ban.hide()

        self.ma_luot_vua_thanh_toan = None
        self.nut_xuat_phieu.hide()
        self.thong_bao.clear()

    def doi_che_do_mat_the(self, mat_the):
        """Chuyển qua lại giữa RFID và biển số xe mất thẻ."""

        self.che_do_mat_the = bool(mat_the)

        self.nut_che_do_mat_the.setChecked(
            self.che_do_mat_the
        )

        self.nut_che_do_rfid.setChecked(
            not self.che_do_mat_the
        )

        self.nhan_kieu_tra_cuu.setText(
            "Biển số xe mất thẻ"
            if self.che_do_mat_the
            else "Mã thẻ RFID"
        )

        self.o_rfid.setPlaceholderText(
            "Nhập biển số xe mất thẻ"
            if self.che_do_mat_the
            else "Quét thẻ RFID"
        )

        self.o_rfid.clear()
        self.o_bien_so.clear()

        self.huy_ket_qua_tra_cuu()

        self.o_rfid.setFocus()

    def dat_tram(self, ma_tram):
        """Cập nhật cổng ra khi nhân viên đổi trạm."""

        if ma_tram not in ("R1", "R2"):
            return

        self.ma_tram = ma_tram

        if ma_tram == "R1":
            self.nhan_tram.setText(
                "Cổng ra xe máy"
            )
        else:
            self.nhan_tram.setText(
                "Cổng ra xe khách / xe tải / container"
            )

        # Mỗi lần đổi trạm, mặc định quét RFID.
        self.doi_che_do_mat_the(False)

    # ==========================================
    # HIỂN THỊ KẾT QUẢ TRA CỨU
    # ==========================================

    def hien_hang_thong_tin(
        self,
        ma_truong,
        noi_dung,
        hien=True,
    ):
        hang, nhan = self.cac_hang_thong_tin[
            ma_truong
        ]

        nhan.setText(str(noi_dung))
        hang.setVisible(bool(hien))

    def hien_thong_tin_xe(self, ket_qua):
        """Hiển thị lượt gửi bằng các dòng ngắn gọn."""

        self.nhan_chua_tra_cuu.hide()

        ten_loai = TEN_LOAI_XE.get(
            ket_qua["MaLoai"],
            ket_qua["MaLoai"],
        )

        self.hien_hang_thong_tin(
            "bien_so",
            ket_qua["BienSoVao"],
        )

        self.hien_hang_thong_tin(
            "loai_xe",
            ten_loai,
        )

        self.hien_hang_thong_tin(
            "gio_vao",
            ket_qua["GioVao"].strftime(
                "%d/%m/%Y %H:%M"
            ),
        )

        self.hien_hang_thong_tin(
            "thoi_gian",
            dinh_dang_thoi_gian_gui(
                ket_qua["TongSoPhut"]
            ),
        )

        if self.che_do_mat_the:

            self.hien_hang_thong_tin(
                "phi_gui",
                dinh_dang_tien(
                    ket_qua["PhiGuiXe"]
                ),
            )

            self.hien_hang_thong_tin(
                "phi_mat_the",
                dinh_dang_tien(
                    ket_qua["PhiMatThe"]
                ),
            )

            self.nut_xem_bien_ban.show()
            self.nut_xem_bien_ban.setEnabled(True)

        else:
            for ma_truong in (
                "phi_gui",
                "phi_mat_the",
            ):
                self.hien_hang_thong_tin(
                    ma_truong,
                    "—",
                    hien=False,
                )

            self.nut_xem_bien_ban.hide()
            self.nut_xem_bien_ban.setEnabled(False)

    # ==========================================
    # TRA CỨU XE
    # ==========================================

    def tra_cuu_xe(self):
        gia_tri_tim = self.o_rfid.text().strip()

        if not gia_tri_tim:
            self.thong_bao_ket_qua(
                "Vui lòng nhập biển số xe."
                if self.che_do_mat_the
                else "Vui lòng quét hoặc nhập mã RFID."
            )
            self.o_rfid.setFocus()
            return

        self.huy_ket_qua_tra_cuu()
        self.nut_tra_cuu.setEnabled(False)

        try:
            if self.che_do_mat_the:
                ket_qua = (
                    self.dich_vu_mat_the.xem_truoc(
                        nguoi_dung=self.nguoi_dung,
                        ma_tram=self.ma_tram,
                        bien_so=gia_tri_tim,
                    )
                )
            else:
                ket_qua = (
                    self.dich_vu.xem_truoc_xe_ra(
                        nguoi_dung=self.nguoi_dung,
                        ma_tram=self.ma_tram,
                        ma_rfid=gia_tri_tim,
                    )
                )

            self.du_lieu_xe = dict(ket_qua)

            self.du_lieu_xe["GiaTriTim"] = (
                gia_tri_tim
            )
            self.du_lieu_xe["MaTram"] = (
                self.ma_tram
            )
            self.du_lieu_xe["MatThe"] = (
                self.che_do_mat_the
            )

            self.hien_thong_tin_xe(
                ket_qua
            )

            self.nhan_so_tien.setText(
                dinh_dang_tien(
                    ket_qua["SoTienDuKien"]
                )
            )

            self.o_bien_so.clear()

            self.nut_thanh_toan.setEnabled(True)

            if self.che_do_mat_the:
                self.thong_bao_ket_qua(
                    "Đã xác nhận có hồ sơ mất thẻ. "
                    "Hãy đối chiếu phương tiện và biển số "
                    "thực tế trước khi cho xe ra.",
                    thanh_cong=True,
                )
            else:
                self.thong_bao_ket_qua(
                    "Đã tra cứu lượt gửi. "
                    "Hãy kiểm tra biển số xe và thu tiền.",
                    thanh_cong=True,
                )

            self.o_bien_so.setFocus()

        except Exception as loi:
            self.thong_bao_ket_qua(
                f"Không thể tra cứu: {loi}"
            )

        finally:
            self.nut_tra_cuu.setEnabled(True)

    # ==========================================
    # XEM BIÊN BẢN MẤT THẺ
    # ==========================================

    def xem_bien_ban_mat_the(self):
        """Mở bản sao biên bản đã lưu, không sửa tệp gốc."""

        du_lieu = self.du_lieu_xe

        if not self.che_do_mat_the or not du_lieu:
            return

        if (
            du_lieu.get("MaTram") != self.ma_tram
            or not du_lieu.get("MatThe")
            or self.o_rfid.text().strip()
            != du_lieu.get("GiaTriTim")
        ):
            self.huy_ket_qua_tra_cuu()

            self.thong_bao_ket_qua(
                "Thông tin đã thay đổi. "
                "Vui lòng tra cứu lại."
            )
            return

        try:
            tep_goc = (
                self.dich_vu_xem_bien_ban
                .lay_duong_dan_bien_ban(
                    nguoi_dung=self.nguoi_dung,
                    ma_tram=self.ma_tram,
                    ma_luot=du_lieu["MaLuot"],
                    ma_bien_ban=du_lieu["MaBBMT"],
                )
            )

            if self.thu_muc_xem_tam is None:
                self.thu_muc_xem_tam = (
                    TemporaryDirectory(
                        prefix="qlbx_xem_bien_ban_"
                    )
                )

            tep_sao = (
                Path(self.thu_muc_xem_tam.name)
                / (
                    f"bien_ban_xem_{uuid4().hex}"
                    f"{tep_goc.suffix}"
                )
            )

            copy2(tep_goc, tep_sao)

            if not QDesktopServices.openUrl(
                QUrl.fromLocalFile(
                    str(tep_sao)
                )
            ):
                raise RuntimeError(
                    "Không thể mở tệp biên bản."
                )

        except Exception as loi:
            QMessageBox.warning(
                self,
                "Không mở được biên bản",
                str(loi),
            )

    # ==========================================
    # THANH TOÁN VÀ CHO XE RA
    # ==========================================

    def xuat_phieu_vua_thanh_toan(self):
        ma_luot = self.ma_luot_vua_thanh_toan
        if not ma_luot:
            return
        try:
            luot = TraCuuLuotGuiService().lay_phieu_cong_ra(
                self.nguoi_dung, ma_luot
            )
            xuat_phieu_thanh_toan(self, luot)
        except Exception as loi:
            QMessageBox.warning(self, "Không xuất được phiếu", str(loi))

    def xac_nhan_thanh_toan(self):

        if self.du_lieu_xe is None:
            self.thong_bao_ket_qua(
                "Vui lòng tra cứu xe trước."
            )
            return

        du_lieu = self.du_lieu_xe

        bien_so_ra = (
            self.o_bien_so.text().strip().upper()
        )

        if not bien_so_ra:
            self.thong_bao_ket_qua(
                "Vui lòng nhập biển số xe thực tế."
            )
            self.o_bien_so.setFocus()
            return

        # Kiểm tra chế độ, trạm và dữ liệu tra cứu.
        if (
            self.ma_tram != du_lieu["MaTram"]
            or self.che_do_mat_the
            != du_lieu["MatThe"]
            or self.o_rfid.text().strip()
            != du_lieu["GiaTriTim"]
        ):
            self.huy_ket_qua_tra_cuu()

            self.thong_bao_ket_qua(
                "Thông tin tra cứu đã thay đổi. "
                "Vui lòng tra cứu lại."
            )
            return

        bien_so_vao_chuan = (
            self.dich_vu.chuan_hoa_bien_so(
                du_lieu["BienSoVao"]
            )
        )

        bien_so_ra_chuan = (
            self.dich_vu.chuan_hoa_bien_so(
                bien_so_ra
            )
        )

        if bien_so_vao_chuan != bien_so_ra_chuan:
            self.thong_bao_ket_qua(
                "BIỂN SỐ KHÔNG KHỚP! "
                "Dừng cho xe ra và chuyển phòng quản lý."
            )
            return

        so_tien = du_lieu["SoTienDuKien"]

        self.nut_thanh_toan.setEnabled(False)

        try:
            if self.che_do_mat_the:
                ket_qua = (
                    self.dich_vu_mat_the.xac_nhan(
                        nguoi_dung=self.nguoi_dung,
                        ma_tram=self.ma_tram,
                        ma_luot=du_lieu["MaLuot"],
                        ma_bien_ban=du_lieu["MaBBMT"],
                        bien_so_ra=bien_so_ra,
                        so_tien_da_thu=so_tien,
                    )
                )

            else:
                ket_qua = (
                    self.dich_vu.xac_nhan_xe_ra(
                        nguoi_dung=self.nguoi_dung,
                        ma_tram=self.ma_tram,
                        ma_rfid=du_lieu["GiaTriTim"],
                        bien_so_ra=bien_so_ra,
                        so_tien_da_thu=so_tien,
                    )
                )

            self.o_rfid.clear()
            self.o_bien_so.clear()

            self.huy_ket_qua_tra_cuu()

            self.thong_bao_ket_qua(
                "THANH TOÁN THÀNH CÔNG!\n"
                f"Biển số: {ket_qua['BienSoRa']}\n"
                f"Số tiền: "
                f"{dinh_dang_tien(ket_qua['SoTien'])}\n"
                f"Mã lượt gửi: {ket_qua['MaLuot']}",
                thanh_cong=True,
            )
            self.ma_luot_vua_thanh_toan = ket_qua['MaLuot']
            self.nut_xuat_phieu.show()

            self.o_rfid.setFocus()

        except Exception as loi:
            self.huy_ket_qua_tra_cuu()

            self.thong_bao_ket_qua(
                f"Chưa thể hoàn tất: {loi}\n"
                "Vui lòng tra cứu lại và kiểm tra "
                "số tiền trước khi xác nhận."
            )

        finally:
            self.nut_thanh_toan.setEnabled(False)

    # ==========================================
    # TỰ ĐIỀU CHỈNH KHI CỬA SỔ THU NHỎ
    # ==========================================

    def resizeEvent(self, event):
        super().resizeEvent(event)

        if not hasattr(
            self,
            "bo_cuc_noi_dung",
        ):
            return

        cua_so_hep = self.width() < 1000

        if cua_so_hep:
            huong = (
                QBoxLayout.Direction.TopToBottom
            )
        else:
            huong = (
                QBoxLayout.Direction.LeftToRight
            )

        if (
            self.bo_cuc_noi_dung.direction()
            != huong
        ):
            self.bo_cuc_noi_dung.setDirection(
                huong
            )

        if hasattr(self, "khung_camera"):
            self.khung_camera.setMaximumHeight(
                250 if cua_so_hep else 16777215
            )
