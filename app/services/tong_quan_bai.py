
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import text

from app.database.ket_noi import SessionLocal
from app.services.thanh_toan import (
    PaymentService,
    LoiTinhPhi,
)


TEN_LOAI_XE = {
    "LX01": "Xe máy",
    "LX02": "Xe khách",
    "LX03": "Xe tải",
    "LX04": "Xe container",
}


class LoiTongQuanBai(Exception):
    """Lỗi nghiệp vụ tổng quan bãi xe."""


class TongQuanBaiService:
    def __init__(self):
        self.dich_vu_thanh_toan = PaymentService()

    @staticmethod
    def kiem_tra_quyen(session, nguoi_dung):
        if not nguoi_dung:
            raise LoiTongQuanBai(
                "Bạn chưa đăng nhập."
            )

        ma_tk = nguoi_dung.get("MaTK")
        ma_nv = nguoi_dung.get("MaNV")

        if not ma_tk or not ma_nv:
            raise LoiTongQuanBai(
                "Thông tin tài khoản không hợp lệ."
            )

        vai_tro = session.execute(
            text("""
                SELECT tk."VaiTro"
                FROM "TAI_KHOAN" tk
                JOIN "NHAN_VIEN" nv
                    ON nv."MaNV" = tk."MaNV"
                WHERE tk."MaTK" = :ma_tk
                  AND tk."MaNV" = :ma_nv
                  AND tk."TrangThai" = 'HoatDong'
                  AND nv."TrangThaiLamViec" = 'DangLam'
            """),
            {
                "ma_tk": ma_tk,
                "ma_nv": ma_nv,
            },
        ).scalar_one_or_none()

        if vai_tro != "QuanLy":
            raise LoiTongQuanBai(
                "Chỉ quản lý được xem tổng quan bãi."
            )

    def lay_tong_quan(self, nguoi_dung):
        """
        Lấy hiện trạng toàn bộ bãi xe.

        Chỉ đọc PostgreSQL.
        Không thay đổi dữ liệu gửi xe.
        """

        with SessionLocal() as session:
            self.kiem_tra_quyen(
                session, nguoi_dung
            )

            # Dùng thời gian từ PostgreSQL.
            thoi_diem = session.execute(
                text("SELECT LOCALTIMESTAMP")
            ).scalar_one()

            # Thống kê số chỗ của từng loại xe.
            thong_ke = session.execute(
                text("""
                    SELECT
                        lx."MaLoai",
                        lx."TenLoai",
                        COUNT(cd."MaCho") AS "TongCho",

                        COUNT(cd."MaCho") FILTER (
                            WHERE cd."TrangThai" = 'Trong'
                        ) AS "ChoTrong",

                        COUNT(cd."MaCho") FILTER (
                            WHERE cd."TrangThai" = 'DaChiem'
                        ) AS "ChoDaChiem"

                    FROM "LOAI_XE" lx

                    LEFT JOIN "KHU_VUC" kv
                        ON kv."MaLoai" = lx."MaLoai"

                    LEFT JOIN "CHO_DAU" cd
                        ON cd."MaKhu" = kv."MaKhu"

                    WHERE lx."MaLoai" IN (
                        'LX01', 'LX02', 'LX03', 'LX04'
                    )

                    GROUP BY
                        lx."MaLoai",
                        lx."TenLoai"
                """)
            ).mappings().all()

            # Lấy những xe chưa ra khỏi bãi.
            cac_xe = session.execute(
                text("""
                    SELECT
                        lg."MaLuot",
                        lg."BienSoVao",
                        lg."MaLoai",
                        lg."MaCho",
                        lg."GioVao",
                        kv."TenKhu"

                    FROM "LUOT_GUI" lg

                    JOIN "CHO_DAU" cd
                        ON cd."MaCho" = lg."MaCho"

                    JOIN "KHU_VUC" kv
                        ON kv."MaKhu" = cd."MaKhu"

                    WHERE lg."TrangThai" = 'DangGui'

                    ORDER BY lg."GioVao" DESC, lg."MaLuot" DESC
                """)
            ).mappings().all()

        # Chuẩn hóa thống kê đủ 4 loại xe.
        thong_ke_theo_loai = {
            ma_loai: {
                "MaLoai": ma_loai,
                "TenLoai": ten_loai,
                "TongCho": 0,
                "ChoTrong": 0,
                "ChoDaChiem": 0,
            }
            for ma_loai, ten_loai
            in TEN_LOAI_XE.items()
        }

        for dong in thong_ke:
            ma_loai = dong["MaLoai"]

            thong_ke_theo_loai[ma_loai] = {
                "MaLoai": ma_loai,
                "TenLoai": TEN_LOAI_XE[ma_loai],
                "TongCho": int(dong["TongCho"]),
                "ChoTrong": int(dong["ChoTrong"]),
                "ChoDaChiem": int(
                    dong["ChoDaChiem"]
                ),
            }

        danh_sach_xe = []
        tong_tien_tam_thu = Decimal("0")
        so_xe_chua_tinh_duoc_phi = 0

        for dong in cac_xe:
            xe = dict(dong)

            gio_vao = xe["GioVao"]

            thoi_gian_gui = max(
                0,
                int(
                    (thoi_diem - gio_vao)
                    .total_seconds() // 60
                ),
            )

            xe["TenLoai"] = TEN_LOAI_XE.get(
                xe["MaLoai"],
                xe["MaLoai"],
            )

            xe["SoPhutDaGui"] = thoi_gian_gui
            xe["TienTamThu"] = None
            xe["LoiTinhPhi"] = None

            try:
                # Tránh thời điểm ra <= giờ vào.
                # Thường chỉ xảy ra khi vừa nhận xe.
                gio_tinh_phi = max(
                    thoi_diem,
                    gio_vao + timedelta(seconds=1),
                )

                ket_qua = (
                    self.dich_vu_thanh_toan
                    .tinh_phi_gui_xe(
                        ma_loai=xe["MaLoai"],
                        gio_vao=gio_vao,
                        gio_ra=gio_tinh_phi,
                    )
                )

                tien = ket_qua["PhiGuiXe"]

                xe["TienTamThu"] = tien
                tong_tien_tam_thu += tien

            except LoiTinhPhi as loi:
                xe["LoiTinhPhi"] = str(loi)
                so_xe_chua_tinh_duoc_phi += 1

            danh_sach_xe.append(xe)

        return {
            "ThoiDiemCapNhat": thoi_diem,
            "ThongKeTheoLoai": list(
                thong_ke_theo_loai.values()
            ),
            "TongCho": sum(
                x["TongCho"]
                for x in thong_ke_theo_loai.values()
            ),
            "TongChoTrong": sum(
                x["ChoTrong"]
                for x in thong_ke_theo_loai.values()
            ),
            "TongXeDangGui": len(danh_sach_xe),
            "TongTienTamThu": tong_tien_tam_thu,
            "SoXeChuaTinhDuocPhi": (
                so_xe_chua_tinh_duoc_phi
            ),
            "DanhSachXe": danh_sach_xe,
        }
