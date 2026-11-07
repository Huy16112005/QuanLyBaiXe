
"""Cho nhân viên cổng ra chỉ đọc biên bản mất thẻ đã được quản lý lưu."""

from sqlalchemy import text

from app.database.ket_noi import SessionLocal
from app.services.xu_ly_mat_the import MatTheService
from app.services.xu_ly_xe_ra import (
    CheckoutService,
    LOAI_XE_THEO_TRAM_RA,
    LoiXuLyXeRa,
)


class XemBienBanMatTheService:
    def __init__(self):
        self.xe_ra = CheckoutService()

    def lay_duong_dan_bien_ban(
        self, nguoi_dung, ma_tram, ma_luot, ma_bien_ban
    ):
        """Xác thực nhân viên và hồ sơ đang gửi, chỉ trả đường dẫn tệp."""

        if not ma_luot or not ma_bien_ban:
            raise LoiXuLyXeRa("Chưa chọn hồ sơ mất thẻ.")

        self.xe_ra.kiem_tra_tram(ma_tram)

        with SessionLocal() as session:
            self.xe_ra.kiem_tra_tai_khoan(
                session, nguoi_dung
            )

            luot = session.execute(text("""
                SELECT
                    lg."MaLoai",
                    bb."MaBBMT",
                    bb."DuongDanTep"
                FROM "LUOT_GUI" lg
                JOIN "THE_RFID" th
                    ON th."MaThe" = lg."MaThe"
                JOIN "BIEN_BAN_MAT_THE" bb
                    ON bb."MaLuot" = lg."MaLuot"
                WHERE lg."MaLuot" = :ma_luot
                  AND lg."TrangThai" = 'DangGui'
                  AND lg."GioRa" IS NULL
                  AND th."TrangThai" = 'Mat'
                  AND bb."DuongDanTep" IS NOT NULL
                  AND BTRIM(bb."DuongDanTep") <> ''
            """), {
                "ma_luot": ma_luot,
            }).mappings().first()

            if luot is None:
                raise LoiXuLyXeRa(
                    "Hồ sơ mất thẻ không còn hợp lệ. "
                    "Vui lòng tra cứu lại."
                )

            if (
                luot["MaLoai"]
                not in LOAI_XE_THEO_TRAM_RA[ma_tram]
            ):
                raise LoiXuLyXeRa(
                    "Xe không thuộc nhóm của cổng ra này."
                )

            if luot["MaBBMT"] != ma_bien_ban:
                raise LoiXuLyXeRa(
                    "Mã biên bản không khớp lượt gửi. "
                    "Vui lòng tra cứu lại."
                )

            return MatTheService.duong_dan_ho_so(
                luot["DuongDanTep"]
            )
