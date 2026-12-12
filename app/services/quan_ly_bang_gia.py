"""Quản lý phiên bản bảng giá: thêm, sửa/xóa khi chưa có hiệu lực."""

from contextlib import nullcontext
from datetime import date
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import text

from app.database.ket_noi import SessionLocal

CAC_BAC_PHUT = (60, 120, 240, 480, 720, 1440)


class LoiBangGia(Exception):
    """Lỗi nghiệp vụ bảng giá."""


class QuanLyBangGiaService:
    @staticmethod
    def _kiem_tra_quyen(session, nguoi_dung):
        nd = nguoi_dung or {}
        vai_tro = session.execute(text('''
            SELECT tk."VaiTro"
            FROM "TAI_KHOAN" tk
            JOIN "NHAN_VIEN" nv ON nv."MaNV" = tk."MaNV"
            WHERE tk."MaTK" = :ma_tk AND tk."MaNV" = :ma_nv
              AND tk."TrangThai" = 'HoatDong'
              AND nv."TrangThaiLamViec" = 'DangLam'
        '''), {"ma_tk": nd.get("MaTK"), "ma_nv": nd.get("MaNV")}).scalar_one_or_none()
        if vai_tro != "QuanLy":
            raise LoiBangGia("Chỉ quản lý đang hoạt động mới được xem và cập nhật bảng giá.")

    @staticmethod
    def _du_lieu_gia(cac_gia, phi_mat_the):
        if not isinstance(cac_gia, (list, tuple)) or len(cac_gia) != 6:
            raise LoiBangGia("Phải nhập đủ 6 mức giá.")
        try:
            gia = [int(x) for x in cac_gia]
            phi = int(phi_mat_the)
        except (TypeError, ValueError, OverflowError):
            raise LoiBangGia("Số tiền phải là số nguyên (đồng).") from None
        if any(x <= 0 or x > 999_999_999 for x in gia):
            raise LoiBangGia("Mỗi mức phí gửi xe phải lớn hơn 0.")
        if any(a > b for a, b in zip(gia, gia[1:])):
            raise LoiBangGia("Giá bậc thời gian dài hơn không được thấp hơn bậc trước.")
        if not 0 <= phi <= 999_999_999:
            raise LoiBangGia("Phí mất thẻ không hợp lệ.")
        return gia, phi

    @staticmethod
    def _ngay_hom_nay(session):
        return session.execute(text("SELECT CURRENT_DATE")).scalar_one()

    @staticmethod
    def _kiem_tra_ngay(ngay):
        if not isinstance(ngay, date):
            raise LoiBangGia("Ngày áp dụng không hợp lệ.")

    @staticmethod
    def _kiem_tra_loai(session, ma_loai):
        if not session.execute(text('''
            SELECT 1 FROM "LOAI_XE" WHERE "MaLoai" = :ma_loai
        '''), {"ma_loai": ma_loai}).first():
            raise LoiBangGia("Loại xe không tồn tại.")

    def lay_du_lieu(self, nguoi_dung):
        with SessionLocal() as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            hom_nay = self._ngay_hom_nay(session)
            loai = session.execute(text('''
                SELECT "MaLoai", "TenLoai" FROM "LOAI_XE" ORDER BY "MaLoai"
            ''')).mappings().all()
            gia = session.execute(text('''
                SELECT "MaGia", "MaLoai", "NgayApDung", "SoPhutToiDa",
                       "DonGia", "PhiMatThe"
                FROM "BANG_GIA"
                ORDER BY "MaLoai", "NgayApDung" DESC, "SoPhutToiDa"
            ''')).mappings().all()
        return {"hom_nay": hom_nay, "loai": [dict(r) for r in loai],
                "gia": [dict(r) for r in gia]}

    @staticmethod
    def _cot_ma_bo_sung(session):
        """Giữ tương thích với bảng có mã giá tự sinh hoặc mã varchar bắt buộc."""
        cot = session.execute(text('''
            SELECT column_name, data_type, character_maximum_length,
                   column_default, is_nullable, is_identity
            FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = 'BANG_GIA'
        ''')).mappings().all()
        if not cot:
            raise LoiBangGia("Không tìm thấy cấu trúc bảng BANG_GIA.")
        cac_cot_co_san = {"MaLoai", "NgayApDung", "SoPhutToiDa", "DonGia", "PhiMatThe"}
        bat_buoc = [r for r in cot if r["column_name"] not in cac_cot_co_san
                    and r["is_nullable"] == "NO"
                    and r["column_default"] is None
                    and r["is_identity"] != "YES"]
        if not bat_buoc:
            return None
        if len(bat_buoc) != 1 or bat_buoc[0]["column_name"] not in ("MaGia", "MaBG", "MaBangGia"):
            ten = ", ".join(r["column_name"] for r in bat_buoc)
            raise LoiBangGia(f"BANG_GIA có cột bắt buộc chưa hỗ trợ: {ten}.")
        return dict(bat_buoc[0])

    @staticmethod
    def _khoa_bang(session):
        # Khoá các thao tác cập nhật lịch giá; SELECT bình thường vẫn đọc được.
        session.execute(text('LOCK TABLE "BANG_GIA" IN SHARE ROW EXCLUSIVE MODE'))

    @staticmethod
    def _lay_phien_ban(session, ma_loai, ngay):
        return [dict(r) for r in session.execute(text('''
            SELECT "MaGia", "SoPhutToiDa", "DonGia", "PhiMatThe"
            FROM "BANG_GIA"
            WHERE "MaLoai" = :ma_loai AND "NgayApDung" = :ngay
            ORDER BY "SoPhutToiDa"
            FOR UPDATE
        '''), {"ma_loai": ma_loai, "ngay": ngay}).mappings().all()]

    @staticmethod
    def _kiem_tra_phien_ban_6_bac(dong):
        if len(dong) != 6 or tuple(int(d["SoPhutToiDa"]) for d in dong) != CAC_BAC_PHUT:
            raise LoiBangGia("Phiên bản giá không đủ đúng 6 bậc; không thể sửa/xóa an toàn.")
        phi = {Decimal(str(d["PhiMatThe"])) for d in dong}
        if len(phi) != 1:
            raise LoiBangGia("Phí mất thẻ của phiên bản không đồng nhất.")

    @staticmethod
    def _kiem_tra_chua_bi_sua(dong, gia_goc, phi_goc):
        try:
            expected = [Decimal(str(x)) for x in gia_goc]
            expected_phi = Decimal(str(phi_goc))
        except (TypeError, ValueError):
            raise LoiBangGia("Vui lòng tải lại dữ liệu trước khi chỉnh sửa.") from None
        actual = [Decimal(str(r["DonGia"])) for r in dong]
        actual_phi = Decimal(str(dong[0]["PhiMatThe"]))
        if expected != actual or expected_phi != actual_phi:
            raise LoiBangGia("Bảng giá vừa thay đổi trên máy khác. Bấm Làm mới trước khi tiếp tục.")

    def them_bang_gia(self, nguoi_dung, ma_loai, ngay_ap_dung, cac_gia, phi_mat_the, *, _session=None):
        self._kiem_tra_ngay(ngay_ap_dung)
        cac_gia, phi_mat_the = self._du_lieu_gia(cac_gia, phi_mat_the)
        with (SessionLocal.begin() if _session is None else nullcontext(_session)) as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            self._khoa_bang(session)
            hom_nay = self._ngay_hom_nay(session)
            if ngay_ap_dung <= hom_nay:
                raise LoiBangGia("Chỉ được lập giá có hiệu lực từ ngày mai trở đi.")
            self._kiem_tra_loai(session, ma_loai)
            ngay_moi_nhat = session.execute(text('''
                SELECT MAX("NgayApDung") FROM "BANG_GIA" WHERE "MaLoai" = :ma_loai
            '''), {"ma_loai": ma_loai}).scalar_one()
            if ngay_moi_nhat and ngay_ap_dung <= ngay_moi_nhat:
                raise LoiBangGia(
                    f"Ngày mới phải sau ngày bảng giá gần nhất ({ngay_moi_nhat:%d/%m/%Y})."
                )
            cot_ma = self._cot_ma_bo_sung(session)
            cols = ['"MaLoai"', '"NgayApDung"', '"SoPhutToiDa"', '"DonGia"', '"PhiMatThe"']
            binds = [':loai', ':ngay', ':bac', ':gia', ':mat_the']
            if cot_ma:
                ten = cot_ma["column_name"]
                cols.append(f'"{ten}"')
                binds.append(':ma_bg')
                kieu = cot_ma["data_type"]
                if kieu in ('integer', 'bigint', 'smallint'):
                    ma_dau = int(session.execute(text(f'SELECT COALESCE(MAX("{ten}"), 0) FROM "BANG_GIA"')).scalar_one())
                elif kieu in ('character varying', 'character', 'text'):
                    gioi_han = cot_ma["character_maximum_length"] or 32
                    if gioi_han < 8:
                        raise LoiBangGia(f"Cột {ten} quá ngắn để sinh mã an toàn.")
                else:
                    raise LoiBangGia(f"Kiểu dữ liệu cột {ten} chưa được hỗ trợ.")
            ban_ghi = []
            for i, (bac, gia) in enumerate(zip(CAC_BAC_PHUT, cac_gia)):
                dong = {"loai": ma_loai, "ngay": ngay_ap_dung,
                        "bac": bac, "gia": Decimal(gia), "mat_the": Decimal(phi_mat_the)}
                if cot_ma:
                    dong['ma_bg'] = (ma_dau + i + 1) if kieu in ('integer', 'bigint', 'smallint') else ('BG' + uuid4().hex.upper())[:gioi_han]
                ban_ghi.append(dong)
            session.execute(text(
                f'INSERT INTO "BANG_GIA" ({", ".join(cols)}) '
                f'VALUES ({", ".join(binds)})'
            ), ban_ghi)
        return 6

    def sua_bang_gia(self, nguoi_dung, ma_loai, ngay_cu, ngay_moi,
                     cac_gia, phi_mat_the, gia_goc, phi_goc, *, _session=None):
        """Sửa đồng thời 6 dòng của một phiên bản CHƯA áp dụng."""
        self._kiem_tra_ngay(ngay_cu)
        self._kiem_tra_ngay(ngay_moi)
        cac_gia, phi_mat_the = self._du_lieu_gia(cac_gia, phi_mat_the)
        with (SessionLocal.begin() if _session is None else nullcontext(_session)) as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            self._khoa_bang(session)
            hom_nay = self._ngay_hom_nay(session)
            if ngay_cu <= hom_nay:
                raise LoiBangGia("Bảng giá này đã có hiệu lực, không được chỉnh sửa.")
            if ngay_moi <= hom_nay:
                raise LoiBangGia("Ngày áp dụng mới phải sau ngày hôm nay.")
            self._kiem_tra_loai(session, ma_loai)
            dong = self._lay_phien_ban(session, ma_loai, ngay_cu)
            self._kiem_tra_phien_ban_6_bac(dong)
            self._kiem_tra_chua_bi_sua(dong, gia_goc, phi_goc)
            if ngay_moi != ngay_cu:
                trung = session.execute(text('''
                    SELECT 1 FROM "BANG_GIA"
                    WHERE "MaLoai" = :ma_loai AND "NgayApDung" = :ngay_moi
                    LIMIT 1
                '''), {"ma_loai": ma_loai, "ngay_moi": ngay_moi}).first()
                if trung:
                    raise LoiBangGia("Loại xe này đã có bảng giá vào ngày vừa chọn.")
            # Cập nhật trên MaGia, giữ nguyên 6 mã dòng để lưu tính liên tục.
            for d, gia in zip(dong, cac_gia):
                result = session.execute(text('''
                    UPDATE "BANG_GIA"
                    SET "NgayApDung" = :ngay_moi,
                        "DonGia" = :gia,
                        "PhiMatThe" = :phi_mat_the
                    WHERE "MaGia" = :ma_gia
                '''), {"ngay_moi": ngay_moi, "gia": Decimal(gia),
                       "phi_mat_the": Decimal(phi_mat_the), "ma_gia": d["MaGia"]})
                if result.rowcount != 1:
                    raise LoiBangGia("Dữ liệu thay đổi bất thường; thao tác đã được hủy.")
        return 6

    def xoa_bang_gia(self, nguoi_dung, ma_loai, ngay_ap_dung, gia_goc, phi_goc, *, _session=None):
        """Chỉ xóa một phiên bản có ngày hiệu lực trong tương lai."""
        self._kiem_tra_ngay(ngay_ap_dung)
        with (SessionLocal.begin() if _session is None else nullcontext(_session)) as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            self._khoa_bang(session)
            if ngay_ap_dung <= self._ngay_hom_nay(session):
                raise LoiBangGia("Bảng giá đã áp dụng không thể xóa.")
            dong = self._lay_phien_ban(session, ma_loai, ngay_ap_dung)
            self._kiem_tra_phien_ban_6_bac(dong)
            self._kiem_tra_chua_bi_sua(dong, gia_goc, phi_goc)
            # Xóa chính xác 6 mã dòng đã kiểm tra, không tác động phiên bản khác.
            for d in dong:
                result = session.execute(text('''
                    DELETE FROM "BANG_GIA" WHERE "MaGia" = :ma_gia
                '''), {"ma_gia": d["MaGia"]})
                if result.rowcount != 1:
                    raise LoiBangGia("Dữ liệu thay đổi bất thường; thao tác đã được hủy.")
        return 6


    @staticmethod
    def _cac_loai_tai_ngay(session, ngay):
        return set(session.execute(text('''
            SELECT DISTINCT "MaLoai" FROM "BANG_GIA" WHERE "NgayApDung" = :ngay
        '''), {"ngay": ngay}).scalars().all())

    def them_bang_gia_chung(self, nguoi_dung, ngay, bang):
        """Mot lan luu tat ca loai xe, mot giao dich; loi thi rollback toan bo."""
        self._kiem_tra_ngay(ngay)
        with SessionLocal.begin() as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            self._khoa_bang(session)
            cac_loai = set(session.execute(text('SELECT "MaLoai" FROM "LOAI_XE"')).scalars().all())
            if not cac_loai or set(bang) != cac_loai:
                raise LoiBangGia("Danh mục loại xe đã thay đổi. Hãy làm mới và nhập đủ giá cho mọi loại xe.")
            for loai, (gia, phi) in bang.items():
                self.them_bang_gia(nguoi_dung, loai, ngay, gia, phi, _session=session)
        return 6 * len(bang)

    def sua_bang_gia_chung(self, nguoi_dung, ngay_cu, ngay_moi, bang, goc):
        """Sua ca nhom theo ngay. Nhom cu thieu loai nao thi khong tu them loai do."""
        self._kiem_tra_ngay(ngay_cu)
        self._kiem_tra_ngay(ngay_moi)
        with SessionLocal.begin() as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            self._khoa_bang(session)
            if not goc or set(bang) != set(goc) or self._cac_loai_tai_ngay(session, ngay_cu) != set(goc):
                raise LoiBangGia("Nhóm bảng giá đã thay đổi. Hãy làm mới.")
            if ngay_moi != ngay_cu and self._cac_loai_tai_ngay(session, ngay_moi):
                raise LoiBangGia("Ngày mới đã có bảng giá khác. Chọn ngày chưa có bảng giá.")
            for loai, (gia, phi) in bang.items():
                gia_goc, phi_goc = goc[loai]
                self.sua_bang_gia(nguoi_dung, loai, ngay_cu, ngay_moi, gia, phi,
                                 gia_goc, phi_goc, _session=session)
        return 6 * len(bang)

    def xoa_bang_gia_chung(self, nguoi_dung, ngay, goc):
        """Xoa toan bo nhom chua co hieu luc, khong xoa mot phan."""
        self._kiem_tra_ngay(ngay)
        with SessionLocal.begin() as session:
            self._kiem_tra_quyen(session, nguoi_dung)
            self._khoa_bang(session)
            if not goc or self._cac_loai_tai_ngay(session, ngay) != set(goc):
                raise LoiBangGia("Nhóm bảng giá đã thay đổi. Hãy làm mới.")
            for loai, (gia, phi) in goc.items():
                self.xoa_bang_gia(nguoi_dung, loai, ngay, gia, phi, _session=session)
        return 6 * len(goc)
