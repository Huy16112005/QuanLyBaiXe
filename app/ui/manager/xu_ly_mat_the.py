
"""Giao diện xử lý mất thẻ RFID tại phòng quản lý và hỗ trợ khách hàng."""

from decimal import Decimal
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.services.xu_ly_mat_the import MatTheService
from app.services.in_bien_ban_mat_the import xuat_pdf_bien_ban


def hien_tien(gia_tri):
    try:
        return f"{Decimal(str(gia_tri)):,.0f}".replace(",", ".") + " đ"
    except Exception:
        return "—"


def hien_gio(thoi_gian):
    if thoi_gian:
        return thoi_gian.strftime("%d/%m/%Y %H:%M")
    return "—"


class GiaoDienXuLyMatThe(QWidget):

    def __init__(self, nguoi_dung, parent=None):
        super().__init__(parent)

        self.nguoi_dung = nguoi_dung
        self.dich_vu = MatTheService()

        self.danh_sach_luot = []
        self.danh_sach_ho_so = []

        self.ma_luot = None
        self.ban_in = None
        self.duong_dan_tep = ""

        self.tao_giao_dien()
        self.nap_lich_su()

    @staticmethod
    def tao_nut(chu, chinh=False):
        nut = QPushButton(chu)
        nut.setMinimumHeight(37)

        if chinh:
            nut.setObjectName("nutChinh")

        return nut

    @staticmethod
    def tao_bang(tieu_de):
        bang = QTableWidget(0, len(tieu_de))

        bang.setHorizontalHeaderLabels(tieu_de)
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

        bang.verticalHeader().setVisible(False)

        bang.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        bang.setMinimumHeight(170)

        return bang

    @staticmethod
    def tao_o(noi_dung):
        muc = QTableWidgetItem(str(noi_dung))
        muc.setTextAlignment(
            Qt.AlignmentFlag.AlignVCenter
        )
        return muc

    def tao_giao_dien(self):
        self.setObjectName("xuLyMatThe")

        self.setStyleSheet("""
            QWidget#xuLyMatThe {
                background: transparent;
                color: #20364B;
            }

            QLabel {
                color: #28465E;
                background: transparent;
            }

            QLabel#nhanTieuDe {
                color: #20364B;
                font-size: 21px;
                font-weight: 750;
            }

            QLineEdit {
                background: white;
                border: 1px solid #CBDDE8;
                border-radius: 7px;
                padding: 7px 10px;
                min-height: 22px;
            }

            QLineEdit:focus {
                border: 1px solid #009DA8;
            }

            QPushButton {
                background: #F3FAFB;
                color: #167986;
                border: 1px solid #9DDCE1;
                border-radius: 8px;
                padding: 7px 14px;
                font-weight: 650;
            }

            QPushButton:hover {
                background: #E0F5F6;
            }

            QPushButton:disabled {
                background: #EBF0F2;
                color: #9BAAB2;
                border-color: #E0E7EB;
            }

            QPushButton#nutChinh {
                background: #009DA8;
                border: none;
                color: white;
            }

            QPushButton#nutChinh:hover {
                background: #008B94;
            }

            QGroupBox {
                border: 1px solid #B7E4E7;
                border-radius: 10px;
                margin-top: 12px;
                padding: 12px 12px 10px;
                font-weight: 700;
                color: #29485E;
            }

            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 14px;
                padding: 0 8px;
            }

            QTableWidget {
                background: white;
                alternate-background-color: #F7FCFD;
                border: 1px solid #D5E5ED;
                border-radius: 7px;
                selection-background-color: #D7F2F3;
                selection-color: #20364B;
            }

            QHeaderView::section {
                background: #E5F1F8;
                border: none;
                padding: 8px 3px;
                font-weight: 700;
                color: #385A74;
            }
        """)

        cot = QVBoxLayout(self)
        cot.setContentsMargins(0, 0, 0, 0)
        cot.setSpacing(14)

        # ===== TIÊU ĐỀ =====

        tieu_de = QLabel("XỬ LÝ MẤT THẺ RFID")
        tieu_de.setObjectName("nhanTieuDe")
        cot.addWidget(tieu_de)

        # ===== TRA CỨU BIỂN SỐ =====

        hang_tim = QHBoxLayout()

        self.o_bien_so = QLineEdit()
        self.o_bien_so.setPlaceholderText(
            "Nhập biển số để tra cứu xe vào / ra"
        )
        self.o_bien_so.returnPressed.connect(
            self.tra_cuu
        )

        nut_tim = self.tao_nut("Tra cứu", True)
        nut_tim.clicked.connect(self.tra_cuu)

        hang_tim.addWidget(self.o_bien_so, 1)
        hang_tim.addWidget(nut_tim)

        cot.addLayout(hang_tim)

        # ===== DANH SÁCH LƯỢT GỬI =====

        self.bang_luot = self.tao_bang([
            "Mã lượt",
            "Biển số",
            "Loại xe",
            "Giờ vào",
            "Trạng thái",
            "Biên bản mất thẻ",
        ])

        self.bang_luot.itemSelectionChanged.connect(
            self.chon_luot
        )

        cot.addWidget(self.bang_luot)

        self.nhan_luot = QLabel("Chưa chọn lượt gửi.")
        self.nhan_luot.setWordWrap(True)
        self.nhan_luot.setStyleSheet(
            "color: #008A94; font-weight: 650;"
        )

        cot.addWidget(self.nhan_luot)

        # ===== BIÊN BẢN MẤT THẺ =====

        nhom = QGroupBox("BIÊN BẢN MẤT THẺ")
        khung = QVBoxLayout(nhom)
        khung.setSpacing(11)

        nhan_huong_dan = QLabel(
            "In biên bản → khách ghi nội dung và hai bên ký "
            "→ tải ảnh/PDF đã ký."
        )
        nhan_huong_dan.setWordWrap(True)
        khung.addWidget(nhan_huong_dan)

        # NÚT IN BIÊN BẢN

        hang_in = QHBoxLayout()

        self.nut_in = self.tao_nut(
            "In biên bản",
            True,
        )
        self.nut_in.clicked.connect(
            self.in_bien_ban
        )
        self.nut_in.setEnabled(False)

        hang_in.addWidget(self.nut_in)
        hang_in.addStretch()

        khung.addLayout(hang_in)

        self.nhan_ma_bien_ban = QLabel(
            "Chưa tạo bản in."
        )
        self.nhan_ma_bien_ban.setWordWrap(True)
        khung.addWidget(self.nhan_ma_bien_ban)

        # CHỌN BIÊN BẢN ĐÃ KÝ

        hang_tep = QHBoxLayout()

        self.nhan_tep = QLabel(
            "Chưa chọn ảnh/PDF biên bản đã ký."
        )
        self.nhan_tep.setWordWrap(True)

        self.nut_chon_tep = self.tao_nut(
            "Chọn ảnh / PDF"
        )
        self.nut_chon_tep.clicked.connect(
            self.chon_tep
        )
        self.nut_chon_tep.setEnabled(False)

        hang_tep.addWidget(self.nhan_tep, 1)
        hang_tep.addWidget(self.nut_chon_tep)

        khung.addLayout(hang_tep)

        # HOÀN TẤT - KHÔNG CẦN TÍCH CHỌN

        hang_luu = QHBoxLayout()

        self.nut_luu = self.tao_nut(
            "Hoàn tất xử lý mất thẻ",
            True,
        )
        self.nut_luu.clicked.connect(
            self.hoan_tat
        )
        self.nut_luu.setEnabled(False)

        hang_luu.addWidget(self.nut_luu)
        hang_luu.addStretch()

        khung.addLayout(hang_luu)
        cot.addWidget(nhom)

        # ===== HỒ SƠ ĐÃ LƯU =====

        hang_lich_su = QHBoxLayout()

        hang_lich_su.addWidget(
            QLabel("HỒ SƠ MẤT THẺ ĐÃ LƯU")
        )
        hang_lich_su.addStretch()

        nut_mo = self.tao_nut(
            "Mở biên bản"
        )
        nut_mo.clicked.connect(
            self.mo_bien_ban
        )

        nut_lam_moi = self.tao_nut(
            "Làm mới"
        )
        nut_lam_moi.clicked.connect(
            self.lam_moi
        )

        hang_lich_su.addWidget(nut_mo)
        hang_lich_su.addWidget(nut_lam_moi)

        cot.addLayout(hang_lich_su)

        self.bang_ho_so = self.tao_bang([
            "Số biên bản",
            "Biển số",
            "Thời gian lập",
            "Người lập",
            "Phí mất thẻ",
        ])

        self.bang_ho_so.setMinimumHeight(190)

        self.bang_ho_so.itemDoubleClicked.connect(
            lambda _item: self.mo_bien_ban()
        )

        cot.addWidget(self.bang_ho_so)

    def _lam_trong_ban_nhap(self):
        """Xóa thông tin biên bản đang thao tác."""

        self.ban_in = None
        self.duong_dan_tep = ""

        self.nhan_ma_bien_ban.setText(
            "Chưa tạo bản in."
        )
        self.nhan_tep.setText(
            "Chưa chọn ảnh/PDF biên bản đã ký."
        )

        self.nut_chon_tep.setEnabled(False)
        self.nut_luu.setEnabled(False)

    def tra_cuu(self):
        """Tra cứu các lượt gửi theo biển số."""

        try:
            self.danh_sach_luot = (
                self.dich_vu.tra_cuu(
                    self.nguoi_dung,
                    self.o_bien_so.text(),
                )
            )

            self.ma_luot = None
            self._lam_trong_ban_nhap()

            self.bang_luot.setRowCount(
                len(self.danh_sach_luot)
            )

            for i, luot in enumerate(
                self.danh_sach_luot
            ):
                gia_tri = [
                    luot["MaLuot"],
                    luot["BienSoVao"],
                    luot["TenLoai"],
                    hien_gio(luot["GioVao"]),
                    luot["TrangThai"],
                    luot["MaBBMT"] or "Chưa có",
                ]

                for j, gia in enumerate(gia_tri):
                    self.bang_luot.setItem(
                        i,
                        j,
                        self.tao_o(gia),
                    )

            self.nhan_luot.setText(
                "Chọn lượt gửi cần xử lý."
                if self.danh_sach_luot
                else "Không tìm thấy lượt gửi cho biển số này."
            )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể tra cứu",
                str(exc),
            )

    def chon_luot(self):
        """Chọn lượt gửi để xử lý mất thẻ."""

        hang = self.bang_luot.currentRow()

        if (
            hang < 0
            or hang >= len(self.danh_sach_luot)
        ):
            self.ma_luot = None
            self.nut_in.setEnabled(False)
            return

        luot = self.danh_sach_luot[hang]

        if self.ma_luot != luot["MaLuot"]:
            self._lam_trong_ban_nhap()

        self.ma_luot = luot["MaLuot"]

        du_dieu_kien = (
            luot["TrangThai"] == "DangGui"
            and luot["GioRa"] is None
            and luot["TrangThaiThe"] == "DangSuDung"
            and not luot["MaBBMT"]
        )

        self.nut_in.setEnabled(du_dieu_kien)

        if du_dieu_kien:
            self.nhan_luot.setText(
                f"Đã chọn lượt {self.ma_luot} · "
                f"{luot['BienSoVao']}. "
                "Có thể in biên bản."
            )
        else:
            self.nhan_luot.setText(
                "Lượt gửi này không đủ điều kiện "
                "lập biên bản mới."
            )

    def in_bien_ban(self):
        """Tạo PDF và mở để quản lý xem trước, in giấy."""

        if not self.ma_luot:
            return

        try:
            # Chỉ tạo mã một lần cho lượt đang xử lý.
            # Bấm In lần nữa vẫn dùng mã cũ.
            if self.ban_in is None:
                self.ban_in = (
                    self.dich_vu.tao_ban_in(
                        self.nguoi_dung,
                        self.ma_luot,
                    )
                )

            tep = xuat_pdf_bien_ban(
                self.ban_in
            )

            self.nhan_ma_bien_ban.setText(
                f"Số: {self.ban_in['MaBBMT']}  ·  "
                f"Ngày lập: "
                f"{hien_gio(self.ban_in['ThoiGianLap'])}  ·  "
                f"Phí mất thẻ: "
                f"{hien_tien(self.ban_in['PhiMatThe'])}"
            )

            self.nut_chon_tep.setEnabled(True)

            # Chưa chọn tệp thì chưa cho hoàn tất.
            self.nut_luu.setEnabled(
                bool(self.duong_dan_tep)
            )

            if not QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(tep))
            ):
                QMessageBox.information(
                    self,
                    "Đã tạo PDF",
                    f"Biên bản đã lưu tại:\n{tep}\n"
                    "Bạn có thể mở tệp này để in.",
                )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể in biên bản",
                str(exc),
            )

    def chon_tep(self):
        """Chọn ảnh hoặc PDF biên bản có chữ ký."""

        if self.ban_in is None:
            return

        duong_dan, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn biên bản giấy đã ký",
            "",
            "Biên bản đã ký (*.pdf *.jpg *.jpeg *.png)",
        )

        if not duong_dan:
            return

        self.duong_dan_tep = duong_dan

        self.nhan_tep.setText(
            Path(duong_dan).name
        )

        # Đủ điều kiện thao tác sau khi đã chọn tệp.
        self.nut_luu.setEnabled(True)

    def hoan_tat(self):
        """Lưu hồ sơ đã ký, ghi nhận thẻ RFID bị mất."""

        if self.ban_in is None:
            return

        if not self.duong_dan_tep:
            QMessageBox.warning(
                self,
                "Thiếu biên bản",
                "Hãy chọn ảnh/PDF biên bản đã ký.",
            )
            return

        try:
            ma_bb = self.dich_vu.hoan_tat(
                self.nguoi_dung,
                self.ban_in,
                self.duong_dan_tep,
            )

            QMessageBox.information(
                self,
                "Đã hoàn tất",
                f"Đã lưu biên bản {ma_bb}.\n"
                "Thẻ RFID đã được đánh dấu Mất.\n"
                "Xe vẫn đang gửi, chưa được cho ra cổng.",
            )

            self.tra_cuu()
            self.nap_lich_su()

        except Exception as exc:
            QMessageBox.critical(
                self,
                "Không thể hoàn tất",
                str(exc),
            )

    def nap_lich_su(self):
        """Tải lịch sử các biên bản đã lưu."""

        try:
            self.danh_sach_ho_so = (
                self.dich_vu.lich_su(
                    self.nguoi_dung
                )
            )

            self.bang_ho_so.setRowCount(
                len(self.danh_sach_ho_so)
            )

            for i, ho_so in enumerate(
                self.danh_sach_ho_so
            ):
                ngay_gio = ho_so["ThoiGianLap"]

                ngay_lap = (
                    hien_gio(ngay_gio)
                    if ngay_gio
                    else str(ho_so["NgayLap"])
                )

                cac_gia_tri = [
                    ho_so["MaBBMT"],
                    ho_so["BienSoVao"],
                    ngay_lap,
                    ho_so["HoTen"],
                    hien_tien(ho_so["PhiMatThe"]),
                ]

                for j, gia_tri in enumerate(
                    cac_gia_tri
                ):
                    self.bang_ho_so.setItem(
                        i,
                        j,
                        self.tao_o(gia_tri),
                    )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không thể tải lịch sử",
                str(exc),
            )

    def mo_bien_ban(self):
        """Mở biên bản đã lưu trong hồ sơ."""

        hang = self.bang_ho_so.currentRow()

        if (
            hang < 0
            or hang >= len(self.danh_sach_ho_so)
        ):
            QMessageBox.information(
                self,
                "Chưa chọn",
                "Hãy chọn hồ sơ muốn mở.",
            )
            return

        try:
            tep = self.dich_vu.duong_dan_ho_so(
                self.danh_sach_ho_so[hang][
                    "DuongDanTep"
                ]
            )

            if not QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(tep))
            ):
                QMessageBox.warning(
                    self,
                    "Không mở được",
                    f"Không mở được tệp:\n{tep}",
                )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Không mở được biên bản",
                str(exc),
            )

    def lam_moi(self):
        """Đưa giao diện về trạng thái ban đầu."""

        self.o_bien_so.clear()

        self.bang_luot.setRowCount(0)
        self.danh_sach_luot = []

        self.ma_luot = None
        self._lam_trong_ban_nhap()

        self.nut_in.setEnabled(False)

        self.nhan_luot.setText(
            "Chưa chọn lượt gửi."
        )

        self.nap_lich_su()
