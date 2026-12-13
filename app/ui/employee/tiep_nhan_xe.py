from app.ui.shared.bien_so import gan_chuan_hoa_bien_so
import os
import cv2
import time

from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QBoxLayout,
    QScrollArea,
    QButtonGroup,
    QPushButton,
    QSizePolicy,
)

from qfluentwidgets import (
    LineEdit,
    PrimaryPushButton,
)

from sqlalchemy import text

from app.database.ket_noi import SessionLocal
from app.services.tiep_nhan_xe import ParkingService
from app.hardware.luong_nhan_dien import LuongNhanDienBienSo

TEN_LOAI_XE = {
    "LX01": "Xe máy",
    "LX02": "Xe khách",
    "LX03": "Xe tải",
    "LX04": "Xe container",
}

LOAI_THEO_TRAM = {
    "V1": ["LX01"],
    "V2": ["LX02", "LX03", "LX04"],
}


class GiaoDienTiepNhanXe(QWidget):
    yeu_cau_nhan_dien = pyqtSignal(object)
    def __init__(self, nguoi_dung, ma_tram="V1"):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.ma_tram = ma_tram
        self.dich_vu = ParkingService()
        self.bat_camera = (os.getenv("QLBX_BAT_CAMERA", "0") == "1"
                           and os.getenv("QLBX_DEMO_TAT_CAMERA") != "1")

        self.tao_giao_dien()
        self.dat_tram(ma_tram)

        self.cau_hinh_quet_rfid_tu_dong()
        # Camera chi hoat dong khi giao dien duoc hien thi
        self.camera = None

        self.hen_gio_camera = QTimer(self)
        self.hen_gio_camera.setInterval(80)
        self.hen_gio_camera.timeout.connect(
            self.cap_nhat_hinh_camera
        )

        # Trang thai xu ly AI
        self.ai_dang_xu_ly = False
        self.lan_gui_ai_cuoi = 0.0

        self.bien_so_ai_tam = None
        self.so_lan_ai_trung = 0
        self.thoi_diem_ai_truoc = 0.0

        # Khoi dong luong AI rieng
        if self.bat_camera:
            self.khoi_tao_luong_ai()
        else:
            self.dong_camera()
            self.nhan_trang_thai_ai.hide()

    def cau_hinh_quet_rfid_tu_dong(self):
        # Dau doc HID tu nhap ky tu vao o RFID.
        # Neu khong co Enter, bo dem tu xu ly sau 400ms.
        self.hen_gio_rfid = QTimer(self)
        self.hen_gio_rfid.setSingleShot(True)
        self.hen_gio_rfid.setInterval(400)
        self.hen_gio_rfid.timeout.connect(
            self.xu_ly_quet_rfid_tu_dong
        )

        self.o_rfid.textChanged.connect(
            self.khoi_dong_dem_rfid
        )

        # Dau doc co gui Enter thi xu ly ngay.
        self.o_rfid.returnPressed.connect(
            self.xu_ly_quet_rfid_tu_dong
        )

        self.dang_xu_ly_rfid = False
        self.o_rfid.setFocus()

    def khoi_dong_dem_rfid(self, *_):
        self.hen_gio_rfid.start()

    def xu_ly_quet_rfid_tu_dong(self):
        self.hen_gio_rfid.stop()

        if self.dang_xu_ly_rfid:
            return

        ma_rfid = self.o_rfid.text().strip()

        # Dau doc dang thu nghiem xuat ma gom 10 chu so.
        # Khong xu ly khi moi nhan duoc mot phan ma.
        if len(ma_rfid) != 10 or not ma_rfid.isdigit():
            return

        # Chua co bien so thi chi ghi nhan ma the.
        # Tuyet doi khong tu tao luot gui voi bien so rong.
        bien_so = self.o_bien_so.text().strip()

        if not bien_so:
            self.o_rfid.setToolTip(
                "Đã nhận thẻ RFID. Đang chờ biển số xe."
            )
            return

        # Da co bien so duoc xac nhan va RFID hop le ve
        # dinh dang: goi nghiep vu tiep nhan hien tai.
        self.dang_xu_ly_rfid = True

        try:
            self.tiep_nhan_xe()
        finally:
            self.dang_xu_ly_rfid = False


    def tao_nhan(self, noi_dung, kich_thuoc=13, dam=False):
        nhan = QLabel(noi_dung)
        do_dam = "600" if dam else "400"

        nhan.setStyleSheet(
            f"font-size: {kich_thuoc}px;"
            f"font-weight: {do_dam};"
            "color: #263445;"
            "background: transparent;"
        )
        return nhan

    def tao_the(self):
        the = QFrame()
        the.setObjectName("theDieuHanh")
        the.setStyleSheet("""
            QFrame#theDieuHanh {
                background-color: #FFFFFF;
                border: 1px solid #DFE5EC;
                border-radius: 14px;
            }
        """)
        return the


    def tao_giao_dien(self):
        # Bo cuc chinh chua vung cuon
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
                background-color: #ECECEC;
                border: none;
            }
        """)

        self.vung_cuon.viewport().setStyleSheet(
            "background-color: #ECECEC;"
        )

        self.noi_dung_cuon = QWidget()
                # Nen cua khu vuc chua hai the giao dien
        self.noi_dung_cuon.setObjectName("noiDungCuonVao")
        self.noi_dung_cuon.setStyleSheet("""
            QWidget#noiDungCuonVao {
                background-color: #ECECEC;
            }
        """)

        self.bo_cuc_noi_dung = QBoxLayout(
            QBoxLayout.Direction.LeftToRight,
            self.noi_dung_cuon,
        )
        self.bo_cuc_noi_dung.setContentsMargins(
            0, 0, 0, 0
        )
        self.bo_cuc_noi_dung.setSpacing(16)

        self.vung_cuon.setWidget(self.noi_dung_cuon)
        bo_cuc_goc.addWidget(self.vung_cuon)

        # -----------------------------------------
        # BEN TRAI: CAMERA

        # -----------------------------------------
        the_camera = self.tao_the()

        bo_cuc_camera = QVBoxLayout(the_camera)
        bo_cuc_camera.setContentsMargins(18, 18, 18, 18)
        bo_cuc_camera.setSpacing(14)

        hang_tieu_de_camera = QHBoxLayout()

        hang_tieu_de_camera.addWidget(
            self.tao_nhan("CAMERA BIỂN SỐ", 15, True)
        )
        hang_tieu_de_camera.addStretch()

        trang_thai_camera = self.tao_nhan(
            "Chưa kết nối", 12
        )
        self.trang_thai_camera = trang_thai_camera
        trang_thai_camera.setStyleSheet("""
            color: #A86816;
            background: #FFF3D6;
            padding: 5px 10px;
            border-radius: 8px;
        """)
        hang_tieu_de_camera.addWidget(trang_thai_camera)

        bo_cuc_camera.addLayout(hang_tieu_de_camera)

        # Vung hien thi hinh anh camera sau nay
        self.khung_camera = QFrame()
        self.khung_camera.setObjectName("khungCamera")
        self.khung_camera.setMinimumHeight(220)
        self.khung_camera.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.khung_camera.setStyleSheet("""
            QFrame#khungCamera {
                background-color: #202833;
                border-radius: 12px;
                border: none;
            }
        """)


        bo_cuc_hinh = QVBoxLayout(self.khung_camera)
        bo_cuc_hinh.setContentsMargins(8, 8, 8, 8)

        self.nhan_hinh_camera = QLabel(
            "CAMERA CHƯA KẾT NỐI"
        )
        self.nhan_hinh_camera.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.nhan_hinh_camera.setMinimumSize(1, 1)
        self.nhan_hinh_camera.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Ignored,
        )
        self.nhan_hinh_camera.setStyleSheet("""
            QLabel {
                color: #E2E8F0;
                background: transparent;
                font-size: 15px;
                font-weight: 600;
            }
        """)

        bo_cuc_hinh.addWidget(self.nhan_hinh_camera, 1)
        if not self.bat_camera:
            self.nhan_hinh_camera.hide()
            bo_cuc_hinh.setContentsMargins(9, 9, 9, 9)
            bo_cuc_hinh.addStretch()
            for noi_dung, style in (
                ("◎", "color:#98A9BB;font-size:60px;background:transparent"),
                ("CAMERA CHƯA KẾT NỐI", "color:#E2E8F0;font-size:15px;font-weight:600;background:transparent"),
                ("Tạm thời xác nhận biển số thủ công", "color:#9CAFC3;font-size:12px;background:transparent"),
            ):
                nhan = QLabel(noi_dung)
                nhan.setAlignment(Qt.AlignmentFlag.AlignCenter)
                nhan.setStyleSheet(style)
                bo_cuc_hinh.addWidget(nhan)
            bo_cuc_hinh.addStretch()

        bo_cuc_camera.addWidget(
            self.khung_camera, 1
        )

        self.nhan_trang_thai_ai = self.tao_nhan(
            "AI: Đang chờ camera...",
            12,
        )
        self.nhan_trang_thai_ai.setWordWrap(True)

        bo_cuc_camera.addWidget(
            self.nhan_trang_thai_ai
        )


        # -----------------------------------------
        # BEN PHAI: THAO TAC TIEP NHAN
        # -----------------------------------------
        the_thao_tac = self.tao_the()

        bo_cuc_thao_tac = QVBoxLayout(the_thao_tac)
        bo_cuc_thao_tac.setContentsMargins(
            20, 18, 20, 18
        )
        bo_cuc_thao_tac.setSpacing(11)

        bo_cuc_thao_tac.addWidget(
            self.tao_nhan("TIẾP NHẬN XE", 16, True)
        )

        # Dong hien thi loai xe va suc chua
        hang_thong_ke = QHBoxLayout()
        self.hang_thong_ke = hang_thong_ke
        hang_thong_ke.setSpacing(12)

        cot_loai = QVBoxLayout()
        cot_loai.setSpacing(6)
        cot_loai.addWidget(
            self.tao_nhan("LOẠI XE", 11, True)
        )

        # V2: chọn trực tiếp loại xe bằng một lần bấm.
        self.khung_loai_xe = QFrame()
        self.khung_loai_xe.setObjectName("khungLoaiXe")
        self.khung_loai_xe.setStyleSheet("""
            QFrame#khungLoaiXe {
                background: #F1F3F5;
                border: none;
                border-radius: 12px;
            }
            QPushButton#nutLoaiXe {
                background: transparent;
                border: none;
                border-radius: 10px;
                padding: 8px 4px;
                color: #657385;
                font-size: 13px;
            }
            QPushButton#nutLoaiXe:checked {
                background: white;
                color: #19384B;
                font-weight: 700;
            }
            QPushButton#nutLoaiXe:hover:!checked {
                background: #E5EBEF;
            }
        """)
        hang_loai = QHBoxLayout(self.khung_loai_xe)
        hang_loai.setContentsMargins(4, 4, 4, 4)
        hang_loai.setSpacing(4)
        self.nhom_loai_xe = QButtonGroup(self)
        self.nhom_loai_xe.setExclusive(True)
        self.cac_nut_loai = {}
        for ma in LOAI_THEO_TRAM["V2"]:
            nut = QPushButton(TEN_LOAI_XE[ma])
            nut.setObjectName("nutLoaiXe")
            nut.setCheckable(True)
            nut.setMinimumHeight(36)
            nut.setCursor(Qt.CursorShape.PointingHandCursor)
            self.nhom_loai_xe.addButton(nut)
            self.cac_nut_loai[ma] = nut
            nut.clicked.connect(lambda checked, m=ma: self.chon_loai_xe(m))
            hang_loai.addWidget(nut, 1)
        cot_loai.addWidget(self.khung_loai_xe)

        self.loai_xe_v1 = self.tao_nhan(
            "Xe máy", 16, True
        )
        cot_loai.addWidget(self.loai_xe_v1)

        hang_thong_ke.addLayout(cot_loai, 3)

        cot_cho = QVBoxLayout()
        cot_cho.setSpacing(3)

        nhan_cho = self.tao_nhan(
            "CHỖ TRỐNG", 11, True
        )
        nhan_cho.setAlignment(
            Qt.AlignmentFlag.AlignRight
        )
        cot_cho.addWidget(nhan_cho)

        self.so_cho_trong = self.tao_nhan(
            "--/--", 25, True
        )
        self.so_cho_trong.setAlignment(
            Qt.AlignmentFlag.AlignRight
        )
        self.so_cho_trong.setStyleSheet("""
            color: #079A78;
            font-size: 25px;
            font-weight: 700;
            background: transparent;
        """)
        cot_cho.addWidget(self.so_cho_trong)

        hang_thong_ke.addLayout(cot_cho, 2)

        bo_cuc_thao_tac.addLayout(hang_thong_ke)

        # Bien so
        bo_cuc_thao_tac.addWidget(
            self.tao_nhan(
                "BIỂN SỐ XE", 12, True
            )
        )

        self.o_bien_so = LineEdit()
        gan_chuan_hoa_bien_so(self.o_bien_so)
        self.o_bien_so.setMinimumHeight(45)
        self.o_bien_so.setPlaceholderText(
            "Ví dụ: 65B178912"
        )
        self.o_bien_so.setClearButtonEnabled(True)
        bo_cuc_thao_tac.addWidget(self.o_bien_so)

        # RFID
        bo_cuc_thao_tac.addWidget(
            self.tao_nhan("THẺ RFID", 12, True)
        )

        self.o_rfid = LineEdit()
        self.o_rfid.setMinimumHeight(45)
        self.o_rfid.setPlaceholderText(
            "Quét thẻ hoặc nhập mã RFID"
        )
        self.o_rfid.setClearButtonEnabled(True)
        bo_cuc_thao_tac.addWidget(self.o_rfid)

        bo_cuc_thao_tac.addSpacing(6)

        self.nut_tiep_nhan = PrimaryPushButton(
            "XÁC NHẬN XE VÀO"
        )
        self.nut_tiep_nhan.setMinimumHeight(49)
        self.nut_tiep_nhan.clicked.connect(
            self.tiep_nhan_xe
        )
        bo_cuc_thao_tac.addWidget(
            self.nut_tiep_nhan
        )

        # Thong bao ket qua
        self.thong_bao = QLabel("")
        self.thong_bao.setWordWrap(True)
        self.thong_bao.setMinimumHeight(42)
        self.thong_bao.setStyleSheet("""
            color: #526579;
            font-size: 12px;
            background: transparent;
        """)
        bo_cuc_thao_tac.addWidget(
            self.thong_bao
        )

        bo_cuc_thao_tac.addStretch()


        self.bo_cuc_noi_dung.addWidget(the_camera, 6)
        self.bo_cuc_noi_dung.addWidget(the_thao_tac, 5)
    def hien_thi_thong_bao(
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

    def dat_tram(self, ma_tram):
        if ma_tram not in LOAI_THEO_TRAM:
            return

        self.ma_tram = ma_tram

        self.ma_loai_xe = LOAI_THEO_TRAM[ma_tram][0]
        la_xe_may = ma_tram == "V1"
        self.khung_loai_xe.setVisible(not la_xe_may)
        self.loai_xe_v1.setVisible(la_xe_may)
        self.hang_thong_ke.setStretch(0, 3 if la_xe_may else 5)
        if not la_xe_may:
            self.cac_nut_loai[self.ma_loai_xe].setChecked(True)

        self.o_rfid.clear()
        self.o_bien_so.clear()
        self.thong_bao.clear()

        self.lam_moi_cho_trong()
        self.o_rfid.setFocus()

    def chon_loai_xe(self, ma_loai):
        if ma_loai not in LOAI_THEO_TRAM[self.ma_tram]:
            return
        self.ma_loai_xe = ma_loai
        self.cac_nut_loai[ma_loai].setChecked(True)
        self.lam_moi_cho_trong()
        # Sau khi chọn loại xe, sẵn sàng nhập biển hoặc quét RFID.
        if self.o_bien_so.text().strip():
            self.o_rfid.setFocus()
        else:
            self.o_bien_so.setFocus()

    def lam_moi_cho_trong(self, *_):
        ma_loai = self.ma_loai_xe

        if not ma_loai:
            return

        try:
            with SessionLocal() as session:
                ket_qua = session.execute(
                    text("""
                        SELECT
                            COUNT(*) AS "TongCho",
                            COUNT(*) FILTER (
                                WHERE cd."TrangThai" = 'Trong'
                            ) AS "ChoTrong"
                        FROM "CHO_DAU" cd
                        JOIN "KHU_VUC" kv
                          ON cd."MaKhu" = kv."MaKhu"
                        WHERE kv."MaLoai" = :ma_loai
                    """),
                    {"ma_loai": ma_loai},
                ).mappings().one()

            con_trong = ket_qua["ChoTrong"]
            tong = ket_qua["TongCho"]

            self.so_cho_trong.setText(
                f"{con_trong}/{tong}"
            )

            mau = (
                "#079A78"
                if con_trong > 0
                else "#C0392B"
            )

            self.so_cho_trong.setStyleSheet(
                f"color: {mau};"
                "font-size: 25px;"
                "font-weight: 700;"
                "background: transparent;"
            )

            self.nut_tiep_nhan.setEnabled(
                con_trong > 0
            )

        except Exception as loi:
            self.so_cho_trong.setText("--/--")
            self.nut_tiep_nhan.setEnabled(False)
            self.hien_thi_thong_bao(
                f"Không đọc được sức chứa: {loi}"
            )

    def tiep_nhan_xe(self):
        ma_loai = self.ma_loai_xe
        ma_rfid = self.o_rfid.text().strip()
        bien_so = self.o_bien_so.text().strip().upper()

        if not ma_rfid:
            self.hien_thi_thong_bao(
                "Vui lòng quét thẻ RFID."
            )
            self.o_rfid.setFocus()
            return

        if not bien_so:
            self.hien_thi_thong_bao(
                "Vui lòng xác nhận biển số xe."
            )
            self.o_bien_so.setFocus()
            return

        self.nut_tiep_nhan.setEnabled(False)

        try:
            ket_qua = self.dich_vu.tiep_nhan_xe(
                nguoi_dung=self.nguoi_dung,
                ma_tram=self.ma_tram,
                ma_rfid=ma_rfid,
                ma_loai=ma_loai,
                bien_so_vao=bien_so,
            )

            self.o_rfid.clear()
            self.o_bien_so.clear()

            self.lam_moi_cho_trong()

            self.hien_thi_thong_bao(
                "TIẾP NHẬN THÀNH CÔNG\n"
                f"Biển số: {ket_qua['BienSoVao']}\n"
                f"Mã lượt: {ket_qua['MaLuot']}",
                thanh_cong=True,
            )

            self.o_rfid.setFocus()

        except Exception as loi:
            self.hien_thi_thong_bao(
                f"Không thể tiếp nhận xe: {loi}"
            )

        finally:
            # Neu khu van con cho thi bat lai nut
            if self.so_cho_trong.text() != "0/0":
                if self.nut_tiep_nhan.isEnabled() is False:
                    try:
                        con_trong = int(
                            self.so_cho_trong.text().split("/")[0]
                        )
                        self.nut_tiep_nhan.setEnabled(
                            con_trong > 0
                        )
                    except (ValueError, IndexError):
                        self.nut_tiep_nhan.setEnabled(False)


    def resizeEvent(self, event):
        super().resizeEvent(event)

        if not hasattr(self, "bo_cuc_noi_dung"):
            return

        # Tu dong thay doi bo cuc theo chieu ngang
        cua_so_hep = self.width() < 900

        if cua_so_hep:
            huong = QBoxLayout.Direction.TopToBottom
        else:
            huong = QBoxLayout.Direction.LeftToRight

        if self.bo_cuc_noi_dung.direction() != huong:
            self.bo_cuc_noi_dung.setDirection(huong)

        # Giam chieu cao camera khi xep doc
        if cua_so_hep:
            self.khung_camera.setMaximumHeight(250)
        else:
            self.khung_camera.setMaximumHeight(16777215)


    def khoi_tao_luong_ai(self):
        # Tao QThread cho YOLO + EasyOCR
        self.luong_ai = QThread(self)

        self.worker_ai = LuongNhanDienBienSo()
        self.worker_ai.moveToThread(self.luong_ai)

        # Gui anh tu giao dien sang luong AI
        self.yeu_cau_nhan_dien.connect(
            self.worker_ai.xu_ly_khung_hinh,
            Qt.ConnectionType.QueuedConnection,
        )

        # Nhan ket qua tro ve giao dien
        self.worker_ai.co_ket_qua.connect(
            self.nhan_ket_qua_ai
        )

        self.worker_ai.co_loi.connect(
            self.nhan_loi_ai
        )

        # Giai phong worker khi luong ket thuc
        self.luong_ai.finished.connect(
            self.worker_ai.deleteLater
        )

        self.luong_ai.start()

        # Bao dam dung luong khi thoat ung dung
        from PyQt6.QtWidgets import QApplication

        ung_dung = QApplication.instance()
        if ung_dung is not None:
            ung_dung.aboutToQuit.connect(
                self.dung_luong_ai
            )


    def nhan_ket_qua_ai(self, ket_qua):
        self.ai_dang_xu_ly = False

        if self.camera is None or not self.isVisible():
            return

        if ket_qua is None:
            self.bien_so_ai_tam = None
            self.so_lan_ai_trung = 0

            self.nhan_trang_thai_ai.setText(
                "AI: Đang tìm biển số..."
            )
            return

        bien_so = ket_qua["bien_so"]
        tin_cay_yolo = ket_qua["do_tin_cay_yolo"]
        tin_cay_ocr = ket_qua["do_tin_cay_ocr"]

        # Ket qua chua du tin cay: khong chap nhan
        if tin_cay_yolo < 0.80 or tin_cay_ocr < 0.60:
            self.bien_so_ai_tam = None
            self.so_lan_ai_trung = 0

            ly_do = (
                "YOLO thấp"
                if tin_cay_yolo < 0.80
                else "OCR thấp"
            )

            self.nhan_trang_thai_ai.setText(
                f"AI: {bien_so} | "
                f"YOLO: {tin_cay_yolo:.1%} | "
                f"OCR: {tin_cay_ocr:.1%} | "
                f"{ly_do}"
            )
            return

        hien_tai = time.monotonic()

        # Chi dem khi cung bien so, khong qua 5 giay
        if (
            bien_so == self.bien_so_ai_tam
            and hien_tai - self.thoi_diem_ai_truoc <= 5.0
        ):
            self.so_lan_ai_trung += 1
        else:
            self.bien_so_ai_tam = bien_so
            self.so_lan_ai_trung = 1

        self.thoi_diem_ai_truoc = hien_tai

        if self.so_lan_ai_trung >= 3:
            self.nhan_trang_thai_ai.setText(
                f"AI đọc ổn định: {bien_so} "
                "| Đã khớp 3 lần"
            )
        else:
            self.nhan_trang_thai_ai.setText(
                f"AI đang kiểm tra: {bien_so} "
                f"({self.so_lan_ai_trung}/3)"
            )

        # CHUA tu dong dien o bien so.
        # CHUA tu dong tao luot gui xe.

    def nhan_loi_ai(self, noi_dung):
        self.ai_dang_xu_ly = False

        if hasattr(self, "nhan_trang_thai_ai"):
            self.nhan_trang_thai_ai.setText(
                f"AI gặp lỗi: {noi_dung}"
            )

        print("LOI NHAN DIEN AI:", noi_dung)

    def dung_luong_ai(self):
        if hasattr(self, "luong_ai"):
            if self.luong_ai.isRunning():
                self.luong_ai.quit()
                self.luong_ai.wait()



    def luu_anh_camera_kiem_thu(self):
        from pathlib import Path
        from datetime import datetime

        anh = getattr(
            self,
            "khung_hinh_moi_nhat",
            None,
        )

        if anh is None or self.camera is None:
            self.nhan_trang_thai_ai.setText(
                "Chưa có hình ảnh camera để lưu."
            )
            return

        thu_muc = Path("data/kiem_thu_ai")
        thu_muc.mkdir(parents=True, exist_ok=True)

        thoi_gian = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        duong_dan = thu_muc / (
            f"camera_thuc_te_{thoi_gian}.jpg"
        )

        thanh_cong = cv2.imwrite(
            str(duong_dan),
            anh,
        )

        if thanh_cong:
            self.nhan_trang_thai_ai.setText(
                f"Đã lưu ảnh: {duong_dan.name}"
            )
            print("ANH CAMERA:", duong_dan.resolve())
        else:
            self.nhan_trang_thai_ai.setText(
                "Không lưu được ảnh camera."
            )

    def mo_camera(self):
        if not self.bat_camera or not self.isVisible():
            return

        if self.camera is not None:
            return

        camera = cv2.VideoCapture(
            1, cv2.CAP_AVFOUNDATION
        )

        if not camera.isOpened():
            camera.release()
            self.nhan_hinh_camera.setText(
                "KHÔNG MỞ ĐƯỢC CAMERA"
            )
            self.trang_thai_camera.setText(
                "Lỗi kết nối"
            )
            return

        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        self.camera = camera

        self.trang_thai_camera.setText(
            "Đang hoạt động"
        )
        self.trang_thai_camera.setStyleSheet("""
            color: #087C67;
            background: #DDF7EA;
            padding: 5px 10px;
            border-radius: 8px;
        """)

        self.hen_gio_camera.start()

    def cap_nhat_hinh_camera(self):
        if self.camera is None:
            return

        thanh_cong, khung_hinh = self.camera.read()

        if thanh_cong and khung_hinh is not None:
            self.khung_hinh_moi_nhat = khung_hinh.copy()

        if not thanh_cong:
            self.dong_camera()
            self.nhan_hinh_camera.setText(
                "MẤT TÍN HIỆU CAMERA"
            )
            return

        rgb = cv2.cvtColor(
            khung_hinh,
            cv2.COLOR_BGR2RGB
        )

        chieu_cao, chieu_rong, so_kenh = rgb.shape

        anh = QImage(
            rgb.data,
            chieu_rong,
            chieu_cao,
            so_kenh * chieu_rong,
            QImage.Format.Format_RGB888,
        ).copy()

        pixmap = QPixmap.fromImage(anh)

        pixmap = pixmap.scaled(
            self.nhan_hinh_camera.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        self.nhan_hinh_camera.setPixmap(pixmap)

        # Moi 2 giay thu nhan dien mot khung hinh.
        # Khong gui them neu AI chua xu ly xong.
        hien_tai = time.monotonic()

        if (
            not self.ai_dang_xu_ly
            and hien_tai - self.lan_gui_ai_cuoi >= 2.0
            and self.luong_ai.isRunning()
        ):
            self.ai_dang_xu_ly = True
            self.lan_gui_ai_cuoi = hien_tai

            self.yeu_cau_nhan_dien.emit(
                khung_hinh.copy()
            )

    def dong_camera(self):
        if not hasattr(self, "hen_gio_camera"):
            return

        self.hen_gio_camera.stop()

        if self.camera is not None:
            self.camera.release()
            self.camera = None

        self.nhan_hinh_camera.clear()
        if not self.bat_camera:
            self.nhan_hinh_camera.setText("CAMERA CHƯA KẾT NỐI")
            self.trang_thai_camera.setText("Chưa kết nối")
            return
        self.nhan_hinh_camera.setText(
            "CAMERA CHƯA KẾT NỐI"
        )
        self.trang_thai_camera.setText(
            "Chưa kết nối"
        )

    def showEvent(self, event):
        super().showEvent(event)

        if self.bat_camera and hasattr(self, "hen_gio_camera"):
            QTimer.singleShot(0, self.mo_camera)

    def hideEvent(self, event):
        self.dong_camera()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.dong_camera()
        self.dung_luong_ai()
        super().closeEvent(event)
