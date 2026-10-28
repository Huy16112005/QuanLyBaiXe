
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QBoxLayout,
    QScrollArea,
    QComboBox,
    QSizePolicy,
)

from qfluentwidgets import (
    LineEdit,
    PrimaryPushButton,
    PushButton,
)

from sqlalchemy import text

from app.database.ket_noi import SessionLocal
from app.services.tiep_nhan_xe import ParkingService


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
    def __init__(self, nguoi_dung, ma_tram="V1"):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.ma_tram = ma_tram
        self.dich_vu = ParkingService()

        self.tao_giao_dien()
        self.dat_tram(ma_tram)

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
        self.vung_cuon.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
        )

        self.noi_dung_cuon = QWidget()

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
        bo_cuc_hinh.setSpacing(8)

        bo_cuc_hinh.addStretch()

        bieu_tuong = QLabel("◎")
        bieu_tuong.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        bieu_tuong.setStyleSheet("""
            color: #98A9BB;
            font-size: 60px;
            background: transparent;
        """)
        bo_cuc_hinh.addWidget(bieu_tuong)

        ghi_chu_camera = QLabel(
            "CAMERA CHƯA KẾT NỐI"
        )
        ghi_chu_camera.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        ghi_chu_camera.setStyleSheet("""
            color: #E2E8F0;
            font-size: 15px;
            font-weight: 600;
            background: transparent;
        """)
        bo_cuc_hinh.addWidget(ghi_chu_camera)

        ghi_chu_nho = QLabel(
            "Tạm thời nhập biển số thủ công"
        )
        ghi_chu_nho.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        ghi_chu_nho.setStyleSheet("""
            color: #9CAFC3;
            font-size: 12px;
            background: transparent;
        """)
        bo_cuc_hinh.addWidget(ghi_chu_nho)

        bo_cuc_hinh.addStretch()

        bo_cuc_camera.addWidget(
            self.khung_camera, 1
        )

        self.nut_chup = PushButton(
            "Chụp và nhận diện biển số"
        )
        self.nut_chup.setEnabled(False)
        self.nut_chup.setMinimumHeight(38)
        self.nut_chup.setToolTip(
            "Sẽ sử dụng khi tích hợp camera và AI."
        )
        bo_cuc_camera.addWidget(self.nut_chup)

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
        hang_thong_ke.setSpacing(12)

        cot_loai = QVBoxLayout()
        cot_loai.setSpacing(6)
        cot_loai.addWidget(
            self.tao_nhan("LOẠI XE", 11, True)
        )

        self.o_loai_xe = QComboBox()
        self.o_loai_xe.setMinimumHeight(36)
        self.o_loai_xe.currentIndexChanged.connect(
            self.lam_moi_cho_trong
        )
        cot_loai.addWidget(self.o_loai_xe)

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
                "BIỂN SỐ ĐÃ XÁC NHẬN", 12, True
            )
        )

        self.o_bien_so = LineEdit()
        self.o_bien_so.setMinimumHeight(45)
        self.o_bien_so.setPlaceholderText(
            "Ví dụ: 65B-789.12"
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

        # Khi dau doc RFID gui Enter:
        # chuyen ve o bien so, khong tu luu giao dich
        self.o_rfid.returnPressed.connect(
            self.o_bien_so.setFocus
        )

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

        self.nut_lam_moi = PushButton(
            "Cập nhật số chỗ trống"
        )
        self.nut_lam_moi.setMinimumHeight(34)
        self.nut_lam_moi.clicked.connect(
            self.lam_moi_cho_trong
        )
        bo_cuc_thao_tac.addWidget(
            self.nut_lam_moi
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

        self.o_loai_xe.blockSignals(True)
        self.o_loai_xe.clear()

        for ma_loai in LOAI_THEO_TRAM[ma_tram]:
            self.o_loai_xe.addItem(
                TEN_LOAI_XE[ma_loai],
                ma_loai,
            )

        self.o_loai_xe.blockSignals(False)

        la_xe_may = ma_tram == "V1"

        self.o_loai_xe.setVisible(
            not la_xe_may
        )
        self.loai_xe_v1.setVisible(
            la_xe_may
        )

        self.o_rfid.clear()
        self.o_bien_so.clear()
        self.thong_bao.clear()

        self.lam_moi_cho_trong()
        self.o_rfid.setFocus()

    def lam_moi_cho_trong(self, *_):
        ma_loai = self.o_loai_xe.currentData()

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
        ma_loai = self.o_loai_xe.currentData()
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
