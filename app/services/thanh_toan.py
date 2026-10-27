
import math
from datetime import datetime
from decimal import Decimal

from sqlalchemy import text

from app.database.ket_noi import SessionLocal


CAC_BAC_PHUT = (60, 120, 240, 480, 720, 1440)


class LoiTinhPhi(Exception):
    """Loi trong qua trinh tinh phi gui xe."""


class PaymentService:
    """Tinh phi theo 6 bac thoi gian da luu trong BANG_GIA."""

    def tinh_phi_gui_xe(
        self,
        ma_loai: str,
        gio_vao: datetime,
        gio_ra: datetime,
    ) -> dict:

        if gio_ra <= gio_vao:
            raise LoiTinhPhi(
                "Gio ra phai lon hon gio vao."
            )

        # Lam tron len den phut tiep theo
        so_phut = math.ceil(
            (gio_ra - gio_vao).total_seconds() / 60
        )

        with SessionLocal() as session:
            # Lay 6 bac gia moi nhat co hieu luc
            # tai ngay xe vao bai.
            cac_muc_gia = session.execute(
                text("""
                    SELECT
                        "SoPhutToiDa",
                        "DonGia",
                        "NgayApDung"
                    FROM "BANG_GIA"
                    WHERE "MaLoai" = :ma_loai
                      AND "NgayApDung" = (
                          SELECT MAX("NgayApDung")
                          FROM "BANG_GIA"
                          WHERE "MaLoai" = :ma_loai
                            AND "NgayApDung" <= :ngay_vao
                      )
                """),
                {
                    "ma_loai": ma_loai,
                    "ngay_vao": gio_vao.date(),
                }
            ).mappings().all()

        if not cac_muc_gia:
            raise LoiTinhPhi(
                "Chua co bang gia co hieu luc cho loai xe."
            )

        bang_gia = {
            int(muc["SoPhutToiDa"]): Decimal(
                str(muc["DonGia"])
            )
            for muc in cac_muc_gia
        }

        if set(bang_gia) != set(CAC_BAC_PHUT):
            raise LoiTinhPhi(
                "Bang gia chua du 6 bac thoi gian."
            )

        # Moi chu ky du 24 gio tinh theo gia 1440 phut
        so_chu_ky, so_phut_le = divmod(so_phut, 1440)

        tien_gui = (
            bang_gia[1440] * so_chu_ky
        )

        # Phan thoi gian le duoc tinh theo bac tuong ung
        if so_phut_le > 0:
            for bac_phut in CAC_BAC_PHUT:
                if so_phut_le <= bac_phut:
                    tien_gui += bang_gia[bac_phut]
                    break

        return {
            "MaLoai": ma_loai,
            "TongSoPhut": so_phut,
            "SoChuKy24Gio": so_chu_ky,
            "SoPhutLe": so_phut_le,
            "PhiGuiXe": tien_gui,
            "NgayApDung": cac_muc_gia[0]["NgayApDung"],
        }
