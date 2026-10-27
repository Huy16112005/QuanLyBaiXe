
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
                "Tram nay khong duoc tiep nhan xe vao."
            )

        if ma_loai not in LOAI_XE_THEO_TRAM[ma_tram]:
            raise LoiTiepNhanXe(
                "Loai xe khong phu hop voi tram dang chon."
            )

        # 2. Kiem tra du lieu dau vao
        if not nguoi_dung or not nguoi_dung.get("MaTK"):
            raise LoiTiepNhanXe(
                "Ban chua dang nhap vao he thong."
            )

        ma_rfid = ma_rfid.strip()
        bien_so_vao = bien_so_vao.strip().upper()

        if bien_so_nhan_dien_vao is not None:
            bien_so_nhan_dien_vao = (
                bien_so_nhan_dien_vao.strip().upper() or None
            )

        if not ma_rfid:
            raise LoiTiepNhanXe("Chua co ma the RFID.")

        if not bien_so_vao:
            raise LoiTiepNhanXe("Chua co bien so xe.")

        if len(bien_so_vao) > 20:
            raise LoiTiepNhanXe("Bien so xe qua dai.")

        if (
            bien_so_nhan_dien_vao is not None
            and len(bien_so_nhan_dien_vao) > 20
        ):
            raise LoiTiepNhanXe(
                "Bien so nhan dien AI qua dai."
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

            if tai_khoan is None:
                raise LoiTiepNhanXe(
                    "Tai khoan khong duoc phep thao tac."
                )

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
                    "The RFID chua duoc dang ky."
                )

            if the["TrangThai"] != "Trong":
                raise LoiTiepNhanXe(
                    "The RFID khong o trang thai Trong."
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
                    "Khu vuc cua loai xe nay da het cho."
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
