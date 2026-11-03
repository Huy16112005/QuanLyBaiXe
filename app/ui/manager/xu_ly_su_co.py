
"""Giao diện xử lý trọn vẹn một sự cố bãi xe."""

from PyQt6.QtCore import Qt, QRegularExpression
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QFrame,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QVBoxLayout,
    QWidget,
)

from app.services.xu_ly_su_co import XuLySuCoService


MAU_CHU = "#20354A"
MAU_CHINH = "#009DA8"

STYLE_NUT = """
QPushButton {
    background: #EAF8F9;
    color: #006F79;
    border: 1px solid #B8DFE3;
    border-radius: 7px;
    font-weight: 600;
    padding: 7px 14px;
}

QPushButton:hover {
    background: #D5F0F2;
}

QPushButton:disabled {
    background: #F1F4F6;
    color: #8C9AA6;
}
"""

STYLE_NUT_CHINH = """
QPushButton {
    background: #009DA8;
    color: white;
    border: none;
    border-radius: 7px;
    font-weight: 700;
    padding: 9px 18px;
}

QPushButton:hover {
    background: #008792;
}

QPushButton:disabled {
    background: #B8D7D9;
    color: #F5FAFB;
}
"""


def ngay_gio(gia_tri):
    if not gia_tri:
        return "—"

    return gia_tri.strftime(
        "%d/%m/%Y %H:%M"
    )


def tao_bang(tieu_de, chieu_cao):
    bang = QTableWidget()

    bang.setColumnCount(
        len(tieu_de)
    )

    bang.setHorizontalHeaderLabels(
        tieu_de
    )

    bang.setSelectionBehavior(
        QTableWidget.SelectionBehavior.SelectRows
    )

    bang.setSelectionMode(
        QTableWidget.SelectionMode.SingleSelection
    )

    bang.setEditTriggers(
        QTableWidget.EditTrigger.NoEditTriggers
    )

    bang.setAlternatingRowColors(True)
    bang.setWordWrap(False)
    bang.setMinimumHeight(chieu_cao)

    bang.verticalHeader().setVisible(False)
    bang.verticalHeader().setDefaultSectionSize(30)

    bang.horizontalHeader().setSectionResizeMode(
        QHeaderView.ResizeMode.Stretch
    )

    return bang


class GiaoDienXuLySuCo(QWidget):
    def __init__(self, nguoi_dung):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.service = XuLySuCoService()

        self.cac_luot = []
        self.cac_su_co = []

        self.tao_giao_dien()
        self.tai_danh_sach_su_co()

    def tao_giao_dien(self):
        ngoai = QVBoxLayout(self)
        ngoai.setContentsMargins(
            0, 0, 0, 0
        )

        cuon = QScrollArea()
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(
            QFrame.Shape.NoFrame
        )

        ngoai.addWidget(cuon)

        noi_dung = QWidget()
        cuon.setWidget(noi_dung)

        cot = QVBoxLayout(noi_dung)
        cot.setContentsMargins(
            6, 6, 10, 12
        )
        cot.setSpacing(12)

        tieu_de = QLabel(
            "XỬ LÝ SỰ CỐ"
        )

        tieu_de.setStyleSheet(
            f"font-size: 21px;"
            f"font-weight: 700;"
            f"color: {MAU_CHU};"
        )

        cot.addWidget(tieu_de)

        mo_ta = QLabel(
            "Quản lý trực tiếp kiểm tra, "
            "ghi nhận và hoàn tất hồ sơ "
            "trong một lần."
        )

        mo_ta.setStyleSheet(
            "color: #6A8198;"
            "font-size: 13px;"
        )

        cot.addWidget(mo_ta)

        # ===== TRA CỨU LƯỢT GỬI =====
        tim = QHBoxLayout()

        self.o_bien_so = QLineEdit()
        self.o_bien_so.setPlaceholderText(
            "Nhập biển số xe..."
        )
        self.o_bien_so.setMinimumHeight(34)

        self.o_bien_so.returnPressed.connect(
            self.tra_cuu_luot_gui
        )

        tim.addWidget(
            self.o_bien_so, 1
        )

        nut_tim = QPushButton(
            "Tra cứu lượt gửi"
        )
        nut_tim.setMinimumHeight(34)
        nut_tim.setStyleSheet(STYLE_NUT)
        nut_tim.clicked.connect(
            self.tra_cuu_luot_gui
        )

        tim.addWidget(nut_tim)
        cot.addLayout(tim)

        nhan_luot = QLabel(
            "CHỌN LƯỢT GỬI CẦN XỬ LÝ"
        )
        nhan_luot.setStyleSheet(
            f"color: {MAU_CHU};"
            "font-weight: 700;"
        )

        cot.addWidget(nhan_luot)

        self.bang_luot = tao_bang(
            [
                "Mã lượt",
                "Biển số",
                "Loại xe",
                "Giờ vào",
                "Giờ ra",
                "Trạng thái",
                "Sự cố",
            ],
            130,
        )

        self.bang_luot.itemSelectionChanged.connect(
            self.chon_luot_gui
        )

        cot.addWidget(
            self.bang_luot
        )

        self.nhan_luot_chon = QLabel(
            "Chưa chọn lượt gửi. "
            "Chỉ xe đang gửi mới được lập hồ sơ."
        )

        self.nhan_luot_chon.setStyleSheet(
            "color: #007F88;"
            "font-weight: 600;"
        )

        cot.addWidget(
            self.nhan_luot_chon
        )

        # ===== BIỂU MẪU XỬ LÝ =====
        khung = QGroupBox(
            "THÔNG TIN VÀ KẾT LUẬN SỰ CỐ"
        )

        khung.setStyleSheet("""
            QGroupBox {
                border: 1px solid #CCE6E8;
                border-radius: 9px;
                margin-top: 12px;
                padding: 10px;
                font-weight: 700;
                color: #20354A;
            }

            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 5px;
            }
        """)

        cot.addWidget(khung)

        luoi = QGridLayout(khung)
        luoi.setContentsMargins(
            12, 18, 12, 12
        )
        luoi.setHorizontalSpacing(18)
        luoi.setVerticalSpacing(9)
        luoi.setColumnStretch(0, 1)
        luoi.setColumnStretch(1, 1)

        def o_ghi_chu(goi_y):
            o = QPlainTextEdit()
            o.setPlaceholderText(
                goi_y
            )
            o.setMinimumHeight(77)
            o.setMaximumHeight(100)
            return o

        self.o_khach_bao = o_ghi_chu(
            "Khách phát hiện vấn đề gì? "
            "Tại vị trí nào trên xe?..."
        )

        self.o_kiem_tra = o_ghi_chu(
            "Kết quả kiểm tra xe, "
            "ảnh vào bãi và thông tin liên quan..."
        )

        self.o_thiet_hai = o_ghi_chu(
            "Mô tả tình trạng và "
            "mức độ thiệt hại thực tế..."
        )

        self.o_ket_luan = o_ghi_chu(
            "Nêu kết luận sau khi "
            "đối chiếu chứng cứ..."
        )

        self.o_huong_xu_ly = o_ghi_chu(
            "Cách giải quyết đã "
            "thống nhất với khách..."
        )

        def them_o(
            hang,
            cot_so,
            ten,
            widget,
        ):
            phan = QVBoxLayout()

            nhan = QLabel(ten)
            nhan.setStyleSheet(
                "font-weight: 600;"
                "color: #274359;"
            )

            phan.addWidget(nhan)
            phan.addWidget(widget)

            luoi.addLayout(
                phan,
                hang,
                cot_so,
            )

        them_o(
            0,
            0,
            "Nội dung khách báo *",
            self.o_khach_bao,
        )

        them_o(
            0,
            1,
            "Kết quả kiểm tra thực tế *",
            self.o_kiem_tra,
        )

        them_o(
            1,
            0,
            "Thiệt hại ghi nhận *",
            self.o_thiet_hai,
        )

        them_o(
            1,
            1,
            "Kết luận sau kiểm tra *",
            self.o_ket_luan,
        )

        them_o(
            2,
            0,
            "Hướng giải quyết *",
            self.o_huong_xu_ly,
        )

        # ===== KẾT LUẬN TRÁCH NHIỆM =====
        phai = QVBoxLayout()

        nhan_trach_nhiem = QLabel(
            "Kết luận trách nhiệm *"
        )

        nhan_trach_nhiem.setStyleSheet(
            "font-weight: 600;"
            "color: #274359;"
        )

        phai.addWidget(
            nhan_trach_nhiem
        )

        self.o_trach_nhiem = QComboBox()

        self.o_trach_nhiem.addItem(
            "-- Chọn trách nhiệm --",
            None,
        )

        self.o_trach_nhiem.addItem(
            "Bãi xe chịu trách nhiệm",
            "BaiXe",
        )

        self.o_trach_nhiem.addItem(
            "Bãi xe không chịu trách nhiệm",
            "KhongPhaiBaiXe",
        )

        self.o_trach_nhiem.setMinimumHeight(
            32
        )

        self.o_trach_nhiem.currentIndexChanged.connect(
            self.cap_nhat_tien
        )

        phai.addWidget(
            self.o_trach_nhiem
        )
        phai.addStretch()

        luoi.addLayout(
            phai, 2, 1
        )

        # ===== TIỀN BỒI THƯỜNG =====
        phan_tien = QFormLayout()
        phan_tien.setSpacing(9)

        self.o_tien = QLineEdit("0")
        self.o_tien.setPlaceholderText("0")

        self.o_tien.setValidator(
            QRegularExpressionValidator(
                QRegularExpression(
                    r"[0-9]{0,12}"
                ),
                self.o_tien,
            )
        )

        self.o_tien.setMinimumHeight(32)

        self.o_tien.textChanged.connect(
            self.cap_nhat_tien
        )

        phan_tien.addRow(
            "Bồi thường (đ):",
            self.o_tien,
        )

        self.o_nguoi_nhan = QLineEdit()
        self.o_nguoi_nhan.setPlaceholderText(
            "Họ tên người đã nhận tiền"
        )
        self.o_nguoi_nhan.setMinimumHeight(32)

        phan_tien.addRow(
            "Người nhận tiền:",
            self.o_nguoi_nhan,
        )

        self.o_da_chi = QCheckBox(
            "Xác nhận đã chi tiền bồi thường"
        )

        phan_tien.addRow(
            "",
            self.o_da_chi,
        )

        luoi.addLayout(
            phan_tien,
            3,
            0,
            1,
            2,
        )

        self.cap_nhat_tien()

        # ===== NÚT THAO TÁC =====
        hang_nut = QHBoxLayout()

        self.nut_luu = QPushButton(
            "Lưu hồ sơ & hoàn tất"
        )
        self.nut_luu.setMinimumHeight(39)
        self.nut_luu.setStyleSheet(
            STYLE_NUT_CHINH
        )
        self.nut_luu.setEnabled(False)

        self.nut_luu.clicked.connect(
            self.luu_ho_so
        )

        hang_nut.addWidget(
            self.nut_luu
        )

        nut_xoa_form = QPushButton(
            "Nhập lại nội dung"
        )
        nut_xoa_form.setMinimumHeight(39)
        nut_xoa_form.setStyleSheet(
            STYLE_NUT
        )

        nut_xoa_form.clicked.connect(
            self.xoa_noi_dung
        )

        hang_nut.addWidget(
            nut_xoa_form
        )
        hang_nut.addStretch()

        cot.addLayout(hang_nut)

        # ===== DANH SÁCH HỒ SƠ =====
        hang_ds = QHBoxLayout()

        nhan_ds = QLabel(
            "HỒ SƠ SỰ CỐ ĐÃ LƯU"
        )

        nhan_ds.setStyleSheet(
            f"color: {MAU_CHU};"
            "font-weight: 700;"
        )

        hang_ds.addWidget(nhan_ds)
        hang_ds.addStretch()

        nut_lam_moi = QPushButton(
            "Làm mới danh sách"
        )
        nut_lam_moi.setMinimumHeight(33)
        nut_lam_moi.setStyleSheet(
            STYLE_NUT
        )

        nut_lam_moi.clicked.connect(
            self.tai_danh_sach_su_co
        )

        hang_ds.addWidget(
            nut_lam_moi
        )

        cot.addLayout(hang_ds)

        self.bang_su_co = tao_bang(
            [
                "Mã sự cố",
                "Biển số",
                "Ngày lập",
                "Người xử lý",
                "Trạng thái",
                "Nội dung khách báo",
            ],
            180,
        )

        self.bang_su_co.cellDoubleClicked.connect(
            self.xem_chi_tiet
        )

        cot.addWidget(
            self.bang_su_co
        )

    def cap_nhat_tien(self, *_):
        duoc_boi_thuong = (
            self.o_trach_nhiem.currentData()
            == "BaiXe"
        )

        self.o_tien.setEnabled(
            duoc_boi_thuong
        )

        if (
            not duoc_boi_thuong
            and self.o_tien.text() != "0"
        ):
            self.o_tien.setText("0")

        so_tien = int(
            self.o_tien.text() or 0
        )

        co_tien = (
            duoc_boi_thuong
            and so_tien > 0
        )

        self.o_nguoi_nhan.setEnabled(
            co_tien
        )

        self.o_da_chi.setEnabled(
            co_tien
        )

        if not co_tien:
            self.o_nguoi_nhan.clear()
            self.o_da_chi.setChecked(False)

    def xoa_noi_dung(self):
        for o in (
            self.o_khach_bao,
            self.o_kiem_tra,
            self.o_thiet_hai,
            self.o_ket_luan,
            self.o_huong_xu_ly,
        ):
            o.clear()

        self.o_trach_nhiem.setCurrentIndex(0)
        self.o_tien.setText("0")
        self.o_nguoi_nhan.clear()
        self.o_da_chi.setChecked(False)

    def tra_cuu_luot_gui(self):
        self.cac_luot = []
        self.bang_luot.setRowCount(0)

        self.nut_luu.setEnabled(False)
        self.nhan_luot_chon.setText(
            "Chưa chọn lượt gửi."
        )

        try:
            self.cac_luot = (
                self.service.tra_cuu_xe_bao_su_co(
                    self.nguoi_dung,
                    self.o_bien_so.text(),
                )
            )

            self.bang_luot.setRowCount(
                len(self.cac_luot)
            )

            for hang, luot in enumerate(
                self.cac_luot
            ):
                if (
                    luot["TrangThaiLuot"]
                    == "DangGui"
                ):
                    trang_thai = "Đang gửi"

                elif (
                    luot["TrangThaiLuot"]
                    == "DaRa"
                ):
                    trang_thai = "Đã ra"

                else:
                    trang_thai = (
                        luot["TrangThaiLuot"]
                    )

                gia_tri = [
                    luot["MaLuot"],
                    luot["BienSoVao"],
                    luot["TenLoai"],
                    ngay_gio(
                        luot["GioVao"]
                    ),
                    ngay_gio(
                        luot["GioRa"]
                    ),
                    trang_thai,
                    (
                        luot["MaSuCo"]
                        or "Chưa có"
                    ),
                ]

                for so_cot, v in enumerate(
                    gia_tri
                ):
                    self.bang_luot.setItem(
                        hang,
                        so_cot,
                        QTableWidgetItem(
                            str(v or "")
                        ),
                    )

            if not self.cac_luot:
                QMessageBox.information(
                    self,
                    "Không tìm thấy",
                    "Không tìm thấy lượt gửi "
                    "của biển số này.",
                )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Lỗi tra cứu lượt gửi",
                str(exc),
            )

    def chon_luot_gui(self):
        hang = self.bang_luot.currentRow()

        if (
            hang < 0
            or hang >= len(self.cac_luot)
            or not self.bang_luot.selectionModel()
                .hasSelection()
        ):
            self.nut_luu.setEnabled(False)
            return

        luot = self.cac_luot[hang]

        self.xoa_noi_dung()

        if (
            luot["TrangThaiLuot"]
            != "DangGui"
        ):
            self.nhan_luot_chon.setText(
                f"Lượt {luot['MaLuot']} "
                "đã ra khỏi bãi — chỉ xem "
                "lịch sử, không lập sự cố."
            )

            self.nut_luu.setEnabled(False)
            return

        if (
            luot["TrangThaiSuCo"]
            == "DaGiaiQuyet"
        ):
            self.nhan_luot_chon.setText(
                f"Lượt {luot['MaLuot']} "
                f"đã có sự cố "
                f"{luot['MaSuCo']} "
                "được giải quyết."
            )

            self.nut_luu.setEnabled(False)
            return

        if luot["MaSuCo"]:
            self.o_khach_bao.setPlainText(
                luot["NoiDungSuCo"] or ""
            )

            self.nhan_luot_chon.setText(
                f"Lượt {luot['MaLuot']} — "
                "bổ sung kết quả cho sự cố "
                f"cũ {luot['MaSuCo']}."
            )

        else:
            self.nhan_luot_chon.setText(
                f"Đang xử lý: "
                f"{luot['MaLuot']} — "
                f"{luot['BienSoVao']}"
            )

        self.nut_luu.setEnabled(True)

    def luu_ho_so(self):
        hang = self.bang_luot.currentRow()

        if (
            hang < 0
            or hang >= len(self.cac_luot)
        ):
            QMessageBox.warning(
                self,
                "Chưa chọn lượt",
                "Vui lòng chọn lượt gửi xe.",
            )
            return

        luot = self.cac_luot[hang]

        tien = int(
            self.o_tien.text() or 0
        )

        if (
            tien > 0
            and not self.o_da_chi.isChecked()
        ):
            QMessageBox.warning(
                self,
                "Chưa chi trả",
                "Chưa xác nhận chi tiền "
                "nên chưa thể hoàn tất hồ sơ.",
            )
            return

        xac_nhan = QMessageBox.question(
            self,
            "Xác nhận hoàn tất",
            (
                f"Lưu toàn bộ kết quả xử lý "
                f"cho lượt {luot['MaLuot']}?\n"
                "Sau khi lưu, hồ sơ được đánh "
                "dấu Đã giải quyết và không "
                "sửa trực tiếp."
            ),
        )

        if (
            xac_nhan
            != QMessageBox.StandardButton.Yes
        ):
            return

        try:
            ma_su_co = (
                self.service.luu_ho_so_va_hoan_tat(
                    nguoi_dung=self.nguoi_dung,
                    ma_luot=luot["MaLuot"],
                    noi_dung_khach_bao=(
                        self.o_khach_bao.toPlainText()
                    ),
                    ket_qua_kiem_tra=(
                        self.o_kiem_tra.toPlainText()
                    ),
                    thiet_hai=(
                        self.o_thiet_hai.toPlainText()
                    ),
                    ket_luan=(
                        self.o_ket_luan.toPlainText()
                    ),
                    trach_nhiem=(
                        self.o_trach_nhiem.currentData()
                    ),
                    huong_giai_quyet=(
                        self.o_huong_xu_ly.toPlainText()
                    ),
                    so_tien_boi_thuong=tien,
                    ten_nguoi_nhan=(
                        self.o_nguoi_nhan.text()
                    ),
                    da_chi_tra=(
                        self.o_da_chi.isChecked()
                    ),
                )
            )

            self.tai_danh_sach_su_co()
            self.tra_cuu_luot_gui()
            self.xoa_noi_dung()

            QMessageBox.information(
                self,
                "Đã hoàn tất",
                f"Hồ sơ {ma_su_co} "
                "đã được lưu thành công.",
            )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể lưu hồ sơ",
                str(exc),
            )

    def tai_danh_sach_su_co(self):
        try:
            self.cac_su_co = (
                self.service.lay_danh_sach_su_co(
                    self.nguoi_dung
                )
            )

            self.bang_su_co.setRowCount(
                len(self.cac_su_co)
            )

            for hang, sc in enumerate(
                self.cac_su_co
            ):
                tt = {
                    "DaGiaiQuyet": "Đã giải quyết",
                    "MoiTiepNhan": "Mới tiếp nhận",
                    "DangXuLy": "Đang xử lý",
                }.get(
                    sc["TrangThai"],
                    sc["TrangThai"],
                )

                ds = [
                    sc["MaSuCo"],
                    (
                        sc["BienSoBao"]
                        or sc["BienSoVao"]
                    ),
                    ngay_gio(
                        sc["NgayBao"]
                    ),
                    (
                        sc["NguoiXuLy"]
                        or "—"
                    ),
                    tt,
                    (
                        sc["NoiDung"]
                        or ""
                    ),
                ]

                for so_cot, v in enumerate(ds):
                    self.bang_su_co.setItem(
                        hang,
                        so_cot,
                        QTableWidgetItem(
                            str(v)
                        ),
                    )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Lỗi danh sách sự cố",
                str(exc),
            )

    def xem_chi_tiet(
        self,
        hang,
        _cot,
    ):
        if not 0 <= hang < len(self.cac_su_co):
            return

        ma = (
            self.cac_su_co[hang]["MaSuCo"]
        )

        try:
            ct = (
                self.service.lay_chi_tiet_su_co(
                    self.nguoi_dung,
                    ma,
                )
            )

            sc = ct["su_co"]
            bb = ct["bien_ban"] or {}
            pc = ct["phieu_chi"] or {}

            hien_thi = (
                f"Mã sự cố: {ma}\n"
                f"Mã lượt: "
                f"{sc.get('MaLuot', '—')}\n"
                f"Biển số: "
                f"{sc.get('BienSoBao') or '—'}\n"
                f"Ngày lập: "
                f"{ngay_gio(sc.get('NgayBao'))}\n"
                f"Trạng thái: "
                f"{sc.get('TrangThai', '—')}\n\n"
                f"NỘI DUNG KHÁCH BÁO\n"
                f"{sc.get('NoiDung') or '—'}\n\n"
                f"KẾT QUẢ KIỂM TRA\n"
                f"{bb.get('KetQuaKiemTra') or '—'}\n\n"
                f"THIỆT HẠI\n"
                f"{bb.get('MucDoThietHai') or '—'}\n\n"
                f"KẾT LUẬN VÀ HƯỚNG GIẢI QUYẾT\n"
                f"{bb.get('KetLuan') or '—'}\n\n"
                f"TIỀN BỒI THƯỜNG\n"
                f"{int(pc.get('SoTien') or 0):,} đ\n"
                f"Người nhận: "
                f"{pc.get('TenNguoiNhan') or pc.get('NguoiNhan') or '—'}"
            )

            hop = QDialog(self)
            hop.setWindowTitle(
                f"Chi tiết sự cố {ma}"
            )
            hop.resize(620, 540)

            cot = QVBoxLayout(hop)

            van_ban = QPlainTextEdit()
            van_ban.setReadOnly(True)
            van_ban.setPlainText(
                hien_thi
            )

            cot.addWidget(
                van_ban
            )

            dong = QPushButton(
                "Đóng"
            )
            dong.setStyleSheet(
                STYLE_NUT
            )
            dong.clicked.connect(
                hop.accept
            )

            cot.addWidget(
                dong,
                alignment=Qt.AlignmentFlag.AlignRight,
            )

            hop.exec()

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể xem chi tiết",
                str(exc),
            )
