
from decimal import Decimal

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QBoxLayout,
    QScrollArea,
    QSizePolicy,
    QMessageBox,
)

from qfluentwidgets import (
    LineEdit,
    PrimaryPushButton,
    PushButton,
)

from app.services.xu_ly_xe_ra import CheckoutService


TEN_LOAI_XE = {
    "LX01": "Xe máy",
    "LX02": "Xe khách",
    "LX03": "Xe tải",
    "LX04": "Xe container",
}


def dinh_dang_tien(so_tien):
    gia_tri = Decimal(str(so_tien))
    return f"{gia_tri:,.0f}".replace(",", ".") + " đ"


class GiaoDienXuLyXeRa(QWidget):
    def __init__(self, nguoi_dung, ma_tram="R1"):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.ma_tram = ma_tram
        self.dich_vu = CheckoutService()
        self.du_lieu_xe = None

        self.tao_giao_dien()
        self.dat_tram(ma_tram)

    def tao_nhan(self, noi_dung, co_chu=13, dam=False):
        nhan = QLabel(noi_dung)
        do_dam = 600 if dam else 400

        nhan.setStyleSheet(
            f"font-size: {co_chu}px;"
            f"font-weight: {do_dam};"
            "color: #263445;"
            "background: transparent;"
        )
        return nhan

    def tao_the(self):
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

    def tao_giao_dien(self):
        # Bo cuc ngoai cung chua vung cuon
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
        self.vung_cuon.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
        )

        # Widget chua hai the: camera va thanh toan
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
        bo_cuc_goc.addWidget(
            self.vung_cuon
        )

        # BEN TRAI: CAMERA
        the_camera = self.tao_the()
        cot_camera = QVBoxLayout(the_camera)
        cot_camera.setContentsMargins(18, 18, 18, 18)
        cot_camera.setSpacing(14)

        hang_camera = QHBoxLayout()
        hang_camera.addWidget(
            self.tao_nhan("CAMERA BIỂN SỐ XE RA", 15, True)
        )
        hang_camera.addStretch()

        nhan_trang_thai = QLabel("Chưa kết nối")
        nhan_trang_thai.setStyleSheet("""
            color: #A86816;
            background: #FFF3D6;
            padding: 5px 10px;
            border-radius: 8px;
        """)
        hang_camera.addWidget(nhan_trang_thai)

        cot_camera.addLayout(hang_camera)

        khung_camera = QFrame()
        self.khung_camera = khung_camera
        khung_camera.setObjectName("cameraRa")
        khung_camera.setMinimumHeight(200)
        khung_camera.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        khung_camera.setStyleSheet("""
            QFrame#cameraRa {
                background: #202833;
                border-radius: 12px;
                border: none;
            }
        """)

        noi_dung_camera = QVBoxLayout(khung_camera)
        noi_dung_camera.addStretch()

        bieu_tuong = QLabel("◎")
        bieu_tuong.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bieu_tuong.setStyleSheet("""
            color: #98A9BB;
            font-size: 60px;
            background: transparent;
        """)
        noi_dung_camera.addWidget(bieu_tuong)

        chu_camera = QLabel("CAMERA CHƯA KẾT NỐI")
        chu_camera.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chu_camera.setStyleSheet("""
            color: #E2E8F0;
            font-size: 15px;
            font-weight: 600;
            background: transparent;
        """)
        noi_dung_camera.addWidget(chu_camera)

        ghi_chu = QLabel(
            "Tạm thời xác nhận biển số thủ công"
        )
        ghi_chu.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ghi_chu.setStyleSheet("""
            color: #9CAFC3;
            font-size: 12px;
            background: transparent;
        """)
        noi_dung_camera.addWidget(ghi_chu)

        noi_dung_camera.addStretch()
        cot_camera.addWidget(khung_camera, 1)

        self.nut_camera = PushButton(
            "Chụp và nhận diện biển số"
        )
        self.nut_camera.setMinimumHeight(38)
        self.nut_camera.setEnabled(False)
        cot_camera.addWidget(self.nut_camera)

        # BEN PHAI: THANH TOAN
        the_thao_tac = self.tao_the()
        cot = QVBoxLayout(the_thao_tac)
        cot.setContentsMargins(20, 18, 20, 18)
        cot.setSpacing(9)

        cot.addWidget(
            self.tao_nhan("XE RA & THANH TOÁN", 16, True)
        )

        self.nhan_tram = self.tao_nhan("", 12)
        cot.addWidget(self.nhan_tram)

        cot.addWidget(
            self.tao_nhan("THẺ RFID", 12, True)
        )

        self.o_rfid = LineEdit()
        self.o_rfid.setMinimumHeight(43)
        self.o_rfid.setPlaceholderText(
            "Quét thẻ hoặc nhập mã RFID"
        )
        self.o_rfid.setClearButtonEnabled(True)
        cot.addWidget(self.o_rfid)

        self.nut_tra_cuu = PushButton(
            "TRA CỨU & TÍNH PHÍ"
        )
        self.nut_tra_cuu.setMinimumHeight(38)
        self.nut_tra_cuu.clicked.connect(self.tra_cuu_xe)
        cot.addWidget(self.nut_tra_cuu)

        # Dau doc RFID HID co the gui Enter
        self.o_rfid.returnPressed.connect(
            self.tra_cuu_xe
        )

        cot.addWidget(
            self.tao_nhan("THÔNG TIN LƯỢT GỬI", 12, True)
        )

        self.thong_tin_xe = QLabel(
            "Chưa tra cứu phương tiện"
        )
        self.thong_tin_xe.setWordWrap(True)
        self.thong_tin_xe.setMinimumHeight(92)
        self.thong_tin_xe.setStyleSheet("""
            color: #334155;
            background: #F3F6FA;
            border-radius: 9px;
            padding: 12px;
            font-size: 12px;
        """)
        cot.addWidget(self.thong_tin_xe)

        cot.addWidget(
            self.tao_nhan(
                "BIỂN SỐ XE RA ĐÃ XÁC NHẬN", 12, True
            )
        )

        self.o_bien_so = LineEdit()
        self.o_bien_so.setMinimumHeight(43)
        self.o_bien_so.setPlaceholderText(
            "Nhập hoặc xác nhận biển số xe ra"
        )
        self.o_bien_so.setClearButtonEnabled(True)
        cot.addWidget(self.o_bien_so)

        hang_tien = QHBoxLayout()
        hang_tien.addWidget(
            self.tao_nhan("TIỀN CẦN THU", 12, True)
        )
        hang_tien.addStretch()

        self.nhan_so_tien = QLabel("—")
        self.nhan_so_tien.setStyleSheet("""
            color: #087C67;
            font-size: 25px;
            font-weight: 700;
            background: transparent;
        """)
        hang_tien.addWidget(self.nhan_so_tien)
        cot.addLayout(hang_tien)

        self.nut_thanh_toan = PrimaryPushButton(
            "XÁC NHẬN THANH TOÁN"
        )
        self.nut_thanh_toan.setMinimumHeight(48)
        self.nut_thanh_toan.setEnabled(False)
        self.nut_thanh_toan.clicked.connect(
            self.xac_nhan_thanh_toan
        )
        cot.addWidget(self.nut_thanh_toan)

        self.nut_mat_the = PushButton("MẤT THẺ RFID")
        self.nut_mat_the.setMinimumHeight(36)
        self.nut_mat_the.setEnabled(False)
        self.nut_mat_the.setToolTip(
            "Sẽ tích hợp ở bước tiếp theo."
        )
        cot.addWidget(self.nut_mat_the)

        self.thong_bao = QLabel("")
        self.thong_bao.setWordWrap(True)
        self.thong_bao.setStyleSheet("""
            color: #526579;
            font-size: 12px;
            background: transparent;
        """)
        cot.addWidget(self.thong_bao)

        cot.addStretch()

        self.bo_cuc_noi_dung.addWidget(
            the_camera, 6
        )
        self.bo_cuc_noi_dung.addWidget(
            the_thao_tac, 5
        )

        # Doi RFID thi phai tra cuu lai
        self.o_rfid.textChanged.connect(
            self.huy_ket_qua_tra_cuu
        )

    def thong_bao_ket_qua(
        self, noi_dung, thanh_cong=False
    ):
        mau = "#087C67" if thanh_cong else "#C0392B"

        self.thong_bao.setStyleSheet(
            f"color: {mau};"
            "font-size: 12px;"
            "font-weight: 600;"
            "background: transparent;"
        )
        self.thong_bao.setText(noi_dung)

    def huy_ket_qua_tra_cuu(self, *_):
        self.du_lieu_xe = None
        self.thong_tin_xe.setText(
            "Chưa tra cứu phương tiện"
        )
        self.nhan_so_tien.setText("—")
        self.nut_thanh_toan.setEnabled(False)
        self.thong_bao.clear()

    def dat_tram(self, ma_tram):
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

        self.o_rfid.clear()
        self.o_bien_so.clear()
        self.huy_ket_qua_tra_cuu()
        self.o_rfid.setFocus()

    def tra_cuu_xe(self):
        ma_rfid = self.o_rfid.text().strip()

        if not ma_rfid:
            self.thong_bao_ket_qua(
                "Vui lòng quét hoặc nhập RFID."
            )
            self.o_rfid.setFocus()
            return

        self.huy_ket_qua_tra_cuu()
        self.nut_tra_cuu.setEnabled(False)

        try:
            ket_qua = self.dich_vu.xem_truoc_xe_ra(
                nguoi_dung=self.nguoi_dung,
                ma_tram=self.ma_tram,
                ma_rfid=ma_rfid,
            )

            self.du_lieu_xe = dict(ket_qua)
            self.du_lieu_xe["MaRFID"] = ma_rfid
            self.du_lieu_xe["MaTram"] = self.ma_tram

            ten_loai = TEN_LOAI_XE.get(
                ket_qua["MaLoai"],
                ket_qua["MaLoai"],
            )

            self.thong_tin_xe.setText(
                f"Biển số vào: {ket_qua['BienSoVao']}\n"
                f"Loại xe: {ten_loai}\n"
                f"Giờ vào: {ket_qua['GioVao']:%d/%m/%Y %H:%M}\n"
                f"Thời gian gửi: "
                f"{ket_qua['TongSoPhut']} phút"
            )

            self.nhan_so_tien.setText(
                dinh_dang_tien(
                    ket_qua["SoTienDuKien"]
                )
            )

            self.o_bien_so.clear()
            self.nut_thanh_toan.setEnabled(True)

            self.thong_bao_ket_qua(
                "Đã tra cứu. Hãy đối chiếu biển số "
                "và xác nhận tiền mặt.",
                thanh_cong=True,
            )
            self.o_bien_so.setFocus()

        except Exception as loi:
            self.thong_bao_ket_qua(
                f"Không thể tra cứu: {loi}"
            )

        finally:
            self.nut_tra_cuu.setEnabled(True)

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
                "Vui lòng xác nhận biển số xe ra."
            )
            self.o_bien_so.setFocus()
            return

        # Khong cho xac nhan neu da chuyen tram
        # hoac thay doi RFID sau khi tra cuu.
        if (
            self.ma_tram != du_lieu["MaTram"]
            or self.o_rfid.text().strip()
            != du_lieu["MaRFID"]
        ):
            self.huy_ket_qua_tra_cuu()
            self.thong_bao_ket_qua(
                "Thông tin đã thay đổi. "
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
                "Dừng thanh toán và xử lý sự cố."
            )
            return

        so_tien = du_lieu["SoTienDuKien"]

        xac_nhan = QMessageBox.question(
            self,
            "Xác nhận thu tiền mặt",
            f"Biển số: {bien_so_ra}\n"
            f"Số tiền: {dinh_dang_tien(so_tien)}\n\n"
            "Bạn xác nhận đã thu đủ tiền mặt "
            "và cho xe ra?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if xac_nhan != QMessageBox.StandardButton.Yes:
            return

        self.nut_thanh_toan.setEnabled(False)

        try:
            ket_qua = self.dich_vu.xac_nhan_xe_ra(
                nguoi_dung=self.nguoi_dung,
                ma_tram=self.ma_tram,
                ma_rfid=du_lieu["MaRFID"],
                bien_so_ra=bien_so_ra,
                so_tien_da_thu=so_tien,
            )

            # Xoa giao dich cu sau khi thanh cong
            self.o_rfid.clear()
            self.o_bien_so.clear()
            self.huy_ket_qua_tra_cuu()

            self.thong_bao_ket_qua(
                "THANH TOÁN THÀNH CÔNG!\n"
                f"Biển số: {ket_qua['BienSoRa']}\n"
                f"Số tiền: "
                f"{dinh_dang_tien(ket_qua['SoTien'])}\n"
                f"Phiếu: {ket_qua['MaPhieu']}",
                thanh_cong=True,
            )

            self.o_rfid.setFocus()

        except Exception as loi:
            # Tinh tien thay doi hoac giao dich loi:
            # can tra cuu lai, khong su dung gia cu.
            self.huy_ket_qua_tra_cuu()
            self.thong_bao_ket_qua(
                f"Chưa thể hoàn tất: {loi}\n"
                "Vui lòng tra cứu lại và kiểm tra "
                "số tiền trước khi xác nhận."
            )

        finally:
            self.nut_thanh_toan.setEnabled(False)


    def resizeEvent(self, event):
        super().resizeEvent(event)

        if not hasattr(self, "bo_cuc_noi_dung"):
            return

        # Nho hon 1000px: xep camera tren, thanh toan duoi
        cua_so_hep = self.width() < 1000

        if cua_so_hep:
            huong = QBoxLayout.Direction.TopToBottom
        else:
            huong = QBoxLayout.Direction.LeftToRight

        if self.bo_cuc_noi_dung.direction() != huong:
            self.bo_cuc_noi_dung.setDirection(huong)

        # Thu gon chieu cao camera khi xep doc
        if hasattr(self, "khung_camera"):
            if cua_so_hep:
                self.khung_camera.setMaximumHeight(250)
            else:
                self.khung_camera.setMaximumHeight(16777215)
