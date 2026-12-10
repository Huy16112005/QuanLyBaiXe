"""Nghiệp vụ hồ sơ nhân viên và tài khoản đăng nhập."""

import re
import secrets
import string
import uuid
from datetime import date

import bcrypt
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database.ket_noi import SessionLocal
from app.services.xac_thuc import kiem_tra_mat_khau_moi


class LoiQuanLyNhanVien(Exception):
    """Lỗi nghiệp vụ hiển thị cho người dùng."""


class QuanLyNhanVienService:
    def __init__(self, nguoi_dung):
        self.nguoi_dung = nguoi_dung or {}

    def _kiem_tra_quyen(self, session):
        if self.nguoi_dung.get("VaiTro") != "QuanLy":
            raise LoiQuanLyNhanVien(
                "Chỉ quản lý được sử dụng chức năng này."
            )

        hop_le = session.execute(
            text("""
                SELECT 1
                FROM "TAI_KHOAN" tk
                JOIN "NHAN_VIEN" nv
                    ON nv."MaNV" = tk."MaNV"
                WHERE tk."MaTK" = :ma_tk
                  AND tk."MaNV" = :ma_nv
                  AND tk."VaiTro" = 'QuanLy'
                  AND tk."TrangThai" = 'HoatDong'
                  AND nv."TrangThaiLamViec" = 'DangLam'
            """),
            {
                "ma_tk": self.nguoi_dung.get("MaTK"),
                "ma_nv": self.nguoi_dung.get("MaNV"),
            },
        ).first()

        if not hop_le:
            raise LoiQuanLyNhanVien(
                "Phiên quản lý không hợp lệ."
            )

    @staticmethod
    def _chuan_hoa(du_lieu):
        def chuoi(khoa):
            return str(du_lieu.get(khoa) or "").strip()

        dl = {
            "HoTen": chuoi("HoTen"),
            "SDT": chuoi("SDT"),
            "CCCD": chuoi("CCCD"),
            "Email": chuoi("Email").lower(),
            "NgaySinh": du_lieu.get("NgaySinh"),
            "NgayVaoLam": du_lieu.get("NgayVaoLam"),
            "TrangThaiLamViec": (
                chuoi("TrangThaiLamViec") or "DangLam"
            ),
        }

        if not dl["HoTen"]:
            raise LoiQuanLyNhanVien(
                "Vui lòng nhập họ tên."
            )

        if not re.fullmatch(r"0[0-9]{9}", dl["SDT"]):
            raise LoiQuanLyNhanVien(
                "Số điện thoại phải có đúng 10 số "
                "và bắt đầu bằng 0."
            )

        if not re.fullmatch(r"[0-9]{12}", dl["CCCD"]):
            raise LoiQuanLyNhanVien(
                "CCCD phải có đúng 12 chữ số."
            )

        if not re.fullmatch(
            r"[^\s@]+@[^\s@]+\.[^\s@]+",
            dl["Email"],
        ):
            raise LoiQuanLyNhanVien(
                "Vui lòng nhập email hợp lệ."
            )

        if (
            not isinstance(dl["NgaySinh"], date)
            or dl["NgaySinh"] >= date.today()
        ):
            raise LoiQuanLyNhanVien(
                "Vui lòng nhập ngày sinh hợp lệ."
            )

        if not isinstance(dl["NgayVaoLam"], date):
            raise LoiQuanLyNhanVien(
                "Ngày vào làm không hợp lệ."
            )

        if dl["NgayVaoLam"] < dl["NgaySinh"]:
            raise LoiQuanLyNhanVien(
                "Ngày vào làm không thể trước ngày sinh."
            )

        if dl["TrangThaiLamViec"] not in (
            "DangLam",
            "TamNghi",
            "NghiViec",
        ):
            raise LoiQuanLyNhanVien(
                "Trạng thái làm việc không hợp lệ."
            )

        return dl

    @staticmethod
    def _kiem_tra_trung(
        session,
        dl,
        ma_bo_qua=None,
    ):
        trung = session.execute(
            text("""
                SELECT "MaNV"
                FROM "NHAN_VIEN"
                WHERE "MaNV" <> :bo_qua
                  AND (
                      "SDT" = :sdt
                      OR "CCCD" = :cccd
                      OR LOWER("Email") = :email
                  )
                LIMIT 1
            """),
            {
                "bo_qua": ma_bo_qua or "",
                "sdt": dl["SDT"],
                "cccd": dl["CCCD"],
                "email": dl["Email"],
            },
        ).first()

        if trung:
            raise LoiQuanLyNhanVien(
                "Số điện thoại, CCCD hoặc email "
                "đã được nhân viên khác sử dụng."
            )

    @staticmethod
    def _khoa_tao_ma(session):
        # Tránh hai máy cùng tạo trùng mã.
        session.execute(
            text("SELECT pg_advisory_xact_lock(48120517)")
        )

    @staticmethod
    def _ma_nv_tiep_theo(session):
        so = session.execute(
            text("""
                SELECT COALESCE(
                    MAX(
                        SUBSTRING("MaNV" FROM 3)::INTEGER
                    ),
                    0
                )
                FROM "NHAN_VIEN"
                WHERE "MaNV" ~ '^NV[0-9]+$'
            """)
        ).scalar_one()

        return f"NV{so + 1:03d}"

    @staticmethod
    def _ma_tk_tiep_theo(session):
        cot = session.execute(
            text("""
                SELECT
                    data_type,
                    column_default,
                    is_identity
                FROM information_schema.columns
                WHERE table_schema =
                    ANY(current_schemas(false))
                  AND table_name = 'TAI_KHOAN'
                  AND column_name = 'MaTK'
                LIMIT 1
            """)
        ).mappings().first()

        if not cot:
            raise LoiQuanLyNhanVien(
                "Không xác định được cột "
                "TAI_KHOAN.MaTK."
            )

        mac_dinh = cot["column_default"] or ""

        if (
            cot["is_identity"] == "YES"
            or mac_dinh.startswith("nextval(")
        ):
            return None

        if cot["data_type"] in (
            "smallint",
            "integer",
            "bigint",
        ):
            return session.execute(
                text("""
                    SELECT COALESCE(
                        MAX("MaTK"), 0
                    ) + 1
                    FROM "TAI_KHOAN"
                """)
            ).scalar_one()

        if cot["data_type"] == "uuid":
            return uuid.uuid4()

        cac_ma = [
            str(x).strip()
            for x in session.execute(
                text("""
                    SELECT "MaTK"
                    FROM "TAI_KHOAN"
                    WHERE "MaTK" IS NOT NULL
                """)
            ).scalars().all()
        ]

        mau = next(
            (
                re.fullmatch(r"(.*?)(\d+)", x)
                for x in sorted(cac_ma)
                if re.fullmatch(r"(.*?)(\d+)", x)
            ),
            None,
        )

        tien_to = mau.group(1) if mau else "TK"
        do_dai = len(mau.group(2)) if mau else 3

        so_max = max(
            (
                int(k.group(1))
                for x in cac_ma
                if (
                    k := re.fullmatch(
                        re.escape(tien_to) + r"(\d+)",
                        x,
                    )
                )
            ),
            default=0,
        )

        return (
            f"{tien_to}"
            f"{so_max + 1:0{do_dai}d}"
        )

    @staticmethod
    def _sinh_mat_khau():
        """Tạo mật khẩu ngẫu nhiên 16 ký tự."""

        ky_tu = [
            secrets.choice(
                string.ascii_uppercase
            ),
            secrets.choice(
                string.ascii_lowercase
            ),
            secrets.choice(
                string.digits
            ),
        ]

        bo_ky_tu = (
            string.ascii_letters
            + string.digits
        )

        ky_tu.extend(
            secrets.choice(bo_ky_tu)
            for _ in range(13)
        )

        secrets.SystemRandom().shuffle(
            ky_tu
        )

        return "".join(ky_tu)

    @staticmethod
    def _bam_mat_khau(mat_khau):
        return bcrypt.hashpw(
            mat_khau.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8")

    def _tao_tai_khoan(
        self,
        session,
        ma_nv,
        mat_khau,
    ):
        da_co = session.execute(
            text("""
                SELECT 1
                FROM "TAI_KHOAN"
                WHERE "MaNV" = :ma
            """),
            {"ma": ma_nv},
        ).first()

        if da_co:
            raise LoiQuanLyNhanVien(
                "Nhân viên đã có tài khoản."
            )

        ten = ma_nv.lower()

        trung_ten = session.execute(
            text("""
                SELECT 1
                FROM "TAI_KHOAN"
                WHERE LOWER("TenDangNhap") = :ten
            """),
            {"ten": ten},
        ).first()

        if trung_ten:
            raise LoiQuanLyNhanVien(
                f"Tên đăng nhập {ten} đã tồn tại."
            )

        ma_tk = self._ma_tk_tiep_theo(session)

        tham_so = {
            "ma": ma_nv,
            "ten": ten,
            "hash": self._bam_mat_khau(
                mat_khau
            ),
        }

        if ma_tk is None:
            session.execute(
                text("""
                    INSERT INTO "TAI_KHOAN" (
                        "MaNV",
                        "TenDangNhap",
                        "MatKhauMaHoa",
                        "VaiTro",
                        "TrangThai"
                    )
                    VALUES (
                        :ma,
                        :ten,
                        :hash,
                        'NhanVien',
                        'HoatDong'
                    )
                """),
                tham_so,
            )

        else:
            session.execute(
                text("""
                    INSERT INTO "TAI_KHOAN" (
                        "MaTK",
                        "MaNV",
                        "TenDangNhap",
                        "MatKhauMaHoa",
                        "VaiTro",
                        "TrangThai"
                    )
                    VALUES (
                        :ma_tk,
                        :ma,
                        :ten,
                        :hash,
                        'NhanVien',
                        'HoatDong'
                    )
                """),
                {
                    **tham_so,
                    "ma_tk": ma_tk,
                },
            )

        return ten

    def du_kien_ten_dang_nhap(self):
        with SessionLocal() as session:
            self._kiem_tra_quyen(session)

            return self._ma_nv_tiep_theo(
                session
            ).lower()

    def lay_danh_sach_nhan_vien(
        self,
        tu_khoa="",
    ):
        tu_khoa = (tu_khoa or "").strip()

        with SessionLocal() as session:
            self._kiem_tra_quyen(session)

            dong = session.execute(
                text("""
                    SELECT
                        nv."MaNV",
                        nv."HoTen",
                        nv."ChucVu",
                        COALESCE(
                            nv."SDT", ''
                        ) AS "SDT",
                        nv."NgayVaoLam",
                        nv."TrangThaiLamViec",
                        COALESCE(
                            nv."CCCD", ''
                        ) AS "CCCD",
                        nv."NgaySinh",
                        COALESCE(
                            nv."Email", ''
                        ) AS "Email",
                        COALESCE(
                            tk."TenDangNhap", ''
                        ) AS "TenDangNhap",
                        COALESCE(
                            tk."VaiTro", ''
                        ) AS "VaiTro",
                        COALESCE(
                            tk."TrangThai", ''
                        ) AS "TrangThaiTaiKhoan"
                    FROM "NHAN_VIEN" nv
                    LEFT JOIN LATERAL (
                        SELECT
                            "TenDangNhap",
                            "VaiTro",
                            "TrangThai"
                        FROM "TAI_KHOAN"
                        WHERE "MaNV" = nv."MaNV"
                        ORDER BY "MaTK"
                        LIMIT 1
                    ) tk ON TRUE
                    WHERE :tu_khoa = ''
                       OR nv."MaNV" ILIKE :mau
                       OR nv."HoTen" ILIKE :mau
                       OR COALESCE(
                           nv."SDT", ''
                       ) ILIKE :mau
                       OR COALESCE(
                           tk."TenDangNhap", ''
                       ) ILIKE :mau
                    ORDER BY nv."MaNV"
                """),
                {
                    "tu_khoa": tu_khoa,
                    "mau": f"%{tu_khoa}%",
                },
            ).mappings().all()

            return [
                dict(x) for x in dong
            ]

    def dem_nhan_vien(self):
        with SessionLocal() as session:
            self._kiem_tra_quyen(session)

            return session.execute(
                text("""
                    SELECT COUNT(*)
                    FROM "NHAN_VIEN"
                """)
            ).scalar_one()

    def them_nhan_vien(self, du_lieu):
        dl = self._chuan_hoa(du_lieu)
        mat_khau = self._sinh_mat_khau()

        try:
            with SessionLocal.begin() as session:
                self._kiem_tra_quyen(session)
                self._khoa_tao_ma(session)
                self._kiem_tra_trung(
                    session, dl
                )

                ma_nv = self._ma_nv_tiep_theo(
                    session
                )

                session.execute(
                    text("""
                        INSERT INTO "NHAN_VIEN" (
                            "MaNV",
                            "HoTen",
                            "ChucVu",
                            "SDT",
                            "NgayVaoLam",
                            "TrangThaiLamViec",
                            "CCCD",
                            "NgaySinh",
                            "Email"
                        )
                        VALUES (
                            :ma,
                            :ho_ten,
                            'Nhân viên',
                            :sdt,
                            :ngay_vao,
                            'DangLam',
                            :cccd,
                            :ngay_sinh,
                            :email
                        )
                    """),
                    {
                        "ma": ma_nv,
                        "ho_ten": dl["HoTen"],
                        "sdt": dl["SDT"],
                        "ngay_vao": dl["NgayVaoLam"],
                        "cccd": dl["CCCD"],
                        "ngay_sinh": dl["NgaySinh"],
                        "email": dl["Email"],
                    },
                )

                ten = self._tao_tai_khoan(
                    session,
                    ma_nv,
                    mat_khau,
                )

            return {
                "MaNV": ma_nv,
                "TenDangNhap": ten,
                "MatKhauBanDau": mat_khau,
            }

        except IntegrityError as exc:
            raise LoiQuanLyNhanVien(
                "Không thể thêm nhân viên: "
                "dữ liệu trùng hoặc vi phạm "
                "ràng buộc cơ sở dữ liệu."
            ) from exc

    def cap_tai_khoan(self, ma_nv):
        """Cấp tài khoản cho nhân viên đã có hồ sơ."""

        mat_khau = self._sinh_mat_khau()

        try:
            with SessionLocal.begin() as session:
                self._kiem_tra_quyen(session)
                self._khoa_tao_ma(session)

                nv = session.execute(
                    text("""
                        SELECT
                            "ChucVu",
                            "TrangThaiLamViec"
                        FROM "NHAN_VIEN"
                        WHERE "MaNV" = :ma
                        FOR UPDATE
                    """),
                    {"ma": ma_nv},
                ).mappings().first()

                if not nv:
                    raise LoiQuanLyNhanVien(
                        "Nhân viên không tồn tại."
                    )

                if nv["ChucVu"] == "Quản lý":
                    raise LoiQuanLyNhanVien(
                        "Không cấp tài khoản "
                        "nhân viên cho quản lý."
                    )

                if (
                    nv["TrangThaiLamViec"]
                    != "DangLam"
                ):
                    raise LoiQuanLyNhanVien(
                        "Chỉ cấp tài khoản cho "
                        "nhân viên đang làm."
                    )

                ten = self._tao_tai_khoan(
                    session,
                    ma_nv,
                    mat_khau,
                )

            return {
                "MaNV": ma_nv,
                "TenDangNhap": ten,
                "MatKhauBanDau": mat_khau,
            }

        except IntegrityError as exc:
            raise LoiQuanLyNhanVien(
                "Không thể cấp tài khoản "
                "do ràng buộc cơ sở dữ liệu."
            ) from exc

    def dat_lai_mat_khau(self, ma_nv, mat_khau_moi=None):
        """
        Quản lý cấp mật khẩu mới cho nhân viên.

        Sau khi transaction commit thành công,
        mật khẩu cũ không thể đăng nhập lại.
        """
        if mat_khau_moi is None:
            mat_khau_moi = self._sinh_mat_khau()
        kiem_tra_mat_khau_moi(mat_khau_moi)

        with SessionLocal.begin() as session:
            self._kiem_tra_quyen(session)

            nv = session.execute(
                text("""
                    SELECT
                        "ChucVu",
                        "TrangThaiLamViec"
                    FROM "NHAN_VIEN"
                    WHERE "MaNV" = :ma
                    FOR UPDATE
                """),
                {"ma": ma_nv},
            ).mappings().first()

            if not nv:
                raise LoiQuanLyNhanVien(
                    "Không tìm thấy nhân viên."
                )

            if nv["ChucVu"] == "Quản lý":
                raise LoiQuanLyNhanVien(
                    "Không đặt lại mật khẩu quản lý "
                    "từ trang nhân viên."
                )

            if (
                nv["TrangThaiLamViec"]
                != "DangLam"
            ):
                raise LoiQuanLyNhanVien(
                    "Chỉ đặt lại mật khẩu cho "
                    "nhân viên đang làm."
                )

            tai_khoan = session.execute(
                text("""
                    SELECT
                        "MaTK",
                        "TenDangNhap",
                        "VaiTro"
                    FROM "TAI_KHOAN"
                    WHERE "MaNV" = :ma
                    FOR UPDATE
                """),
                {"ma": ma_nv},
            ).mappings().first()

            if not tai_khoan:
                raise LoiQuanLyNhanVien(
                    "Nhân viên chưa có tài khoản. "
                    "Hãy dùng Cấp tài khoản."
                )

            if tai_khoan["VaiTro"] != "NhanVien":
                raise LoiQuanLyNhanVien(
                    "Không thể đặt lại mật khẩu "
                    "của tài khoản quản lý."
                )

            session.execute(
                text("""
                    UPDATE "TAI_KHOAN"
                    SET "MatKhauMaHoa" = :hash
                    WHERE "MaTK" = :ma_tk
                      AND "VaiTro" = 'NhanVien'
                """),
                {
                    "hash": self._bam_mat_khau(
                        mat_khau_moi
                    ),
                    "ma_tk": tai_khoan["MaTK"],
                },
            )

            ten = tai_khoan["TenDangNhap"]

        return {
            "MaNV": ma_nv,
            "TenDangNhap": ten,
            "MatKhauBanDau": mat_khau_moi,
        }

    def cap_nhat_nhan_vien(
        self,
        ma_nv,
        du_lieu,
    ):
        dl = self._chuan_hoa(du_lieu)

        try:
            with SessionLocal.begin() as session:
                self._kiem_tra_quyen(session)

                nv = session.execute(
                    text("""
                        SELECT "ChucVu"
                        FROM "NHAN_VIEN"
                        WHERE "MaNV" = :ma
                        FOR UPDATE
                    """),
                    {"ma": ma_nv},
                ).mappings().first()

                if not nv:
                    raise LoiQuanLyNhanVien(
                        "Nhân viên không tồn tại."
                    )

                if (
                    nv["ChucVu"] == "Quản lý"
                    and dl["TrangThaiLamViec"]
                    != "DangLam"
                ):
                    raise LoiQuanLyNhanVien(
                        "Không được ngừng quyền "
                        "truy cập quản lý tại đây."
                    )

                self._kiem_tra_trung(
                    session, dl, ma_nv
                )

                session.execute(
                    text("""
                        UPDATE "NHAN_VIEN"
                        SET
                            "HoTen" = :ho_ten,
                            "SDT" = :sdt,
                            "CCCD" = :cccd,
                            "Email" = :email,
                            "NgaySinh" = :ngay_sinh,
                            "NgayVaoLam" = :ngay_vao,
                            "TrangThaiLamViec" =
                                :trang_thai
                        WHERE "MaNV" = :ma
                    """),
                    {
                        "ma": ma_nv,
                        "ho_ten": dl["HoTen"],
                        "sdt": dl["SDT"],
                        "cccd": dl["CCCD"],
                        "email": dl["Email"],
                        "ngay_sinh": dl["NgaySinh"],
                        "ngay_vao": dl["NgayVaoLam"],
                        "trang_thai": dl[
                            "TrangThaiLamViec"
                        ],
                    },
                )

        except IntegrityError as exc:
            raise LoiQuanLyNhanVien(
                "Không cập nhật được: "
                "dữ liệu trùng hoặc vi phạm "
                "ràng buộc cơ sở dữ liệu."
            ) from exc

    def cap_nhat_trang_thai(
        self,
        ma_nv,
        trang_thai_moi,
    ):
        if trang_thai_moi not in (
            "DangLam",
            "TamNghi",
            "NghiViec",
        ):
            raise LoiQuanLyNhanVien(
                "Trạng thái không hợp lệ."
            )

        with SessionLocal.begin() as session:
            self._kiem_tra_quyen(session)

            nv = session.execute(
                text("""
                    SELECT "ChucVu"
                    FROM "NHAN_VIEN"
                    WHERE "MaNV" = :ma
                    FOR UPDATE
                """),
                {"ma": ma_nv},
            ).mappings().first()

            if not nv:
                raise LoiQuanLyNhanVien(
                    "Nhân viên không tồn tại."
                )

            if nv["ChucVu"] == "Quản lý":
                raise LoiQuanLyNhanVien(
                    "Không được đổi trạng thái "
                    "người quản lý tại đây."
                )

            session.execute(
                text("""
                    UPDATE "NHAN_VIEN"
                    SET "TrangThaiLamViec" = :tt
                    WHERE "MaNV" = :ma
                """),
                {
                    "ma": ma_nv,
                    "tt": trang_thai_moi,
                },
            )