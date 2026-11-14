
"""Nghiệp vụ mất thẻ RFID tại phòng quản lý và hỗ trợ khách hàng."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from shutil import copyfile
from uuid import uuid4

from sqlalchemy import text

from app.database.ket_noi import SessionLocal


GOC_DU_AN = Path(__file__).resolve().parents[2]
THU_MUC_HO_SO = GOC_DU_AN / "data" / "bien_ban_mat_the"
KICH_THUOC_TOI_DA = 15 * 1024 * 1024


class LoiMatThe(Exception):
    """Lỗi nghiệp vụ xử lý mất thẻ."""


class MatTheService:

    @staticmethod
    def _chuan_hoa_bien_so(bien_so):
        return "".join(
            c for c in bien_so.upper()
            if c.isascii() and c.isalnum()
        )

    @staticmethod
    def _kiem_tra_quan_ly(session, nguoi_dung):
        if (
            not nguoi_dung
            or not nguoi_dung.get("MaNV")
            or not nguoi_dung.get("MaTK")
        ):
            raise LoiMatThe(
                "Bạn cần đăng nhập bằng tài khoản quản lý."
            )

        tai_khoan = session.execute(text("""
            SELECT nv."MaNV", nv."HoTen"
            FROM "TAI_KHOAN" tk
            JOIN "NHAN_VIEN" nv
                ON nv."MaNV" = tk."MaNV"
            WHERE tk."MaTK" = :ma_tk
              AND tk."MaNV" = :ma_nv
              AND tk."VaiTro" = 'QuanLy'
              AND tk."TrangThai" = 'HoatDong'
              AND nv."TrangThaiLamViec" = 'DangLam'
        """), {
            "ma_tk": nguoi_dung["MaTK"],
            "ma_nv": nguoi_dung["MaNV"],
        }).mappings().first()

        if not tai_khoan:
            raise LoiMatThe(
                "Tài khoản không có quyền xử lý mất thẻ."
            )

        return dict(tai_khoan)

    @staticmethod
    def _doc_luot(session, ma_luot, khoa=False):
        sql = """
            SELECT
                lg."MaLuot",
                lg."MaThe",
                lg."BienSoVao",
                lg."MaLoai",
                lg."GioVao",
                lg."GioRa",
                lg."TrangThai",
                lx."TenLoai",
                th."TrangThai" AS "TrangThaiThe",
                bb."MaBBMT" AS "MaBBMTCu"
            FROM "LUOT_GUI" lg
            JOIN "LOAI_XE" lx
                ON lx."MaLoai" = lg."MaLoai"
            JOIN "THE_RFID" th
                ON th."MaThe" = lg."MaThe"
            LEFT JOIN "BIEN_BAN_MAT_THE" bb
                ON bb."MaLuot" = lg."MaLuot"
            WHERE lg."MaLuot" = :ma_luot
        """

        if khoa:
            sql += ' FOR UPDATE OF lg, th'

        luot = session.execute(
            text(sql),
            {"ma_luot": ma_luot}
        ).mappings().first()

        if not luot:
            raise LoiMatThe(
                "Không tìm thấy lượt gửi xe."
            )

        return dict(luot)

    @staticmethod
    def _kiem_tra_luot_duoc_xu_ly(luot):
        if (
            luot["TrangThai"] != "DangGui"
            or luot["GioRa"] is not None
        ):
            raise LoiMatThe(
                "Xe đã ra khỏi bãi, không thể lập biên bản mất thẻ."
            )

        if luot["MaBBMTCu"]:
            raise LoiMatThe(
                "Lượt gửi này đã có biên bản mất thẻ."
            )

        if luot["TrangThaiThe"] != "DangSuDung":
            raise LoiMatThe(
                "Thẻ RFID không ở trạng thái đang sử dụng."
            )

    @staticmethod
    def _phi_mat_the(session, ma_loai, ngay):
        gia = session.execute(text("""
            SELECT DISTINCT bg."PhiMatThe"
            FROM "BANG_GIA" bg
            WHERE bg."MaLoai" = :ma_loai
              AND bg."NgayApDung" = (
                  SELECT MAX(x."NgayApDung")
                  FROM "BANG_GIA" x
                  WHERE x."MaLoai" = :ma_loai
                    AND x."NgayApDung" <= :ngay
              )
        """), {
            "ma_loai": ma_loai,
            "ngay": ngay,
        }).scalars().all()

        if not gia:
            raise LoiMatThe(
                "Chưa thiết lập phí mất thẻ trong bảng giá."
            )

        if len(gia) != 1:
            raise LoiMatThe(
                "Phí mất thẻ trong bảng giá không thống nhất."
            )

        phi = Decimal(str(gia[0]))

        if not phi.is_finite() or phi < 0:
            raise LoiMatThe(
                "Phí mất thẻ không hợp lệ."
            )

        return phi

    def tra_cuu(self, nguoi_dung, bien_so):
        bien_so = self._chuan_hoa_bien_so(
            bien_so.strip()
        )

        if not bien_so:
            raise LoiMatThe(
                "Vui lòng nhập biển số cần tra cứu."
            )

        with SessionLocal() as session:
            self._kiem_tra_quan_ly(
                session, nguoi_dung
            )

            ket_qua = session.execute(text("""
                SELECT
                    lg."MaLuot",
                    lg."BienSoVao",
                    lx."TenLoai",
                    lg."GioVao",
                    lg."GioRa",
                    lg."TrangThai",
                    th."TrangThai" AS "TrangThaiThe",
                    bb."MaBBMT"
                FROM "LUOT_GUI" lg
                JOIN "LOAI_XE" lx
                    ON lx."MaLoai" = lg."MaLoai"
                JOIN "THE_RFID" th
                    ON th."MaThe" = lg."MaThe"
                LEFT JOIN "BIEN_BAN_MAT_THE" bb
                    ON bb."MaLuot" = lg."MaLuot"
                WHERE regexp_replace(
                    upper(lg."BienSoVao"),
                    '[^0-9A-Z]',
                    '',
                    'g'
                ) = :bien_so
                ORDER BY
                    CASE
                        WHEN lg."TrangThai" = 'DangGui'
                        THEN 0 ELSE 1
                    END,
                    lg."GioVao" DESC
                LIMIT 30
            """), {
                "bien_so": bien_so,
            }).mappings().all()

            return [dict(x) for x in ket_qua]

    # ============================================
    # TẠO MÃ BIÊN BẢN TỪ MÃ LƯỢT GỬI
    # ============================================

    @staticmethod
    def _ma_bien_ban_tu_luot(ma_luot):
        """
        Chuyển mã lượt gửi sang mã biên bản mất thẻ.

        Ví dụ:
            LG622C7DBF4517453EBE
            -> MT622C7DBF4517453EBE

        Không sử dụng sequence PostgreSQL.
        """

        if (
            not isinstance(ma_luot, str)
            or not ma_luot.startswith("LG")
        ):
            raise LoiMatThe(
                "Mã lượt gửi không có tiền tố LG như dự kiến."
            )

        if not (3 <= len(ma_luot) <= 20):
            raise LoiMatThe(
                "Độ dài mã lượt gửi không hợp lệ."
            )

        return "MT" + ma_luot[2:]

    # ============================================
    # TẠO DỮ LIỆU IN BIÊN BẢN
    # ============================================

    def tao_ban_in(self, nguoi_dung, ma_luot):
        """
        Tạo dữ liệu cho PDF.

        Không INSERT vào BIEN_BAN_MAT_THE.
        Không khóa RFID.
        Không sử dụng nextval().
        """

        with SessionLocal() as session:
            nhan_vien = self._kiem_tra_quan_ly(
                session, nguoi_dung
            )

            luot = self._doc_luot(
                session, ma_luot
            )

            self._kiem_tra_luot_duoc_xu_ly(luot)

            thoi_gian = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()

            phi = self._phi_mat_the(
                session,
                luot["MaLoai"],
                thoi_gian.date(),
            )

            ma_bien_ban = self._ma_bien_ban_tu_luot(
                luot["MaLuot"]
            )

            return {
                "MaBBMT": ma_bien_ban,
                "MaLuot": luot["MaLuot"],
                "MaNVLap": nhan_vien["MaNV"],
                "HoTenNhanVien": nhan_vien["HoTen"],
                "ThoiGianLap": thoi_gian,
                "BienSoVao": luot["BienSoVao"],
                "TenLoai": luot["TenLoai"],
                "PhiMatThe": phi,
            }

    # ============================================
    # KIỂM TRA TỆP BIÊN BẢN
    # ============================================

    @staticmethod
    def _xac_minh_tep(duong_dan):
        tep = Path(
            duong_dan
        ).expanduser().resolve()

        if not tep.is_file():
            raise LoiMatThe(
                "Không tìm thấy ảnh/PDF biên bản đã ký."
            )

        kich_thuoc = tep.stat().st_size

        if (
            kich_thuoc == 0
            or kich_thuoc > KICH_THUOC_TOI_DA
        ):
            raise LoiMatThe(
                "Tệp biên bản phải có dung lượng từ 1 byte đến 15 MB."
            )

        with tep.open("rb") as f:
            dau = f.read(12)

        if (
            tep.suffix.lower() == ".pdf"
            and dau.startswith(b"%PDF-")
        ):
            return tep, ".pdf"

        if (
            tep.suffix.lower() in (".jpg", ".jpeg")
            and dau.startswith(b"\xff\xd8\xff")
        ):
            return tep, ".jpg"

        if (
            tep.suffix.lower() == ".png"
            and dau.startswith(b"\x89PNG\r\n\x1a\n")
        ):
            return tep, ".png"

        raise LoiMatThe(
            "Chỉ nhận tệp PDF, JPG hoặc PNG hợp lệ."
        )

    # ============================================
    # HOÀN TẤT XỬ LÝ MẤT THẺ
    # ============================================

    def hoan_tat(
        self,
        nguoi_dung,
        ban_in,
        duong_dan_tep,
    ):
        """
        Lưu hồ sơ sau khi có biên bản giấy đã ký.

        Mã biên bản phải khớp với mã lượt gửi.
        Xe vẫn ở trạng thái DangGui.
        Thẻ RFID được đánh dấu Mat.
        """

        if (
            not ban_in
            or not isinstance(
                ban_in.get("ThoiGianLap"),
                datetime,
            )
        ):
            raise LoiMatThe(
                "Hãy in biên bản trước khi hoàn tất."
            )

        tep_nguon, duoi = self._xac_minh_tep(
            duong_dan_tep
        )

        thu_muc_ban_in = (
            GOC_DU_AN
            / "data"
            / "bien_ban_mat_the_ban_in"
        ).resolve()

        if tep_nguon.is_relative_to(thu_muc_ban_in):
            raise LoiMatThe(
                "Đây là PDF chưa ký do hệ thống tạo. "
                "Hãy chọn ảnh hoặc bản scan biên bản đã ký."
            )

        tep_da_luu = None

        try:
            with SessionLocal.begin() as session:
                nhan_vien = self._kiem_tra_quan_ly(
                    session, nguoi_dung
                )

                if nhan_vien["MaNV"] != ban_in["MaNVLap"]:
                    raise LoiMatThe(
                        "Biên bản được tạo bằng tài khoản quản lý khác."
                    )

                luot = self._doc_luot(
                    session,
                    ban_in["MaLuot"],
                    khoa=True,
                )

                self._kiem_tra_luot_duoc_xu_ly(luot)

                # Mã trên bản in phải đúng với lượt gửi.
                ma_bien_ban_dung = (
                    self._ma_bien_ban_tu_luot(
                        luot["MaLuot"]
                    )
                )

                if ban_in["MaBBMT"] != ma_bien_ban_dung:
                    raise LoiMatThe(
                        "Mã biên bản không khớp với lượt gửi. "
                        "Hãy in lại biên bản."
                    )

                if (
                    luot["BienSoVao"]
                    != ban_in["BienSoVao"]
                ):
                    raise LoiMatThe(
                        "Thông tin xe đã thay đổi. "
                        "Hãy lập lại biên bản."
                    )

                # Sao chép tệp đã ký vào thư mục hồ sơ.
                THU_MUC_HO_SO.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                ten_tep = (
                    f"mat_the_{uuid4().hex}{duoi}"
                )

                tep_da_luu = (
                    THU_MUC_HO_SO / ten_tep
                )

                copyfile(
                    tep_nguon,
                    tep_da_luu,
                )

                self._xac_minh_tep(
                    str(tep_da_luu)
                )

                duong_dan_luu = str(
                    tep_da_luu.relative_to(GOC_DU_AN)
                )

                # Lưu biên bản vào PostgreSQL.
                session.execute(text("""
                    INSERT INTO "BIEN_BAN_MAT_THE"
                    (
                        "MaBBMT",
                        "MaLuot",
                        "MaNVLap",
                        "NgayLap",
                        "ThoiGianLap",
                        "HoTenKhach",
                        "SoCCCD",
                        "SoGiayDangKyXe",
                        "GhiChu",
                        "PhiMatThe",
                        "DuongDanTep"
                    )
                    VALUES
                    (
                        :ma_bb,
                        :ma_luot,
                        :ma_nv,
                        :ngay_lap,
                        :thoi_gian,
                        NULL,
                        NULL,
                        NULL,
                        NULL,
                        :phi,
                        :duong_dan
                    )
                """), {
                    "ma_bb": ban_in["MaBBMT"],
                    "ma_luot": ban_in["MaLuot"],
                    "ma_nv": nhan_vien["MaNV"],
                    "ngay_lap": (
                        ban_in["ThoiGianLap"].date()
                    ),
                    "thoi_gian": ban_in["ThoiGianLap"],
                    "phi": Decimal(
                        str(ban_in["PhiMatThe"])
                    ),
                    "duong_dan": duong_dan_luu,
                })

                # Đánh dấu thẻ đã mất.
                ket_qua_khoa_the = session.execute(
                    text("""
                        UPDATE "THE_RFID"
                        SET "TrangThai" = 'Mat'
                        WHERE "MaThe" = :ma_the
                          AND "TrangThai" = 'DangSuDung'
                    """),
                    {
                        "ma_the": luot["MaThe"],
                    },
                )

                if ket_qua_khoa_the.rowcount != 1:
                    raise LoiMatThe(
                        "Không khóa được thẻ RFID. "
                        "Hồ sơ chưa được lưu."
                    )

                return ban_in["MaBBMT"]

        except Exception:
            if tep_da_luu is not None:
                tep_da_luu.unlink(
                    missing_ok=True
                )
            raise

    # ============================================
    # LỊCH SỬ BIÊN BẢN MẤT THẺ
    # ============================================

    def lich_su(self, nguoi_dung):
        with SessionLocal() as session:
            self._kiem_tra_quan_ly(
                session, nguoi_dung
            )

            ket_qua = session.execute(text("""
                SELECT
                    bb."MaBBMT",
                    bb."MaLuot",
                    lg."BienSoVao",
                    bb."ThoiGianLap",
                    bb."NgayLap",
                    nv."HoTen",
                    bb."PhiMatThe",
                    bb."DuongDanTep"
                FROM "BIEN_BAN_MAT_THE" bb
                JOIN "LUOT_GUI" lg
                    ON lg."MaLuot" = bb."MaLuot"
                JOIN "NHAN_VIEN" nv
                    ON nv."MaNV" = bb."MaNVLap"
                ORDER BY
                    bb."NgayLap" DESC,
                    bb."MaBBMT" DESC
                LIMIT 100
            """)).mappings().all()

            return [dict(x) for x in ket_qua]

    def lich_su_phan_trang(
        self, nguoi_dung, tu_khoa="", tu_ngay=None, den_ngay=None,
        trang=1, moi_trang=20,
    ):
        """Lọc hồ sơ mất thẻ ở PostgreSQL và tải đúng trang được yêu cầu."""
        tu_khoa = str(tu_khoa or "").strip().upper()[:60]
        bien_so = self._chuan_hoa_bien_so(tu_khoa)
        trang = max(1, int(trang))
        moi_trang = max(1, min(100, int(moi_trang)))
        tham_so = {
            "tu_khoa": tu_khoa,
            "bien_so": bien_so,
            "tu_ngay": tu_ngay,
            "den_ngay": den_ngay,
        }
        dieu_kien = """
            FROM "BIEN_BAN_MAT_THE" bb
            JOIN "LUOT_GUI" lg
              ON lg."MaLuot" = bb."MaLuot"
            JOIN "NHAN_VIEN" nv
              ON nv."MaNV" = bb."MaNVLap"
            WHERE (
                :tu_khoa = ''
                OR UPPER(bb."MaBBMT") LIKE '%' || :tu_khoa || '%'
                OR UPPER(lg."BienSoVao") LIKE '%' || :tu_khoa || '%'
                OR (
                    :bien_so <> ''
                    AND UPPER(REGEXP_REPLACE(
                        COALESCE(lg."BienSoVao", ''),
                        '[^A-Za-z0-9]', '', 'g'
                    )) LIKE '%' || :bien_so || '%'
                )
            )
            AND (
                CAST(:tu_ngay AS date) IS NULL
                OR bb."NgayLap" >= CAST(:tu_ngay AS date)
            )
            AND (
                CAST(:den_ngay AS date) IS NULL
                OR bb."NgayLap" <= CAST(:den_ngay AS date)
            )
        """
        with SessionLocal() as session:
            self._kiem_tra_quan_ly(session, nguoi_dung)
            tong = session.execute(
                text("SELECT COUNT(*) " + dieu_kien), tham_so
            ).scalar_one()
            tham_so.update({
                "gioi_han": moi_trang,
                "bo_qua": (trang - 1) * moi_trang,
            })
            rows = session.execute(text("""
                SELECT bb."MaBBMT", bb."MaLuot",
                       lg."BienSoVao", bb."ThoiGianLap",
                       bb."NgayLap", nv."HoTen",
                       bb."PhiMatThe", bb."DuongDanTep"
            """ + dieu_kien + """
                ORDER BY bb."NgayLap" DESC,
                         bb."ThoiGianLap" DESC NULLS LAST,
                         bb."MaBBMT" DESC
                LIMIT :gioi_han OFFSET :bo_qua
            """), tham_so).mappings().all()
        return [dict(row) for row in rows], tong

    # ============================================
    # MỞ BIÊN BẢN ĐÃ LƯU
    # ============================================

    @staticmethod
    def duong_dan_ho_so(duong_dan_luu):
        if not duong_dan_luu:
            raise LoiMatThe(
                "Hồ sơ này chưa có tệp biên bản."
            )

        duong_dan = (
            GOC_DU_AN / duong_dan_luu
        ).resolve()

        if not duong_dan.is_relative_to(
            THU_MUC_HO_SO.resolve()
        ):
            raise LoiMatThe(
                "Đường dẫn biên bản không hợp lệ."
            )

        if not duong_dan.is_file():
            raise LoiMatThe(
                "Tệp biên bản không còn trên máy chủ dữ liệu."
            )

        return duong_dan
