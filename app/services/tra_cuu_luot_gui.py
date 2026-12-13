"""Tra cứu lịch sử lượt gửi và thanh toán (chỉ đọc)."""

from datetime import datetime, time, timedelta
from sqlalchemy import text

from app.database.ket_noi import SessionLocal


class LoiTraCuuLuotGui(Exception):
    """Lỗi nghiệp vụ khi quản lý tra cứu lịch sử."""


class TraCuuLuotGuiService:
    GIOI_HAN = 25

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
                 ma_loai="", tu_ngay=None, den_ngay=None, *, theo_ngay="vao", trang=1, xuat=False):
        """Tra cứu theo trang hoặc lấy toàn bộ dữ liệu để xuất Excel."""
        if theo_ngay not in ("vao", "ra"):
            raise LoiTraCuuLuotGui("Kiểu ngày không hợp lệ.")
        if trang_thai not in ("", "DangGui", "DaRa"):
            raise LoiTraCuuLuotGui("Trạng thái lượt gửi không hợp lệ.")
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
            # Tìm theo biển số hoặc mã lượt. Escape ký tự LIKE.
            khong_dau = tu_khoa.upper().replace("-", "").replace(".", "").replace(" ", "")
            def thoat(s):
                return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            tham_so["tim"] = f"%{thoat(tu_khoa)}%"
            tham_so["tim_bien_so"] = f"%{thoat(khong_dau)}%"
            dieu_kien.append('''(
                lg."BienSoVao" ILIKE :tim ESCAPE '\\'
                OR lg."MaLuot" ILIKE :tim ESCAPE '\\'
                
                OR UPPER(regexp_replace(COALESCE(lg."BienSoVao", ''),
                    '[^A-Za-z0-9]', '', 'g')) LIKE :tim_bien_so ESCAPE '\\'
            )''')

        if trang_thai:
            dieu_kien.append('lg."TrangThai" = :trang_thai')
            tham_so["trang_thai"] = trang_thai
        if ma_loai:
            dieu_kien.append('lg."MaLoai" = :ma_loai')
            tham_so["ma_loai"] = ma_loai
        if tu_ngay is not None:
            cot_ngay = 'lg."GioRa"' if theo_ngay == "ra" else 'lg."GioVao"'
            dieu_kien.append(f'{cot_ngay} >= :tu_gio AND {cot_ngay} < :den_gio')
            tham_so["tu_gio"] = datetime.combine(tu_ngay, time.min)
            tham_so["den_gio"] = datetime.combine(den_ngay + timedelta(days=1), time.min)

        where_sql = "WHERE " + " AND ".join(dieu_kien) if dieu_kien else ""

        cot_sap_xep = 'lg."GioRa"' if theo_ngay == "ra" and tu_ngay is not None else 'lg."GioVao"'
        sql = f'''
            SELECT
                lg."MaLuot", lg."BienSoVao", lg."MaLoai",
                lx."TenLoai", lg."MaCho", kv."TenKhu",
                lg."GioVao", lg."GioRa", lg."TrangThai",
                lg."MaThe", th."MaRFID",
                nv_vao."HoTen" AS "NhanVienVao",
                lg."GioRa" AS "GioThanhToan",
                lg."MaNVThu", nv_thu."HoTen" AS "NhanVienThu",
                lg."BienSoRa", lg."KetQuaDoiChieu",
                COALESCE(bb."PhiMatThe", 0) AS "PhiMatThe", lg."SoTien",
                bb."MaBBMT"
            FROM "LUOT_GUI" lg
            LEFT JOIN "LOAI_XE" lx ON lx."MaLoai" = lg."MaLoai"
            LEFT JOIN "CHO_DAU" cd ON cd."MaCho" = lg."MaCho"
            LEFT JOIN "KHU_VUC" kv ON kv."MaKhu" = cd."MaKhu"
            LEFT JOIN "THE_RFID" th ON th."MaThe" = lg."MaThe"
            LEFT JOIN "NHAN_VIEN" nv_vao ON nv_vao."MaNV" = lg."MaNV"
            LEFT JOIN "NHAN_VIEN" nv_thu ON nv_thu."MaNV" = lg."MaNVThu"
            LEFT JOIN "BIEN_BAN_MAT_THE" bb ON bb."MaLuot" = lg."MaLuot"
            {where_sql}
            ORDER BY {cot_sap_xep} DESC, lg."MaLuot" DESC
        '''

        with SessionLocal() as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            if xuat:
                return [dict(d) for d in session.execute(text(sql), tham_so).mappings()]
            # Dem tren toan bo ket qua loc, khong phu thuoc trang hien thi.
            dem = session.execute(text(f"""
                SELECT COUNT(*) AS tong,
                    COUNT(*) FILTER (WHERE lg."TrangThai"='DangGui') AS dang_gui,
                    COUNT(*) FILTER (WHERE lg."TrangThai"='DaRa') AS da_ra
                FROM "LUOT_GUI" lg {where_sql}
            """), tham_so).mappings().one()
            tong_trang = max(1, (dem["tong"] + self.GIOI_HAN - 1)//self.GIOI_HAN)
            trang = min(max(1, int(trang)), tong_trang)
            tham_so["bo"] = (trang-1)*self.GIOI_HAN
            rows = [dict(d) for d in session.execute(text(sql+" LIMIT :gioi_han OFFSET :bo"), tham_so).mappings()]
            return {"danh_sach": rows, "trang": trang, "tong_trang": tong_trang, **dict(dem)}

    def lay_phieu_cong_ra(self, nguoi_dung, ma_luot):
        """Chỉ đọc lượt đã thanh toán của chính nhân viên thu tiền."""
        nguoi_dung = nguoi_dung or {}
        if nguoi_dung.get("VaiTro") != "NhanVien" or not ma_luot:
            raise LoiTraCuuLuotGui("Không có lượt thanh toán hợp lệ.")
        with SessionLocal() as session:
            row = session.execute(text('''
                SELECT lg."MaLuot", lg."BienSoVao", lx."TenLoai",
                       lg."GioVao", lg."GioRa", lg."TrangThai", lg."SoTien",
                       nv."HoTen" AS "NhanVienThu",
                       COALESCE(bb."PhiMatThe", 0) AS "PhiMatThe"
                FROM "LUOT_GUI" lg
                JOIN "LOAI_XE" lx ON lx."MaLoai" = lg."MaLoai"
                JOIN "NHAN_VIEN" nv ON nv."MaNV" = lg."MaNVThu"
                JOIN "TAI_KHOAN" tk ON tk."MaNV" = nv."MaNV"
                LEFT JOIN "BIEN_BAN_MAT_THE" bb ON bb."MaLuot" = lg."MaLuot"
                WHERE lg."MaLuot" = :ma_luot
                  AND lg."TrangThai" = 'DaRa'
                  AND lg."GioRa" IS NOT NULL
                  AND lg."SoTien" IS NOT NULL
                  AND tk."MaTK" = :ma_tk AND nv."MaNV" = :ma_nv
                  AND tk."VaiTro" = 'NhanVien'
                  AND tk."TrangThai" = 'HoatDong'
                  AND nv."TrangThaiLamViec" = 'DangLam'
            '''), {
                "ma_luot": ma_luot,
                "ma_tk": nguoi_dung.get("MaTK"),
                "ma_nv": nguoi_dung.get("MaNV"),
            }).mappings().one_or_none()
        if row is None:
            raise LoiTraCuuLuotGui("Không tìm thấy lượt đã thanh toán của nhân viên này.")
        return dict(row)
