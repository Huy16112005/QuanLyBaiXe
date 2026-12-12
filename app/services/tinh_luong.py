"""Thong ke cham cong va tinh luong du kien theo CDM moi.

Tinh luong theo xac nhan co mat cua quan ly, khong phu thuoc gio dang nhap/xuat.
"""
from calendar import monthrange
from uuid import uuid4
from datetime import date, datetime, timedelta

from sqlalchemy import text

from app.database.ket_noi import SessionLocal


class DichVuTinhLuong:
    def __init__(self, nguoi_dung):
        self.nguoi_dung = nguoi_dung

    def _kiem_tra_quyen(self):
        if not self.nguoi_dung or self.nguoi_dung.get("VaiTro") != "QuanLy":
            raise PermissionError("Chi quan ly duoc xem cham cong va luong.")

    def cham_cong_ca(self, ngay, ma_ca, danh_sach):
        """Luu toan bo ca: {MaNV: (MaViTri, co_mat)}."""
        self._kiem_tra_quyen()
        if not danh_sach or any(type(v[1]) is not bool for v in danh_sach.values()):
            raise ValueError("Cần xác nhận có mặt hoặc vắng mặt cho từng nhân viên.")
        with SessionLocal.begin() as session:
            hop_le = session.execute(text("""
                SELECT 1 FROM "TAI_KHOAN" tk JOIN "NHAN_VIEN" nv ON nv."MaNV" = tk."MaNV"
                WHERE tk."MaTK" = :tk AND tk."MaNV" = :nv AND tk."VaiTro" = 'QuanLy'
                AND tk."TrangThai" = 'HoatDong' AND nv."TrangThaiLamViec" = 'DangLam'
            """), {"tk": self.nguoi_dung.get("MaTK"), "nv": self.nguoi_dung.get("MaNV")}).first()
            if not hop_le:
                raise PermissionError("Không có quyền chấm công.")
            session.execute(text("SELECT pg_advisory_xact_lock(48120518)"))
            ca = session.execute(text('SELECT "GioBatDau", "GioKetThuc" FROM "CA_LAM" WHERE "MaCa" = :ca'), {"ca": ma_ca}).mappings().one()
            ket_thuc = datetime.combine(ngay, ca["GioKetThuc"])
            if ca["GioKetThuc"] <= ca["GioBatDau"]:
                ket_thuc += timedelta(days=1)
            hien_tai = session.execute(text("SELECT CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'")).scalar_one()
            if ket_thuc > hien_tai:
                raise ValueError("Chỉ chấm công sau khi ca kết thúc.")
            rows = session.execute(text("""
                SELECT "MaNV", "MaViTri" FROM "PHAN_CONG"
                WHERE "Ngay" = :ngay AND "MaCa" = :ca FOR UPDATE
            """), {"ngay": ngay, "ca": ma_ca}).mappings().all()
            if {x["MaNV"]: x["MaViTri"] for x in rows} != {nv: v[0] for nv, v in danh_sach.items()}:
                raise ValueError("Danh sách phân công đã thay đổi. Hãy làm mới.")
            for nv, (_, co_mat) in danh_sach.items():
                session.execute(text("""
                    UPDATE "PHAN_CONG" SET "DuCa" = :mat, "DaXacNhanCong" = TRUE
                    WHERE "MaNV" = :nv AND "MaCa" = :ca AND "Ngay" = :ngay
                """), {"mat": co_mat, "nv": nv, "ca": ma_ca, "ngay": ngay})
            self.luu_bang_luong_thang(ngay.year, ngay.month, session=session)
        return len(danh_sach)

    def thong_ke_thang(self, nam: int, thang: int, session=None):
        if session is None:
            with SessionLocal() as phien:
                return self.thong_ke_thang(nam, thang, session=phien)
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
                COALESCE(pc."DuCa", FALSE) AS "DuCa", pc."DaXacNhanCong",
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

        dong = [dict(d) for d in session.execute(cau_lenh, {
            "tu_ngay": tu_ngay,
            "den_ngay": den_ngay,
        }).mappings()]

        theo_nhan_vien = {}
        for d in dong:
            # Co ca dem qua ngay: gio ket thuc <= gio bat dau.
            la_ca_dem = d["GioKetThuc"] <= d["GioBatDau"]
            hop_le = bool(d["DaXacNhanCong"] and d["DuCa"] and d["DonGiaCa"] is not None)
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
                    "TongCaNgay": 0,
                    "TongCaDem": 0,
                    "SoCaChuaDu": 0, "SoCaSang": 0, "SoCaChieu": 0, "SoCaXacNhan": 0,
                    "TongLuongDuKien": 0,
                }
            tong = theo_nhan_vien[ma]
            tong["TongCaDem" if la_ca_dem else "TongCaNgay"] += 1
            if d["DaXacNhanCong"]:
                tong["SoCaXacNhan"] += 1
            if hop_le:
                tong["SoCaDem" if la_ca_dem else "SoCaNgay"] += 1
                tong["TongLuongDuKien"] += d["DonGiaCa"]
                if not la_ca_dem:
                    tong["SoCaSang" if d["GioBatDau"].hour < 12 else "SoCaChieu"] += 1
            else:
                tong["SoCaChuaDu"] += 1

        return {
            "nam": nam,
            "thang": thang,
            "phan_cong": dong,
            "ca": [dict(x) for x in session.execute(text('SELECT "MaCa", "TenCa", "GioBatDau", "GioKetThuc" FROM "CA_LAM" ORDER BY "GioBatDau"')).mappings()],
            "hien_tai": session.execute(text("SELECT CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'")).scalar_one(),
            "nhan_vien": sorted(
                theo_nhan_vien.values(), key=lambda d: d["HoTen"]
            ),
        }

    def lay_bang_luong_da_luu(self, nam: int, thang: int):
        """Lay ban luong da luu; chi doc, khong tinh lai."""
        self._kiem_tra_quyen()
        nam, thang = int(nam), int(thang)
        if not (1900 <= nam <= 2200 and 1 <= thang <= 12):
            raise ValueError("Thang, nam khong hop le.")
        ma_thang = f"{nam:04d}-{thang:02d}"
        with SessionLocal() as session:
            return [dict(d) for d in session.execute(text("""
                SELECT bl."MaBL", bl."MaNV", nv."HoTen",
                       bl."Thang", bl."SoCaNgay", bl."SoCaDem",
                       bl."TongLuong"
                FROM public."BANG_LUONG" bl
                JOIN public."NHAN_VIEN" nv
                  ON nv."MaNV" = bl."MaNV"
                WHERE bl."Thang" = :thang
                ORDER BY nv."HoTen", bl."MaNV"
            """), {"thang": ma_thang}).mappings()]

    def luu_bang_luong_thang(self, nam: int, thang: int, session=None):
        """Dong bo luong tu cham cong, dung cung giao dich neu duoc truyen session."""
        self._kiem_tra_quyen()
        nam, thang = int(nam), int(thang)
        if not (1900 <= nam <= 2200 and 1 <= thang <= 12):
            raise ValueError("Thang, nam khong hop le.")
        ma_thang = f"{nam:04d}-{thang:02d}"
        if session is None:
            with SessionLocal.begin() as phien:
                return self.luu_bang_luong_thang(nam, thang, session=phien)
        # Khoa theo cung thu tu voi cham_cong_ca.
        session.execute(text("SELECT pg_advisory_xact_lock(48120518)"))
        # Kiem tra quyen quan ly dua tren CSDL.
        tai_khoan = session.execute(text("""
            SELECT 1 FROM public."TAI_KHOAN" tk
            JOIN public."NHAN_VIEN" nv
              ON nv."MaNV" = tk."MaNV"
            WHERE tk."MaTK" = :ma_tk AND tk."MaNV" = :ma_nv
              AND tk."VaiTro" = 'QuanLy'
              AND tk."TrangThai" = 'HoatDong'
              AND nv."TrangThaiLamViec" = 'DangLam'
        """), {
            "ma_tk": self.nguoi_dung.get("MaTK"),
            "ma_nv": self.nguoi_dung.get("MaNV"),
        }).first()
        if not tai_khoan:
            raise PermissionError("Phien quan ly khong hop le.")

        # Ngan 2 lan luu bang luong cung thang chay dong thoi.
        session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:khoa))"),
            {"khoa": "BANG_LUONG:" + ma_thang},
        )
        du_lieu = self.thong_ke_thang(nam, thang, session=session)
        if any(d["DaXacNhanCong"] and d["DuCa"] and d["DonGiaCa"] is None for d in du_lieu["phan_cong"]):
            raise ValueError("Có ca đã xác nhận có mặt nhưng chưa có đơn giá ca áp dụng. Cần kiểm tra đơn giá trước khi tính lương.")
        da_luu = {
            d["MaNV"] for d in session.execute(text("""
                SELECT "MaNV" FROM public."BANG_LUONG"
                WHERE "Thang" = :thang
            """), {"thang": ma_thang}).mappings()
        }

        so_them, so_cap_nhat = 0, 0
        for nv in du_lieu["nhan_vien"]:
            ma_nv = nv["MaNV"]
            so_ca = nv["SoCaNgay"] + nv["SoCaDem"]

            # Khong tao ban ghi 0 dong cho nhan vien chua duyet ca.
            # Neu truoc do da luu, van cap nhat ve 0 khi bo duyet.
            if nv["SoCaXacNhan"] == 0 and ma_nv not in da_luu:
                continue

            session.execute(text("""
                INSERT INTO public."BANG_LUONG"
                    ("MaBL", "MaNV", "Thang",
                     "SoCaNgay", "SoCaDem", "TongLuong")
                VALUES (:ma_bl, :ma_nv, :thang,
                        :ca_ngay, :ca_dem, :tong)
                ON CONFLICT ("MaNV", "Thang") DO UPDATE SET
                    "SoCaNgay" = EXCLUDED."SoCaNgay",
                    "SoCaDem" = EXCLUDED."SoCaDem",
                    "TongLuong" = EXCLUDED."TongLuong"
                WHERE ("BANG_LUONG"."SoCaNgay", "BANG_LUONG"."SoCaDem", "BANG_LUONG"."TongLuong")
                      IS DISTINCT FROM (EXCLUDED."SoCaNgay", EXCLUDED."SoCaDem", EXCLUDED."TongLuong")
            """), {
                "ma_bl": "BL" + uuid4().hex[:18].upper(),
                "ma_nv": ma_nv,
                "thang": ma_thang,
                "ca_ngay": nv["SoCaNgay"],
                "ca_dem": nv["SoCaDem"],
                "tong": nv["TongLuongDuKien"],
            })
            if ma_nv in da_luu:
                so_cap_nhat += 1
            else:
                so_them += 1

        return {
        "thang": ma_thang, "so_them": so_them,
        "so_cap_nhat": so_cap_nhat,
        }
