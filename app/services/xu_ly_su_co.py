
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
    def _kiem_tra_cot_tep(session):
        ton_tai = session.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'BIEN_BAN_SU_CO'
                      AND column_name = 'DuongDanTep'
                )
            """)
        ).scalar_one()

        if not ton_tai:
            raise LoiXuLySuCo(
                'CSDL thiếu BIEN_BAN_SU_CO."DuongDanTep". '
                "Hãy chạy lệnh ALTER TABLE trong DBeaver."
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

    def tra_cuu_xe_bao_su_co(
        self,
        nguoi_dung,
        bien_so,
    ):
        bien_so_chuan = self._chuan_hoa_bien_so(
            bien_so
        )

        if not 4 <= len(bien_so_chuan) <= 20:
            raise LoiXuLySuCo(
                "Nhập biển số hợp lệ để tra cứu."
            )

        with SessionLocal() as session:
            self._kiem_tra_quyen(
                session,
                nguoi_dung,
            )

            rows = session.execute(
                text("""
                    SELECT
                        lg."MaLuot",
                        lg."BienSoVao",
                        lg."MaLoai",
                        lx."TenLoai",
                        lg."GioVao",
                        lg."GioRa",
                        lg."TrangThai"
                            AS "TrangThaiLuot",
                        sc."MaSuCo",
                        sc."TrangThai"
                            AS "TrangThaiSuCo",
                        bb."MaBB"

                    FROM "LUOT_GUI" lg

                    LEFT JOIN "LOAI_XE" lx
                        ON lx."MaLoai" = lg."MaLoai"

                    LEFT JOIN "SU_CO" sc
                        ON sc."MaLuot" = lg."MaLuot"

                    LEFT JOIN "BIEN_BAN_SU_CO" bb
                        ON bb."MaSuCo" = sc."MaSuCo"

                    WHERE UPPER(
                        REGEXP_REPLACE(
                            COALESCE(
                                lg."BienSoVao", ''
                            ),
                            '[^A-Za-z0-9]',
                            '',
                            'g'
                        )
                    ) = :bien_so

                    ORDER BY lg."GioVao" DESC
                    LIMIT 50
                """),
                {"bien_so": bien_so_chuan},
            ).mappings().all()

            return [
                dict(row) for row in rows
            ]

    def lay_danh_sach_su_co(self, nguoi_dung):
        with SessionLocal() as session:
            self._kiem_tra_quyen(
                session,
                nguoi_dung,
            )

            self._kiem_tra_cot_tep(session)

            rows = session.execute(
                text("""
                    SELECT
                        sc."MaSuCo",
                        sc."MaLuot",
                        lg."BienSoVao",
                        sc."NoiDung",
                        sc."TrangThai",
                        sc."NgayBao",
                        nv."HoTen" AS "NguoiXuLy",
                        bb."MaBB",
                        bb."DuongDanTep",
                        bb."NgayLap",
                        COALESCE(
                            pc."TienBoiThuong", 0
                        ) AS "TienBoiThuong"

                    FROM "SU_CO" sc

                    JOIN "LUOT_GUI" lg
                        ON lg."MaLuot" = sc."MaLuot"

                    LEFT JOIN "NHAN_VIEN" nv
                        ON nv."MaNV" = sc."MaNVTiepNhan"

                    LEFT JOIN "BIEN_BAN_SU_CO" bb
                        ON bb."MaSuCo" = sc."MaSuCo"

                    LEFT JOIN LATERAL (
                        SELECT
                            SUM(p."SoTien")
                                AS "TienBoiThuong"
                        FROM "PHIEU_CHI" p
                        WHERE p."MaBB" = bb."MaBB"
                          AND p."TrangThaiDuyet"
                              = 'DaDuyet'
                    ) pc ON TRUE

                    ORDER BY
                        sc."NgayBao" DESC,
                        sc."MaSuCo" DESC

                    LIMIT 200
                """)
            ).mappings().all()

            return [
                dict(row) for row in rows
            ]

    def luu_bien_ban_hoan_tat(
        self,
        nguoi_dung,
        ma_luot,
        noi_dung,
        tep_bien_ban,
        da_kiem_tra,
        da_ky,
        so_tien_boi_thuong=0,
        da_chi_tien=False,
    ):
        ma_luot = str(
            ma_luot or ""
        ).strip()

        noi_dung = str(
            noi_dung or ""
        ).strip()

        if not ma_luot:
            raise LoiXuLySuCo(
                "Vui lòng chọn một lượt gửi."
            )

        if not 8 <= len(noi_dung) <= 1000:
            raise LoiXuLySuCo(
                "Nội dung tóm tắt cần từ 8 "
                "đến 1.000 ký tự."
            )

        if not da_kiem_tra:
            raise LoiXuLySuCo(
                "Quản lý phải xác nhận "
                "đã kiểm tra hiện trường."
            )

        if not da_ky:
            raise LoiXuLySuCo(
                "Biên bản phải có chữ ký "
                "xác nhận của hai bên."
            )

        chuoi_tien = str(
            so_tien_boi_thuong or "0"
        ).strip()

        if not re.fullmatch(
            r"\d{1,12}",
            chuoi_tien,
        ):
            raise LoiXuLySuCo(
                "Tiền bồi thường phải là "
                "số nguyên không âm."
            )

        so_tien = int(chuoi_tien)

        if so_tien > 0 and not da_chi_tien:
            raise LoiXuLySuCo(
                "Phải xác nhận đã chi "
                "và khách đã nhận tiền."
            )

        tep_nguon = self._kiem_tra_tep(
            tep_bien_ban
        )

        ma_moi = (
            "SC" + uuid4().hex[:18].upper()
        )

        ma_bb = (
            "BB" + uuid4().hex[:18].upper()
        )

        ma_phieu_chi = (
            "PC" + uuid4().hex[:18].upper()
            if so_tien
            else None
        )

        ten_tep = (
            ma_bb + tep_nguon.suffix.lower()
        )

        duong_dan_tuong_doi = str(
            Path("data")
            / "bien_ban_su_co"
            / ten_tep
        )

        tep_da_luu = (
            THU_MUC_BIEN_BAN / ten_tep
        )

        da_sao_chep = False

        try:
            with SessionLocal.begin() as session:
                ma_nv = self._kiem_tra_quyen(
                    session,
                    nguoi_dung,
                )

                self._kiem_tra_cot_tep(session)

                # Khóa lượt gửi để tránh
                # hai quản lý lập trùng.
                luot = session.execute(
                    text("""
                        SELECT
                            "MaLuot",
                            "BienSoVao",
                            "TrangThai",
                            "GioRa"
                        FROM "LUOT_GUI"
                        WHERE "MaLuot" = :ma_luot
                        FOR UPDATE
                    """),
                    {"ma_luot": ma_luot},
                ).mappings().first()

                if luot is None:
                    raise LoiXuLySuCo(
                        "Lượt gửi không tồn tại."
                    )

                if (
                    luot["TrangThai"] != "DangGui"
                    or luot["GioRa"] is not None
                ):
                    raise LoiXuLySuCo(
                        "Xe đã ra khỏi bãi. "
                        "Không lập hồ sơ mới "
                        "theo quy trình này."
                    )

                su_co_cu = session.execute(
                    text("""
                        SELECT
                            "MaSuCo",
                            "TrangThai"
                        FROM "SU_CO"
                        WHERE "MaLuot" = :ma_luot
                        FOR UPDATE
                    """),
                    {"ma_luot": ma_luot},
                ).mappings().first()

                if su_co_cu:
                    ma_su_co = (
                        su_co_cu["MaSuCo"]
                    )

                    if (
                        su_co_cu["TrangThai"]
                        == "DaGiaiQuyet"
                    ):
                        raise LoiXuLySuCo(
                            "Lượt này đã có sự cố "
                            "được giải quyết."
                        )

                    co_bb = session.execute(
                        text("""
                            SELECT 1
                            FROM "BIEN_BAN_SU_CO"
                            WHERE "MaSuCo" = :ma_su_co
                        """),
                        {"ma_su_co": ma_su_co},
                    ).first()

                    if co_bb:
                        raise LoiXuLySuCo(
                            "Sự cố đã có biên bản, "
                            "không ghi đè."
                        )

                    # Hoàn tất sự cố cũ chưa có biên bản.
                    session.execute(
                        text("""
                            UPDATE "SU_CO"
                            SET
                                "NoiDung" = :noi_dung,
                                "TrangThai" = 'DaGiaiQuyet'
                            WHERE "MaSuCo" = :ma_su_co
                        """),
                        {
                            "noi_dung": noi_dung,
                            "ma_su_co": ma_su_co,
                        },
                    )

                else:
                    ma_su_co = ma_moi

                    # LoaiSuCo bắt buộc trong CSDL.
                    # Không yêu cầu quản lý chọn loại.
                    session.execute(
                        text("""
                            INSERT INTO "SU_CO" (
                                "MaSuCo",
                                "MaLuot",
                                "MaNVTiepNhan",
                                "NgayBao",
                                "LoaiSuCo",
                                "NoiDung",
                                "TrangThai",
                                "BienSoBao"
                            )
                            VALUES (
                                :ma_su_co,
                                :ma_luot,
                                :ma_nv,
                                CURRENT_DATE,
                                'Khac',
                                :noi_dung,
                                'DaGiaiQuyet',
                                :bien_so
                            )
                        """),
                        {
                            "ma_su_co": ma_su_co,
                            "ma_luot": ma_luot,
                            "ma_nv": ma_nv,
                            "noi_dung": noi_dung,
                            "bien_so": luot["BienSoVao"],
                        },
                    )

                # Lưu bản sao vào thư mục
                # riêng của hệ thống.
                THU_MUC_BIEN_BAN.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                with (
                    tep_nguon.open("rb") as nguon,
                    tep_da_luu.open("xb") as dich,
                ):
                    da_sao_chep = True

                    shutil.copyfileobj(
                        nguon,
                        dich,
                        length=1024 * 1024,
                    )

                # Lập biên bản liên kết đúng sự cố.
                session.execute(
                    text("""
                        INSERT INTO "BIEN_BAN_SU_CO" (
                            "MaBB",
                            "MaSuCo",
                            "MaNVLap",
                            "NgayLap",
                            "DuongDanTep"
                        )
                        VALUES (
                            :ma_bb,
                            :ma_su_co,
                            :ma_nv,
                            CURRENT_DATE,
                            :tep
                        )
                    """),
                    {
                        "ma_bb": ma_bb,
                        "ma_su_co": ma_su_co,
                        "ma_nv": ma_nv,
                        "tep": duong_dan_tuong_doi,
                    },
                )

                # Chỉ lập phiếu chi khi
                # có tiền đã bồi thường.
                if so_tien > 0:
                    session.execute(
                        text("""
                            INSERT INTO "PHIEU_CHI" (
                                "MaPhieuChi",
                                "MaBB",
                                "MaNVDuyet",
                                "SoTien",
                                "NgayChi",
                                "TrangThaiDuyet",
                                "NgayDuyet"
                            )
                            VALUES (
                                :ma_pc,
                                :ma_bb,
                                :ma_nv,
                                :so_tien,
                                CURRENT_DATE,
                                'DaDuyet',
                                CURRENT_DATE
                            )
                        """),
                        {
                            "ma_pc": ma_phieu_chi,
                            "ma_bb": ma_bb,
                            "ma_nv": ma_nv,
                            "so_tien": so_tien,
                        },
                    )

            return {
                "MaSuCo": ma_su_co,
                "MaBB": ma_bb,
                "MaPhieuChi": ma_phieu_chi,
                "SoTien": so_tien,
            }

        except Exception as exc:
            # Nếu PostgreSQL thất bại,
            # xóa bản sao của tệp vừa tạo.
            if da_sao_chep:
                tep_da_luu.unlink(
                    missing_ok=True
                )

            if isinstance(exc, LoiXuLySuCo):
                raise

            if isinstance(exc, IntegrityError):
                raise LoiXuLySuCo(
                    "CSDL từ chối lưu vì trùng "
                    "hoặc sai ràng buộc. "
                    "Không có hồ sơ nào "
                    "được lưu một phần."
                ) from exc

            if isinstance(exc, SQLAlchemyError):
                raise LoiXuLySuCo(
                    "Lỗi PostgreSQL khi lưu hồ sơ: "
                    + str(
                        getattr(exc, "orig", exc)
                    )
                ) from exc

            raise LoiXuLySuCo(
                "Không thể lưu tệp biên bản: "
                + str(exc)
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
