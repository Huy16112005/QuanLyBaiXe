
"""Xử lý sự cố đã xác minh, có biên bản giấy đã ký.

Không thay đổi trạng thái xe, thẻ RFID hoặc chỗ đỗ.
"""

import re
import shutil
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database.ket_noi import SessionLocal


GOC_DU_AN = Path(__file__).resolve().parents[2]
THU_MUC_BIEN_BAN = GOC_DU_AN / "data" / "bien_ban_su_co"
GIOI_HAN_TEP = 15 * 1024 * 1024


class LoiXuLySuCo(Exception):
    pass


class XuLySuCoService:
    @staticmethod
    def _kiem_tra_quyen(session, nguoi_dung):
        nguoi_dung = nguoi_dung or {}

        if nguoi_dung.get("VaiTro") != "QuanLy":
            raise LoiXuLySuCo(
                "Chỉ quản lý được giải quyết sự cố."
            )

        ma_nv = nguoi_dung.get("MaNV")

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
                "ma_tk": nguoi_dung.get("MaTK"),
                "ma_nv": ma_nv,
            },
        ).first()

        if not hop_le:
            raise LoiXuLySuCo(
                "Phiên đăng nhập quản lý không hợp lệ."
            )

        return ma_nv

    @staticmethod
    def _chuan_hoa_bien_so(bien_so):
        return re.sub(
            r"[^A-Z0-9]",
            "",
            str(bien_so or "").upper(),
        )

    @staticmethod
    def _kiem_tra_cau_truc(session, can_ghi=False):
        """Khong tu ALTER TABLE, chi thong bao neu CDM moi chua san sang."""
        rows = session.execute(text("""
            SELECT column_name, is_nullable
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'BIEN_BAN_SU_CO'
        """)).mappings().all()
        cot = {d["column_name"]: d["is_nullable"] for d in rows}
        can_co = {
            "MaBB", "MaLuot", "MaNVLap", "NgayLap",
            "DuongDanTep", "SoTienBoiThuong",
        }
        thieu = sorted(can_co - cot.keys())
        if thieu:
            raise LoiXuLySuCo(
                "CSDL chua du cau truc BIEN_BAN_SU_CO theo CDM moi: "
                + ", ".join(thieu)
                + ". Hay kiem tra tren quan_ly_bai_xe_test truoc."
            )
        if can_ghi and cot.get("MaSuCo") == "NO":
            raise LoiXuLySuCo(
                'BIEN_BAN_SU_CO."MaSuCo" van bat buoc theo CDM cu. '
                "Can di chuyen rang buoc sau khi kiem tra du lieu cu; "
                "khong tu dong sua CSDL."
            )

    @staticmethod
    def _kiem_tra_tep(duong_dan):
        tep = Path(
            str(duong_dan or "")
        ).expanduser()

        if not tep.is_file():
            raise LoiXuLySuCo(
                "Bạn chưa chọn tệp biên bản hợp lệ."
            )

        kich_thuoc = tep.stat().st_size

        if not 0 < kich_thuoc <= GIOI_HAN_TEP:
            raise LoiXuLySuCo(
                "Tệp phải có nội dung và không quá 15 MB."
            )

        duoi = tep.suffix.lower()

        if duoi not in (
            ".pdf",
            ".jpg",
            ".jpeg",
            ".png",
        ):
            raise LoiXuLySuCo(
                "Chỉ nhận PDF, JPG, JPEG hoặc PNG."
            )

        with tep.open("rb") as f:
            dau = f.read(12)

        hop_le = (
            (
                duoi == ".pdf"
                and dau.startswith(b"%PDF-")
            )
            or (
                duoi == ".png"
                and dau.startswith(b"\x89PNG\r\n\x1a\n")
            )
            or (
                duoi in (".jpg", ".jpeg")
                and dau.startswith(b"\xff\xd8\xff")
            )
        )

        if not hop_le:
            raise LoiXuLySuCo(
                "Định dạng thực tế của tệp không hợp lệ."
            )

        return tep

    def tra_cuu_xe_bao_su_co(self, nguoi_dung, bien_so):
        bien_so_chuan = self._chuan_hoa_bien_so(bien_so)
        if not 4 <= len(bien_so_chuan) <= 20:
            raise LoiXuLySuCo("Nhap bien so hop le de tra cuu.")

        with SessionLocal() as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            self._kiem_tra_cau_truc(session)
            rows = session.execute(text("""
                SELECT lg."MaLuot", lg."BienSoVao",
                       lg."MaLoai", lx."TenLoai",
                       lg."GioVao", lg."GioRa",
                       lg."TrangThai" AS "TrangThaiLuot",
                       bb."MaBB",
                       COALESCE(bb."SoHoSo", 0) AS "SoHoSo"
                FROM public."LUOT_GUI" lg
                LEFT JOIN public."LOAI_XE" lx
                  ON lx."MaLoai" = lg."MaLoai"
                LEFT JOIN LATERAL (
                    SELECT b."MaBB",
                           COUNT(*) OVER () AS "SoHoSo"
                    FROM public."BIEN_BAN_SU_CO" b
                    WHERE b."MaLuot" = lg."MaLuot"
                    ORDER BY b."NgayLap" DESC, b."MaBB" DESC
                    LIMIT 1
                ) bb ON TRUE
                WHERE UPPER(REGEXP_REPLACE(
                    COALESCE(lg."BienSoVao", ''),
                    '[^A-Za-z0-9]', '', 'g'
                )) = :bien_so
                ORDER BY lg."GioVao" DESC
                LIMIT 50
            """), {"bien_so": bien_so_chuan}).mappings().all()
            return [dict(row) for row in rows]

    def lay_danh_sach_su_co(self, nguoi_dung):
        with SessionLocal() as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            self._kiem_tra_cau_truc(session)
            rows = session.execute(text("""
                SELECT bb."MaBB", bb."MaLuot",
                       lg."BienSoVao", bb."NgayLap",
                       bb."DuongDanTep", bb."SoTienBoiThuong",
                       nv."HoTen" AS "NguoiLap"
                FROM public."BIEN_BAN_SU_CO" bb
                JOIN public."LUOT_GUI" lg
                  ON lg."MaLuot" = bb."MaLuot"
                JOIN public."NHAN_VIEN" nv
                  ON nv."MaNV" = bb."MaNVLap"
                ORDER BY bb."NgayLap" DESC, bb."MaBB" DESC
                LIMIT 200
            """)).mappings().all()
            return [dict(row) for row in rows]

    def tim_ho_so_phan_trang(
        self, nguoi_dung, tu_khoa="", tu_ngay=None, den_ngay=None,
        trang=1, moi_trang=20,
    ):
        """Tra cứu toàn bộ hồ sơ đã lưu, lọc ở PostgreSQL trước khi phân trang."""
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
            FROM public."BIEN_BAN_SU_CO" bb
            JOIN public."LUOT_GUI" lg
              ON lg."MaLuot" = bb."MaLuot"
            JOIN public."NHAN_VIEN" nv
              ON nv."MaNV" = bb."MaNVLap"
            WHERE (
                :tu_khoa = ''
                OR UPPER(bb."MaBB") LIKE '%' || :tu_khoa || '%'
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
            self._kiem_tra_quyen(session, nguoi_dung)
            self._kiem_tra_cau_truc(session)
            tong = session.execute(
                text("SELECT COUNT(*) " + dieu_kien), tham_so
            ).scalar_one()
            tham_so.update({
                "gioi_han": moi_trang,
                "bo_qua": (trang - 1) * moi_trang,
            })
            rows = session.execute(text("""
                SELECT bb."MaBB", bb."MaLuot",
                       lg."BienSoVao", bb."NgayLap",
                       bb."DuongDanTep", bb."SoTienBoiThuong",
                       nv."HoTen" AS "NguoiLap"
            """ + dieu_kien + """
                ORDER BY bb."NgayLap" DESC, bb."MaBB" DESC
                LIMIT :gioi_han OFFSET :bo_qua
            """), tham_so).mappings().all()
        return [dict(row) for row in rows], tong

    def tao_ban_in(self, nguoi_dung, ma_luot, so_tien_boi_thuong=0):
        """Tao du lieu PDF ma chua ghi bien ban xuong CSDL."""
        ma_luot = str(ma_luot or "").strip()
        chuoi_tien = str(so_tien_boi_thuong or "0").strip()
        if not re.fullmatch(r"\d{1,12}", chuoi_tien):
            raise LoiXuLySuCo(
                "Tien boi thuong phai la so nguyen khong am."
            )
        so_tien = int(chuoi_tien)
        with SessionLocal() as session:
            ma_nv = self._kiem_tra_quyen(session, nguoi_dung)
            self._kiem_tra_cau_truc(session, can_ghi=True)
            nhan_vien = session.execute(text("""
                SELECT "HoTen" FROM public."NHAN_VIEN"
                WHERE "MaNV" = :ma_nv
            """), {"ma_nv": ma_nv}).scalar_one()
            luot = session.execute(text("""
                SELECT lg."MaLuot", lg."BienSoVao",
                       lg."GioVao", lg."GioRa",
                       lg."TrangThai", lx."TenLoai"
                FROM public."LUOT_GUI" lg
                JOIN public."LOAI_XE" lx
                  ON lx."MaLoai" = lg."MaLoai"
                WHERE lg."MaLuot" = :ma_luot
            """), {"ma_luot": ma_luot}).mappings().first()
            if not luot:
                raise LoiXuLySuCo("Khong tim thay luot gui xe.")
            if luot["TrangThai"] != "DangGui" or luot["GioRa"] is not None:
                raise LoiXuLySuCo("Xe da ra, khong the lap bien ban moi.")
            thoi_gian = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()
            return {
                "MaBB": "BB" + uuid4().hex[:18].upper(),
                "MaLuot": ma_luot,
                "MaNVLap": ma_nv,
                "HoTenNhanVien": nhan_vien,
                "ThoiGianLap": thoi_gian,
                "BienSoVao": luot["BienSoVao"],
                "TenLoai": luot["TenLoai"],
                "GioVao": luot["GioVao"],
                "SoTienBoiThuong": so_tien,
            }

    def luu_bien_ban_hoan_tat(self, nguoi_dung, ban_in, tep_bien_ban):
        """Luu ban scan da ky dung ma biên ban tren ban in."""
        if not isinstance(ban_in, dict) or not ban_in.get("MaBB"):
            raise LoiXuLySuCo("Hay in bien ban truoc khi tai ban da ky.")
        ma_bb = str(ban_in["MaBB"])
        ma_luot = str(ban_in.get("MaLuot") or "").strip()
        ma_nv_in = ban_in.get("MaNVLap")
        if not re.fullmatch(r"BB[A-F0-9]{18}", ma_bb):
            raise LoiXuLySuCo("Ma bien ban tren ban in khong hop le.")
        so_tien_in = ban_in.get("SoTienBoiThuong")
        if not isinstance(so_tien_in, int) or not 0 <= so_tien_in < 10**12:
            raise LoiXuLySuCo("So tien tren ban in khong hop le.")
        if not ma_luot or not ma_nv_in:
            raise LoiXuLySuCo("Thong tin ban in khong day du.")

        tep_nguon = self._kiem_tra_tep(tep_bien_ban).resolve()
        thu_muc_ban_in = (
            GOC_DU_AN / "data" / "bien_ban_su_co_ban_in"
        ).resolve()
        if tep_nguon.is_relative_to(thu_muc_ban_in):
            raise LoiXuLySuCo(
                "Day la ban PDF chua ky. Hay tai ban scan da co chu ky."
            )
        ten_tep = ma_bb + tep_nguon.suffix.lower()
        tep_da_luu = THU_MUC_BIEN_BAN / ten_tep
        duong_dan_tuong_doi = str(
            Path("data") / "bien_ban_su_co" / ten_tep
        )
        da_sao_chep = False

        try:
            with SessionLocal.begin() as session:
                ma_nv = self._kiem_tra_quyen(session, nguoi_dung)
                self._kiem_tra_cau_truc(session, can_ghi=True)
                if ma_nv != ma_nv_in:
                    raise LoiXuLySuCo(
                        "Ban in duoc tao boi tai khoan quan ly khac."
                    )
                ten_db = session.execute(
                    text("SELECT current_database()")
                ).scalar_one()
                if ten_db != "quan_ly_bai_xe_test":
                    raise LoiXuLySuCo(
                        "Chi duoc ghi bien ban tren CSDL thu nghiem."
                    )

                luot = session.execute(text("""
                    SELECT "MaLuot", "BienSoVao", "TrangThai", "GioRa"
                    FROM public."LUOT_GUI"
                    WHERE "MaLuot" = :ma_luot
                    FOR UPDATE
                """), {"ma_luot": ma_luot}).mappings().first()
                if not luot or luot["TrangThai"] != "DangGui" or (
                    luot["GioRa"] is not None
                ):
                    raise LoiXuLySuCo(
                        "Luot gui khong con hop le de lap bien ban."
                    )
                if luot["BienSoVao"] != ban_in.get("BienSoVao"):
                    raise LoiXuLySuCo(
                        "Bien so da thay doi; hay in lai bien ban."
                    )

                # Mot ma bien ban khong duoc su dung lai.
                da_ton_tai = session.execute(text("""
                    SELECT 1 FROM public."BIEN_BAN_SU_CO"
                    WHERE "MaBB" = :ma_bb
                """), {"ma_bb": ma_bb}).first()
                if da_ton_tai:
                    raise LoiXuLySuCo(
                        "Bien ban nay da luu, khong tai lai lan hai."
                    )

                THU_MUC_BIEN_BAN.mkdir(parents=True, exist_ok=True)
                with (tep_nguon.open("rb") as nguon,
                      tep_da_luu.open("xb") as dich):
                    da_sao_chep = True
                    shutil.copyfileobj(nguon, dich, length=1024 * 1024)

                session.execute(text("""
                    INSERT INTO public."BIEN_BAN_SU_CO"
                        ("MaBB", "MaLuot", "MaNVLap", "NgayLap",
                         "DuongDanTep", "SoTienBoiThuong")
                    VALUES (:ma_bb, :ma_luot, :ma_nv,
                            :ngay, :tep, :so_tien)
                """), {
                    "ma_bb": ma_bb,
                    "ma_luot": ma_luot,
                    "ma_nv": ma_nv,
                    "ngay": ban_in["ThoiGianLap"].date(),
                    "tep": duong_dan_tuong_doi,
                    "so_tien": so_tien_in,
                })
            return {"MaBB": ma_bb, "SoTien": so_tien_in}

        except Exception as exc:
            if da_sao_chep:
                tep_da_luu.unlink(missing_ok=True)
            if isinstance(exc, LoiXuLySuCo):
                raise
            if isinstance(exc, IntegrityError):
                raise LoiXuLySuCo(
                    "CSDL tu choi luu. Kiem tra rang buoc va du lieu cu."
                ) from exc
            if isinstance(exc, SQLAlchemyError):
                raise LoiXuLySuCo(
                    "Loi PostgreSQL: " +
                    str(getattr(exc, "orig", exc))
                ) from exc
            raise LoiXuLySuCo(
                "Khong the luu bien ban: " + str(exc)
            ) from exc

    @staticmethod
    def duong_dan_bien_ban(duong_dan):
        if not duong_dan:
            raise LoiXuLySuCo(
                "Hồ sơ chưa có tệp biên bản."
            )

        tep = (
            GOC_DU_AN / str(duong_dan)
        ).resolve()

        if not tep.is_relative_to(
            THU_MUC_BIEN_BAN.resolve()
        ):
            raise LoiXuLySuCo(
                "Đường dẫn biên bản không hợp lệ."
            )

        if not tep.is_file():
            raise LoiXuLySuCo(
                "Không tìm thấy tệp biên bản trên máy."
            )

        return tep
