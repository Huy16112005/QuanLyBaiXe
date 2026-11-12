
"""Điểm khởi chạy ứng dụng quản lý bãi giữ xe."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import QApplication, QMessageBox

from app.ui.auth.dang_nhap import CuaSoDangNhap
from app.ui.manager.giao_dien_quan_ly import GiaoDienQuanLy
from app.ui.employee.giao_dien_nhan_vien import GiaoDienNhanVien
from app.services.ghi_nhan_gio_cong import GhiNhanGioCong


def doc_cau_hinh():
    load_dotenv(Path(__file__).resolve().parent / ".env")

    che_do = os.getenv("APP_MODE", "Demo").strip()
    ma_tram = os.getenv("TRAM_ID", "V1").strip().upper()

    if che_do not in ("Demo", "ThucTe"):
        raise ValueError("APP_MODE phải là Demo hoặc ThucTe.")

    if ma_tram not in ("V1", "V2", "R1", "R2"):
        raise ValueError("TRAM_ID phải là V1, V2, R1 hoặc R2.")

    return che_do, ma_tram


class UngDung:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.che_do, self.ma_tram = doc_cau_hinh()

        self.cua_so_dang_nhap = CuaSoDangNhap()
        self.cua_so_chinh = None
        self.nguoi_dung_hien_tai = None

        self.cua_so_dang_nhap.dang_nhap_thanh_cong.connect(
            self.mo_man_hinh_chinh
        )

    @staticmethod
    def _dung_luong_cua_so(cua_so):
        """Khong huy QWidget khi con QThread dang chay trong cay con."""
        if cua_so is None:
            return True

        for luong in cua_so.findChildren(QThread):
            if not luong.isRunning():
                continue
            luong.requestInterruption()
            luong.quit()
            if not luong.wait(12000):
                return False
        return True

    def mo_man_hinh_chinh(self, nguoi_dung):
        vai_tro = nguoi_dung.get("VaiTro")

        try:
            if vai_tro == "QuanLy":
                cua_so = GiaoDienQuanLy(
                    nguoi_dung=nguoi_dung,
                    xu_ly_dang_xuat=self.quay_lai_dang_nhap,
                )

            elif vai_tro == "NhanVien":
                cua_so = GiaoDienNhanVien(
                    nguoi_dung=nguoi_dung,
                    che_do=self.che_do,
                    ma_tram=self.ma_tram,
                    xu_ly_dang_xuat=self.quay_lai_dang_nhap,
                )

            else:
                QMessageBox.warning(
                    self.cua_so_dang_nhap,
                    "Quyền truy cập",
                    "Tài khoản không có quyền truy cập hệ thống.",
                )
                return

        except Exception as exc:
            QMessageBox.critical(
                self.cua_so_dang_nhap,
                "Không thể mở giao diện",
                str(exc),
            )
            return

        # Qt se huy cua so cu khi tham chieu Python cuoi bi thay.
        # Bao dam khong con QThread chay truoc khi thay the no.
        if not self._dung_luong_cua_so(self.cua_so_chinh):
            QMessageBox.warning(
                self.cua_so_dang_nhap,
                "Chưa thể chuyển tài khoản",
                "Luồng của phiên trước chưa dừng. Vui lòng thử lại.",
            )
            cua_so.close()
            return

        self.cua_so_chinh = cua_so
        self.nguoi_dung_hien_tai = nguoi_dung
        self.cua_so_chinh.show()
        self.cua_so_dang_nhap.hide()

        # Chi ho tro ghi moc thoi gian; khong tu xac nhan DuCa.
        # Dang nhap van thanh cong ke ca khi khong co phan cong.
        if vai_tro == "NhanVien":
            try:
                GhiNhanGioCong.ghi_dang_nhap(nguoi_dung)
            except Exception as loi:
                print("Khong ghi duoc gio cong khi dang nhap:", loi)

    def quay_lai_dang_nhap(self):
        if self.nguoi_dung_hien_tai is not None:
            try:
                GhiNhanGioCong.ghi_dang_xuat(self.nguoi_dung_hien_tai)
            except Exception as loi:
                print("Khong ghi duoc gio cong khi dang xuat:", loi)
        self.nguoi_dung_hien_tai = None
        self.cua_so_dang_nhap.o_mat_khau.clear()
        self.cua_so_dang_nhap.thong_bao.clear()
        self.cua_so_dang_nhap.nguoi_dung = None

        self.cua_so_dang_nhap.show()
        self.cua_so_dang_nhap.activateWindow()

    def chay(self):
        self.cua_so_dang_nhap.show()
        return self.app.exec()


if __name__ == "__main__":
    sys.exit(UngDung().chay())
