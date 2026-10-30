
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from app.hardware.nhan_dien_bien_so import NhanDienBienSo


class LuongNhanDienBienSo(QObject):
    """
    Xu ly YOLO + EasyOCR trong QThread rieng.

    Khong cap nhat giao dien truc tiep.
    Khong ghi du lieu vao PostgreSQL.
    """

    co_ket_qua = pyqtSignal(object)
    co_loi = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.bo_nhan_dien = None

    @pyqtSlot(object)
    def xu_ly_khung_hinh(self, khung_hinh):
        try:
            # Chi tai YOLO va EasyOCR mot lan.
            # Ham nay se duoc goi trong luong AI.
            if self.bo_nhan_dien is None:
                self.bo_nhan_dien = NhanDienBienSo()

            ket_qua = self.bo_nhan_dien.nhan_dien(
                khung_hinh
            )

            self.co_ket_qua.emit(ket_qua)

        except Exception as loi:
            self.co_loi.emit(str(loi))
