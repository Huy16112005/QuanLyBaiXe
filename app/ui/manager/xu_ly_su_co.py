
"""Giao diện quản lý: lưu biên bản sự cố đã giải quyết."""

from pathlib import Path

from PyQt6.QtCore import Qt, QRegularExpression, QUrl
from PyQt6.QtGui import (
    QDesktopServices,
    QRegularExpressionValidator,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QVBoxLayout,
    QWidget,
)

from app.services.xu_ly_su_co import (
    XuLySuCoService,
    LoiXuLySuCo,
)


NUT_CHINH = """
QPushButton {
    background: #009DA8;
    color: white;
    border: none;
    border-radius: 7px;
    font-weight: 700;
    padding: 9px 14px;
}
QPushButton:hover {
    background: #008893;
}
QPushButton:disabled {
    background: #CADCE0;
    color: #80949C;
}
"""

NUT_PHU = """
QPushButton {
    background: #EAF8F9;
    color: #006F79;
    border: 1px solid #B9DBE0;
    border-radius: 7px;
    font-weight: 600;
    padding: 8px 13px;
}
QPushButton:hover {
    background: #D7F0F2;
}
QPushButton:disabled {
    background: #EFF3F4;
    color: #9BA6AD;
}
"""


def hien_ngay(gia_tri, co_gio=True):
    if not gia_tri:
        return "—"

    if co_gio and hasattr(gia_tri, "hour"):
        dinh_dang = "%d/%m/%Y %H:%M"
    else:
        dinh_dang = "%d/%m/%Y"

    return gia_tri.strftime(dinh_dang)


def dinh_dang_tien(gia_tri):
    return (
        f"{int(gia_tri or 0):,}".replace(",", ".")
        + " đ"
    )


def tao_bang(tieu_de, cao=165):
    bang = QTableWidget()
    bang.setColumnCount(len(tieu_de))
    bang.setHorizontalHeaderLabels(tieu_de)
    bang.setMinimumHeight(cao)

    bang.verticalHeader().setVisible(False)
    bang.verticalHeader().setDefaultSectionSize(36)

    bang.setShowGrid(False)
    bang.setAlternatingRowColors(True)

    bang.setSelectionBehavior(
        QAbstractItemView.SelectionBehavior.SelectRows
    )
    bang.setSelectionMode(
        QAbstractItemView.SelectionMode.SingleSelection
    )
    bang.setEditTriggers(
        QAbstractItemView.EditTrigger.NoEditTriggers
    )

    bang.horizontalHeader().setSectionResizeMode(
        QHeaderView.ResizeMode.Stretch
    )

    for chi_so in range(len(tieu_de)):
        bang.horizontalHeaderItem(
            chi_so
        ).setTextAlignment(
            Qt.AlignmentFlag.AlignCenter
            | Qt.AlignmentFlag.AlignVCenter
        )

    bang.setStyleSheet("""
        QTableWidget {
            background: white;
            border: 1px solid #D7E4EF;
            border-radius: 8px;
            color: #233247;
            alternate-background-color: #F5F9FC;
            selection-background-color: #D4F0F2;
            selection-color: #20354A;
        }

        QHeaderView::section {
            background: #E9F1F7;
            color: #4C647A;
            padding: 9px 3px;
            border: none;
            font-weight: 700;
        }
    """)

    return bang


class GiaoDienXuLySuCo(QWidget):
    def __init__(self, nguoi_dung):
        super().__init__()

        self.nguoi_dung = nguoi_dung
        self.service = XuLySuCoService()

        self.cac_luot = []
        self.cac_su_co = []
        self.ma_luot_chon = None
        self.tep_bien_ban = None

        self.tao_giao_dien()
        self.tai_danh_sach_su_co()

    def tao_giao_dien(self):
        ngoai = QVBoxLayout(self)
        ngoai.setContentsMargins(0, 0, 0, 0)

        cuon = QScrollArea()
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(
            QFrame.Shape.NoFrame
        )
        ngoai.addWidget(cuon)

        noi_dung = QWidget()
        cuon.setWidget(noi_dung)

        cot_chinh = QVBoxLayout(noi_dung)
        cot_chinh.setContentsMargins(
            14, 12, 16, 15
        )
        cot_chinh.setSpacing(13)

        # ===== TIÊU ĐỀ =====
        tieu_de = QLabel("XỬ LÝ SỰ CỐ")
        tieu_de.setStyleSheet(
            "font-size: 22px;"
            "font-weight: 750;"
            "color: #233247;"
        )
        cot_chinh.addWidget(tieu_de)

        # ===== TRA CỨU XE VÀO / RA =====
        hang_tim = QHBoxLayout()

        self.o_bien_so = QLineEdit()
        self.o_bien_so.setMinimumHeight(36)
        self.o_bien_so.setMaxLength(25)
        self.o_bien_so.setPlaceholderText(
            "Nhập biển số để kiểm tra xe vào / ra"
        )
        self.o_bien_so.returnPressed.connect(
            self.tra_cuu
        )
        hang_tim.addWidget(
            self.o_bien_so, 1
        )

        nut_tim = QPushButton("Tra cứu")
        nut_tim.setMinimumHeight(36)
        nut_tim.setStyleSheet(NUT_CHINH)
        nut_tim.clicked.connect(self.tra_cuu)
        hang_tim.addWidget(nut_tim)

        cot_chinh.addLayout(hang_tim)

        self.bang_luot = tao_bang(
            [
                "Mã lượt",
                "Biển số",
                "Loại xe",
                "Giờ vào",
                "Giờ ra",
                "Trạng thái",
                "Hồ sơ sự cố",
            ],
            150,
        )

        self.bang_luot.itemSelectionChanged.connect(
            self.chon_luot
        )
        cot_chinh.addWidget(self.bang_luot)

        self.nhan_luot = QLabel(
            "Chưa chọn lượt gửi."
        )
        self.nhan_luot.setStyleSheet(
            "font-weight: 600;"
            "color: #006F79;"
        )
        self.nhan_luot.setWordWrap(True)
        cot_chinh.addWidget(self.nhan_luot)

        # ===== BIỂU MẪU HOÀN TẤT SỰ CỐ =====
        self.khung = QGroupBox(
            "LƯU BIÊN BẢN ĐÃ GIẢI QUYẾT"
        )
        self.khung.setStyleSheet("""
            QGroupBox {
                border: 1px solid #CDE6E8;
                border-radius: 9px;
                margin-top: 13px;
                padding: 10px;
                color: #233247;
                font-weight: 700;
            }

            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
            }
        """)
        cot_chinh.addWidget(self.khung)

        form = QVBoxLayout(self.khung)
        form.setContentsMargins(12, 18, 12, 12)
        form.setSpacing(10)

        self.xac_nhan_kiem_tra = QCheckBox(
            "Tôi đã kiểm tra xe tại hiện trường "
            "và xác nhận sự cố đúng thực tế"
        )
        form.addWidget(
            self.xac_nhan_kiem_tra
        )

        nhan_noi_dung = QLabel(
            "Nội dung sự cố (tóm tắt) *"
        )
        nhan_noi_dung.setStyleSheet(
            "font-weight: 600;"
            "color: #334C61;"
        )
        form.addWidget(nhan_noi_dung)

        self.o_noi_dung = QPlainTextEdit()
        self.o_noi_dung.setPlaceholderText(
            "Ví dụ: Khách báo trầy phần ốp phải; "
            "đã kiểm tra và giải quyết theo biên bản giấy."
        )
        self.o_noi_dung.setMaximumHeight(90)
        form.addWidget(self.o_noi_dung)

        # ===== TẢI BIÊN BẢN ĐÃ KÝ =====
        nhan_tep = QLabel(
            "Biên bản đã ký (PDF / JPG / PNG) *"
        )
        nhan_tep.setStyleSheet(
            "font-weight: 600;"
            "color: #334C61;"
        )
        form.addWidget(nhan_tep)

        hang_tep = QHBoxLayout()

        self.o_ten_tep = QLineEdit()
        self.o_ten_tep.setReadOnly(True)
        self.o_ten_tep.setPlaceholderText(
            "Chưa chọn biên bản đã ký"
        )
        self.o_ten_tep.setMinimumHeight(35)
        hang_tep.addWidget(
            self.o_ten_tep, 1
        )

        nut_chon_tep = QPushButton(
            "Chọn ảnh / PDF"
        )
        nut_chon_tep.setStyleSheet(NUT_PHU)
        nut_chon_tep.clicked.connect(
            self.chon_tep
        )
        hang_tep.addWidget(nut_chon_tep)
        form.addLayout(hang_tep)

        self.xac_nhan_ky = QCheckBox(
            "Hai bên đã đọc biên bản và ký xác nhận; "
            "hướng giải quyết đã hoàn tất"
        )
        form.addWidget(self.xac_nhan_ky)

        # ===== BỒI THƯỜNG =====
        hang_tien = QHBoxLayout()

        nhan_tien = QLabel(
            "Tiền bồi thường đã chi (đ):"
        )
        nhan_tien.setStyleSheet(
            "font-weight: 600;"
            "color: #334C61;"
        )
        hang_tien.addWidget(nhan_tien)

        self.o_tien = QLineEdit("0")
        self.o_tien.setMaximumWidth(170)
        self.o_tien.setMinimumHeight(35)
        self.o_tien.setMaxLength(12)

        self.o_tien.setValidator(
            QRegularExpressionValidator(
                QRegularExpression(
                    r"[0-9]{0,12}"
                ),
                self.o_tien,
            )
        )

        self.o_tien.textChanged.connect(
            self.cap_nhat_xac_nhan_tien
        )

        hang_tien.addWidget(self.o_tien)
        hang_tien.addStretch()
        form.addLayout(hang_tien)

        self.xac_nhan_chi_tien = QCheckBox(
            "Xác nhận đã giao tiền và khách "
            "đã nhận đủ số tiền bồi thường"
        )
        form.addWidget(
            self.xac_nhan_chi_tien
        )

        self.cap_nhat_xac_nhan_tien()

        # ===== LƯU HỒ SƠ =====
        hang_nut = QHBoxLayout()

        self.nut_luu = QPushButton(
            "Lưu biên bản & hoàn tất"
        )
        self.nut_luu.setMinimumHeight(39)
        self.nut_luu.setStyleSheet(NUT_CHINH)
        self.nut_luu.clicked.connect(
            self.luu_ho_so
        )

        hang_nut.addWidget(self.nut_luu)
        hang_nut.addStretch()
        form.addLayout(hang_nut)

        self.khung.setEnabled(False)

        # ===== HỒ SƠ ĐÃ LƯU =====
        hang_ds = QHBoxLayout()

        ten_ds = QLabel(
            "HỒ SƠ SỰ CỐ ĐÃ LƯU"
        )
        ten_ds.setStyleSheet(
            "font-size: 14px;"
            "font-weight: 700;"
            "color: #233247;"
        )
        hang_ds.addWidget(ten_ds)
        hang_ds.addStretch()

        self.nut_mo = QPushButton(
            "Mở / In biên bản"
        )
        self.nut_mo.setStyleSheet(NUT_PHU)
        self.nut_mo.clicked.connect(
            self.mo_bien_ban
        )
        hang_ds.addWidget(self.nut_mo)

        nut_lam_moi = QPushButton(
            "Làm mới"
        )
        nut_lam_moi.setStyleSheet(NUT_PHU)
        nut_lam_moi.clicked.connect(
            self.tai_danh_sach_su_co
        )
        hang_ds.addWidget(nut_lam_moi)

        cot_chinh.addLayout(hang_ds)

        self.bang_su_co = tao_bang(
            [
                "Mã sự cố",
                "Biển số",
                "Ngày lập",
                "Người xử lý",
                "Trạng thái",
                "Bồi thường",
                "Biên bản",
            ],
            190,
        )

        self.bang_su_co.itemSelectionChanged.connect(
            self.cap_nhat_nut_mo_bien_ban
        )
        self.bang_su_co.cellDoubleClicked.connect(
            lambda _hang, _cot: self.mo_bien_ban()
        )

        cot_chinh.addWidget(self.bang_su_co)
        self.cap_nhat_nut_mo_bien_ban()

    def _lam_moi_form(self):
        self.o_noi_dung.clear()
        self.tep_bien_ban = None
        self.o_ten_tep.clear()
        self.o_tien.setText("0")

        self.xac_nhan_kiem_tra.setChecked(
            False
        )
        self.xac_nhan_ky.setChecked(False)
        self.xac_nhan_chi_tien.setChecked(
            False
        )

    def cap_nhat_xac_nhan_tien(self, *_):
        co_tien = (
            int(self.o_tien.text() or 0) > 0
        )

        self.xac_nhan_chi_tien.setEnabled(
            co_tien
        )

        if not co_tien:
            self.xac_nhan_chi_tien.setChecked(
                False
            )

    def tra_cuu(self):
        self.ma_luot_chon = None
        self.cac_luot = []

        self.bang_luot.clearSelection()
        self.bang_luot.setRowCount(0)
        self.khung.setEnabled(False)

        self._lam_moi_form()

        self.nhan_luot.setText(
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

            for i, luot in enumerate(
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
                    trang_thai = str(
                        luot["TrangThaiLuot"]
                    )

                if luot["MaBB"]:
                    ho_so = "Đã có biên bản"
                elif (
                    luot["TrangThaiSuCo"]
                    == "DaGiaiQuyet"
                ):
                    ho_so = "Đã giải quyết"
                elif luot["MaSuCo"]:
                    ho_so = "Đang xử lý"
                else:
                    ho_so = "Chưa có"

                ds = [
                    luot["MaLuot"],
                    luot["BienSoVao"],
                    (
                        luot["TenLoai"]
                        or luot["MaLoai"]
                    ),
                    hien_ngay(luot["GioVao"]),
                    hien_ngay(luot["GioRa"]),
                    trang_thai,
                    ho_so,
                ]

                for j, gia_tri in enumerate(
                    ds
                ):
                    item = QTableWidgetItem(
                        str(gia_tri or "—")
                    )
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )
                    self.bang_luot.setItem(
                        i, j, item
                    )

            if not self.cac_luot:
                QMessageBox.information(
                    self,
                    "Không tìm thấy",
                    "Không có lượt gửi cho "
                    "biển số này.",
                )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể tra cứu",
                str(exc),
            )

    def chon_luot(self):
        self.ma_luot_chon = None
        self.khung.setEnabled(False)
        self._lam_moi_form()

        hang = self.bang_luot.currentRow()

        if (
            hang < 0
            or hang >= len(self.cac_luot)
            or not self.bang_luot.selectedItems()
        ):
            return

        luot = self.cac_luot[hang]

        if (
            luot["TrangThaiLuot"]
            != "DangGui"
        ):
            self.nhan_luot.setText(
                f'Lượt {luot["MaLuot"]}: '
                "Xe đã ra khỏi bãi. "
                "Chỉ được tra cứu lịch sử, "
                "không lập sự cố mới."
            )
            return

        if (
            luot["MaBB"]
            or luot["TrangThaiSuCo"]
                == "DaGiaiQuyet"
        ):
            self.nhan_luot.setText(
                f'Lượt {luot["MaLuot"]} '
                "đã có sự cố được giải quyết. "
            )
            return

        self.ma_luot_chon = luot["MaLuot"]
        self.khung.setEnabled(True)

        self.nhan_luot.setText(
            f'Đã chọn: {luot["BienSoVao"]} '
            f'· lượt {luot["MaLuot"]} '
            "· xe đang ở bãi. "
            "Quản lý cần kiểm tra thực tế "
            "trước khi lưu."
        )

    def chon_tep(self):
        duong_dan, _ = (
            QFileDialog.getOpenFileName(
                self,
                "Chọn biên bản giấy đã ký",
                "",
                "Biên bản (*.pdf *.jpg *.jpeg *.png)",
            )
        )

        if duong_dan:
            self.tep_bien_ban = duong_dan

            self.o_ten_tep.setText(
                Path(duong_dan).name
            )

            self.o_ten_tep.setToolTip(
                duong_dan
            )

    def luu_ho_so(self):
        if not self.ma_luot_chon:
            QMessageBox.warning(
                self,
                "Chưa chọn xe",
                "Chọn lượt gửi hợp lệ trước.",
            )
            return

        if not self.tep_bien_ban:
            QMessageBox.warning(
                self,
                "Thiếu biên bản",
                "Chọn ảnh/PDF biên bản đã ký.",
            )
            return

        so_tien = int(
            self.o_tien.text() or "0"
        )

        if so_tien:
            thong_tin_tien = (
                "Đã bồi thường: "
                f"{dinh_dang_tien(so_tien)}."
            )
        else:
            thong_tin_tien = (
                "Không phát sinh bồi thường."
            )

        xac_nhan = QMessageBox.question(
            self,
            "Xác nhận hoàn tất",
            (
                f"Lưu biên bản cho lượt "
                f"{self.ma_luot_chon} "
                "và đánh dấu Đã giải quyết?\n"
                + thong_tin_tien
            ),
            (
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No
            ),
            QMessageBox.StandardButton.No,
        )

        if (
            xac_nhan
            != QMessageBox.StandardButton.Yes
        ):
            return

        self.nut_luu.setEnabled(False)

        try:
            ket_qua = (
                self.service.luu_bien_ban_hoan_tat(
                    nguoi_dung=self.nguoi_dung,
                    ma_luot=self.ma_luot_chon,
                    noi_dung=self.o_noi_dung.toPlainText(),
                    tep_bien_ban=self.tep_bien_ban,
                    da_kiem_tra=(
                        self.xac_nhan_kiem_tra.isChecked()
                    ),
                    da_ky=(
                        self.xac_nhan_ky.isChecked()
                    ),
                    so_tien_boi_thuong=(
                        self.o_tien.text() or "0"
                    ),
                    da_chi_tien=(
                        self.xac_nhan_chi_tien.isChecked()
                    ),
                )
            )

            self.tai_danh_sach_su_co()
            self.tra_cuu()

            QMessageBox.information(
                self,
                "Đã lưu thành công",
                (
                    f'Đã hoàn tất sự cố '
                    f'{ket_qua["MaSuCo"]}.\n'
                    f'Biên bản: '
                    f'{ket_qua["MaBB"]}.\n'
                    f'Bồi thường đã chi: '
                    f'{dinh_dang_tien(ket_qua["SoTien"])}.'
                ),
            )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể hoàn tất sự cố",
                str(exc),
            )

        finally:
            self.nut_luu.setEnabled(True)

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

            for i, su_co in enumerate(
                self.cac_su_co
            ):
                trang_thai = {
                    "DaGiaiQuyet": "Đã giải quyết",
                    "DangXuLy": "Đang xử lý",
                    "MoiTiepNhan": "Mới tiếp nhận",
                }.get(
                    su_co["TrangThai"],
                    su_co["TrangThai"],
                )

                gia_tri = [
                    su_co["MaSuCo"],
                    su_co["BienSoVao"],
                    hien_ngay(
                        su_co["NgayLap"]
                        or su_co["NgayBao"],
                        False,
                    ),
                    su_co["NguoiXuLy"] or "—",
                    trang_thai,
                    dinh_dang_tien(
                        su_co["TienBoiThuong"]
                    ),
                    (
                        "Có tệp"
                        if su_co["DuongDanTep"]
                        else "Chưa có"
                    ),
                ]

                for j, noi_dung in enumerate(
                    gia_tri
                ):
                    item = QTableWidgetItem(
                        str(noi_dung or "—")
                    )
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                    if j == 0:
                        item.setToolTip(
                            su_co["NoiDung"] or ""
                        )

                    self.bang_su_co.setItem(
                        i, j, item
                    )

            self.cap_nhat_nut_mo_bien_ban()

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không tải được hồ sơ",
                str(exc),
            )

    def cap_nhat_nut_mo_bien_ban(self):
        hang = self.bang_su_co.currentRow()

        co_tep = (
            0 <= hang < len(self.cac_su_co)
            and bool(
                self.cac_su_co[hang].get(
                    "DuongDanTep"
                )
            )
            and bool(
                self.bang_su_co.selectedItems()
            )
        )

        self.nut_mo.setEnabled(co_tep)

    def mo_bien_ban(self):
        hang = self.bang_su_co.currentRow()

        if not (
            0 <= hang < len(self.cac_su_co)
        ):
            return

        try:
            tep = (
                self.service.duong_dan_bien_ban(
                    self.cac_su_co[hang].get(
                        "DuongDanTep"
                    )
                )
            )

            mo_duoc = QDesktopServices.openUrl(
                QUrl.fromLocalFile(
                    str(tep)
                )
            )

            if not mo_duoc:
                raise LoiXuLySuCo(
                    "Không thể mở tệp bằng "
                    "ứng dụng mặc định."
                )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không mở được biên bản",
                str(exc),
            )
