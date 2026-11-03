
from decimal import Decimal

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QBoxLayout,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QPushButton,
)

from app.services.tong_quan_bai import TongQuanBaiService


def dinh_dang_tien(gia_tri):
    if gia_tri is None:
        return "Chưa tính được"
    return f"{Decimal(str(gia_tri)):,.0f}".replace(",", ".") + " đ"


class GiaoDienTongQuan(QWidget):
    """Giao diện tổng quan dành cho quản lý."""

    def __init__(self, nguoi_dung):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.dich_vu = TongQuanBaiService()

        self.cac_the_khu = {}
        self.danh_sach_the = []
        self.so_cot_hien_tai = 2

        self.tao_giao_dien()

        self.hen_gio = QTimer(self)
        self.hen_gio.setInterval(5_000)
        self.hen_gio.timeout.connect(self.lam_moi_du_lieu)

    def tao_giao_dien(self):
        # Vùng cuộn cho toàn bộ trang.
        bo_cuc_goc = QVBoxLayout(self)
        bo_cuc_goc.setContentsMargins(0, 0, 0, 0)

        self.vung_cuon = QScrollArea()
        self.vung_cuon.setWidgetResizable(True)
        self.vung_cuon.setFrameShape(
            QFrame.Shape.NoFrame
        )
        self.vung_cuon.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.vung_cuon.setStyleSheet(
            "QScrollArea {"
            "background: transparent;"
            "border: none;"
            "}"
        )

        self.noi_dung = QWidget()
        self.noi_dung.setStyleSheet(
            "background: transparent;"
        )

        bo_cuc = QVBoxLayout(self.noi_dung)
        bo_cuc.setContentsMargins(20, 20, 20, 20)
        bo_cuc.setSpacing(18)

        self.vung_cuon.setWidget(self.noi_dung)
        bo_cuc_goc.addWidget(self.vung_cuon)

        # TIÊU ĐỀ
        hang_tieu_de = QHBoxLayout()
        hang_tieu_de.setSpacing(12)

        cot_tieu_de = QVBoxLayout()
        cot_tieu_de.setSpacing(5)

        tieu_de = QLabel("TỔNG QUAN BÃI GIỮ XE")
        tieu_de.setWordWrap(True)
        tieu_de.setStyleSheet(
            "font-size: 23px;"
            "font-weight: 700;"
            "color: #233247;"
        )

        mo_ta = QLabel(
            "Theo dõi hiện trạng bãi xe "
            "và số tiền tạm thu."
        )
        mo_ta.setWordWrap(True)
        mo_ta.setStyleSheet(
            "font-size: 13px;"
            "color: #718096;"
        )

        cot_tieu_de.addWidget(tieu_de)
        cot_tieu_de.addWidget(mo_ta)

        hang_tieu_de.addLayout(cot_tieu_de, 1)

        self.nut_lam_moi = QPushButton("Làm mới")
        self.nut_lam_moi.setMinimumHeight(38)
        self.nut_lam_moi.setFixedWidth(110)
        self.nut_lam_moi.clicked.connect(
            self.lam_moi_du_lieu
        )

        hang_tieu_de.addWidget(
            self.nut_lam_moi,
            alignment=Qt.AlignmentFlag.AlignTop,
        )
        bo_cuc.addLayout(hang_tieu_de)

        # BỐN THẺ KHU VỰC
        self.luoi_khu = QGridLayout()
        self.luoi_khu.setSpacing(12)

        cac_khu = [
            ("LX01", "XE MÁY"),
            ("LX02", "XE BUÝT"),
            ("LX03", "XE TẢI"),
            ("LX04", "XE CONTAINER"),
        ]

        for vi_tri, (ma_loai, ten_khu) in enumerate(
            cac_khu
        ):
            the = QFrame()
            the.setMinimumHeight(110)
            the.setStyleSheet("""
                QFrame {
                    background: #FFFFFF;
                    border: 1px solid #DFE5EC;
                    border-radius: 12px;
                }
            """)

            cot = QVBoxLayout(the)
            cot.setContentsMargins(16, 14, 16, 14)
            cot.setSpacing(5)

            nhan_ten = QLabel(ten_khu)
            nhan_ten.setStyleSheet(
                "font-size: 12px;"
                "font-weight: 600;"
                "color: #63758A;"
                "border: none;"
            )

            nhan_so_cho = QLabel("--/--")
            nhan_so_cho.setStyleSheet(
                "font-size: 28px;"
                "font-weight: 700;"
                "color: #087C67;"
                "border: none;"
            )

            nhan_chi_tiet = QLabel(
                "Chỗ trống / Tổng chỗ"
            )
            nhan_chi_tiet.setWordWrap(True)
            nhan_chi_tiet.setStyleSheet(
                "font-size: 12px;"
                "color: #718096;"
                "border: none;"
            )

            cot.addWidget(nhan_ten)
            cot.addWidget(nhan_so_cho)
            cot.addWidget(nhan_chi_tiet)

            self.danh_sach_the.append(the)
            self.cac_the_khu[ma_loai] = (
                nhan_so_cho,
                nhan_chi_tiet,
            )

            self.luoi_khu.addWidget(
                the,
                vi_tri // 2,
                vi_tri % 2,
            )

        bo_cuc.addLayout(self.luoi_khu)

        # THỐNG KÊ TỔNG
        khung_tong = QFrame()
        khung_tong.setStyleSheet("""
            QFrame {
                background: #F1F6FB;
                border: 1px solid #DFE7F0;
                border-radius: 12px;
            }
        """)

        self.hang_tong = QBoxLayout(
            QBoxLayout.Direction.LeftToRight,
            khung_tong,
        )
        self.hang_tong.setContentsMargins(
            18, 16, 18, 16
        )
        self.hang_tong.setSpacing(12)

        self.nhan_tong_xe = QLabel(
            "Xe đang gửi: --"
        )
        self.nhan_tong_tien = QLabel(
            "Tổng tiền tạm thu: --"
        )

        for nhan in (
            self.nhan_tong_xe,
            self.nhan_tong_tien,
        ):
            nhan.setWordWrap(True)
            nhan.setStyleSheet(
                "font-size: 15px;"
                "font-weight: 600;"
                "color: #233247;"
                "border: none;"
            )

        self.hang_tong.addWidget(
            self.nhan_tong_xe, 1
        )
        self.hang_tong.addWidget(
            self.nhan_tong_tien, 1
        )

        bo_cuc.addWidget(khung_tong)

        # BẢNG XE ĐANG GỬI
        tieu_de_bang = QLabel(
            "DANH SÁCH XE ĐANG GỬI"
        )
        tieu_de_bang.setStyleSheet(
            "font-size: 15px;"
            "font-weight: 700;"
            "color: #233247;"
        )
        bo_cuc.addWidget(tieu_de_bang)

        self.bang_xe = QTableWidget()
        self.bang_xe.setColumnCount(7)
        self.bang_xe.setHorizontalHeaderLabels([
            "Biển số",
            "Loại xe",
            "Khu vực",
            "Chỗ đỗ",
            "Giờ vào",
            "Thời gian gửi",
            "Tiền tạm thu",
        ])

        self.bang_xe.setMinimumHeight(280)

        self.bang_xe.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.bang_xe.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.bang_xe.setAlternatingRowColors(True)
        self.bang_xe.setShowGrid(False)
        self.bang_xe.setWordWrap(False)

        self.bang_xe.verticalHeader().hide()
        self.bang_xe.verticalHeader().setDefaultSectionSize(
            38
        )

        # Giữ chiều rộng hợp lý và cho cuộn ngang.
        tieu_de_cot = self.bang_xe.horizontalHeader()
        tieu_de_cot.setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        tieu_de_cot.setStretchLastSection(False)

        do_rong_cot = [
            135, 120, 145, 100, 155, 150, 150
        ]

        for vi_tri, do_rong in enumerate(do_rong_cot):
            self.bang_xe.setColumnWidth(
                vi_tri, do_rong
            )

        self.bang_xe.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.bang_xe.setStyleSheet("""
            QTableWidget {
                background: white;
                alternate-background-color: #F7FAFD;
                border: 1px solid #DFE5EC;
                border-radius: 10px;
                color: #233247;
            }
            QHeaderView::section {
                background: #EAF0F6;
                color: #41556C;
                font-weight: 600;
                padding: 9px;
                border: none;
                border-bottom: 1px solid #DFE5EC;
            }
        """)

        bo_cuc.addWidget(self.bang_xe)

        self.nhan_trang_thai = QLabel(
            "Chưa tải dữ liệu."
        )
        self.nhan_trang_thai.setWordWrap(True)
        self.nhan_trang_thai.setStyleSheet(
            "font-size: 12px;"
            "color: #718096;"
        )
        bo_cuc.addWidget(self.nhan_trang_thai)

    def sap_xep_giao_dien(self):
        """Thay đổi số cột theo chiều rộng cửa sổ."""

        do_rong = self.width()

        if do_rong >= 1350:
            so_cot = 4
        elif do_rong >= 720:
            so_cot = 2
        else:
            so_cot = 1


        # Điều chỉnh chiều rộng bảng theo cửa sổ.
        tieu_de_bang = self.bang_xe.horizontalHeader()

        if do_rong >= 1100:
            # Cửa sổ rộng: các cột tự giãn đều,
            # sử dụng hết chiều rộng của bảng.
            tieu_de_bang.setSectionResizeMode(
                QHeaderView.ResizeMode.Stretch
            )
        else:
            # Cửa sổ hẹp: giữ chiều rộng tối thiểu,
            # cho phép cuộn ngang để không ép chữ.
            tieu_de_bang.setSectionResizeMode(
                QHeaderView.ResizeMode.Interactive
            )

            do_rong_cot = [
                135, 120, 145, 100, 155, 150, 150
            ]

            for vi_tri, kich_thuoc in enumerate(
                do_rong_cot
            ):
                self.bang_xe.setColumnWidth(
                    vi_tri, kich_thuoc
                )

        if so_cot == self.so_cot_hien_tai:
            return


        self.so_cot_hien_tai = so_cot

        # Di chuyển các widget hiện có,
        # không tạo lại và không mất dữ liệu.
        for the in self.danh_sach_the:
            self.luoi_khu.removeWidget(the)

        for vi_tri, the in enumerate(
            self.danh_sach_the
        ):
            self.luoi_khu.addWidget(
                the,
                vi_tri // so_cot,
                vi_tri % so_cot,
            )

        for cot in range(4):
            self.luoi_khu.setColumnStretch(
                cot, 1 if cot < so_cot else 0
            )

        if so_cot == 1:
            self.hang_tong.setDirection(
                QBoxLayout.Direction.TopToBottom
            )
        else:
            self.hang_tong.setDirection(
                QBoxLayout.Direction.LeftToRight
            )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.sap_xep_giao_dien()

    def lam_moi_du_lieu(self):
        self.nut_lam_moi.setEnabled(False)

        try:
            du_lieu = self.dich_vu.lay_tong_quan(
                self.nguoi_dung
            )

            for khu in du_lieu["ThongKeTheoLoai"]:
                ma_loai = khu["MaLoai"]

                if ma_loai not in self.cac_the_khu:
                    continue

                nhan_so, nhan_chi_tiet = (
                    self.cac_the_khu[ma_loai]
                )

                con_trong = khu["ChoTrong"]
                tong_cho = khu["TongCho"]

                nhan_so.setText(
                    f"{con_trong}/{tong_cho}"
                )

                nhan_chi_tiet.setText(
                    f"Đã chiếm: {khu['ChoDaChiem']} chỗ"
                )

                mau = (
                    "#087C67"
                    if con_trong > 0
                    else "#C0392B"
                )

                nhan_so.setStyleSheet(
                    "font-size: 28px;"
                    "font-weight: 700;"
                    f"color: {mau};"
                    "border: none;"
                )

            self.nhan_tong_xe.setText(
                "Xe đang gửi: "
                f"{du_lieu['TongXeDangGui']}"
            )

            self.nhan_tong_tien.setText(
                "Tổng tiền tạm thu: "
                + dinh_dang_tien(
                    du_lieu["TongTienTamThu"]
                )
            )

            cac_xe = du_lieu["DanhSachXe"]
            self.bang_xe.setRowCount(len(cac_xe))

            for hang, xe in enumerate(cac_xe):
                so_phut = xe["SoPhutDaGui"]

                ngay = so_phut // 1440
                gio = (so_phut % 1440) // 60
                phut = so_phut % 60

                thoi_gian = (
                    f"{ngay} ngày "
                    f"{gio} giờ "
                    f"{phut} phút"
                )

                gio_vao = xe["GioVao"].strftime(
                    "%d/%m/%Y %H:%M"
                )

                cac_gia_tri = [
                    xe["BienSoVao"],
                    xe["TenLoai"],
                    xe["TenKhu"],
                    xe["MaCho"],
                    gio_vao,
                    thoi_gian,
                    dinh_dang_tien(
                        xe["TienTamThu"]
                    ),
                ]

                for cot, gia_tri in enumerate(
                    cac_gia_tri
                ):
                    o = QTableWidgetItem(
                        str(gia_tri)
                    )

                    if cot == 6:
                        o.setTextAlignment(
                            Qt.AlignmentFlag.AlignRight
                            | Qt.AlignmentFlag.AlignVCenter
                        )

                        if xe["TienTamThu"] is None:
                            o.setToolTip(
                                xe["LoiTinhPhi"] or ""
                            )

                    self.bang_xe.setItem(
                        hang, cot, o
                    )

            thoi_diem = du_lieu[
                "ThoiDiemCapNhat"
            ].strftime("%d/%m/%Y %H:%M:%S")

            thong_bao = (
                f"Cập nhật lúc: {thoi_diem}"
            )

            so_loi = du_lieu[
                "SoXeChuaTinhDuocPhi"
            ]

            if so_loi:
                thong_bao += (
                    f" | {so_loi} xe "
                    "chưa tính được phí."
                )

            self.nhan_trang_thai.setText(
                thong_bao
            )

        except Exception as loi:
            self.nhan_trang_thai.setText(
                f"Không tải được dữ liệu: {loi}"
            )

        finally:
            self.nut_lam_moi.setEnabled(True)

    def showEvent(self, event):
        super().showEvent(event)
        self.sap_xep_giao_dien()
        self.lam_moi_du_lieu()
        self.hen_gio.start()

    def hideEvent(self, event):
        self.hen_gio.stop()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.hen_gio.stop()
        super().closeEvent(event)
