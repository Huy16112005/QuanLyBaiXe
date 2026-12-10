"""Cua so kiem thu 5 phien doc lap tren cung co so du lieu."""

import os
import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QApplication, QLabel, QMessageBox, QStackedWidget,
    QTabWidget, QVBoxLayout, QHBoxLayout, QWidget,
)

from main import doc_cau_hinh
from app.ui.auth.dang_nhap import CuaSoDangNhap
from app.ui.manager.giao_dien_quan_ly import GiaoDienQuanLy
from app.ui.employee.giao_dien_nhan_vien import GiaoDienNhanVien
from app.services.ghi_nhan_gio_cong import GhiNhanGioCong


CAC_TAB = (
    ("QL", "Quản lý", "QuanLy"),
    ("V1", "V1 – Xe vào", "NhanVien"),
    ("V2", "V2 – Xe vào", "NhanVien"),
    ("R1", "R1 – Xe ra", "NhanVien"),
    ("R2", "R2 – Xe ra", "NhanVien"),
)


class PhienDemo(QStackedWidget):
    """Mot tab: dang nhap, giao dien nghiep vu va dang xuat rieng."""

    def __init__(self, chu, ma_tram, vai_tro):
        super().__init__()
        self.chu = chu
        self.ma_tram = ma_tram
        self.vai_tro = vai_tro
        self.nguoi_dung = None
        self.cua_so = None

        self.dang_nhap = CuaSoDangNhap()
        self.dang_nhap.dang_nhap_thanh_cong.connect(self.mo_giao_dien)
        self.addWidget(self.dang_nhap)

    def bao_loi(self, noi_dung):
        self.dang_nhap.nguoi_dung = None
        self.dang_nhap.o_mat_khau.clear()
        self.dang_nhap.hien_thi_thong_bao(noi_dung)

    def mo_giao_dien(self, nguoi_dung):
        if self.cua_so is not None:
            return

        if nguoi_dung.get("VaiTro") != self.vai_tro:
            self.bao_loi("Tài khoản không đúng vai trò của tab này.")
            return

        if any(
            p is not self and p.nguoi_dung is not None
            and p.nguoi_dung["MaNV"] == nguoi_dung["MaNV"]
            for p in self.chu.cac_phien
        ):
            self.bao_loi("Nhân viên này đã đăng nhập ở tab khác.")
            return

        try:
            if self.vai_tro == "QuanLy":
                cua_so = GiaoDienQuanLy(
                    nguoi_dung=nguoi_dung,
                    xu_ly_dang_xuat=self.dang_xuat,
                )
            else:
                # Che do Demo nhu main.py; khoa bo chon tram trong tab.
                cua_so = GiaoDienNhanVien(
                    nguoi_dung=nguoi_dung,
                    che_do="Demo",
                    ma_tram=self.ma_tram,
                    xu_ly_dang_xuat=self.dang_xuat,
                )
                cua_so.o_chon_tram.setEnabled(False)

        except Exception as loi:
            self.bao_loi(f"Không thể mở giao diện: {loi}")
            return

        self.cua_so = cua_so
        self.nguoi_dung = nguoi_dung
        self.dang_nhap.o_mat_khau.clear()
        self.dang_nhap.nguoi_dung = None
        self.addWidget(cua_so)
        self.setCurrentWidget(cua_so)

        if self.vai_tro == "NhanVien":
            try:
                GhiNhanGioCong.ghi_dang_nhap(nguoi_dung)
            except Exception as loi:
                print("Không ghi được giờ đăng nhập:", loi)

        self.chu.cap_nhat_tab(self)

    def ghi_gio_dang_xuat(self):
        if self.nguoi_dung is not None and self.vai_tro == "NhanVien":
            try:
                GhiNhanGioCong.ghi_dang_xuat(self.nguoi_dung)
            except Exception as loi:
                print("Không ghi được giờ đăng xuất:", loi)

    def dang_xuat(self):
        # Giao dien nghiep vu da dung luong nen truoc khi goi callback.
        cua_so = self.cua_so
        self.ghi_gio_dang_xuat()
        self.nguoi_dung = None
        self.cua_so = None

        self.dang_nhap.nguoi_dung = None
        self.dang_nhap.o_mat_khau.clear()
        self.dang_nhap.thong_bao.clear()
        self.setCurrentWidget(self.dang_nhap)

        if cua_so is not None:
            self.removeWidget(cua_so)
            # Cho ham dang_xuat cua giao dien goi close() xong.
            cua_so.deleteLater()

        self.dang_nhap.o_mat_khau.setFocus()
        self.chu.cap_nhat_tab(self)

    def dung_luong(self):
        cua_so = self.cua_so
        if cua_so is None:
            return True

        if self.vai_tro == "NhanVien":
            return cua_so._dung_dong_bo()

        for trang in cua_so.cac_trang.values():
            dung = getattr(trang, "dung_dong_bo", None)
            if callable(dung) and dung() is False:
                return False
        return True


class CuaSoDemo(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Hệ thống quản lý bãi giữ xe – Demo")
        self.setMinimumSize(800, 600)
        self.resize(1280, 850)
        self.cac_phien = []

        bo_cuc = QVBoxLayout(self)
        bo_cuc.setContentsMargins(0, 0, 0, 0)
        bo_cuc.setSpacing(0)

        dau_trang = QWidget()
        hang = QHBoxLayout(dau_trang)
        hang.setContentsMargins(16, 12, 16, 12)
        tieu_de = QLabel("HỆ THỐNG QUẢN LÝ BÃI GIỮ XE")
        tieu_de.setStyleSheet("font-size: 17px; font-weight: 700;")
        hang.addWidget(tieu_de)
        hang.addStretch()
        nhan_demo = QLabel("Demo")
        nhan_demo.setStyleSheet("color: #64748B;")
        hang.addWidget(nhan_demo)
        bo_cuc.addWidget(dau_trang)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("demoTabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setMovable(False)
        self.tabs.setTabsClosable(False)
        self.tabs.tabBar().setExpanding(True)
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.tabBar().setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.setStyleSheet("""
            QTabWidget#demoTabs::pane {
                border: 0;
                border-top: 1px solid #D5DEE5;
            }
            QTabWidget#demoTabs > QTabBar::tab {
                background: #E8EDF1;
                color: #475569;
                border: 0;
                border-right: 1px solid #D5DEE5;
                border-bottom: 3px solid #D5DEE5;
                border-radius: 0;
                margin: 0;
                padding: 12px 16px;
                min-width: 95px;
                font-size: 13px;
            }
            QTabWidget#demoTabs > QTabBar::tab:selected {
                background: #FFFFFF;
                color: #17475A;
                border-bottom: 3px solid #176B87;
                font-weight: 600;
            }
            QTabWidget#demoTabs > QTabBar::tab:hover:!selected {
                background: #F1F5F9;
            }
        """)
        bo_cuc.addWidget(self.tabs, 1)

        for ma_tram, ten_tab, vai_tro in CAC_TAB:
            phien = PhienDemo(self, ma_tram, vai_tro)
            self.cac_phien.append(phien)
            self.tabs.addTab(phien, ten_tab)
            self.cap_nhat_tab(phien)

    def cap_nhat_tab(self, phien):
        chi_so = self.tabs.indexOf(phien)
        if chi_so < 0:
            return
        if phien.nguoi_dung is None:
            noi_dung = "Chưa đăng nhập"
        else:
            noi_dung = "Đã đăng nhập: " + phien.nguoi_dung["HoTen"]
        self.tabs.setTabToolTip(chi_so, noi_dung)

    def closeEvent(self, event):
        # Khong huy widget khi QThread LISTEN/AI van dang chay.
        for phien in self.cac_phien:
            if not phien.dung_luong():
                QMessageBox.warning(
                    self, "Chưa thể thoát",
                    "Một luồng nền chưa dừng. Vui lòng thử lại.",
                )
                event.ignore()
                return

        for phien in self.cac_phien:
            phien.ghi_gio_dang_xuat()
            phien.nguoi_dung = None
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    doc_cau_hinh()
    # Demo ghi du lieu that (luot gui, thanh toan, gio cong) vao DB test.
    if os.getenv("DB_NAME", "").strip() != "quan_ly_bai_xe_test":
        QMessageBox.critical(
            None, "Cơ sở dữ liệu Demo",
            "Hãy cấu hình DB_NAME=quan_ly_bai_xe_test trong .env "
            "trước khi chạy Demo.",
        )
        return 1

    # Tat camera va luong nhan dien trong cua so kiem thu 5 tab.
    os.environ["QLBX_DEMO_TAT_CAMERA"] = "1"
    cua_so = CuaSoDemo()
    cua_so.showMaximized()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
