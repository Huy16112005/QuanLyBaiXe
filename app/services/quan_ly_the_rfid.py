"""Quản lý kho thẻ RFID (tách biệt nghiệp vụ báo mất thẻ)."""

from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database.ket_noi import SessionLocal


class LoiQuanLyTheRFID(Exception):
    """Lỗi nghiệp vụ hiển thị cho quản lý."""


TRANG_THAI_THE = ("Trong", "DangSuDung", "BiKhoa", "Mat")


class QuanLyTheRFIDService:
    def __init__(self, nguoi_dung):
        self.nguoi_dung = nguoi_dung or {}

    def _kiem_tra_quyen(self, session):
        if self.nguoi_dung.get("VaiTro") != "QuanLy":
            raise LoiQuanLyTheRFID("Chỉ quản lý được sử dụng chức năng này.")

        hop_le = session.execute(text('''
            SELECT 1
            FROM "TAI_KHOAN" tk
            JOIN "NHAN_VIEN" nv ON nv."MaNV" = tk."MaNV"
            WHERE tk."MaTK" = :ma_tk AND tk."MaNV" = :ma_nv
              AND tk."VaiTro" = 'QuanLy'
              AND tk."TrangThai" = 'HoatDong'
              AND nv."TrangThaiLamViec" = 'DangLam'
        '''), {
            "ma_tk": self.nguoi_dung.get("MaTK"),
            "ma_nv": self.nguoi_dung.get("MaNV"),
        }).first()
        if not hop_le:
            raise LoiQuanLyTheRFID("Phiên quản lý không hợp lệ hoặc đã bị khóa.")

    def lay_danh_sach(self, tu_khoa="", trang_thai="", trang=1):
        """Danh sách thẻ theo bộ lọc, phân trang 25 thẻ."""
        if trang_thai and trang_thai not in TRANG_THAI_THE:
            raise LoiQuanLyTheRFID("Bộ lọc trạng thái thẻ không hợp lệ.")

        tu_khoa = str(tu_khoa or "").strip()[:100]
        tham_so = {"mau": f"%{tu_khoa}%", "trang_thai": trang_thai}
        with SessionLocal() as session:
            self._kiem_tra_quyen(session)
            thong_ke = session.execute(text('''
                SELECT "TrangThai", COUNT(*) AS "SoLuong"
                FROM "THE_RFID"
                GROUP BY "TrangThai"
            ''')).mappings().all()
            tong_so = session.execute(text('''
                SELECT COUNT(*)
                FROM "THE_RFID" t
                WHERE (:trang_thai = '' OR t."TrangThai" = :trang_thai)
                  AND (:mau = '%%' OR t."MaRFID" ILIKE :mau
                       OR t."MaThe" ILIKE :mau
                       OR EXISTS (SELECT 1 FROM "LUOT_GUI" lg
                           WHERE lg."MaThe"=t."MaThe" AND lg."TrangThai"='DangGui'
                             AND lg."BienSoVao" ILIKE :mau))
            '''), tham_so).scalar_one()
            kich_thuoc = 25
            tong_trang = max(1, (tong_so + kich_thuoc - 1)//kich_thuoc)
            trang = min(max(1, int(trang)), tong_trang)
            tham_so.update(gioi_han=kich_thuoc, bo_qua=(trang-1)*kich_thuoc)
            dong = session.execute(text('''
                SELECT t."MaThe", t."MaRFID", t."TrangThai",
                       lg."MaLuot" AS "MaLuotDangGui",
                       lg."BienSoVao" AS "BienSoDangGui",
                       lg."GioVao" AS "GioVaoDangGui",
                       COALESCE(ls."SoLuot", 0) AS "SoLuotSuDung"
                FROM "THE_RFID" t
                LEFT JOIN "LUOT_GUI" lg
                  ON lg."MaThe" = t."MaThe" AND lg."TrangThai" = 'DangGui'
                LEFT JOIN (
                    SELECT "MaThe", COUNT(*) AS "SoLuot"
                    FROM "LUOT_GUI" GROUP BY "MaThe"
                ) ls ON ls."MaThe" = t."MaThe"
                WHERE (:trang_thai = '' OR t."TrangThai" = :trang_thai)
                  AND (:mau = '%%' OR t."MaRFID" ILIKE :mau
                       OR t."MaThe" ILIKE :mau
                       OR lg."BienSoVao" ILIKE :mau)
                ORDER BY t."MaThe"
                LIMIT :gioi_han OFFSET :bo_qua
            '''), tham_so).mappings().all()

        return {
            "thong_ke": {x["TrangThai"]: x["SoLuong"] for x in thong_ke},
            "danh_sach": [dict(x) for x in dong],
            "tong_so": tong_so,
            "trang": trang,
            "tong_trang": tong_trang,
            "kich_thuoc": kich_thuoc,
        }

    def them_the(self, ma_rfid):
        ma_rfid = str(ma_rfid or "").strip()
        if not ma_rfid or len(ma_rfid) > 100:
            raise LoiQuanLyTheRFID("Mã RFID phải có từ 1 đến 100 ký tự.")
        if any(x.isspace() for x in ma_rfid):
            raise LoiQuanLyTheRFID("Mã RFID không được chứa khoảng trắng.")
        # MaThe <=20 ký tự theo bảng THE_RFID; mã RFID từ đầu đọc được giữ nguyên.
        ma_the = "THE" + uuid4().hex[:16].upper()
        try:
            with SessionLocal.begin() as session:
                self._kiem_tra_quyen(session)
                session.execute(text('''
                    INSERT INTO "THE_RFID" ("MaThe", "MaRFID", "TrangThai")
                    VALUES (:ma_the, :ma_rfid, 'Trong')
                '''), {"ma_the": ma_the, "ma_rfid": ma_rfid})
        except IntegrityError as e:
            raise LoiQuanLyTheRFID(
                "Mã RFID này đã được đăng ký hoặc trùng mã thẻ."
            ) from e
        return ma_the

    def doi_trang_thai(self, ma_the, trang_thai_moi):
        """Chỉ khóa thẻ trống hoặc mở khóa thẻ bị khóa; không phục hồi thẻ mất."""
        if trang_thai_moi not in ("Trong", "BiKhoa"):
            raise LoiQuanLyTheRFID("Chỉ hỗ trợ khóa hoặc mở khóa thẻ.")
        with SessionLocal.begin() as session:
            self._kiem_tra_quyen(session)
            the = session.execute(text('''
                SELECT "MaThe", "TrangThai" FROM "THE_RFID"
                WHERE "MaThe" = :ma_the FOR UPDATE
            '''), {"ma_the": ma_the}).mappings().first()
            if the is None:
                raise LoiQuanLyTheRFID("Thẻ không còn tồn tại. Hãy làm mới.")

            cu = the["TrangThai"]
            cho_phep = ((cu, trang_thai_moi) in (
                ("Trong", "BiKhoa"), ("BiKhoa", "Trong")
            ))
            if not cho_phep:
                if cu == "Mat":
                    raise LoiQuanLyTheRFID(
                        "Thẻ đã báo mất không thể mở khóa ở đây; cần xác minh riêng."
                    )
                if cu == "DangSuDung":
                    raise LoiQuanLyTheRFID(
                        "Thẻ đang gắn lượt gửi. Chỉ xử lý sau khi xe ra."
                    )
                raise LoiQuanLyTheRFID("Trạng thái thẻ đã thay đổi. Hãy làm mới.")

            dang_gui = session.execute(text('''
                SELECT 1 FROM "LUOT_GUI"
                WHERE "MaThe" = :ma_the AND "TrangThai" = 'DangGui'
                LIMIT 1
            '''), {"ma_the": ma_the}).first()
            if dang_gui:
                raise LoiQuanLyTheRFID(
                    "Thẻ đang thuộc lượt gửi chưa kết thúc, không thể đổi trạng thái."
                )

            session.execute(text('''
                UPDATE "THE_RFID" SET "TrangThai" = :trang_thai
                WHERE "MaThe" = :ma_the AND "TrangThai" = :cu
            '''), {"ma_the": ma_the, "trang_thai": trang_thai_moi, "cu": cu})

    
    def la_csdl_thu_nghiem(self):
        """Chi hien thao tac khoi phuc the mat tren database test."""
        with SessionLocal() as session:
            self._kiem_tra_quyen(session)
            return session.execute(
                text("SELECT current_database() = 'quan_ly_bai_xe_test'")
            ).scalar_one()

    def khoi_phuc_the_mat_de_test(self, ma_the):
        """Chuyen Mat -> Trong de kiem thu; khong xoa ho so lich su."""
        ma_the = str(ma_the or "").strip()
        if not ma_the:
            raise LoiQuanLyTheRFID("Chua chon the RFID can khoi phuc.")

        with SessionLocal.begin() as session:
            self._kiem_tra_quyen(session)

            # Phai kiem tra tai PostgreSQL, khong chi dua vao giao dien.
            ten_csdl = session.execute(
                text("SELECT current_database()")
            ).scalar_one()
            if ten_csdl != "quan_ly_bai_xe_test":
                raise LoiQuanLyTheRFID(
                    "Khoi phuc the bao mat chi duoc phep tren "
                    "quan_ly_bai_xe_test."
                )

            the = session.execute(text("""
                SELECT "MaThe", "TrangThai"
                FROM public."THE_RFID"
                WHERE "MaThe" = :ma_the
                FOR UPDATE
            """), {"ma_the": ma_the}).mappings().first()

            if the is None:
                raise LoiQuanLyTheRFID(
                    "The khong con ton tai. Hay lam moi danh sach."
                )
            if the["TrangThai"] != "Mat":
                raise LoiQuanLyTheRFID(
                    "Chi co the khoi phuc the dang o trang thai Da mat."
                )

            # Khong cho cap lai the dang thuoc xe chua ra, ke ca
            # truong hop du lieu TrangThai/GioRa khong dong bo.
            dang_su_dung = session.execute(text("""
                SELECT 1
                FROM public."LUOT_GUI"
                WHERE "MaThe" = :ma_the
                  AND ("TrangThai" = 'DangGui' OR "GioRa" IS NULL)
                LIMIT 1
            """), {"ma_the": ma_the}).first()
            if dang_su_dung:
                raise LoiQuanLyTheRFID(
                    "The van gan voi luot gui chua ket thuc. "
                    "Khong the khoi phuc."
                )

            ket_qua = session.execute(text("""
                UPDATE public."THE_RFID"
                SET "TrangThai" = 'Trong'
                WHERE "MaThe" = :ma_the
                  AND "TrangThai" = 'Mat'
            """), {"ma_the": ma_the})
            if ket_qua.rowcount != 1:
                raise LoiQuanLyTheRFID(
                    "Trang thai the da thay doi, hay lam moi."
                )

        return True

    def lay_lich_su(
        self,
        ma_the,
        tu_khoa="",
        trang_thai="",
        tu_ngay=None,
        den_ngay=None,
        trang=1,
    ):
        """Tìm kiếm toàn bộ lịch sử, phân trang 25 lượt."""

        if trang_thai not in ("", "DangGui", "DaRa"):
            raise LoiQuanLyTheRFID(
                "Trạng thái lượt gửi không hợp lệ."
            )

        if (
            tu_ngay is not None
            and den_ngay is not None
            and tu_ngay > den_ngay
        ):
            raise LoiQuanLyTheRFID(
                "Ngày bắt đầu không được sau ngày kết thúc."
            )

        kich_thuoc = 25
        trang = max(1, int(trang))
        tu_khoa = str(tu_khoa or "").strip()[:100]

        dieu_kien = ['lg."MaThe" = :ma_the']
        tham_so = {"ma_the": ma_the}

        if tu_khoa:
            dieu_kien.append("""
                (
                    STRPOS(
                        LOWER(lg."MaLuot"), :tu_khoa
                    ) > 0
                    OR STRPOS(
                        LOWER(
                            COALESCE(lg."BienSoVao", '')
                        ),
                        :tu_khoa
                    ) > 0
                )
            """)
            tham_so["tu_khoa"] = tu_khoa.lower()

        if trang_thai:
            dieu_kien.append(
                'lg."TrangThai" = :trang_thai'
            )
            tham_so["trang_thai"] = trang_thai

        if tu_ngay is not None:
            dieu_kien.append(
                'lg."GioVao" >= CAST(:tu_ngay AS DATE)'
            )
            tham_so["tu_ngay"] = tu_ngay

        if den_ngay is not None:
            dieu_kien.append("""
                lg."GioVao" <
                (CAST(:den_ngay AS DATE) + INTERVAL '1 day')
            """)
            tham_so["den_ngay"] = den_ngay

        where_sql = " AND ".join(dieu_kien)

        with SessionLocal() as session:
            self._kiem_tra_quyen(session)

            tong_so = session.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM "LUOT_GUI" lg
                    WHERE {where_sql}
                """),
                tham_so,
            ).scalar_one()

            tong_so = int(tong_so)

            tong_trang = max(
                1,
                (tong_so + kich_thuoc - 1) // kich_thuoc,
            )

            trang = min(trang, tong_trang)
            offset = (trang - 1) * kich_thuoc

            du_lieu = session.execute(
                text(f"""
                    SELECT
                        lg."MaLuot",
                        lg."BienSoVao",
                        lg."GioVao",
                        lg."GioRa",
                        lg."TrangThai"
                    FROM "LUOT_GUI" lg
                    WHERE {where_sql}
                    ORDER BY
                        lg."GioVao" DESC,
                        lg."MaLuot" DESC
                    LIMIT :gioi_han
                    OFFSET :bo_qua
                """),
                {
                    **tham_so,
                    "gioi_han": kich_thuoc,
                    "bo_qua": offset,
                },
            ).mappings().all()

        return {
            "danh_sach": [dict(d) for d in du_lieu],
            "tong_so": tong_so,
            "trang": trang,
            "tong_trang": tong_trang,
            "kich_thuoc": kich_thuoc,
        }

