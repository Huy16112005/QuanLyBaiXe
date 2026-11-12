"""Thong ke cham cong va tinh luong du kien theo CDM moi.

Khong thay doi du lieu. Chi tinh ca du dieu kien khi DuCa = TRUE
va co ca gio dang nhap, dang xuat hop le.
"""
from calendar import monthrange
from datetime import date, datetime, timedelta

from sqlalchemy import text

from app.database.ket_noi import SessionLocal


class DichVuTinhLuong:
    def __init__(self, nguoi_dung):
        self.nguoi_dung = nguoi_dung

    def _kiem_tra_quyen(self):
        if not self.nguoi_dung or self.nguoi_dung.get("VaiTro") != "QuanLy":
            raise PermissionError("Chi quan ly duoc xem cham cong va luong.")

    def xac_nhan_cong(
        self, ma_nv, ma_ca, ngay, gio_dang_nhap, gio_dang_xuat, du_ca
    ):
        """Quan ly duyet hoac bo duyet ca va dieu chinh moc thuc te."""
        self._kiem_tra_quyen()
        if not isinstance(ngay, date) or not all(
            isinstance(g, datetime) for g in (gio_dang_nhap, gio_dang_xuat)
        ):
            raise ValueError("Thoi gian cham cong khong hop le.")
        if gio_dang_nhap > gio_dang_xuat:
            raise ValueError("Gio ket thuc khong duoc truoc gio bat dau.")
        if gio_dang_xuat - gio_dang_nhap > timedelta(hours=24):
            raise ValueError("Khoang thoi gian vuot 24 gio, can kiem tra lai.")

        with SessionLocal.begin() as session:
            # Kiem tra quyen tu CSDL, khong chi tin du lieu giao dien.
            hop_le = session.execute(text("""
                SELECT 1 FROM "TAI_KHOAN" tk
                JOIN "NHAN_VIEN" nv ON nv."MaNV" = tk."MaNV"
                WHERE tk."MaTK" = :ma_tk
                  AND tk."MaNV" = :ma_nv
                  AND tk."VaiTro" = 'QuanLy'
                  AND tk."TrangThai" = 'HoatDong'
                  AND nv."TrangThaiLamViec" = 'DangLam'
            """), {
                "ma_tk": self.nguoi_dung.get("MaTK"),
                "ma_nv": self.nguoi_dung.get("MaNV"),
            }).first()
            if not hop_le:
                raise PermissionError("Tai khoan khong co quyen duyet cong.")

            if gio_dang_xuat > session.execute(text("""
                SELECT CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
            """)).scalar_one():
                raise ValueError("Khong the xac nhan gio lam trong tuong lai.")

            ket_qua = session.execute(text("""
                UPDATE "PHAN_CONG"
                SET "GioDangNhap" = :vao,
                    "GioDangXuat" = :ra,
                    "DuCa" = :du_ca
                WHERE "MaNV" = :nv AND "MaCa" = :ca AND "Ngay" = :ngay
            """), {
                "vao": gio_dang_nhap, "ra": gio_dang_xuat,
                "du_ca": bool(du_ca),
                "nv": ma_nv, "ca": ma_ca, "ngay": ngay,
            })
            if ket_qua.rowcount != 1:
                raise ValueError("Khong tim thay phan cong can xac nhan.")
        return True

    def thong_ke_thang(self, nam: int, thang: int):
        self._kiem_tra_quyen()
        nam, thang = int(nam), int(thang)
        if not (1900 <= nam <= 2200 and 1 <= thang <= 12):
            raise ValueError("Thang, nam khong hop le.")

        tu_ngay = date(nam, thang, 1)
        den_ngay = date(nam, thang, monthrange(nam, thang)[1])

        # Lay dung gia co hieu luc tai NGAY cua moi phan cong,
        # khong lay gia hien tai de tinh cho ca cu.
        cau_lenh = text("""
            SELECT
                nv."MaNV", nv."HoTen", pc."Ngay", pc."MaCa",
                ca."TenCa", ca."GioBatDau", ca."GioKetThuc",
                pc."MaViTri", vt."TenViTri",
                pc."GioDangNhap", pc."GioDangXuat",
                COALESCE(pc."DuCa", FALSE) AS "DuCa",
                gia."DonGiaCa"
            FROM "PHAN_CONG" pc
            JOIN "NHAN_VIEN" nv ON nv."MaNV" = pc."MaNV"
            JOIN "CA_LAM" ca ON ca."MaCa" = pc."MaCa"
            LEFT JOIN "VI_TRI" vt ON vt."MaViTri" = pc."MaViTri"
            LEFT JOIN LATERAL (
                SELECT dg."DonGiaCa"
                FROM "DON_GIA_CA" dg
                WHERE dg."MaCa" = pc."MaCa"
                  AND dg."NgayApDungDGC" <= pc."Ngay"
                ORDER BY dg."NgayApDungDGC" DESC
                LIMIT 1
            ) gia ON TRUE
            WHERE pc."Ngay" BETWEEN :tu_ngay AND :den_ngay
            ORDER BY pc."Ngay" DESC, nv."HoTen", pc."MaCa"
        """)

        with SessionLocal() as session:
            dong = [dict(d) for d in session.execute(cau_lenh, {
                "tu_ngay": tu_ngay,
                "den_ngay": den_ngay,
            }).mappings()]

        theo_nhan_vien = {}
        for d in dong:
            # Co ca dem qua ngay: gio ket thuc <= gio bat dau.
            la_ca_dem = d["GioKetThuc"] <= d["GioBatDau"]
            co_gio = (
                d["GioDangNhap"] is not None
                and d["GioDangXuat"] is not None
                and d["GioDangXuat"] >= d["GioDangNhap"]
            )
            hop_le = bool(d["DuCa"] and co_gio and d["DonGiaCa"] is not None)
            d["LoaiCaLuong"] = "Dem" if la_ca_dem else "Ngay"
            d["DuDieuKienLuong"] = hop_le
            d["TienCa"] = d["DonGiaCa"] if hop_le else 0

            ma = d["MaNV"]
            if ma not in theo_nhan_vien:
                theo_nhan_vien[ma] = {
                    "MaNV": ma,
                    "HoTen": d["HoTen"],
                    "SoCaNgay": 0,
                    "SoCaDem": 0,
                    "SoCaChuaDu": 0,
                    "TongLuongDuKien": 0,
                }
            tong = theo_nhan_vien[ma]
            if hop_le:
                tong["SoCaDem" if la_ca_dem else "SoCaNgay"] += 1
                tong["TongLuongDuKien"] += d["DonGiaCa"]
            else:
                tong["SoCaChuaDu"] += 1

        return {
            "nam": nam,
            "thang": thang,
            "phan_cong": dong,
            "nhan_vien": sorted(
                theo_nhan_vien.values(), key=lambda d: d["HoTen"]
            ),
        }
