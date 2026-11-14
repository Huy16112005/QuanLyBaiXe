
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

    def luu_bien_ban_hoan_tat(
        self, nguoi_dung, ma_luot, tep_bien_ban,
        da_kiem_tra, da_ky, so_tien_boi_thuong=0,
        da_chi_tien=False,
    ):
        """Luu biên ban da ky va so tien trong BIEN_BAN_SU_CO.

        Khong ghi vao SU_CO hay PHIEU_CHI cu.
        """
        ma_luot = str(ma_luot or "").strip()
        if not ma_luot:
            raise LoiXuLySuCo("Vui long chon mot luot gui.")
        if not da_kiem_tra:
            raise LoiXuLySuCo("Quan ly can xac nhan da kiem tra xe.")
        if not da_ky:
            raise LoiXuLySuCo("Bien ban can co chu ky cua hai ben.")
        chuoi_tien = str(so_tien_boi_thuong or "0").strip()
        if not re.fullmatch(r"\d{1,12}", chuoi_tien):
            raise LoiXuLySuCo(
                "Tien boi thuong phai la so nguyen khong am."
            )
        so_tien = int(chuoi_tien)
        if so_tien > 0 and not da_chi_tien:
            raise LoiXuLySuCo(
                "Can xac nhan da giao tien va khach da nhan du."
            )
        tep_nguon = self._kiem_tra_tep(tep_bien_ban)
        ma_bb = "BB" + uuid4().hex[:18].upper()
        ten_tep = ma_bb + tep_nguon.suffix.lower()
        tep_da_luu = THU_MUC_BIEN_BAN / ten_tep
        duong_dan_tuong_doi = str(
            Path("data") / "bien_ban_su_co" / ten_tep
        )
        da_sao_chep = False

        try:
            with SessionLocal.begin() as session:
                self._kiem_tra_quyen(session, nguoi_dung)
                self._kiem_tra_cau_truc(session, can_ghi=True)

                ten_db = session.execute(
                    text("SELECT current_database()")
                ).scalar_one()
                if ten_db != "quan_ly_bai_xe_test":
                    raise LoiXuLySuCo(
                        "Chi duoc ghi bien ban tren CSDL thu nghiem."
                    )

                luot = session.execute(text("""
                    SELECT "MaLuot", "TrangThai", "GioRa"
                    FROM public."LUOT_GUI"
                    WHERE "MaLuot" = :ma_luot
                    FOR UPDATE
                """), {"ma_luot": ma_luot}).mappings().first()
                if not luot:
                    raise LoiXuLySuCo("Luot gui khong ton tai.")
                if luot["TrangThai"] != "DangGui" or luot["GioRa"] is not None:
                    raise LoiXuLySuCo(
                        "Xe da ra khoi bai, khong lap bien ban moi."
                    )

                THU_MUC_BIEN_BAN.mkdir(
                    parents=True, exist_ok=True
                )
                with (tep_nguon.open("rb") as nguon,
                      tep_da_luu.open("xb") as dich):
                    da_sao_chep = True
                    shutil.copyfileobj(
                        nguon, dich, length=1024 * 1024
                    )

                ma_nv = nguoi_dung["MaNV"]
                session.execute(text("""
                    INSERT INTO public."BIEN_BAN_SU_CO"
                        ("MaBB", "MaLuot", "MaNVLap", "NgayLap",
                         "DuongDanTep", "SoTienBoiThuong")
                    VALUES (:ma_bb, :ma_luot, :ma_nv,
                            CURRENT_DATE, :tep, :so_tien)
                """), {
                    "ma_bb": ma_bb,
                    "ma_luot": ma_luot,
                    "ma_nv": ma_nv,
                    "tep": duong_dan_tuong_doi,
                    "so_tien": so_tien,
                })
            return {"MaBB": ma_bb, "SoTien": so_tien}

        except Exception as exc:
            if da_sao_chep:
                tep_da_luu.unlink(missing_ok=True)
            if isinstance(exc, LoiXuLySuCo):
                raise
            if isinstance(exc, IntegrityError):
                raise LoiXuLySuCo(
                    "CSDL tu choi luu: co the con rang buoc "
                    "cu hoac du lieu khong hop le."
                ) from exc
            if isinstance(exc, SQLAlchemyError):
                raise LoiXuLySuCo(
                    "Loi PostgreSQL: "
                    + str(getattr(exc, "orig", exc))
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
