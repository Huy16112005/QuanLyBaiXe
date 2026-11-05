
"""Đọc chi tiết lượt gửi đang hoạt động cho giao diện quản lý.

Chỉ truy vấn SELECT: không xử lý sự cố, mất thẻ, thanh toán hoặc xe ra.
"""

from sqlalchemy import text

from app.database.ket_noi import SessionLocal


class LoiChiTietLuotGui(Exception):
    """Lỗi khi tra cứu chi tiết lượt gửi."""


class ChiTietLuotGuiService:
    def lay_chi_tiet(self, nguoi_dung, ma_luot):
        nguoi_dung = nguoi_dung or {}
        ma_luot = str(ma_luot or "").strip()

        if not ma_luot:
            raise LoiChiTietLuotGui("Bạn chưa chọn lượt gửi xe.")

        with SessionLocal() as session:
            vai_tro = session.execute(
                text('''
                    SELECT tk."VaiTro"
                    FROM "TAI_KHOAN" tk
                    JOIN "NHAN_VIEN" nv
                        ON nv."MaNV" = tk."MaNV"
                    WHERE tk."MaTK" = :ma_tk
                      AND tk."MaNV" = :ma_nv
                      AND tk."TrangThai" = 'HoatDong'
                      AND nv."TrangThaiLamViec" = 'DangLam'
                '''),
                {
                    "ma_tk": nguoi_dung.get("MaTK"),
                    "ma_nv": nguoi_dung.get("MaNV"),
                },
            ).scalar_one_or_none()

            if vai_tro != "QuanLy":
                raise LoiChiTietLuotGui(
                    "Chỉ tài khoản quản lý đang hoạt động "
                    "mới được xem chi tiết lượt gửi."
                )

            # lg.* lấy mọi cột thực sự có trong LUOT_GUI,
            # gồm AnhVao và các cột ảnh mới nếu được bổ sung sau này.
            luot = session.execute(
                text('''
                    SELECT
                        lg.*,
                        th."MaRFID" AS "MaRFID",
                        nv."HoTen" AS "HoTenNhanVien",
                        kv."MaKhu" AS "MaKhu",
                        kv."TenKhu" AS "TenKhu"
                    FROM "LUOT_GUI" lg
                    LEFT JOIN "THE_RFID" th
                        ON th."MaThe" = lg."MaThe"
                    LEFT JOIN "NHAN_VIEN" nv
                        ON nv."MaNV" = lg."MaNV"
                    LEFT JOIN "CHO_DAU" cd
                        ON cd."MaCho" = lg."MaCho"
                    LEFT JOIN "KHU_VUC" kv
                        ON kv."MaKhu" = cd."MaKhu"
                    WHERE lg."MaLuot" = :ma_luot
                      AND lg."TrangThai" = 'DangGui'
                '''),
                {"ma_luot": ma_luot},
            ).mappings().first()

        if luot is None:
            raise LoiChiTietLuotGui(
                "Không tìm thấy lượt gửi đang hoạt động. "
                "Xe có thể đã ra; hãy bấm Làm mới."
            )

        return dict(luot)
