"""Tu dong luu moc dang nhap/dang xuat cua nhan vien tren PHAN_CONG.

Chi ghi nhan neu tim duoc dung mot phan cong phu hop trong khung gio ca.
Khong tu dong danh dau DuCa (quan ly duyet thu cong).
"""
from sqlalchemy import text
from app.database.ket_noi import SessionLocal


class GhiNhanGioCong:
    @staticmethod
    def _lay_ca_phu_hop(session, ma_nv, khi_dang_nhap):
        # Gio local do PostgreSQL cung cap, xu ly ca qua nua dem.
        # Cho phep dang nhap som toi da 30 phut; dang xuat muon
        # toi da 4 gio sau khi ket thuc ca.
        dieu_kien = (
            """AND pc."GioDangNhap" IS NULL
               AND h.hien_tai >= h.bat_dau - INTERVAL '30 minutes'
               AND h.hien_tai <= h.ket_thuc"""
            if khi_dang_nhap else
            """AND pc."GioDangNhap" IS NOT NULL
               AND h.hien_tai >= h.bat_dau
               AND h.hien_tai <= h.ket_thuc + INTERVAL '4 hours'"""
        )
        return session.execute(text(f"""
            SELECT pc."MaNV", pc."MaCa", pc."Ngay"
            FROM "PHAN_CONG" pc
            JOIN "CA_LAM" ca ON ca."MaCa" = pc."MaCa"
            CROSS JOIN LATERAL (
                SELECT
                    CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh' AS hien_tai,
                    (pc."Ngay" + ca."GioBatDau") AS bat_dau,
                    (pc."Ngay" + ca."GioKetThuc")
                    + CASE WHEN ca."GioKetThuc" <= ca."GioBatDau"
                        THEN INTERVAL '1 day' ELSE INTERVAL '0 day' END
                    AS ket_thuc
            ) h
            WHERE pc."MaNV" = :ma_nv
              {dieu_kien}
            ORDER BY pc."Ngay", pc."MaCa"
            LIMIT 2
        """), {"ma_nv": ma_nv}).mappings().all()

    @classmethod
    def ghi_dang_nhap(cls, nguoi_dung):
        if not nguoi_dung or nguoi_dung.get("VaiTro") != "NhanVien":
            return False
        with SessionLocal.begin() as session:
            ket_qua = cls._lay_ca_phu_hop(
                session, nguoi_dung["MaNV"], True
            )
            if len(ket_qua) != 1:
                return False  # Khong co ca, hoac phan cong trung gio
            pc = ket_qua[0]
            kq = session.execute(text("""
                UPDATE "PHAN_CONG"
                SET "GioDangNhap" =
                    CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
                WHERE "MaNV" = :nv AND "MaCa" = :ca AND "Ngay" = :ngay
                  AND "GioDangNhap" IS NULL AND "DuCa" = FALSE
            """), {"nv": pc["MaNV"], "ca": pc["MaCa"], "ngay": pc["Ngay"]})
            return kq.rowcount == 1

    @classmethod
    def ghi_dang_xuat(cls, nguoi_dung):
        if not nguoi_dung or nguoi_dung.get("VaiTro") != "NhanVien":
            return False
        with SessionLocal.begin() as session:
            ket_qua = cls._lay_ca_phu_hop(
                session, nguoi_dung["MaNV"], False
            )
            if len(ket_qua) != 1:
                return False
            pc = ket_qua[0]
            kq = session.execute(text("""
                UPDATE "PHAN_CONG"
                SET "GioDangXuat" =
                    GREATEST(
                        COALESCE("GioDangXuat", "GioDangNhap"),
                        CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
                    )
                WHERE "MaNV" = :nv AND "MaCa" = :ca AND "Ngay" = :ngay
                  AND "GioDangNhap" IS NOT NULL
                  AND "DuCa" = FALSE
            """), {"nv": pc["MaNV"], "ca": pc["MaCa"], "ngay": pc["Ngay"]})
            return kq.rowcount == 1
