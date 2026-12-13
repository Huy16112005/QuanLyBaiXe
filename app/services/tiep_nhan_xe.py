
import re
from uuid import uuid4

from sqlalchemy import text
from app.database.ket_noi import SessionLocal


# Loai xe ma tung tram duoc tiep nhan
LOAI_XE_THEO_TRAM = {
    "V1": {"LX01"},
    "V2": {"LX02", "LX03", "LX04"},
}


class LoiTiepNhanXe(Exception):
    """Loi nghiep vu khi tiep nhan xe."""


def chuan_hoa_bien_so(bien_so, ma_loai):
    """Kiểm tra định dạng phổ thông, không xác minh đăng ký xe."""
    bien_so = str(bien_so or "").strip().upper()
    if not bien_so:
        raise LoiTiepNhanXe("Chưa có biển số xe.")
    if len(bien_so) > 20 or not re.fullmatch(r"[A-Z0-9 .-]+", bien_so):
        raise LoiTiepNhanXe("Biển số xe chứa ký tự không hợp lệ hoặc quá dài.")
    chuan = re.sub(r"[ .-]", "", bien_so)
    # Xe máy: hai ký tự số đầu, sê-ri chữ hoặc chữ/số, 4–5 số cuối.
    # Xe lớn: sê-ri một hoặc hai chữ (hỗ trợ cả định dạng cũ).
    mau = (r"[0-9]{2}[A-Z][A-Z0-9]?[0-9]{4,5}"
           if ma_loai == "LX01"
           else r"[0-9]{2}[A-Z]{1,2}[0-9]{4,5}")
    if not re.fullmatch(mau, chuan):
        vi_du = "65B1-789.12" if ma_loai == "LX01" else "65C-123.45"
        raise LoiTiepNhanXe(f"Biển số xe không đúng định dạng. Ví dụ: {vi_du}.")
    return chuan


class ParkingService:
    """Xu ly nghiep vu tiep nhan xe vao bai."""

    def tiep_nhan_xe(
        self,
        nguoi_dung: dict,
        ma_tram: str,
        ma_rfid: str,
        ma_loai: str,
        bien_so_vao: str,
        bien_so_nhan_dien_vao: str | None = None,
        anh_vao: str | None = None,
    ) -> dict:

        # 1. Kiem tra tram lam viec
        if ma_tram not in LOAI_XE_THEO_TRAM:
            raise LoiTiepNhanXe(
                "Trạm này không được tiếp nhận xe vào."
            )

        if ma_loai not in LOAI_XE_THEO_TRAM[ma_tram]:
            raise LoiTiepNhanXe(
                "Loại xe không phù hợp với trạm đang chọn."
            )

        # 2. Kiem tra du lieu dau vao
        if not nguoi_dung or not nguoi_dung.get("MaTK"):
            raise LoiTiepNhanXe(
                "Bạn chưa đăng nhập vào hệ thống."
            )

        ma_rfid = ma_rfid.strip()
        bien_so_vao = bien_so_vao.strip().upper()

        if bien_so_nhan_dien_vao is not None:
            bien_so_nhan_dien_vao = (
                bien_so_nhan_dien_vao.strip().upper() or None
            )

        if not ma_rfid:
            raise LoiTiepNhanXe("Chưa có mã thẻ RFID.")

        bien_so_chuan = chuan_hoa_bien_so(bien_so_vao, ma_loai)
        bien_so_vao = bien_so_chuan  # Lưu biển số đã chuẩn hóa.

        if (
            bien_so_nhan_dien_vao is not None
            and len(bien_so_nhan_dien_vao) > 20
        ):
            raise LoiTiepNhanXe(
                "Biển số nhận diện AI quá dài."
            )

        # MaLuot co toi da 20 ky tu
        ma_luot = "LG" + uuid4().hex[:18].upper()

        # 3. Giao dich co so du lieu
        with SessionLocal.begin() as session:

            # Kiem tra tai khoan van dang hoat dong
            tai_khoan = session.execute(
                text("""
                    SELECT
                        tk."MaNV",
                        tk."VaiTro"
                    FROM "TAI_KHOAN" tk
                    JOIN "NHAN_VIEN" nv
                        ON tk."MaNV" = nv."MaNV"
                    WHERE tk."MaTK" = :ma_tk
                      AND tk."MaNV" = :ma_nv
                      AND tk."TrangThai" = 'HoatDong'
                      AND nv."TrangThaiLamViec" = 'DangLam'
                """),
                {
                    "ma_tk": nguoi_dung["MaTK"],
                    "ma_nv": nguoi_dung["MaNV"],
                }
            ).mappings().first()

            if tai_khoan is None or tai_khoan["VaiTro"] != "NhanVien":
                raise LoiTiepNhanXe(
                    "Tài khoản không được phép thao tác."
                )

            # Tuần tự hóa tiếp nhận cùng biển số giữa các trạm.
            # Khóa tự giải phóng khi giao dịch commit hoặc rollback.
            session.execute(text("""
                SELECT pg_advisory_xact_lock(48120519, hashtext(:bien_so))
            """), {"bien_so": bien_so_chuan})
            trung = session.execute(text("""
                SELECT 1 FROM "LUOT_GUI"
                WHERE "TrangThai" = 'DangGui'
                  AND regexp_replace(upper("BienSoVao"), '[^A-Z0-9]', '', 'g')
                      = :bien_so
                LIMIT 1
            """), {"bien_so": bien_so_chuan}).first()
            if trung:
                raise LoiTiepNhanXe("Xe có biển số này đang gửi trong bãi.")

            # 4. Kiem tra va khoa the RFID
            the = session.execute(
                text("""
                    SELECT
                        "MaThe",
                        "TrangThai"
                    FROM "THE_RFID"
                    WHERE "MaRFID" = :ma_rfid
                    FOR UPDATE
                """),
                {"ma_rfid": ma_rfid}
            ).mappings().first()

            if the is None:
                raise LoiTiepNhanXe(
                    "Thẻ RFID chưa được đăng ký."
                )

            if the["TrangThai"] != "Trong":
                ly_do = {
                    "DangSuDung": "Thẻ RFID đang được sử dụng.",
                    "BiKhoa": "Thẻ RFID đã bị khóa.",
                    "Mat": "Thẻ RFID đã được báo mất.",
                }
                raise LoiTiepNhanXe(
                    ly_do.get(the["TrangThai"], "Thẻ RFID không khả dụng.")
                )

            # 5. Tim cho dau dung loai xe
            # Khoa cho duoc chon de tranh cap trung
            cho_dau = session.execute(
                text("""
                    SELECT cd."MaCho"
                    FROM "CHO_DAU" cd
                    JOIN "KHU_VUC" kv
                        ON cd."MaKhu" = kv."MaKhu"
                    WHERE kv."MaLoai" = :ma_loai
                      AND cd."TrangThai" = 'Trong'
                    ORDER BY cd."MaCho"
                    LIMIT 1
                    FOR UPDATE OF cd SKIP LOCKED
                """),
                {"ma_loai": ma_loai}
            ).mappings().first()

            if cho_dau is None:
                raise LoiTiepNhanXe(
                    "Khu vực của loại xe này đã hết chỗ."
                )

            ma_the = the["MaThe"]
            ma_cho = cho_dau["MaCho"]

            # 6. Tao luot gui xe
            session.execute(
                text("""
                    INSERT INTO "LUOT_GUI" (
                        "MaLuot",
                        "MaThe",
                        "MaCho",
                        "MaLoai",
                        "MaNV",
                        "BienSoNhanDienVao",
                        "BienSoVao",
                        "AnhVao",
                        "GioVao",
                        "TrangThai"
                    )
                    VALUES (
                        :ma_luot,
                        :ma_the,
                        :ma_cho,
                        :ma_loai,
                        :ma_nv,
                        :bien_so_ai,
                        :bien_so_vao,
                        :anh_vao,
                        CURRENT_TIMESTAMP,
                        'DangGui'
                    )
                """),
                {
                    "ma_luot": ma_luot,
                    "ma_the": ma_the,
                    "ma_cho": ma_cho,
                    "ma_loai": ma_loai,
                    "ma_nv": nguoi_dung["MaNV"],
                    "bien_so_ai": bien_so_nhan_dien_vao,
                    "bien_so_vao": bien_so_vao,
                    "anh_vao": anh_vao,
                }
            )

            # 7. Chuyen cho dau sang DaChiem
            session.execute(
                text("""
                    UPDATE "CHO_DAU"
                    SET "TrangThai" = 'DaChiem'
                    WHERE "MaCho" = :ma_cho
                """),
                {"ma_cho": ma_cho}
            )

            # 8. Chuyen the sang DangSuDung
            session.execute(
                text("""
                    UPDATE "THE_RFID"
                    SET "TrangThai" = 'DangSuDung'
                    WHERE "MaThe" = :ma_the
                """),
                {"ma_the": ma_the}
            )

        # Ra khoi giao dich thanh cong -> COMMIT
        return {
            "MaLuot": ma_luot,
            "MaThe": ma_the,
            "MaCho": ma_cho,
            "MaLoai": ma_loai,
            "BienSoVao": bien_so_vao,
            "MaNV": nguoi_dung["MaNV"],
            "MaTram": ma_tram,
            "TrangThai": "DangGui",
        }
