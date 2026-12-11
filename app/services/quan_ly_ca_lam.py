
"""Quản lý ca làm và phân công nhân viên."""

from datetime import datetime, timedelta
from unicodedata import normalize

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database.ket_noi import SessionLocal


class LoiQuanLyCaLam(Exception):
    pass


def ten_khong_dau(chuoi):
    return "".join(
        c for c in normalize("NFD", str(chuoi or "").lower())
        if not ("\u0300" <= c <= "\u036f")
    ).replace("đ", "d")


class QuanLyCaLamService:
    def __init__(self, nguoi_dung):
        self.nguoi_dung = nguoi_dung or {}

    def _quyen(self, session):
        if self.nguoi_dung.get("VaiTro") != "QuanLy":
            raise LoiQuanLyCaLam(
                "Chỉ quản lý được phân công ca."
            )

        hop_le = session.execute(text("""
            SELECT 1
            FROM "TAI_KHOAN" tk
            JOIN "NHAN_VIEN" nv
                ON nv."MaNV" = tk."MaNV"
            WHERE tk."MaTK" = :tk
              AND tk."MaNV" = :nv
              AND tk."VaiTro" = 'QuanLy'
              AND tk."TrangThai" = 'HoatDong'
              AND nv."TrangThaiLamViec" = 'DangLam'
        """), {
            "tk": self.nguoi_dung.get("MaTK"),
            "nv": self.nguoi_dung.get("MaNV"),
        }).first()

        if not hop_le:
            raise LoiQuanLyCaLam(
                "Phiên đăng nhập quản lý không hợp lệ."
            )

    @staticmethod
    def _thoi_diem(ngay, ca):
        bat_dau = datetime.combine(
            ngay, ca["GioBatDau"]
        )
        ket_thuc = datetime.combine(
            ngay, ca["GioKetThuc"]
        )

        if ket_thuc <= bat_dau:
            ket_thuc += timedelta(days=1)

        return bat_dau, ket_thuc

    @staticmethod
    def _hien_tai(session):
        return session.execute(text("""
            SELECT CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Ho_Chi_Minh'
        """)).scalar_one()

    # ==========================================
    # DANH MỤC CA, VỊ TRÍ VÀ NHÂN VIÊN
    # ==========================================
    def lay_danh_muc(self):
        with SessionLocal() as session:
            self._quyen(session)

            ca = session.execute(text("""
                SELECT
                    ca."MaCa",
                    ca."TenCa",
                    ca."GioBatDau",
                    ca."GioKetThuc",
                    dgc."DonGiaCa"
                FROM "CA_LAM" ca
                LEFT JOIN LATERAL (
                    SELECT "DonGiaCa"
                    FROM "DON_GIA_CA"
                    WHERE "MaCa" = ca."MaCa"
                      AND "NgayApDungDGC" <= CURRENT_DATE
                    ORDER BY "NgayApDungDGC" DESC
                    LIMIT 1
                ) dgc ON TRUE
                ORDER BY ca."GioBatDau"
            """)).mappings().all()

            vi_tri = session.execute(text("""
                SELECT "MaViTri", "TenViTri"
                FROM "VI_TRI"
                ORDER BY "MaViTri"
            """)).mappings().all()

            nhan_vien = session.execute(text("""
                SELECT nv."MaNV", nv."HoTen"
                FROM "NHAN_VIEN" nv
                WHERE nv."TrangThaiLamViec" = 'DangLam'
                  AND NOT EXISTS (
                    SELECT 1
                    FROM "TAI_KHOAN" tk
                    WHERE tk."MaNV" = nv."MaNV"
                      AND tk."VaiTro" = 'QuanLy'
                  )
                ORDER BY nv."HoTen", nv."MaNV"
            """)).mappings().all()

        # Không xếp lịch cho vị trí giải quyết sự cố.
        vi_tri = [
            dict(v)
            for v in vi_tri
            if "su co" not in ten_khong_dau(
                v["TenViTri"]
            )
        ]

        return {
            "ca": [dict(c) for c in ca],
            "vi_tri": vi_tri,
            "nhan_vien": [
                dict(n) for n in nhan_vien
            ],
        }

    # ==========================================
    # PHÂN CÔNG CỦA MỘT CA
    # ==========================================
    def lay_theo_ca(self, ngay, ma_ca):
        with SessionLocal() as session:
            self._quyen(session)

            dong = session.execute(text("""
                SELECT
                    pc."MaNV",
                    nv."HoTen",
                    pc."MaViTri",
                    vt."TenViTri"
                FROM "PHAN_CONG" pc
                JOIN "NHAN_VIEN" nv
                    ON nv."MaNV" = pc."MaNV"
                JOIN "VI_TRI" vt
                    ON vt."MaViTri" = pc."MaViTri"
                WHERE pc."Ngay" = :ngay
                  AND pc."MaCa" = :ca
                ORDER BY nv."HoTen", nv."MaNV"
            """), {
                "ngay": ngay,
                "ca": ma_ca,
            }).mappings().all()

        return [dict(x) for x in dong]

    # ==========================================
    # TRA CỨU LỊCH PHÂN CÔNG
    # ==========================================
    def tra_cuu(
        self,
        tu_ngay,
        den_ngay,
        ma_ca="",
        tu_khoa="",
        trang=1,
    ):
        if tu_ngay > den_ngay:
            raise LoiQuanLyCaLam(
                "Khoảng ngày không hợp lệ."
            )

        if (den_ngay - tu_ngay).days > 93:
            raise LoiQuanLyCaLam(
                "Chỉ tra cứu tối đa 94 ngày mỗi lần."
            )

        dieu_kien = [
            'pc."Ngay" BETWEEN :tu AND :den'
        ]
        tham_so = {
            "tu": tu_ngay,
            "den": den_ngay,
        }

        if ma_ca:
            dieu_kien.append(
                'pc."MaCa" = :ca'
            )
            tham_so["ca"] = ma_ca

        tu_khoa = str(
            tu_khoa or ""
        ).strip()[:80]

        if tu_khoa:
            dieu_kien.append("""
                (
                    nv."MaNV" ILIKE :mau
                    OR nv."HoTen" ILIKE :mau
                    OR vt."TenViTri" ILIKE :mau
                )
            """)
            tham_so["mau"] = f"%{tu_khoa}%"

        where = " AND ".join(dieu_kien)

        join = """
            FROM "PHAN_CONG" pc
            JOIN "NHAN_VIEN" nv
                ON nv."MaNV" = pc."MaNV"
            JOIN "CA_LAM" ca
                ON ca."MaCa" = pc."MaCa"
            JOIN "VI_TRI" vt
                ON vt."MaViTri" = pc."MaViTri"
        """

        with SessionLocal() as session:
            self._quyen(session)

            tong = session.execute(
                text(
                    f"SELECT COUNT(*) {join} "
                    f"WHERE {where}"
                ),
                tham_so,
            ).scalar_one()

            tong_trang = max(
                1,
                (tong + 24) // 25,
            )

            trang = min(
                max(1, int(trang)),
                tong_trang,
            )

            dong = session.execute(text(f"""
                SELECT
                    pc."MaNV",
                    pc."MaCa",
                    pc."Ngay",
                    pc."MaViTri",
                    nv."HoTen",
                    ca."TenCa",
                    ca."GioBatDau",
                    vt."TenViTri"
                {join}
                WHERE {where}
                ORDER BY
                    pc."Ngay" DESC,
                    ca."GioBatDau",
                    vt."MaViTri",
                    nv."HoTen"
                LIMIT 25 OFFSET :bo
            """), {
                **tham_so,
                "bo": (trang - 1) * 25,
            }).mappings().all()

        return {
            "danh_sach": [
                dict(x) for x in dong
            ],
            "tong": tong,
            "trang": trang,
            "tong_trang": tong_trang,
        }

    @staticmethod
    def _lay_ca(session, ma_ca):
        ca = session.execute(text("""
            SELECT
                "MaCa",
                "GioBatDau",
                "GioKetThuc"
            FROM "CA_LAM"
            WHERE "MaCa" = :ma
        """), {
            "ma": ma_ca,
        }).mappings().first()

        if not ca:
            raise LoiQuanLyCaLam(
                "Ca làm không tồn tại."
            )

        return ca

    @staticmethod
    def _kiem_tra_vi_tri(session, ma_vi_tri):
        vt = session.execute(text("""
            SELECT "TenViTri"
            FROM "VI_TRI"
            WHERE "MaViTri" = :ma
        """), {
            "ma": ma_vi_tri,
        }).scalar_one_or_none()

        if not vt or "su co" in ten_khong_dau(vt):
            raise LoiQuanLyCaLam(
                "Vị trí phân công không hợp lệ."
            )

    @staticmethod
    def _khoa_nhan_vien(
        session,
        ma_nv,
        yeu_cau_dang_lam=True,
    ):
        nv = session.execute(text("""
            SELECT "TrangThaiLamViec"
            FROM "NHAN_VIEN"
            WHERE "MaNV" = :ma
            FOR UPDATE
        """), {
            "ma": ma_nv,
        }).scalar_one_or_none()

        if nv is None:
            raise LoiQuanLyCaLam(
                "Không tìm thấy nhân viên."
            )

        if yeu_cau_dang_lam and nv != "DangLam":
            raise LoiQuanLyCaLam(
                "Nhân viên không còn đang làm việc."
            )

        manager = session.execute(text("""
            SELECT 1
            FROM "TAI_KHOAN"
            WHERE "MaNV" = :ma
              AND "VaiTro" = 'QuanLy'
            LIMIT 1
        """), {
            "ma": ma_nv,
        }).first()

        if manager:
            raise LoiQuanLyCaLam(
                "Không phân công tài khoản quản lý "
                "vào vị trí trực."
            )

    @staticmethod
    def _co_cham_cong(
        session,
        ma_nv,
        ma_ca,
        ngay,
    ):
        return bool(session.execute(text("""
            SELECT 1
            FROM "PHAN_CONG"
            WHERE "MaNV" = :nv
              AND "MaCa" = :ca
              AND "Ngay" = :ngay
              AND (
                  "GioDangNhap" IS NOT NULL
                  OR "GioDangXuat" IS NOT NULL
                  OR "DuCa" = TRUE
              )
        """), {
            "nv": ma_nv,
            "ca": ma_ca,
            "ngay": ngay,
        }).first())

    # ==========================================
    # KIỂM TRA QUY TẮC XẾP CA
    # ==========================================
    def _kiem_tra_lich(
        self,
        session,
        ma_nv,
        ma_ca,
        ngay,
        bo_qua=None,
    ):
        ca = self._lay_ca(session, ma_ca)

        bat_dau, ket_thuc = self._thoi_diem(
            ngay, ca
        )

        if bat_dau <= self._hien_tai(session):
            raise LoiQuanLyCaLam(
                "Chỉ được xếp hoặc sửa ca "
                "chưa bắt đầu."
            )

        lich = session.execute(text("""
            SELECT
                pc."Ngay",
                pc."MaCa",
                ca."GioBatDau",
                ca."GioKetThuc"
            FROM "PHAN_CONG" pc
            JOIN "CA_LAM" ca
                ON ca."MaCa" = pc."MaCa"
            WHERE pc."MaNV" = :nv
              AND pc."Ngay" BETWEEN :tu AND :den
        """), {
            "nv": ma_nv,
            "tu": ngay - timedelta(days=7),
            "den": ngay + timedelta(days=7),
        }).mappings().all()

        dau_tuan = ngay - timedelta(
            days=ngay.weekday()
        )
        cuoi_tuan = dau_tuan + timedelta(
            days=6
        )

        so_ca_tuan = 0

        for x in lich:
            # Khi sửa không tính chính phân công cũ.
            if (
                bo_qua
                and (x["Ngay"], x["MaCa"]) == bo_qua
            ):
                continue

            # Tối đa một ca mỗi ngày.
            if x["Ngay"] == ngay:
                raise LoiQuanLyCaLam(
                    "Nhân viên đã được xếp "
                    "ca khác trong ngày."
                )

            if dau_tuan <= x["Ngay"] <= cuoi_tuan:
                so_ca_tuan += 1

            d, k = self._thoi_diem(
                x["Ngay"], x
            )

            # Không trùng ca hoặc làm liên tiếp.
            # Cần ít nhất 8 giờ nghỉ giữa hai ca.
            if (
                bat_dau < k + timedelta(hours=8)
                and d < ket_thuc + timedelta(hours=8)
            ):
                raise LoiQuanLyCaLam(
                    "Hai ca bị trùng hoặc liền nhau; "
                    "cần nghỉ ít nhất 8 giờ."
                )

        if so_ca_tuan >= 6:
            raise LoiQuanLyCaLam(
                "Nhân viên đã đủ 6 ca trong tuần."
            )

    def lay_lich_khoang(self, tu_ngay, den_ngay):
        if tu_ngay > den_ngay or (den_ngay - tu_ngay).days > 62:
            raise LoiQuanLyCaLam("Khoảng ngày không hợp lệ.")
        with SessionLocal() as session:
            self._quyen(session)
            dong = session.execute(text("""
                SELECT pc."Ngay", pc."MaNV", nv."HoTen", pc."MaCa",
                       pc."MaViTri", vt."TenViTri",
                       ca."GioBatDau", ca."GioKetThuc",
                       (pc."GioDangNhap" IS NOT NULL OR pc."GioDangXuat" IS NOT NULL OR pc."DuCa" IS TRUE) AS "DaChamCong"
                FROM "PHAN_CONG" pc
                JOIN "NHAN_VIEN" nv ON nv."MaNV" = pc."MaNV"
                JOIN "CA_LAM" ca ON ca."MaCa" = pc."MaCa"
                JOIN "VI_TRI" vt ON vt."MaViTri" = pc."MaViTri"
                WHERE pc."Ngay" BETWEEN :tu AND :den
                ORDER BY pc."Ngay", pc."MaCa", pc."MaViTri", pc."MaNV"
            """), {"tu": tu_ngay, "den": den_ngay}).mappings().all()
            return {"lich": [dict(x) for x in dong], "hien_tai": self._hien_tai(session)}

    @staticmethod
    def _khoa_phan_cong(session):
        session.execute(text("SELECT pg_advisory_xact_lock(48120518)"))

    @staticmethod
    def _kiem_tra_o_trong(session, ngay, ma_ca, ma_vi_tri, bo_qua=None):
        ds = session.execute(text("""
            SELECT "MaNV", "Ngay", "MaCa" FROM "PHAN_CONG"
            WHERE "Ngay" = :ngay AND "MaCa" = :ca AND "MaViTri" = :vt
        """), {"ngay": ngay, "ca": ma_ca, "vt": ma_vi_tri}).mappings().all()
        if any((x["MaNV"], x["Ngay"], x["MaCa"]) != bo_qua for x in ds):
            raise LoiQuanLyCaLam(f"{ngay:%d/%m/%Y}: vị trí này đã có người trực.")

    def luu_de_xuat(self, tuan, rows):
        """Luu toan bo ca nhap trong mot giao dich; khong sua lich cu."""
        rows = list(rows)
        if tuan.weekday() != 0 or not 1 <= len(rows) <= 168:
            raise LoiQuanLyCaLam("Lịch đề xuất không hợp lệ.")
        keys = [(x["Ngay"], x["MaCa"], x["MaViTri"]) for x in rows]
        if len(set(keys)) != len(keys) or any(
            not tuan <= x["Ngay"] <= tuan + timedelta(days=6) or not x["MaNV"]
            for x in rows
        ):
            raise LoiQuanLyCaLam("Lịch đề xuất có ca trùng hoặc ngoài tuần.")
        try:
            with SessionLocal.begin() as session:
                self._quyen(session)
                self._khoa_phan_cong(session)
                for nv in sorted({x["MaNV"] for x in rows}):
                    self._khoa_nhan_vien(session, nv)
                for x in sorted(rows, key=lambda x: (x["Ngay"], x["MaCa"], x["MaViTri"])):
                    d, c, vt, nv = x["Ngay"], x["MaCa"], x["MaViTri"], x["MaNV"]
                    self._kiem_tra_vi_tri(session, vt)
                    self._kiem_tra_o_trong(session, d, c, vt)
                    self._kiem_tra_lich(session, nv, c, d)
                    session.execute(text("""
                        INSERT INTO "PHAN_CONG" ("MaNV", "MaCa", "Ngay", "MaViTri")
                        VALUES (:nv, :ca, :ngay, :vt)
                    """), {"nv": nv, "ca": c, "ngay": d, "vt": vt})
            return len(rows)
        except IntegrityError as exc:
            raise LoiQuanLyCaLam("Lịch bị trùng hoặc không hợp lệ. Chưa lưu ca nào.") from exc

    def lay_lich_nhan_vien(self, ma_nv, tu_ngay, den_ngay):
        """Lich cua mot nhan vien, gom ca sat bien thang de kiem tra nghi."""
        if tu_ngay > den_ngay or (den_ngay - tu_ngay).days > 62:
            raise LoiQuanLyCaLam("Khoảng ngày không hợp lệ.")
        with SessionLocal() as session:
            self._quyen(session)
            dong = session.execute(text("""
                SELECT pc."Ngay", pc."MaCa", pc."MaViTri",
                       ca."GioBatDau", ca."GioKetThuc",
                       vt."TenViTri"
                FROM "PHAN_CONG" pc
                JOIN "CA_LAM" ca ON ca."MaCa" = pc."MaCa"
                JOIN "VI_TRI" vt ON vt."MaViTri" = pc."MaViTri"
                WHERE pc."MaNV" = :nv
                  AND pc."Ngay" BETWEEN :tu AND :den
                ORDER BY pc."Ngay", ca."GioBatDau"
            """), {"nv": ma_nv, "tu": tu_ngay, "den": den_ngay}).mappings().all()
            hien_tai = self._hien_tai(session)
        return {"lich": [dict(x) for x in dong], "hien_tai": hien_tai}

    def them_nhieu(self, ma_nv, ma_vi_tri, cac_ca):
        """Luu ca loat hoac rollback toan bo neu co bat ky ca nao sai."""
        cac_ca = list(cac_ca)
        if not cac_ca or len(cac_ca) > 31:
            raise LoiQuanLyCaLam("Chọn từ 1 đến 31 ca mỗi lần.")
        if len({ngay for ngay, _ in cac_ca}) != len(cac_ca):
            raise LoiQuanLyCaLam("Chỉ được phân công một ca mỗi ngày.")
        try:
            with SessionLocal.begin() as session:
                self._quyen(session)
                self._khoa_phan_cong(session)
                self._khoa_nhan_vien(session, ma_nv)
                self._kiem_tra_vi_tri(session, ma_vi_tri)
                for ngay, ma_ca in sorted(cac_ca):
                    self._kiem_tra_o_trong(session, ngay, ma_ca, ma_vi_tri)
                    try:
                        self._kiem_tra_lich(session, ma_nv, ma_ca, ngay)
                    except LoiQuanLyCaLam as exc:
                        raise LoiQuanLyCaLam(
                            f"{ngay:%d/%m/%Y}: {exc}"
                        ) from exc
                    session.execute(text("""
                        INSERT INTO "PHAN_CONG" (
                            "MaNV", "MaCa", "Ngay", "MaViTri"
                        ) VALUES (:nv, :ca, :ngay, :vt)
                    """), {
                        "nv": ma_nv, "ca": ma_ca,
                        "ngay": ngay, "vt": ma_vi_tri,
                    })
            return len(cac_ca)
        except IntegrityError as exc:
            raise LoiQuanLyCaLam(
                "Phân công bị trùng hoặc không hợp lệ. Chưa lưu ca nào."
            ) from exc

    # ==========================================
    # THÊM PHÂN CÔNG
    # ==========================================
    def them(
        self,
        ma_nv,
        ma_ca,
        ngay,
        ma_vi_tri,
    ):
        try:
            with SessionLocal.begin() as session:
                self._quyen(session)
                self._khoa_phan_cong(session)

                self._khoa_nhan_vien(
                    session, ma_nv
                )

                self._kiem_tra_vi_tri(
                    session, ma_vi_tri
                )

                self._kiem_tra_o_trong(session, ngay, ma_ca, ma_vi_tri)
                self._kiem_tra_lich(
                    session,
                    ma_nv,
                    ma_ca,
                    ngay,
                )

                session.execute(text("""
                    INSERT INTO "PHAN_CONG" (
                        "MaNV",
                        "MaCa",
                        "Ngay",
                        "MaViTri"
                    )
                    VALUES (
                        :nv,
                        :ca,
                        :ngay,
                        :vt
                    )
                """), {
                    "nv": ma_nv,
                    "ca": ma_ca,
                    "ngay": ngay,
                    "vt": ma_vi_tri,
                })

        except IntegrityError as exc:
            raise LoiQuanLyCaLam(
                "Phân công bị trùng hoặc không hợp lệ."
            ) from exc

    # ==========================================
    # SỬA PHÂN CÔNG
    # ==========================================
    def doi_nhan_vien(self, ma_nv_cu, ma_nv_moi, ngay, ma_ca, ma_vi_tri):
        """Thay nguoi truc trong cung o ca; mot giao dich, khong mat lich cu neu loi."""
        if not ma_nv_moi or ma_nv_cu == ma_nv_moi:
            raise LoiQuanLyCaLam("Hãy chọn nhân viên thay thế khác.")
        try:
            with SessionLocal.begin() as session:
                self._quyen(session)
                self._khoa_phan_cong(session)
                for nv in sorted({ma_nv_cu, ma_nv_moi}):
                    self._khoa_nhan_vien(session, nv, yeu_cau_dang_lam=(nv == ma_nv_moi))
                cu = session.execute(text("""
                    SELECT "MaViTri" FROM "PHAN_CONG"
                    WHERE "MaNV" = :nv AND "Ngay" = :ngay AND "MaCa" = :ca
                    FOR UPDATE
                """), {"nv": ma_nv_cu, "ngay": ngay, "ca": ma_ca}).scalar_one_or_none()
                if cu != ma_vi_tri:
                    raise LoiQuanLyCaLam("Phân công đã thay đổi. Hãy làm mới lịch.")
                ca = self._lay_ca(session, ma_ca)
                if self._thoi_diem(ngay, ca)[0] <= self._hien_tai(session):
                    raise LoiQuanLyCaLam("Không đổi nhân viên của ca đã bắt đầu.")
                if self._co_cham_cong(session, ma_nv_cu, ma_ca, ngay):
                    raise LoiQuanLyCaLam("Ca đã có chấm công, không được đổi.")
                self._kiem_tra_vi_tri(session, ma_vi_tri)
                self._kiem_tra_o_trong(session, ngay, ma_ca, ma_vi_tri, (ma_nv_cu, ngay, ma_ca))
                self._kiem_tra_lich(session, ma_nv_moi, ma_ca, ngay)
                kq = session.execute(text("""
                    UPDATE "PHAN_CONG" SET "MaNV" = :moi
                    WHERE "MaNV" = :cu AND "Ngay" = :ngay AND "MaCa" = :ca
                      AND "MaViTri" = :vt
                """), {"moi": ma_nv_moi, "cu": ma_nv_cu, "ngay": ngay, "ca": ma_ca, "vt": ma_vi_tri})
                if kq.rowcount != 1:
                    raise LoiQuanLyCaLam("Phân công đã thay đổi. Chưa đổi nhân viên.")
        except IntegrityError as exc:
            raise LoiQuanLyCaLam("Không thể đổi nhân viên. Phân công cũ được giữ nguyên.") from exc

    def sua(
        self,
        ma_nv,
        ca_cu,
        ngay_cu,
        ca_moi,
        ngay_moi,
        vt_moi,
    ):
        try:
            with SessionLocal.begin() as session:
                self._quyen(session)
                self._khoa_phan_cong(session)

                self._khoa_nhan_vien(
                    session, ma_nv
                )

                cu = session.execute(text("""
                    SELECT "MaViTri"
                    FROM "PHAN_CONG"
                    WHERE "MaNV" = :nv
                      AND "MaCa" = :ca
                      AND "Ngay" = :ngay
                    FOR UPDATE
                """), {
                    "nv": ma_nv,
                    "ca": ca_cu,
                    "ngay": ngay_cu,
                }).first()

                if not cu:
                    raise LoiQuanLyCaLam(
                        "Phân công đã bị xóa "
                        "hoặc thay đổi."
                    )

                if self._co_cham_cong(
                    session,
                    ma_nv,
                    ca_cu,
                    ngay_cu,
                ):
                    raise LoiQuanLyCaLam(
                        "Ca đã có chấm công, "
                        "không được sửa."
                    )

                ca = self._lay_ca(
                    session, ca_cu
                )

                if (
                    self._thoi_diem(
                        ngay_cu, ca
                    )[0] <= self._hien_tai(session)
                ):
                    raise LoiQuanLyCaLam(
                        "Không sửa ca đã bắt đầu."
                    )

                self._kiem_tra_vi_tri(
                    session, vt_moi
                )

                self._kiem_tra_o_trong(session, ngay_moi, ca_moi, vt_moi, (ma_nv, ngay_cu, ca_cu))
                self._kiem_tra_lich(
                    session,
                    ma_nv,
                    ca_moi,
                    ngay_moi,
                    bo_qua=(ngay_cu, ca_cu),
                )

                session.execute(text("""
                    UPDATE "PHAN_CONG"
                    SET
                        "MaCa" = :ca_moi,
                        "Ngay" = :ngay_moi,
                        "MaViTri" = :vt
                    WHERE "MaNV" = :nv
                      AND "MaCa" = :ca_cu
                      AND "Ngay" = :ngay_cu
                """), {
                    "nv": ma_nv,
                    "ca_cu": ca_cu,
                    "ngay_cu": ngay_cu,
                    "ca_moi": ca_moi,
                    "ngay_moi": ngay_moi,
                    "vt": vt_moi,
                })

        except IntegrityError as exc:
            raise LoiQuanLyCaLam(
                "Không thể sửa: lịch mới bị trùng."
            ) from exc

    # ==========================================
    # XÓA PHÂN CÔNG
    # ==========================================
    def xoa(
        self,
        ma_nv,
        ma_ca,
        ngay,
        ma_vi_tri=None,
    ):
        with SessionLocal.begin() as session:
            self._quyen(session)
            self._khoa_phan_cong(session)

            self._khoa_nhan_vien(
                session,
                ma_nv,
                yeu_cau_dang_lam=False,
            )

            cu = session.execute(text("""
                SELECT "MaViTri" FROM "PHAN_CONG"
                WHERE "MaNV" = :nv AND "MaCa" = :ca AND "Ngay" = :ngay
                FOR UPDATE
            """), {"nv": ma_nv, "ca": ma_ca, "ngay": ngay}).scalar_one_or_none()
            if cu is None or (ma_vi_tri is not None and cu != ma_vi_tri):
                raise LoiQuanLyCaLam("Phân công đã thay đổi. Hãy làm mới lịch.")

            ca = self._lay_ca(
                session, ma_ca
            )

            if (
                self._thoi_diem(
                    ngay, ca
                )[0] <= self._hien_tai(session)
            ):
                raise LoiQuanLyCaLam(
                    "Không xóa phân công "
                    "đã bắt đầu."
                )

            if self._co_cham_cong(
                session,
                ma_nv,
                ma_ca,
                ngay,
            ):
                raise LoiQuanLyCaLam(
                    "Đã có chấm công, "
                    "không được xóa."
                )

            ket_qua = session.execute(text("""
                DELETE FROM "PHAN_CONG"
                WHERE "MaNV" = :nv
                  AND "MaCa" = :ca
                  AND "Ngay" = :ngay
            """), {
                "nv": ma_nv,
                "ca": ma_ca,
                "ngay": ngay,
            })

            if ket_qua.rowcount != 1:
                raise LoiQuanLyCaLam(
                    "Phân công không còn tồn tại."
                )
