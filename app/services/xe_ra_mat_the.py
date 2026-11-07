
"""Cho xe đã được quản lý hoàn tất thủ tục mất thẻ ra cổng.

Không tạo thêm biên bản. Không thay đổi trạng thái thẻ RFID 'Mat'.
Phí mất thẻ lấy từ biên bản đã lưu; phí gửi xe tính tại thời điểm ra.
"""

from decimal import Decimal, InvalidOperation
from uuid import uuid4

from sqlalchemy import text

from app.database.ket_noi import SessionLocal
from app.services.xu_ly_xe_ra import (
    CheckoutService,
    LOAI_XE_THEO_TRAM_RA,
    LoiXuLyXeRa,
)


class XeRaMatTheService:
    def __init__(self):
        self.xe_ra_thuong = CheckoutService()

    @staticmethod
    def _chuan_hoa_bien_so(bien_so):
        return CheckoutService.chuan_hoa_bien_so(
            str(bien_so or "")
        )

    @staticmethod
    def _so_tien(gia_tri, ten_truong):
        try:
            so = Decimal(str(gia_tri))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise LoiXuLyXeRa(
                f"{ten_truong} không hợp lệ."
            ) from exc

        if not so.is_finite() or so < 0:
            raise LoiXuLyXeRa(
                f"{ten_truong} không hợp lệ."
            )

        return so

    def _kiem_tra_tram_va_tai_khoan(
        self, session, nguoi_dung, ma_tram
    ):
        self.xe_ra_thuong.kiem_tra_tram(ma_tram)
        return self.xe_ra_thuong.kiem_tra_tai_khoan(
            session, nguoi_dung
        )

    @staticmethod
    def _dieu_kien_ho_so():
        return """
            lg."TrangThai" = 'DangGui'
            AND lg."GioRa" IS NULL
            AND th."TrangThai" = 'Mat'
            AND bb."DuongDanTep" IS NOT NULL
            AND LENGTH(BTRIM(bb."DuongDanTep")) > 0
        """

    def _lay_luot(
        self,
        session,
        *,
        ma_luot=None,
        bien_so=None,
        khoa=False,
    ):
        if (ma_luot is None) == (bien_so is None):
            raise ValueError(
                "Phải chọn đúng một cách tìm lượt gửi."
            )

        if ma_luot is not None:
            dieu_kien_tim = 'lg."MaLuot" = :gia_tri'
            gia_tri = ma_luot
        else:
            dieu_kien_tim = """
                REGEXP_REPLACE(
                    UPPER(lg."BienSoVao"),
                    '[^A-Z0-9]',
                    '',
                    'g'
                ) = :gia_tri
            """
            gia_tri = bien_so

        sql = f"""
            SELECT
                lg."MaLuot",
                lg."MaThe",
                lg."MaCho",
                lg."MaLoai",
                lg."BienSoVao",
                lg."GioVao",
                lg."GioRa",
                lg."TrangThai",
                th."TrangThai" AS "TrangThaiThe",
                bb."MaBBMT",
                bb."PhiMatThe",
                bb."DuongDanTep"
            FROM "LUOT_GUI" lg
            JOIN "THE_RFID" th
                ON th."MaThe" = lg."MaThe"
            JOIN "BIEN_BAN_MAT_THE" bb
                ON bb."MaLuot" = lg."MaLuot"
            WHERE {dieu_kien_tim}
              AND {self._dieu_kien_ho_so()}
        """

        if khoa:
            sql += ' FOR UPDATE OF lg, th'

        ket_qua = session.execute(
            text(sql),
            {"gia_tri": gia_tri},
        ).mappings().all()

        return [dict(row) for row in ket_qua]

    def xem_truoc(
        self,
        nguoi_dung,
        ma_tram,
        bien_so,
    ):
        """Tra cứu xe mất thẻ đã có biên bản hợp lệ."""

        bien_so_chuan = self._chuan_hoa_bien_so(
            bien_so
        )

        if not bien_so_chuan or len(bien_so_chuan) > 20:
            raise LoiXuLyXeRa(
                "Vui lòng nhập biển số hợp lệ."
            )

        with SessionLocal() as session:
            self._kiem_tra_tram_va_tai_khoan(
                session,
                nguoi_dung,
                ma_tram,
            )

            cac_luot = self._lay_luot(
                session,
                bien_so=bien_so_chuan,
            )

            cac_luot = [
                luot
                for luot in cac_luot
                if luot["MaLoai"]
                in LOAI_XE_THEO_TRAM_RA[ma_tram]
            ]

            if not cac_luot:
                raise LoiXuLyXeRa(
                    "Không có lượt gửi mất thẻ hợp lệ "
                    "tại cổng này. Yêu cầu khách đến "
                    "phòng quản lý hoàn tất biên bản trước."
                )

            if len(cac_luot) != 1:
                raise LoiXuLyXeRa(
                    "Có nhiều lượt gửi trùng biển số. "
                    "Chưa được phép cho xe ra; "
                    "cần quản lý kiểm tra."
                )

            luot = cac_luot[0]

            phi_mat_the = self._so_tien(
                luot["PhiMatThe"],
                "Phí mất thẻ",
            )

            gio_ra_du_kien = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()

        ket_qua_phi = (
            self.xe_ra_thuong
            .payment_service
            .tinh_phi_gui_xe(
                ma_loai=luot["MaLoai"],
                gio_vao=luot["GioVao"],
                gio_ra=gio_ra_du_kien,
            )
        )

        phi_gui = self._so_tien(
            ket_qua_phi["PhiGuiXe"],
            "Phí gửi xe",
        )

        return {
            "MaLuot": luot["MaLuot"],
            "MaBBMT": luot["MaBBMT"],
            "MaThe": luot["MaThe"],
            "MaCho": luot["MaCho"],
            "MaLoai": luot["MaLoai"],
            "BienSoVao": luot["BienSoVao"],
            "GioVao": luot["GioVao"],
            "GioRaDuKien": gio_ra_du_kien,
            "TongSoPhut": ket_qua_phi["TongSoPhut"],
            "PhiGuiXe": phi_gui,
            "PhiMatThe": phi_mat_the,
            "SoTienDuKien": phi_gui + phi_mat_the,
        }

    def xac_nhan(
        self,
        nguoi_dung,
        ma_tram,
        ma_luot,
        ma_bien_ban,
        bien_so_ra,
        so_tien_da_thu,
    ):
        """Thu tiền và cho xe ra, giữ RFID ở trạng thái Mat."""

        bien_so_chuan = self._chuan_hoa_bien_so(
            bien_so_ra
        )

        if not bien_so_chuan or len(bien_so_chuan) > 20:
            raise LoiXuLyXeRa(
                "Biển số xe ra không hợp lệ."
            )

        tien_da_thu = self._so_tien(
            so_tien_da_thu,
            "Số tiền đã thu",
        )

        ma_phieu = "PT" + uuid4().hex[:18].upper()

        # Mọi thay đổi được thực hiện trong một giao dịch.
        with SessionLocal.begin() as session:
            tai_khoan = self._kiem_tra_tram_va_tai_khoan(
                session,
                nguoi_dung,
                ma_tram,
            )

            # Khóa lượt gửi và RFID để tránh cho xe ra hai lần.
            cac_luot = self._lay_luot(
                session,
                ma_luot=ma_luot,
                khoa=True,
            )

            if len(cac_luot) != 1:
                raise LoiXuLyXeRa(
                    "Lượt gửi không còn đủ điều kiện "
                    "ra bằng biên bản mất thẻ. "
                    "Vui lòng tra cứu lại."
                )

            luot = cac_luot[0]

            if (
                luot["MaLoai"]
                not in LOAI_XE_THEO_TRAM_RA[ma_tram]
            ):
                raise LoiXuLyXeRa(
                    "Xe không thuộc nhóm của cổng ra này."
                )

            if luot["MaBBMT"] != ma_bien_ban:
                raise LoiXuLyXeRa(
                    "Biên bản đã thay đổi. "
                    "Vui lòng tra cứu lại."
                )

            if (
                self._chuan_hoa_bien_so(
                    luot["BienSoVao"]
                )
                != bien_so_chuan
            ):
                raise LoiXuLyXeRa(
                    "Biển số xe thực tế không khớp lượt gửi. "
                    "Dừng cho xe ra và chuyển phòng quản lý."
                )

            da_thanh_toan = session.execute(
                text("""
                    SELECT 1
                    FROM "PHIEU_THANH_TOAN"
                    WHERE "MaLuot" = :ma_luot
                """),
                {"ma_luot": ma_luot},
            ).first()

            if da_thanh_toan:
                raise LoiXuLyXeRa(
                    "Lượt gửi này đã có phiếu thanh toán."
                )

            gio_ra = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()

            # Tính lại phí tại đúng thời điểm cho xe ra.
            ket_qua_phi = (
                self.xe_ra_thuong
                .payment_service
                .tinh_phi_gui_xe(
                    ma_loai=luot["MaLoai"],
                    gio_vao=luot["GioVao"],
                    gio_ra=gio_ra,
                )
            )

            phi_gui = self._so_tien(
                ket_qua_phi["PhiGuiXe"],
                "Phí gửi xe",
            )

            # Giữ nguyên phí mất thẻ đã ghi trên biên bản.
            phi_mat_the = self._so_tien(
                luot["PhiMatThe"],
                "Phí mất thẻ",
            )

            tong_tien = phi_gui + phi_mat_the

            if tien_da_thu != tong_tien:
                raise LoiXuLyXeRa(
                    "Tổng tiền đã thay đổi, hiện tại là "
                    f"{tong_tien:,.0f} đồng. "
                    "Vui lòng tra cứu lại trước khi thu."
                )

            # 1. Kết thúc lượt gửi.
            cap_nhat = session.execute(
                text("""
                    UPDATE "LUOT_GUI"
                    SET
                        "GioRa" = :gio_ra,
                        "TrangThai" = 'DaRa'
                    WHERE "MaLuot" = :ma_luot
                      AND "TrangThai" = 'DangGui'
                      AND "GioRa" IS NULL
                """),
                {
                    "gio_ra": gio_ra,
                    "ma_luot": ma_luot,
                },
            )

            if cap_nhat.rowcount != 1:
                raise LoiXuLyXeRa(
                    "Không thể hoàn tất lượt gửi."
                )

            # 2. Lập phiếu thanh toán.
            session.execute(
                text("""
                    INSERT INTO "PHIEU_THANH_TOAN" (
                        "MaPhieu",
                        "MaLuot",
                        "MaNVThu",
                        "GioRa",
                        "BienSoNhanDienRa",
                        "BienSoRa",
                        "AnhRa",
                        "KetQuaDoiChieu",
                        "PhiMatThe",
                        "SoTien"
                    )
                    VALUES (
                        :ma_phieu,
                        :ma_luot,
                        :ma_nv,
                        :gio_ra,
                        NULL,
                        :bien_so_ra,
                        NULL,
                        'TrungKhop',
                        :phi_mat_the,
                        :tong_tien
                    )
                """),
                {
                    "ma_phieu": ma_phieu,
                    "ma_luot": ma_luot,
                    "ma_nv": tai_khoan["MaNV"],
                    "gio_ra": gio_ra,
                    "bien_so_ra": bien_so_ra.strip().upper(),
                    "phi_mat_the": phi_mat_the,
                    "tong_tien": tong_tien,
                },
            )

            # 3. Giải phóng chỗ đỗ.
            cap_nhat_cho = session.execute(
                text("""
                    UPDATE "CHO_DAU"
                    SET "TrangThai" = 'Trong'
                    WHERE "MaCho" = :ma_cho
                      AND "TrangThai" = 'DaChiem'
                """),
                {"ma_cho": luot["MaCho"]},
            )

            if cap_nhat_cho.rowcount != 1:
                raise LoiXuLyXeRa(
                    "Trạng thái chỗ đỗ không hợp lệ. "
                    "Giao dịch đã được hủy; "
                    "cần kiểm tra dữ liệu."
                )

            # Không cập nhật THE_RFID.
            # Thẻ đã mất phải giữ trạng thái 'Mat'.

        return {
            "MaPhieu": ma_phieu,
            "MaLuot": ma_luot,
            "MaBBMT": ma_bien_ban,
            "BienSoRa": bien_so_ra.strip().upper(),
            "GioRa": gio_ra,
            "PhiGuiXe": phi_gui,
            "PhiMatThe": phi_mat_the,
            "SoTien": tong_tien,
            "TrangThai": "DaRa",
        }
