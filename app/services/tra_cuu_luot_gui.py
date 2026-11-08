"""Tra cứu lịch sử lượt gửi và phiếu thanh toán (chỉ đọc)."""

from datetime import datetime, time, timedelta
from sqlalchemy import text

from app.database.ket_noi import SessionLocal


class LoiTraCuuLuotGui(Exception):
    """Lỗi nghiệp vụ khi quản lý tra cứu lịch sử."""


class TraCuuLuotGuiService:
    GIOI_HAN = 500

    @staticmethod
    def _kiem_tra_quyen(session, nguoi_dung):
        nguoi_dung = nguoi_dung or {}
        if nguoi_dung.get("VaiTro") != "QuanLy":
            raise LoiTraCuuLuotGui("Chỉ quản lý được xem lịch sử lượt gửi.")

        hop_le = session.execute(text('''
            SELECT 1
            FROM "TAI_KHOAN" tk
            JOIN "NHAN_VIEN" nv ON nv."MaNV" = tk."MaNV"
            WHERE tk."MaTK" = :ma_tk
              AND tk."MaNV" = :ma_nv
              AND tk."VaiTro" = 'QuanLy'
              AND tk."TrangThai" = 'HoatDong'
              AND nv."TrangThaiLamViec" = 'DangLam'
        '''), {
            "ma_tk": nguoi_dung.get("MaTK"),
            "ma_nv": nguoi_dung.get("MaNV"),
        }).first()

        if not hop_le:
            raise LoiTraCuuLuotGui("Phiên quản lý không hợp lệ hoặc đã bị khóa.")

    def tim_kiem(self, nguoi_dung, tu_khoa="", trang_thai="",
                 thanh_toan="", ma_loai="", tu_ngay=None, den_ngay=None):
        """Trả về tối đa 500 lượt mới nhất theo bộ lọc; không sửa dữ liệu."""
        if trang_thai not in ("", "DangGui", "DaRa"):
            raise LoiTraCuuLuotGui("Trạng thái lượt gửi không hợp lệ.")
        if thanh_toan not in ("", "da_thu", "chua_co_phieu"):
            raise LoiTraCuuLuotGui("Bộ lọc thanh toán không hợp lệ.")
        if ma_loai not in ("", "LX01", "LX02", "LX03", "LX04"):
            raise LoiTraCuuLuotGui("Loại xe không hợp lệ.")
        if (tu_ngay is None) != (den_ngay is None):
            raise LoiTraCuuLuotGui("Phải chọn đủ ngày bắt đầu và ngày kết thúc.")
        if tu_ngay and tu_ngay > den_ngay:
            raise LoiTraCuuLuotGui("Ngày bắt đầu không được sau ngày kết thúc.")

        tu_khoa = str(tu_khoa or "").strip()[:100]
        dieu_kien = []
        tham_so = {"gioi_han": self.GIOI_HAN}

        if tu_khoa:
            # Tìm theo biển số, mã lượt hoặc mã phiếu. Escape ký tự LIKE.
            khong_dau = tu_khoa.upper().replace("-", "").replace(".", "").replace(" ", "")
            def thoat(s):
                return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            tham_so["tim"] = f"%{thoat(tu_khoa)}%"
            tham_so["tim_bien_so"] = f"%{thoat(khong_dau)}%"
            dieu_kien.append('''(
                lg."BienSoVao" ILIKE :tim ESCAPE '\\'
                OR lg."MaLuot" ILIKE :tim ESCAPE '\\'
                OR pt."MaPhieu" ILIKE :tim ESCAPE '\\'
                OR UPPER(regexp_replace(COALESCE(lg."BienSoVao", ''),
                    '[^A-Za-z0-9]', '', 'g')) LIKE :tim_bien_so ESCAPE '\\'
            )''')

        if trang_thai:
            dieu_kien.append('lg."TrangThai" = :trang_thai')
            tham_so["trang_thai"] = trang_thai
        if thanh_toan == "da_thu":
            dieu_kien.append('pt."MaPhieu" IS NOT NULL')
        elif thanh_toan == "chua_co_phieu":
            dieu_kien.append('pt."MaPhieu" IS NULL')
        if ma_loai:
            dieu_kien.append('lg."MaLoai" = :ma_loai')
            tham_so["ma_loai"] = ma_loai
        if tu_ngay is not None:
            dieu_kien.append('lg."GioVao" >= :tu_gio AND lg."GioVao" < :den_gio')
            tham_so["tu_gio"] = datetime.combine(tu_ngay, time.min)
            tham_so["den_gio"] = datetime.combine(den_ngay + timedelta(days=1), time.min)

        where_sql = "WHERE " + " AND ".join(dieu_kien) if dieu_kien else ""

        sql = f'''
            SELECT
                lg."MaLuot", lg."BienSoVao", lg."MaLoai",
                lx."TenLoai", lg."MaCho", kv."TenKhu",
                lg."GioVao", lg."GioRa", lg."TrangThai",
                lg."MaThe", th."MaRFID",
                nv_vao."HoTen" AS "NhanVienVao",
                pt."MaPhieu", pt."GioRa" AS "GioThanhToan",
                pt."MaNVThu", nv_thu."HoTen" AS "NhanVienThu",
                pt."BienSoRa", pt."KetQuaDoiChieu",
                pt."PhiMatThe", pt."SoTien",
                bb."MaBBMT"
            FROM "LUOT_GUI" lg
            LEFT JOIN "LOAI_XE" lx ON lx."MaLoai" = lg."MaLoai"
            LEFT JOIN "CHO_DAU" cd ON cd."MaCho" = lg."MaCho"
            LEFT JOIN "KHU_VUC" kv ON kv."MaKhu" = cd."MaKhu"
            LEFT JOIN "THE_RFID" th ON th."MaThe" = lg."MaThe"
            LEFT JOIN "NHAN_VIEN" nv_vao ON nv_vao."MaNV" = lg."MaNV"
            LEFT JOIN LATERAL (
                SELECT p."MaPhieu", p."MaNVThu", p."GioRa",
                       p."BienSoRa", p."KetQuaDoiChieu",
                       p."PhiMatThe", p."SoTien"
                FROM "PHIEU_THANH_TOAN" p
                WHERE p."MaLuot" = lg."MaLuot"
                ORDER BY p."GioRa" DESC NULLS LAST, p."MaPhieu" DESC
                LIMIT 1
            ) pt ON TRUE
            LEFT JOIN "NHAN_VIEN" nv_thu ON nv_thu."MaNV" = pt."MaNVThu"
            LEFT JOIN "BIEN_BAN_MAT_THE" bb ON bb."MaLuot" = lg."MaLuot"
            {where_sql}
            ORDER BY lg."GioVao" DESC, lg."MaLuot" DESC
            LIMIT :gioi_han
        '''

        with SessionLocal() as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            return [dict(d) for d in session.execute(text(sql), tham_so).mappings().all()]
