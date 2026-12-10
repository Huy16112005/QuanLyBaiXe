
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

    @staticmethod
    def co_quyen(nguoi_dung, vai_tro: str) -> bool:
        """Kiem tra quyen truy cap theo vai tro."""
        if not nguoi_dung:
            return False

        return nguoi_dung.get("VaiTro") == vai_tro
