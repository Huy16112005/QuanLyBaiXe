
from uuid import uuid4
from decimal import Decimal

from sqlalchemy import text

from app.database.ket_noi import SessionLocal
from app.services.thanh_toan import PaymentService


LOAI_XE_THEO_TRAM_RA = {
    "R1": {"LX01"},
    "R2": {"LX02", "LX03", "LX04"},
}


class LoiXuLyXeRa(Exception):
    """Loi nghiep vu khi xu ly xe ra."""


class CheckoutService:
    def __init__(self):
        self.payment_service = PaymentService()

    @staticmethod
    def chuan_hoa_bien_so(bien_so):
        # Bo dau gach, cham, khoang trang khi doi chieu
        return "".join(
            ky_tu
            for ky_tu in bien_so.upper()
            if ky_tu.isalnum()
        )

    @staticmethod
    def kiem_tra_tai_khoan(session, nguoi_dung):
        if not nguoi_dung:
            raise LoiXuLyXeRa("Ban chua dang nhap.")

        ma_tk = nguoi_dung.get("MaTK")
        ma_nv = nguoi_dung.get("MaNV")

        if not ma_tk or not ma_nv:
            raise LoiXuLyXeRa(
                "Thieu thong tin tai khoan."
            )

        tai_khoan = session.execute(
            text("""
                SELECT tk."MaNV", tk."VaiTro"
                FROM "TAI_KHOAN" tk
                JOIN "NHAN_VIEN" nv
                    ON tk."MaNV" = nv."MaNV"
                WHERE tk."MaTK" = :ma_tk
                  AND tk."MaNV" = :ma_nv
                  AND tk."TrangThai" = 'HoatDong'
                  AND nv."TrangThaiLamViec" = 'DangLam'
                  AND tk."VaiTro" IN ('NhanVien', 'QuanLy')
            """),
            {"ma_tk": ma_tk, "ma_nv": ma_nv}
        ).mappings().first()

        if tai_khoan is None:
            raise LoiXuLyXeRa(
                "Tai khoan khong duoc phep xu ly xe ra."
            )

        return tai_khoan

    @staticmethod
    def kiem_tra_tram(ma_tram):
        if ma_tram not in LOAI_XE_THEO_TRAM_RA:
            raise LoiXuLyXeRa(
                "Tram nay khong duoc xu ly xe ra."
            )

    def lay_luot_gui(
        self,
        session,
        ma_rfid,
        khoa_ban_ghi=False,
    ):
        cau_sql = """
            SELECT
                lg."MaLuot",
                lg."MaThe",
                lg."MaCho",
                lg."MaLoai",
                lg."BienSoVao",
                lg."GioVao",
                th."TrangThai" AS "TrangThaiThe"
            FROM "THE_RFID" th
            JOIN "LUOT_GUI" lg
                ON th."MaThe" = lg."MaThe"
            WHERE th."MaRFID" = :ma_rfid
              AND lg."TrangThai" = 'DangGui'
        """

        if khoa_ban_ghi:
            cau_sql += " FOR UPDATE OF th, lg"

        luot_gui = session.execute(
            text(cau_sql),
            {"ma_rfid": ma_rfid}
        ).mappings().first()

        if luot_gui is None:
            raise LoiXuLyXeRa(
                "Khong tim thay luot gui dang hoat dong."
            )

        if luot_gui["TrangThaiThe"] != "DangSuDung":
            raise LoiXuLyXeRa(
                "Trang thai the RFID khong hop le."
            )

        return luot_gui

    def xem_truoc_xe_ra(
        self,
        nguoi_dung,
        ma_tram,
        ma_rfid,
    ):
        """Tra cuu xe va tinh phi, chua thay doi CSDL."""

        self.kiem_tra_tram(ma_tram)
        ma_rfid = ma_rfid.strip()

        if not ma_rfid:
            raise LoiXuLyXeRa("Chua co ma RFID.")

        with SessionLocal() as session:
            self.kiem_tra_tai_khoan(
                session, nguoi_dung
            )

            luot_gui = self.lay_luot_gui(
                session, ma_rfid
            )

            if (
                luot_gui["MaLoai"]
                not in LOAI_XE_THEO_TRAM_RA[ma_tram]
            ):
                raise LoiXuLyXeRa(
                    "Xe khong thuoc nhom cua tram nay."
                )

            gio_ra_du_kien = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()

            thong_tin = dict(luot_gui)

        ket_qua_tinh_phi = (
            self.payment_service.tinh_phi_gui_xe(
                ma_loai=thong_tin["MaLoai"],
                gio_vao=thong_tin["GioVao"],
                gio_ra=gio_ra_du_kien,
            )
        )

        return {
            "MaLuot": thong_tin["MaLuot"],
            "MaThe": thong_tin["MaThe"],
            "MaCho": thong_tin["MaCho"],
            "MaLoai": thong_tin["MaLoai"],
            "BienSoVao": thong_tin["BienSoVao"],
            "GioVao": thong_tin["GioVao"],
            "GioRaDuKien": gio_ra_du_kien,
            "TongSoPhut": ket_qua_tinh_phi[
                "TongSoPhut"
            ],
            "SoTienDuKien": ket_qua_tinh_phi[
                "PhiGuiXe"
            ],
        }

    def xac_nhan_xe_ra(
        self,
        nguoi_dung,
        ma_tram,
        ma_rfid,
        bien_so_ra,
        so_tien_da_thu,
        bien_so_nhan_dien_ra=None,
        anh_ra=None,
    ):
        """
        Hoan tat xe ra sau khi nhan vien da
        doi chieu bien so va thu tien mat.
        """

        self.kiem_tra_tram(ma_tram)

        ma_rfid = ma_rfid.strip()
        bien_so_ra = bien_so_ra.strip().upper()

        if not ma_rfid:
            raise LoiXuLyXeRa("Chua co ma RFID.")

        if not bien_so_ra or len(bien_so_ra) > 20:
            raise LoiXuLyXeRa(
                "Bien so xe ra khong hop le."
            )

        if bien_so_nhan_dien_ra is not None:
            bien_so_nhan_dien_ra = (
                bien_so_nhan_dien_ra.strip().upper()
                or None
            )

            if (
                bien_so_nhan_dien_ra is not None
                and len(bien_so_nhan_dien_ra) > 20
            ):
                raise LoiXuLyXeRa(
                    "Bien so AI qua dai."
                )

        try:
            tien_da_thu = Decimal(
                str(so_tien_da_thu)
            )
        except Exception:
            raise LoiXuLyXeRa(
                "So tien da thu khong hop le."
            )

        if not tien_da_thu.is_finite() or tien_da_thu < 0:
            raise LoiXuLyXeRa(
                "So tien da thu khong hop le."
            )

        ma_phieu = "PT" + uuid4().hex[:18].upper()

        # Toan bo thao tac trong mot giao dich
        with SessionLocal.begin() as session:
            tai_khoan = self.kiem_tra_tai_khoan(
                session, nguoi_dung
            )

            # Khoa the va luot gui, tranh xu ly trung
            luot_gui = self.lay_luot_gui(
                session,
                ma_rfid,
                khoa_ban_ghi=True,
            )

            if (
                luot_gui["MaLoai"]
                not in LOAI_XE_THEO_TRAM_RA[ma_tram]
            ):
                raise LoiXuLyXeRa(
                    "Xe khong thuoc nhom cua tram nay."
                )

            # Doi chieu bien so da xac nhan
            bien_so_vao_chuan = (
                self.chuan_hoa_bien_so(
                    luot_gui["BienSoVao"]
                )
            )
            bien_so_ra_chuan = (
                self.chuan_hoa_bien_so(bien_so_ra)
            )

            if bien_so_vao_chuan != bien_so_ra_chuan:
                raise LoiXuLyXeRa(
                    "Bien so vao va ra khong trung khop. "
                    "Can xu ly su co truoc khi cho xe ra."
                )

            # Thoi diem xe ra lay tu PostgreSQL
            gio_ra = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()

            ket_qua_tinh_phi = (
                self.payment_service.tinh_phi_gui_xe(
                    ma_loai=luot_gui["MaLoai"],
                    gio_vao=luot_gui["GioVao"],
                    gio_ra=gio_ra,
                )
            )

            so_tien = ket_qua_tinh_phi["PhiGuiXe"]

            # Phai thu dung so tien tai thoi diem
            # xac nhan; neu thay doi bac gia thi xem lai
            if tien_da_thu != so_tien:
                raise LoiXuLyXeRa(
                    f"So tien hien tai la {so_tien} VND. "
                    "Vui long kiem tra va xac nhan lai."
                )

            # Ket thuc luot gui
            session.execute(
                text("""
                    UPDATE "LUOT_GUI"
                    SET
                        "GioRa" = :gio_ra,
                        "TrangThai" = 'DaRa'
                    WHERE "MaLuot" = :ma_luot
                """),
                {
                    "gio_ra": gio_ra,
                    "ma_luot": luot_gui["MaLuot"],
                }
            )

            # Tao phieu thanh toan
            session.execute(
                text("""
                    INSERT INTO "PHIEU_THANH_TOAN" (
                        "MaPhieu",
                        "MaLuot",
                        "MaNVThu",
                        "GioRa",
                        "BienSoNhanDienRa",
                        "BienSoRa",
                        "AnhRa",
                        "KetQuaDoiChieu",
                        "PhiMatThe",
                        "SoTien"
                    )
                    VALUES (
                        :ma_phieu,
                        :ma_luot,
                        :ma_nv_thu,
                        :gio_ra,
                        :bien_so_ai,
                        :bien_so_ra,
                        :anh_ra,
                        'TrungKhop',
                        0,
                        :so_tien
                    )
                """),
                {
                    "ma_phieu": ma_phieu,
                    "ma_luot": luot_gui["MaLuot"],
                    "ma_nv_thu": tai_khoan["MaNV"],
                    "gio_ra": gio_ra,
                    "bien_so_ai": bien_so_nhan_dien_ra,
                    "bien_so_ra": bien_so_ra,
                    "anh_ra": anh_ra,
                    "so_tien": so_tien,
                }
            )

            # Tra lai cho trong
            session.execute(
                text("""
                    UPDATE "CHO_DAU"
                    SET "TrangThai" = 'Trong'
                    WHERE "MaCho" = :ma_cho
                """),
                {"ma_cho": luot_gui["MaCho"]}
            )

            # Thu hoi the RFID de tai su dung
            session.execute(
                text("""
                    UPDATE "THE_RFID"
                    SET "TrangThai" = 'Trong'
                    WHERE "MaThe" = :ma_the
                """),
                {"ma_the": luot_gui["MaThe"]}
            )

        return {
            "MaPhieu": ma_phieu,
            "MaLuot": luot_gui["MaLuot"],
            "MaThe": luot_gui["MaThe"],
            "MaCho": luot_gui["MaCho"],
            "BienSoRa": bien_so_ra,
            "GioRa": gio_ra,
            "SoTien": so_tien,
            "TrangThai": "DaRa",
        }


    def tim_xe_mat_the(
        self,
        nguoi_dung: dict,
        ma_tram: str,
        bien_so: str,
    ) -> list[dict]:
        """
        Tim cac luot gui dang hoat dong theo bien so.
        Khong can quet the RFID.
        Chua thay doi du lieu co so du lieu.
        """

        self.kiem_tra_tram(ma_tram)

        bien_so_chuan = self.chuan_hoa_bien_so(
            bien_so.strip()
        )

        if not bien_so_chuan:
            raise LoiXuLyXeRa(
                "Vui long nhap bien so xe."
            )

        if len(bien_so_chuan) > 20:
            raise LoiXuLyXeRa(
                "Bien so xe khong hop le."
            )

        with SessionLocal() as session:
            self.kiem_tra_tai_khoan(
                session, nguoi_dung
            )

            cac_luot_gui = session.execute(
                text("""
                    SELECT
                        lg."MaLuot",
                        lg."MaThe",
                        lg."MaCho",
                        lg."MaLoai",
                        lg."BienSoVao",
                        lg."AnhVao",
                        lg."GioVao",
                        lg."TrangThai",
                        th."TrangThai" AS "TrangThaiThe"
                    FROM "LUOT_GUI" lg
                    JOIN "THE_RFID" th
                        ON lg."MaThe" = th."MaThe"
                    WHERE lg."TrangThai" = 'DangGui'
                      AND UPPER(
                          REGEXP_REPLACE(
                              lg."BienSoVao",
                              '[^A-Za-z0-9]',
                              '',
                              'g'
                          )
                      ) = :bien_so
                    ORDER BY lg."GioVao" DESC
                """),
                {"bien_so": bien_so_chuan}
            ).mappings().all()

        # Chi hien thi xe thuoc nhom phu trach cua tram
        loai_xe_cho_phep = LOAI_XE_THEO_TRAM_RA[
            ma_tram
        ]

        ket_qua = [
            dict(luot)
            for luot in cac_luot_gui
            if luot["MaLoai"] in loai_xe_cho_phep
        ]

        return ket_qua


    def _lay_phi_mat_the(
        self, session, ma_loai, ngay_vao
    ):
        """Lay phi mat the theo bang gia co hieu luc."""
        gia = session.execute(
            text("""
                SELECT "PhiMatThe"
                FROM "BANG_GIA"
                WHERE "MaLoai" = :ma_loai
                  AND "SoPhutToiDa" = 1440
                  AND "NgayApDung" <= :ngay_vao
                ORDER BY "NgayApDung" DESC
                LIMIT 1
            """),
            {
                "ma_loai": ma_loai,
                "ngay_vao": ngay_vao,
            }
        ).scalar_one_or_none()

        if gia is None:
            raise LoiXuLyXeRa(
                "Khong tim thay phi mat the trong bang gia."
            )

        return Decimal(str(gia))

    def xem_truoc_mat_the(
        self,
        nguoi_dung,
        ma_tram,
        ma_luot,
    ):
        """
        Xem tien gui va phi mat the.
        Khong sua du lieu PostgreSQL.
        """
        self.kiem_tra_tram(ma_tram)

        with SessionLocal() as session:
            tai_khoan = self.kiem_tra_tai_khoan(
                session, nguoi_dung
            )

            if tai_khoan["VaiTro"] != "QuanLy":
                raise LoiXuLyXeRa(
                    "Can quan ly xac minh truong hop mat the."
                )

            xe = session.execute(
                text("""
                    SELECT
                        lg."MaLuot",
                        lg."MaThe",
                        lg."MaCho",
                        lg."MaLoai",
                        lg."BienSoVao",
                        lg."GioVao"
                    FROM "LUOT_GUI" lg
                    JOIN "THE_RFID" th
                        ON lg."MaThe" = th."MaThe"
                    WHERE lg."MaLuot" = :ma_luot
                      AND lg."TrangThai" = 'DangGui'
                      AND th."TrangThai" = 'DangSuDung'
                """),
                {"ma_luot": ma_luot}
            ).mappings().first()

            if xe is None:
                raise LoiXuLyXeRa(
                    "Khong tim thay luot gui dang hoat dong."
                )

            if (
                xe["MaLoai"]
                not in LOAI_XE_THEO_TRAM_RA[ma_tram]
            ):
                raise LoiXuLyXeRa(
                    "Xe khong thuoc nhom cua tram nay."
                )

            gio_tinh_phi = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()

            phi_mat_the = self._lay_phi_mat_the(
                session,
                xe["MaLoai"],
                xe["GioVao"].date(),
            )

            thong_tin_xe = dict(xe)

        phi_gui = self.payment_service.tinh_phi_gui_xe(
            ma_loai=thong_tin_xe["MaLoai"],
            gio_vao=thong_tin_xe["GioVao"],
            gio_ra=gio_tinh_phi,
        )["PhiGuiXe"]

        return {
            "MaLuot": thong_tin_xe["MaLuot"],
            "MaThe": thong_tin_xe["MaThe"],
            "MaCho": thong_tin_xe["MaCho"],
            "BienSoVao": thong_tin_xe["BienSoVao"],
            "GioVao": thong_tin_xe["GioVao"],
            "ThoiDiemTinhPhi": gio_tinh_phi,
            "PhiGuiXe": phi_gui,
            "PhiMatThe": phi_mat_the,
            "TongTienTamTinh": phi_gui + phi_mat_the,
        }

    def xac_nhan_mat_the(
        self,
        nguoi_dung,
        ma_tram,
        ma_luot,
        bien_so_ra,
        ho_ten_khach,
        so_cccd,
        so_giay_dang_ky_xe,
        so_tien_da_thu,
        da_xac_minh_giay_to=False,
        ghi_chu=None,
    ):
        """
        Lap bien ban, thanh toan, khoa the mat
        va hoan tat luot gui trong mot giao dich.
        """
        self.kiem_tra_tram(ma_tram)

        bien_so_ra = bien_so_ra.strip().upper()
        ho_ten_khach = ho_ten_khach.strip()
        so_cccd = so_cccd.strip()
        so_giay_dang_ky_xe = (
            so_giay_dang_ky_xe.strip()
        )

        if not da_xac_minh_giay_to:
            raise LoiXuLyXeRa(
                "Chua xac minh giay to cua khach."
            )

        if not ho_ten_khach or len(ho_ten_khach) > 100:
            raise LoiXuLyXeRa(
                "Ho ten khach khong hop le."
            )

        if len(so_cccd) != 12 or not so_cccd.isdigit():
            raise LoiXuLyXeRa(
                "CCCD phai gom 12 chu so."
            )

        if (
            not so_giay_dang_ky_xe
            or len(so_giay_dang_ky_xe) > 50
        ):
            raise LoiXuLyXeRa(
                "Can nhap so giay dang ky xe."
            )

        if not bien_so_ra or len(bien_so_ra) > 20:
            raise LoiXuLyXeRa(
                "Bien so xe ra khong hop le."
            )

        try:
            tien_da_thu = Decimal(
                str(so_tien_da_thu)
            )
        except Exception as exc:
            raise LoiXuLyXeRa(
                "So tien da thu khong hop le."
            ) from exc

        if (
            not tien_da_thu.is_finite()
            or tien_da_thu < 0
        ):
            raise LoiXuLyXeRa(
                "So tien da thu khong hop le."
            )

        ma_bbmt = "BBMT" + uuid4().hex[:16].upper()
        ma_phieu = "PT" + uuid4().hex[:18].upper()

        with SessionLocal.begin() as session:
            tai_khoan = self.kiem_tra_tai_khoan(
                session, nguoi_dung
            )

            if tai_khoan["VaiTro"] != "QuanLy":
                raise LoiXuLyXeRa(
                    "Chi quan ly duoc phep xac nhan mat the."
                )

            # Khoa luot gui va the de tranh xu ly 2 lan
            xe = session.execute(
                text("""
                    SELECT
                        lg."MaLuot",
                        lg."MaThe",
                        lg."MaCho",
                        lg."MaLoai",
                        lg."BienSoVao",
                        lg."GioVao"
                    FROM "LUOT_GUI" lg
                    JOIN "THE_RFID" th
                        ON lg."MaThe" = th."MaThe"
                    WHERE lg."MaLuot" = :ma_luot
                      AND lg."TrangThai" = 'DangGui'
                      AND th."TrangThai" = 'DangSuDung'
                    FOR UPDATE OF lg, th
                """),
                {"ma_luot": ma_luot}
            ).mappings().first()

            if xe is None:
                raise LoiXuLyXeRa(
                    "Luot gui da xu ly hoac khong ton tai."
                )

            if (
                xe["MaLoai"]
                not in LOAI_XE_THEO_TRAM_RA[ma_tram]
            ):
                raise LoiXuLyXeRa(
                    "Xe khong thuoc nhom cua tram nay."
                )

            if (
                self.chuan_hoa_bien_so(xe["BienSoVao"])
                != self.chuan_hoa_bien_so(bien_so_ra)
            ):
                raise LoiXuLyXeRa(
                    "Bien so khong trung khop. "
                    "Can xu ly su co rieng."
                )

            gio_ra = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()

            phi_gui = (
                self.payment_service.tinh_phi_gui_xe(
                    ma_loai=xe["MaLoai"],
                    gio_vao=xe["GioVao"],
                    gio_ra=gio_ra,
                )["PhiGuiXe"]
            )

            phi_mat_the = self._lay_phi_mat_the(
                session,
                xe["MaLoai"],
                xe["GioVao"].date(),
            )

            tong_tien = phi_gui + phi_mat_the

            if tien_da_thu != tong_tien:
                raise LoiXuLyXeRa(
                    f"Tong tien hien tai la {tong_tien} VND. "
                    "Vui long kiem tra lai."
                )

            # 1. Lap bien ban mat the
            session.execute(
                text("""
                    INSERT INTO "BIEN_BAN_MAT_THE" (
                        "MaBBMT",
                        "MaLuot",
                        "MaNVLap",
                        "NgayLap",
                        "HoTenKhach",
                        "SoCCCD",
                        "SoGiayDangKyXe",
                        "GhiChu"
                    )
                    VALUES (
                        :ma_bbmt,
                        :ma_luot,
                        :ma_nv,
                        CURRENT_DATE,
                        :ho_ten,
                        :cccd,
                        :giay_dang_ky,
                        :ghi_chu
                    )
                """),
                {
                    "ma_bbmt": ma_bbmt,
                    "ma_luot": xe["MaLuot"],
                    "ma_nv": tai_khoan["MaNV"],
                    "ho_ten": ho_ten_khach,
                    "cccd": so_cccd,
                    "giay_dang_ky": so_giay_dang_ky_xe,
                    "ghi_chu": ghi_chu,
                }
            )

            # 2. Hoan tat luot gui
            session.execute(
                text("""
                    UPDATE "LUOT_GUI"
                    SET "GioRa" = :gio_ra,
                        "TrangThai" = 'DaRa'
                    WHERE "MaLuot" = :ma_luot
                """),
                {
                    "gio_ra": gio_ra,
                    "ma_luot": xe["MaLuot"],
                }
            )

            # 3. Lap phieu thanh toan
            session.execute(
                text("""
                    INSERT INTO "PHIEU_THANH_TOAN" (
                        "MaPhieu",
                        "MaLuot",
                        "MaNVThu",
                        "GioRa",
                        "BienSoNhanDienRa",
                        "BienSoRa",
                        "AnhRa",
                        "KetQuaDoiChieu",
                        "PhiMatThe",
                        "SoTien"
                    )
                    VALUES (
                        :ma_phieu,
                        :ma_luot,
                        :ma_nv,
                        :gio_ra,
                        NULL,
                        :bien_so_ra,
                        NULL,
                        'TrungKhop',
                        :phi_mat_the,
                        :tong_tien
                    )
                """),
                {
                    "ma_phieu": ma_phieu,
                    "ma_luot": xe["MaLuot"],
                    "ma_nv": tai_khoan["MaNV"],
                    "gio_ra": gio_ra,
                    "bien_so_ra": bien_so_ra,
                    "phi_mat_the": phi_mat_the,
                    "tong_tien": tong_tien,
                }
            )

            # 4. The bi mat khong duoc tai su dung
            session.execute(
                text("""
                    UPDATE "THE_RFID"
                    SET "TrangThai" = 'Mat'
                    WHERE "MaThe" = :ma_the
                """),
                {"ma_the": xe["MaThe"]}
            )

            # 5. Giai phong cho dau
            session.execute(
                text("""
                    UPDATE "CHO_DAU"
                    SET "TrangThai" = 'Trong'
                    WHERE "MaCho" = :ma_cho
                """),
                {"ma_cho": xe["MaCho"]}
            )

        return {
            "MaBBMT": ma_bbmt,
            "MaPhieu": ma_phieu,
            "MaLuot": xe["MaLuot"],
            "MaThe": xe["MaThe"],
            "PhiGuiXe": phi_gui,
            "PhiMatThe": phi_mat_the,
            "TongTien": tong_tien,
            "TrangThaiLuot": "DaRa",
            "TrangThaiThe": "Mat",
        }