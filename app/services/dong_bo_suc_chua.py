
"""Đồng bộ sức chứa giữa các trạm qua PostgreSQL."""

import psycopg

from PyQt6.QtCore import QThread, pyqtSignal

from app.database.ket_noi import (
    DB_HOST,
    DB_PORT,
    DB_NAME,
    DB_USER,
    DB_PASSWORD,
)


class LuongDongBoSucChua(QThread):
    """Lắng nghe sự kiện chỗ đỗ mà không khóa giao diện."""

    cho_dau_thay_doi = pyqtSignal()

    def run(self):
        while not self.isInterruptionRequested():
            try:
                with psycopg.connect(
                    host=DB_HOST,
                    port=int(DB_PORT),
                    dbname=DB_NAME,
                    user=DB_USER,
                    password=DB_PASSWORD,
                    autocommit=True,
                    connect_timeout=4,
                ) as ket_noi:

                    ket_noi.execute(
                        "LISTEN qlbx_cho_dau"
                    )

                    # Đồng bộ ngay sau khi kết nối,
                    # kể cả khi đã bỏ lỡ sự kiện trước đó.
                    self.cho_dau_thay_doi.emit()

                    while not self.isInterruptionRequested():
                        for _ in ket_noi.notifies(
                            timeout=1.0,
                            stop_after=1,
                        ):
                            if not self.isInterruptionRequested():
                                self.cho_dau_thay_doi.emit()

            except Exception as loi:
                if not self.isInterruptionRequested():
                    print(
                        "Mất kết nối đồng bộ sức chứa:",
                        loi,
                    )

                # Thử kết nối lại sau khoảng 3 giây.
                for _ in range(12):
                    if self.isInterruptionRequested():
                        return

                    self.msleep(250)
