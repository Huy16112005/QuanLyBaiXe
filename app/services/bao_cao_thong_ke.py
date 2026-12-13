"""Thống kê doanh thu thực thu theo thời điểm xe ra."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from app.database.ket_noi import SessionLocal
from app.services.tra_cuu_luot_gui import TraCuuLuotGuiService
from sqlalchemy import text

LOAI_XE = {"LX01": "Xe máy", "LX02": "Xe khách", "LX03": "Xe tải", "LX04": "Xe container"}

def _muc(ten):
    return {"ten": ten, "luot": 0, "gui": Decimal(0), "mat": Decimal(0), "tong": Decimal(0)}

def _cong(m, r):
    for k in ("luot", "gui", "mat", "tong"):
        m[k] += r[k]

class DichVuThongKeDoanhThu:
    def thong_ke(self, nguoi_dung, tu, den, kieu):
        if not isinstance(tu, date) or not isinstance(den, date) or tu > den:
            raise ValueError("Khoảng thời gian không hợp lệ.")
        if (den-tu).days > 3660:
            raise ValueError("Chọn khoảng thời gian tối đa 10 năm.")
        if kieu not in ("ngay", "thang", "nam", "tuychon"):
            raise ValueError("Kiểu thống kê không hợp lệ.")
        nhom = "hour" if kieu == "ngay" else "month" if kieu == "nam" or (den-tu).days >= 62 else "day"
        bat_dau = datetime.combine(tu, time.min)
        ket_thuc = datetime.combine(den + timedelta(days=1), time.min)
        with SessionLocal() as session:
            TraCuuLuotGuiService._kiem_tra_quyen(session, nguoi_dung)
            rows = session.execute(text("""
                SELECT date_trunc(:nhom, lg."GioRa") AS moc,
                    lg."MaLoai" AS loai, COUNT(*) AS luot,
                    SUM(lg."SoTien") AS tong,
                    SUM(COALESCE(bb.phi, 0)) AS mat,
                    SUM(lg."SoTien" - COALESCE(bb.phi, 0)) AS gui
                FROM "LUOT_GUI" lg
                LEFT JOIN LATERAL (
                    SELECT SUM(b."PhiMatThe") AS phi
                    FROM "BIEN_BAN_MAT_THE" b WHERE b."MaLuot" = lg."MaLuot"
                ) bb ON TRUE
                WHERE lg."TrangThai" = 'DaRa' AND lg."SoTien" IS NOT NULL
                    AND lg."GioRa" >= :tu AND lg."GioRa" < :den
                GROUP BY 1, 2 ORDER BY 1, 2
            """), {"nhom":nhom, "tu":bat_dau, "den":ket_thuc}).mappings().all()
            # Bồi thường là chi phí riêng, tính theo ngày lập biên bản.
            # Không JOIN vào lượt gửi để tránh nhân đôi doanh thu hoặc bỏ
            # sót sự cố của xe chưa thanh toán / thanh toán ở kỳ khác.
            boi_thuong = session.execute(text("""
                SELECT COALESCE(SUM("SoTienBoiThuong"), 0)
                FROM "BIEN_BAN_SU_CO"
                WHERE "NgayLap" >= :tu AND "NgayLap" < :den
            """), {"tu":tu, "den":den + timedelta(days=1)}).scalar_one()
            # Cùng quy tắc với DichVuTinhLuong: ca đã xác nhận có mặt,
            # đơn giá có hiệu lực vào ngày bắt đầu ca (kể cả ca đêm).
            luong = session.execute(text("""
                SELECT COALESCE(SUM(gia."DonGiaCa") FILTER (
                    WHERE pc."DaXacNhanCong" AND pc."DuCa"
                ), 0) AS tien_luong,
                COUNT(*) FILTER (
                    WHERE pc."DaXacNhanCong" AND pc."DuCa"
                      AND gia."DonGiaCa" IS NULL
                ) AS thieu_don_gia,
                COUNT(*) FILTER (
                    WHERE NOT COALESCE(pc."DaXacNhanCong", FALSE)
                      AND (pc."Ngay" + ca."GioKetThuc"
                           + CASE WHEN ca."GioKetThuc" <= ca."GioBatDau"
                                  THEN INTERVAL '1 day' ELSE INTERVAL '0 day' END)
                          <= (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh')
                ) AS chua_xac_nhan
                FROM "PHAN_CONG" pc
                JOIN "CA_LAM" ca ON ca."MaCa" = pc."MaCa"
                LEFT JOIN LATERAL (
                    SELECT dg."DonGiaCa"
                    FROM "DON_GIA_CA" dg
                    WHERE dg."MaCa" = pc."MaCa"
                      AND dg."NgayApDungDGC" <= pc."Ngay"
                    ORDER BY dg."NgayApDungDGC" DESC
                    LIMIT 1
                ) gia ON TRUE
                WHERE pc."Ngay" BETWEEN :tu AND :den
            """), {"tu":tu, "den":den}).mappings().one()
        moc = bat_dau.replace(day=1) if nhom == "month" else bat_dau
        theo_tg = {}
        while moc < ket_thuc:
            nhan = moc.strftime("%H:00" if nhom=="hour" else "%m/%Y" if nhom=="month" else "%d/%m")
            theo_tg[moc] = _muc(nhan)
            if nhom == "month":
                moc = moc.replace(year=moc.year+(moc.month==12), month=moc.month%12+1)
            else:
                moc += timedelta(hours=1) if nhom=="hour" else timedelta(days=1)
        theo_loai = {k:_muc(v) for k,v in LOAI_XE.items()}
        tong = _muc("Tổng cộng")
        for r in rows:
            _cong(tong,r)
            _cong(theo_loai.setdefault(r["loai"],_muc(str(r["loai"]))),r)
            _cong(theo_tg[r["moc"]],r)
        tong["boi_thuong"] = Decimal(boi_thuong)
        tong["luong"] = Decimal(luong["tien_luong"])
        tong["chi_phi"] = tong["boi_thuong"] + tong["luong"]
        tong["con_lai"] = tong["tong"] - tong["chi_phi"]
        tong["ca_chua_xac_nhan"] = luong["chua_xac_nhan"]
        tong["ca_thieu_don_gia"] = luong["thieu_don_gia"]
        return {"tu":tu, "den":den, "nhom":nhom, "tong":tong,
                "thoi_gian":list(theo_tg.values()), "loai_xe":list(theo_loai.values())}
