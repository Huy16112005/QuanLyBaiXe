
"""Xử lý sự cố: lưu sự cố, biên bản và phiếu chi cùng một giao dịch."""

import re
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from sqlalchemy import (
    MetaData,
    Table,
    func,
    insert,
    inspect,
    select,
    text,
)
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.sql.sqltypes import Integer, Numeric, String

from app.database.ket_noi import SessionLocal


class LoiXuLySuCo(Exception):
    """Lỗi nghiệp vụ xử lý sự cố."""


class XuLySuCoService:
    @staticmethod
    def _kiem_tra_quan_ly(session, nguoi_dung):
        nguoi_dung = nguoi_dung or {}

        if nguoi_dung.get("VaiTro") != "QuanLy":
            raise LoiXuLySuCo(
                "Chỉ tài khoản quản lý được xử lý sự cố."
            )

        ma_tk = nguoi_dung.get("MaTK")
        ma_nv = nguoi_dung.get("MaNV")

        if not ma_tk or not ma_nv:
            raise LoiXuLySuCo(
                "Phiên đăng nhập không hợp lệ."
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
                "ma_tk": ma_tk,
                "ma_nv": ma_nv,
            },
        ).first()

        if not hop_le:
            raise LoiXuLySuCo(
                "Tài khoản quản lý đã bị khóa "
                "hoặc không còn hợp lệ."
            )

        return ma_nv

    @staticmethod
    def _bien_so(bien_so):
        return re.sub(
            r"[^A-Z0-9]",
            "",
            str(bien_so or "").upper(),
        )

    @staticmethod
    def _bang(session, ten):
        ket_noi = session.connection()

        if not inspect(ket_noi).has_table(ten):
            raise LoiXuLySuCo(
                f"CSDL chưa có bảng {ten}."
            )

        return Table(
            ten,
            MetaData(),
            autoload_with=ket_noi,
        )

    @staticmethod
    def _them_neu_co(
        bang,
        du_lieu,
        ten_cot,
        gia_tri,
    ):
        if ten_cot in bang.c:
            du_lieu[ten_cot] = gia_tri

    @staticmethod
    def _them_cot_dau_tien(
        bang,
        du_lieu,
        cac_ten,
        gia_tri,
    ):
        for ten in cac_ten:
            if ten in bang.c:
                du_lieu[ten] = gia_tri
                return ten

        return None

    @staticmethod
    def _tao_khoa_chinh(
        bang,
        du_lieu,
        tien_to,
    ):
        """Tạo mã cho khóa chính chuỗi nếu DB không tự cấp."""

        cac_khoa = list(
            bang.primary_key.columns
        )

        if len(cac_khoa) != 1:
            return

        cot = cac_khoa[0]

        if (
            cot.name in du_lieu
            or cot.server_default is not None
            or cot.identity
        ):
            return

        if isinstance(
            cot.type,
            (Integer, Numeric),
        ):
            return

        if isinstance(cot.type, String):
            chieu_dai = (
                cot.type.length or 64
            )

            ma = (
                tien_to
                + uuid4().hex.upper()
            )

            if chieu_dai < 8:
                raise LoiXuLySuCo(
                    f"Cột {bang.name}.{cot.name} "
                    "quá ngắn để tạo mã an toàn."
                )

            du_lieu[cot.name] = (
                ma[:chieu_dai]
            )

    @staticmethod
    def _kiem_tra_cot_bat_buoc(
        bang,
        du_lieu,
    ):
        thieu = []

        for cot in bang.columns:
            if cot.name in du_lieu:
                continue

            if (
                not cot.nullable
                and cot.default is None
                and cot.server_default is None
                and cot.identity is None
                and cot.computed is None
            ):
                thieu.append(
                    cot.name
                )

        if thieu:
            raise LoiXuLySuCo(
                f"Bảng {bang.name} còn cột "
                "bắt buộc chưa được ánh xạ: "
                f"{', '.join(thieu)}. "
                "Hãy gửi cấu trúc bảng để "
                "chỉnh đúng, không nên "
                "tự thêm dữ liệu giả."
            )

    @staticmethod
    def _tao_ma_su_co(session):
        session.execute(
            text("""
                SELECT pg_advisory_xact_lock(
                    48120518
                )
            """)
        )

        so_lon_nhat = session.execute(
            text("""
                SELECT COALESCE(
                    MAX(
                        SUBSTRING(
                            "MaSuCo" FROM 3
                        )::INTEGER
                    ),
                    0
                )
                FROM "SU_CO"
                WHERE "MaSuCo" ~ '^SC[0-9]+$'
            """)
        ).scalar_one()

        return (
            f"SC{so_lon_nhat + 1:03d}"
        )

    def tra_cuu_xe_bao_su_co(
        self,
        nguoi_dung,
        bien_so,
    ):
        bs = self._bien_so(
            bien_so
        )

        if not 4 <= len(bs) <= 20:
            raise LoiXuLySuCo(
                "Biển số xe không hợp lệ."
            )

        with SessionLocal() as session:
            self._kiem_tra_quan_ly(
                session,
                nguoi_dung,
            )

            dong = session.execute(
                text("""
                    SELECT
                        lg."MaLuot",
                        lg."BienSoVao",
                        lg."MaLoai",
                        COALESCE(
                            lx."TenLoai",
                            lg."MaLoai"
                        ) AS "TenLoai",
                        lg."GioVao",
                        lg."GioRa",
                        lg."TrangThai"
                            AS "TrangThaiLuot",
                        sc."MaSuCo",
                        sc."TrangThai"
                            AS "TrangThaiSuCo",
                        sc."NoiDung"
                            AS "NoiDungSuCo"

                    FROM "LUOT_GUI" lg

                    LEFT JOIN "LOAI_XE" lx
                        ON lx."MaLoai" = lg."MaLoai"

                    LEFT JOIN LATERAL (
                        SELECT
                            "MaSuCo",
                            "TrangThai",
                            "NoiDung"
                        FROM "SU_CO"
                        WHERE "MaLuot" = lg."MaLuot"
                        ORDER BY "NgayBao" DESC
                        LIMIT 1
                    ) sc ON TRUE

                    WHERE UPPER(
                        REGEXP_REPLACE(
                            COALESCE(
                                lg."BienSoVao", ''
                            ),
                            '[^A-Za-z0-9]',
                            '',
                            'g'
                        )
                    ) = :bs

                    ORDER BY lg."GioVao" DESC
                    LIMIT 100
                """),
                {"bs": bs},
            ).mappings().all()

            return [
                dict(x) for x in dong
            ]

    def lay_danh_sach_su_co(
        self,
        nguoi_dung,
    ):
        with SessionLocal() as session:
            self._kiem_tra_quan_ly(
                session,
                nguoi_dung,
            )

            dong = session.execute(
                text("""
                    SELECT
                        sc."MaSuCo",
                        sc."MaLuot",
                        sc."BienSoBao",
                        sc."NgayBao",
                        sc."NoiDung",
                        sc."TrangThai",
                        lg."BienSoVao",
                        nv."HoTen"
                            AS "NguoiXuLy"

                    FROM "SU_CO" sc

                    JOIN "LUOT_GUI" lg
                        ON lg."MaLuot" = sc."MaLuot"

                    LEFT JOIN "NHAN_VIEN" nv
                        ON nv."MaNV" =
                            sc."MaNVTiepNhan"

                    ORDER BY
                        sc."NgayBao" DESC,
                        sc."MaSuCo" DESC

                    LIMIT 200
                """)
            ).mappings().all()

            return [
                dict(x) for x in dong
            ]

    def lay_chi_tiet_su_co(
        self,
        nguoi_dung,
        ma_su_co,
    ):
        with SessionLocal() as session:
            self._kiem_tra_quan_ly(
                session,
                nguoi_dung,
            )

            su_co = session.execute(
                text("""
                    SELECT *
                    FROM "SU_CO"
                    WHERE "MaSuCo" = :ma
                """),
                {"ma": ma_su_co},
            ).mappings().first()

            if not su_co:
                raise LoiXuLySuCo(
                    "Không tìm thấy sự cố này."
                )

            ket_qua = {
                "su_co": dict(su_co),
                "bien_ban": None,
                "phieu_chi": None,
            }

            bb = self._bang(
                session,
                "BIEN_BAN_SU_CO",
            )

            if "MaSuCo" not in bb.c:
                raise LoiXuLySuCo(
                    "BIEN_BAN_SU_CO cần cột "
                    "MaSuCo để truy xuất hồ sơ."
                )

            bien_ban = session.execute(
                select(bb)
                .where(
                    bb.c.MaSuCo
                    == ma_su_co
                )
                .limit(1)
            ).mappings().first()

            if bien_ban:
                ket_qua["bien_ban"] = (
                    dict(bien_ban)
                )

            pc = self._bang(
                session,
                "PHIEU_CHI",
            )

            if "MaSuCo" in pc.c:
                phieu = session.execute(
                    select(pc)
                    .where(
                        pc.c.MaSuCo
                        == ma_su_co
                    )
                    .limit(1)
                ).mappings().first()

            else:
                phieu = None

                if bien_ban:
                    for ten in (
                        "MaBBSC",
                        "MaBienBan",
                    ):
                        if (
                            ten in bb.c
                            and ten in pc.c
                        ):
                            phieu = session.execute(
                                select(pc)
                                .where(
                                    pc.c[ten]
                                    == bien_ban[ten]
                                )
                                .limit(1)
                            ).mappings().first()

                            break

            if phieu:
                ket_qua["phieu_chi"] = (
                    dict(phieu)
                )

            return ket_qua

    def luu_ho_so_va_hoan_tat(
        self,
        nguoi_dung,
        ma_luot,
        noi_dung_khach_bao,
        ket_qua_kiem_tra,
        thiet_hai,
        ket_luan,
        trach_nhiem,
        huong_giai_quyet,
        so_tien_boi_thuong,
        ten_nguoi_nhan="",
        da_chi_tra=False,
    ):
        ma_luot = str(
            ma_luot or ""
        ).strip()

        noi_dung_khach_bao = str(
            noi_dung_khach_bao or ""
        ).strip()

        ket_qua_kiem_tra = str(
            ket_qua_kiem_tra or ""
        ).strip()

        thiet_hai = str(
            thiet_hai or ""
        ).strip()

        ket_luan = str(
            ket_luan or ""
        ).strip()

        huong_giai_quyet = str(
            huong_giai_quyet or ""
        ).strip()

        ten_nguoi_nhan = str(
            ten_nguoi_nhan or ""
        ).strip()

        if not ma_luot:
            raise LoiXuLySuCo(
                "Chưa chọn lượt gửi xe."
            )

        for nhan, noi_dung in (
            (
                "Nội dung khách báo",
                noi_dung_khach_bao,
            ),
            (
                "Kết quả kiểm tra",
                ket_qua_kiem_tra,
            ),
            (
                "Thiệt hại ghi nhận",
                thiet_hai,
            ),
            (
                "Kết luận",
                ket_luan,
            ),
            (
                "Hướng giải quyết",
                huong_giai_quyet,
            ),
        ):
            if len(noi_dung) < 8:
                raise LoiXuLySuCo(
                    f"{nhan} phải có "
                    "ít nhất 8 ký tự."
                )

            if len(noi_dung) > 1900:
                raise LoiXuLySuCo(
                    f"{nhan} không được "
                    "quá 1.900 ký tự."
                )

        if trach_nhiem not in (
            "BaiXe",
            "KhongPhaiBaiXe",
        ):
            raise LoiXuLySuCo(
                "Vui lòng kết luận "
                "bên chịu trách nhiệm."
            )

        try:
            so_tien = Decimal(
                str(
                    so_tien_boi_thuong
                    or 0
                )
            )
        except (
            ValueError,
            InvalidOperation,
        ) as exc:
            raise LoiXuLySuCo(
                "Số tiền bồi thường không hợp lệ."
            ) from exc

        if (
            not so_tien.is_finite()
            or so_tien < 0
            or so_tien
            != so_tien.to_integral_value()
        ):
            raise LoiXuLySuCo(
                "Tiền bồi thường phải là "
                "số nguyên không âm."
            )

        if so_tien > 0:
            if trach_nhiem != "BaiXe":
                raise LoiXuLySuCo(
                    "Chỉ lập phiếu chi khi "
                    "bãi xe chịu trách nhiệm."
                )

            if not ten_nguoi_nhan:
                raise LoiXuLySuCo(
                    "Phải nhập tên người "
                    "nhận tiền bồi thường."
                )

            if not da_chi_tra:
                raise LoiXuLySuCo(
                    "Chỉ hoàn tất khi đã thực sự "
                    "chi trả tiền bồi thường."
                )

        try:
            with SessionLocal.begin() as session:
                ma_nv = (
                    self._kiem_tra_quan_ly(
                        session,
                        nguoi_dung,
                    )
                )

                luot = session.execute(
                    text("""
                        SELECT
                            "MaLuot",
                            "BienSoVao",
                            "TrangThai"
                        FROM "LUOT_GUI"
                        WHERE "MaLuot" = :ma_luot
                        FOR UPDATE
                    """),
                    {
                        "ma_luot": ma_luot
                    },
                ).mappings().first()

                if luot is None:
                    raise LoiXuLySuCo(
                        "Lượt gửi xe không tồn tại."
                    )

                if (
                    luot["TrangThai"]
                    != "DangGui"
                ):
                    raise LoiXuLySuCo(
                        "Xe đã ra khỏi bãi. "
                        "Không lập hồ sơ sự cố "
                        "mới cho lượt này."
                    )

                hien_co = session.execute(
                    text("""
                        SELECT
                            "MaSuCo",
                            "TrangThai"
                        FROM "SU_CO"
                        WHERE "MaLuot" = :ma_luot
                        FOR UPDATE
                    """),
                    {
                        "ma_luot": ma_luot
                    },
                ).mappings().all()

                if len(hien_co) > 1:
                    raise LoiXuLySuCo(
                        "Lượt gửi này có nhiều "
                        "sự cố cũ. Cần kiểm tra "
                        "trước khi lưu."
                    )

                if (
                    hien_co
                    and hien_co[0]["TrangThai"]
                    == "DaGiaiQuyet"
                ):
                    raise LoiXuLySuCo(
                        "Lượt gửi này đã có "
                        "sự cố được giải quyết."
                    )

                sc = self._bang(
                    session,
                    "SU_CO",
                )

                bb = self._bang(
                    session,
                    "BIEN_BAN_SU_CO",
                )

                pc = (
                    self._bang(
                        session,
                        "PHIEU_CHI",
                    )
                    if so_tien > 0
                    else None
                )

                if "MaSuCo" not in bb.c:
                    raise LoiXuLySuCo(
                        "BIEN_BAN_SU_CO thiếu "
                        "cột MaSuCo."
                    )

                if (
                    "KetQuaKiemTra"
                    not in bb.c
                    or "KetLuan" not in bb.c
                ):
                    raise LoiXuLySuCo(
                        "BIEN_BAN_SU_CO cần cột "
                        "KetQuaKiemTra và KetLuan."
                    )

                if "MucDoThietHai" not in bb.c:
                    raise LoiXuLySuCo(
                        "BIEN_BAN_SU_CO cần cột "
                        "MucDoThietHai."
                    )

                ma_su_co = (
                    hien_co[0]["MaSuCo"]
                    if hien_co
                    else self._tao_ma_su_co(
                        session
                    )
                )

                if not hien_co:
                    du_lieu_sc = {
                        "MaSuCo": ma_su_co,
                        "MaLuot": ma_luot,
                    }

                    for ten, gia_tri in (
                        ("MaNVTiepNhan", ma_nv),
                        ("NgayBao", func.now()),
                        (
                            "BienSoBao",
                            luot["BienSoVao"],
                        ),
                        (
                            "NoiDung",
                            noi_dung_khach_bao,
                        ),
                        (
                            "TrangThai",
                            "DaGiaiQuyet",
                        ),
                    ):
                        self._them_neu_co(
                            sc,
                            du_lieu_sc,
                            ten,
                            gia_tri,
                        )

                    if "LoaiSuCo" in sc.c:
                        du_lieu_sc["LoaiSuCo"] = (
                            None
                            if sc.c.LoaiSuCo.nullable
                            else "Khac"
                        )

                    self._kiem_tra_cot_bat_buoc(
                        sc,
                        du_lieu_sc,
                    )

                    session.execute(
                        insert(sc).values(
                            **du_lieu_sc
                        )
                    )

                else:
                    session.execute(
                        text("""
                            UPDATE "SU_CO"
                            SET
                                "NoiDung" = :noi_dung,
                                "TrangThai" =
                                    'DaGiaiQuyet'
                            WHERE "MaSuCo" = :ma
                        """),
                        {
                            "noi_dung": (
                                noi_dung_khach_bao
                            ),
                            "ma": ma_su_co,
                        },
                    )

                da_co_bien_ban = session.execute(
                    select(bb)
                    .where(
                        bb.c.MaSuCo
                        == ma_su_co
                    )
                    .limit(1)
                ).first()

                if da_co_bien_ban:
                    raise LoiXuLySuCo(
                        "Sự cố đã có biên bản. "
                        "Không tự ghi đè hồ sơ."
                    )

                ten_trach_nhiem = (
                    "Bãi xe chịu trách nhiệm"
                    if trach_nhiem == "BaiXe"
                    else (
                        "Bãi xe không "
                        "chịu trách nhiệm"
                    )
                )

                gia_tri_ket_luan = (
                    f"Trách nhiệm: "
                    f"{ten_trach_nhiem}.\n"
                    f"Kết luận: {ket_luan}\n"
                    f"Hướng giải quyết: "
                    f"{huong_giai_quyet}"
                )

                du_lieu_bb = {
                    "MaSuCo": ma_su_co,
                    "KetQuaKiemTra": (
                        ket_qua_kiem_tra
                    ),
                    "MucDoThietHai": thiet_hai,
                    "KetLuan": (
                        gia_tri_ket_luan
                    ),
                }

                for ten, gia_tri in (
                    ("MaLuot", ma_luot),
                    ("MaNVLap", ma_nv),
                    ("MaNVKiemTra", ma_nv),
                    ("NgayLap", func.now()),
                    (
                        "HuongGiaiQuyet",
                        huong_giai_quyet,
                    ),
                ):
                    self._them_neu_co(
                        bb,
                        du_lieu_bb,
                        ten,
                        gia_tri,
                    )

                self._tao_khoa_chinh(
                    bb,
                    du_lieu_bb,
                    "BBSC",
                )

                self._kiem_tra_cot_bat_buoc(
                    bb,
                    du_lieu_bb,
                )

                pk_bb = list(
                    bb.primary_key.columns
                )

                them_bb = insert(bb).values(
                    **du_lieu_bb
                )

                if len(pk_bb) == 1:
                    ma_bb = session.execute(
                        them_bb.returning(
                            pk_bb[0]
                        )
                    ).scalar_one()

                    ten_khoa_bb = (
                        pk_bb[0].name
                    )

                else:
                    session.execute(
                        them_bb
                    )

                    ma_bb = None
                    ten_khoa_bb = None

                if so_tien > 0:
                    if "SoTien" not in pc.c:
                        raise LoiXuLySuCo(
                            "PHIEU_CHI chưa có "
                            "cột SoTien."
                        )

                    du_lieu_pc = {
                        "SoTien": so_tien
                    }

                    lien_ket = False

                    if "MaSuCo" in pc.c:
                        du_lieu_pc["MaSuCo"] = (
                            ma_su_co
                        )
                        lien_ket = True

                    if (
                        ten_khoa_bb
                        and ma_bb is not None
                        and ten_khoa_bb in pc.c
                    ):
                        du_lieu_pc[
                            ten_khoa_bb
                        ] = ma_bb

                        lien_ket = True

                    if not lien_ket:
                        raise LoiXuLySuCo(
                            "PHIEU_CHI chưa có "
                            "khóa liên kết MaSuCo "
                            "hoặc mã biên bản."
                        )

                    noi_dung_chi = (
                        f"Bồi thường sự cố "
                        f"{ma_su_co}; "
                        f"người nhận: "
                        f"{ten_nguoi_nhan}"
                    )

                    for ten, gia_tri in (
                        ("MaNVLap", ma_nv),
                        ("MaNVChi", ma_nv),
                        ("NgayChi", func.now()),
                        ("NgayLap", func.now()),
                        (
                            "TenNguoiNhan",
                            ten_nguoi_nhan,
                        ),
                        (
                            "NguoiNhan",
                            ten_nguoi_nhan,
                        ),
                        (
                            "LyDo",
                            noi_dung_chi,
                        ),
                        (
                            "NoiDung",
                            noi_dung_chi,
                        ),
                    ):
                        self._them_neu_co(
                            pc,
                            du_lieu_pc,
                            ten,
                            gia_tri,
                        )

                    self._tao_khoa_chinh(
                        pc,
                        du_lieu_pc,
                        "PC",
                    )

                    self._kiem_tra_cot_bat_buoc(
                        pc,
                        du_lieu_pc,
                    )

                    session.execute(
                        insert(pc).values(
                            **du_lieu_pc
                        )
                    )

            return ma_su_co

        except IntegrityError as exc:
            raise LoiXuLySuCo(
                "CSDL từ chối lưu do "
                "trùng dữ liệu hoặc "
                "vi phạm ràng buộc. "
                "Toàn bộ giao dịch "
                "đã được hoàn tác. "
                f"Chi tiết: {exc.orig}"
            ) from exc

        except SQLAlchemyError as exc:
            raise LoiXuLySuCo(
                "Không ghi được hồ sơ "
                "vào PostgreSQL. "
                "Toàn bộ giao dịch "
                "đã được hoàn tác. "
                f"Chi tiết: "
                f"{getattr(exc, 'orig', exc)}"
            ) from exc
