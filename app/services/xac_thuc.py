
import bcrypt
from sqlalchemy import text

from app.database.ket_noi import SessionLocal


def kiem_tra_mat_khau_moi(mat_khau):
    """Chinh sach chung cho dat lai va tu doi mat khau (bcrypt)."""
    if not isinstance(mat_khau, str) or len(mat_khau) < 8 or not mat_khau.strip():
        raise ValueError("Mật khẩu mới phải có ít nhất 8 ký tự.")
    if len(mat_khau.encode("utf-8")) > 72:
        raise ValueError("Mật khẩu mới không được vượt quá 72 byte UTF-8.")


class AuthService:
    """Xu ly dang nhap va xac thuc tai khoan."""

    def dang_nhap(self, ten_dang_nhap: str, mat_khau: str):
        """
        Tra ve thong tin nguoi dung neu dang nhap thanh cong.
        Tra ve None neu thong tin dang nhap khong hop le.
        """

        ten_dang_nhap = ten_dang_nhap.strip()

        if not ten_dang_nhap or not mat_khau:
            return None

        with SessionLocal() as session:
            ket_qua = session.execute(
                text("""
                    SELECT
                        tk."MaTK",
                        tk."MaNV",
                        tk."TenDangNhap",
                        tk."MatKhauMaHoa",
                        tk."VaiTro",
                        tk."TrangThai",
                        nv."HoTen",
                        nv."ChucVu",
                        nv."TrangThaiLamViec"
                    FROM "TAI_KHOAN" tk
                    JOIN "NHAN_VIEN" nv
                        ON tk."MaNV" = nv."MaNV"
                    WHERE tk."TenDangNhap" = :ten_dang_nhap
                """),
                {"ten_dang_nhap": ten_dang_nhap}
            ).mappings().first()

        if ket_qua is None:
            return None

        if ket_qua["TrangThai"] != "HoatDong":
            return None

        if ket_qua["TrangThaiLamViec"] != "DangLam":
            return None
        
        # Chỉ cho phép hai vai trò hợp lệ đăng nhập.
        if ket_qua["VaiTro"] not in ("QuanLy", "NhanVien"):
            return None

        # Kiem tra mat khau voi chuoi bcrypt da luu
        mat_khau_hop_le = bcrypt.checkpw(
            mat_khau.encode("utf-8"),
            ket_qua["MatKhauMaHoa"].encode("utf-8")
        )

        if not mat_khau_hop_le:
            return None

        # Khong tra ve mat khau da bam cho giao dien
        return {
            "MaTK": ket_qua["MaTK"],
            "MaNV": ket_qua["MaNV"],
            "TenDangNhap": ket_qua["TenDangNhap"],
            "HoTen": ket_qua["HoTen"],
            "ChucVu": ket_qua["ChucVu"],
            "VaiTro": ket_qua["VaiTro"]
        }

    def doi_mat_khau(self, nguoi_dung, mat_khau_cu, mat_khau_moi):
        kiem_tra_mat_khau_moi(mat_khau_moi)
        if not mat_khau_cu:
            raise ValueError("Vui lòng nhập mật khẩu hiện tại.")

        with SessionLocal.begin() as session:
            tk = session.execute(
                text("""
                    SELECT tk."MaTK", tk."MatKhauMaHoa"
                    FROM "TAI_KHOAN" tk
                    JOIN "NHAN_VIEN" nv ON nv."MaNV" = tk."MaNV"
                    WHERE tk."MaTK" = :ma_tk
                      AND tk."MaNV" = :ma_nv
                      AND tk."VaiTro" = :vai_tro
                      AND tk."VaiTro" IN ('NhanVien', 'QuanLy')
                      AND tk."TrangThai" = 'HoatDong'
                      AND nv."TrangThaiLamViec" = 'DangLam'
                    FOR UPDATE OF tk
                """),
                {
                    "ma_tk": nguoi_dung.get("MaTK"),
                    "ma_nv": nguoi_dung.get("MaNV"),
                    "vai_tro": nguoi_dung.get("VaiTro"),
                },
            ).mappings().first()

            if not tk:
                raise ValueError("Phiên đăng nhập không hợp lệ.")
            hash_cu = tk["MatKhauMaHoa"].encode("utf-8")
            cu = mat_khau_cu.encode("utf-8")
            if len(cu) > 72 or not bcrypt.checkpw(cu, hash_cu):
                raise ValueError("Mật khẩu hiện tại không đúng.")
            moi = mat_khau_moi.encode("utf-8")
            if bcrypt.checkpw(moi, hash_cu):
                raise ValueError("Mật khẩu mới phải khác mật khẩu hiện tại.")

            session.execute(
                text("""
                    UPDATE "TAI_KHOAN"
                    SET "MatKhauMaHoa" = :hash
                    WHERE "MaTK" = :ma_tk
                """),
                {
                    "hash": bcrypt.hashpw(moi, bcrypt.gensalt()).decode("utf-8"),
                    "ma_tk": tk["MaTK"],
                },
            )

    @staticmethod
    def co_quyen(nguoi_dung, vai_tro: str) -> bool:
        """Kiem tra quyen truy cap theo vai tro."""
        if not nguoi_dung:
            return False

        return nguoi_dung.get("VaiTro") == vai_tro
