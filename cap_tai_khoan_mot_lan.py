
"""Cấp tài khoản một lần cho NV004 đến NV037."""

import csv
import os
import re

from datetime import date, datetime
from getpass import getpass
from pathlib import Path

from sqlalchemy import text

from app.database.ket_noi import SessionLocal
from app.services.xac_thuc import AuthService
from app.services.quan_ly_nhan_vien import (
    QuanLyNhanVienService,
    LoiQuanLyNhanVien,
)


def cap_tai_khoan():
    print("=== CẤP TÀI KHOẢN NHÂN VIÊN ===")
    print("Phạm vi: NV004 đến NV037")
    print()

    ten_dang_nhap = input(
        "Tên đăng nhập quản lý: "
    ).strip()

    mat_khau = getpass(
        "Mật khẩu quản lý: "
    )

    nguoi_dung = AuthService().dang_nhap(
        ten_dang_nhap,
        mat_khau,
    )

    del mat_khau

    if (
        not nguoi_dung
        or nguoi_dung.get("VaiTro") != "QuanLy"
    ):
        print(
            "Tài khoản hoặc mật khẩu quản lý "
            "không hợp lệ."
        )
        return

    service = QuanLyNhanVienService(
        nguoi_dung
    )

    da_tao = []
    da_co = []

    # Đặt CSV ngoài thư mục Git của dự án.
    ten_file = (
        "tai_khoan_NV004_NV037_"
        + datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )
        + ".csv"
    )

    duong_dan = Path.home() / ten_file
    tep_da_tao = False

    try:
        with SessionLocal.begin() as session:
            # Kiểm tra quyền quản lý.
            service._kiem_tra_quyen(session)

            # Ngăn hai tiến trình cấp mã TK đồng thời.
            service._khoa_tao_ma(session)

            # Lấy đúng 34 hồ sơ cần kiểm tra.
            nhan_vien = session.execute(text("""
                SELECT
                    nv."MaNV",
                    nv."HoTen",
                    nv."ChucVu",
                    nv."TrangThaiLamViec",
                    nv."SDT",
                    nv."CCCD",
                    nv."Email",
                    nv."NgaySinh"
                FROM "NHAN_VIEN" nv
                WHERE nv."MaNV" ~ '^NV[0-9]{3}$'
                  AND SUBSTRING(
                      nv."MaNV" FROM 3
                  )::INTEGER BETWEEN 4 AND 37
                ORDER BY nv."MaNV"
                FOR UPDATE OF nv
            """)).mappings().all()

            theo_ma = {
                nv["MaNV"]: nv
                for nv in nhan_vien
            }

            # Không cấp tài khoản nếu thiếu hồ sơ.
            thieu = [
                f"NV{i:03d}"
                for i in range(4, 38)
                if f"NV{i:03d}" not in theo_ma
            ]

            if thieu:
                raise LoiQuanLyNhanVien(
                    "Chưa có hồ sơ: "
                    + ", ".join(thieu)
                    + ". Hãy chạy SQL thêm nhân viên trước."
                )

            # Xác nhận hồ sơ hợp lệ.
            for nv in nhan_vien:
                ma = nv["MaNV"]

                if (
                    nv["ChucVu"] != "Nhân viên"
                    or nv["TrangThaiLamViec"] != "DangLam"
                ):
                    raise LoiQuanLyNhanVien(
                        f"{ma} không phải nhân viên "
                        "đang làm."
                    )

                if not re.fullmatch(
                    r"0[0-9]{9}",
                    str(nv["SDT"] or ""),
                ):
                    raise LoiQuanLyNhanVien(
                        f"{ma} thiếu số điện thoại hợp lệ."
                    )

                if not re.fullmatch(
                    r"[0-9]{12}",
                    str(nv["CCCD"] or ""),
                ):
                    raise LoiQuanLyNhanVien(
                        f"{ma} thiếu CCCD hợp lệ."
                    )

                if not re.fullmatch(
                    r"[^\s@]+@[^\s@]+\.[^\s@]+",
                    str(nv["Email"] or ""),
                ):
                    raise LoiQuanLyNhanVien(
                        f"{ma} thiếu email hợp lệ."
                    )

                if (
                    not isinstance(nv["NgaySinh"], date)
                    or nv["NgaySinh"] >= date.today()
                ):
                    raise LoiQuanLyNhanVien(
                        f"{ma} thiếu ngày sinh hợp lệ."
                    )

            # Tạo tài khoản cho những người chưa có.
            for nv in nhan_vien:
                ma = nv["MaNV"]

                tai_khoan = session.execute(text("""
                    SELECT "TenDangNhap"
                    FROM "TAI_KHOAN"
                    WHERE "MaNV" = :ma
                    LIMIT 1
                """), {
                    "ma": ma,
                }).scalar_one_or_none()

                if tai_khoan is not None:
                    da_co.append(ma)
                    continue

                # Dùng hàm sẵn có trong dự án:
                # tự sinh mật khẩu và mã hóa bcrypt.
                mat_khau_moi = (
                    service._sinh_mat_khau()
                )

                ten_moi = service._tao_tai_khoan(
                    session,
                    ma,
                    mat_khau_moi,
                )

                da_tao.append({
                    "MaNV": ma,
                    "HoTen": nv["HoTen"],
                    "TenDangNhap": ten_moi,
                    "MatKhauBanDau": mat_khau_moi,
                })

            # Ghi CSV trước khi commit DB.
            # Nếu ghi lỗi, transaction sẽ rollback.
            if da_tao:
                fd = os.open(
                    str(duong_dan),
                    os.O_WRONLY
                    | os.O_CREAT
                    | os.O_EXCL,
                    0o600,
                )
                tep_da_tao = True

                with os.fdopen(
                    fd,
                    "w",
                    newline="",
                    encoding="utf-8-sig",
                ) as tep:
                    writer = csv.writer(tep)

                    writer.writerow([
                        "MaNV",
                        "HoTen",
                        "TenDangNhap",
                        "MatKhauBanDau",
                    ])

                    for dong in da_tao:
                        writer.writerow([
                            dong["MaNV"],
                            dong["HoTen"],
                            dong["TenDangNhap"],
                            dong["MatKhauBanDau"],
                        ])

                    tep.flush()
                    os.fsync(tep.fileno())

        # Đến đây transaction đã commit thành công.
        print()
        print("=== HOÀN TẤT ===")
        print(
            f"Tài khoản mới: {len(da_tao)}"
        )
        print(
            f"Đã có, bỏ qua: {len(da_co)}"
        )

        if da_tao:
            print()
            print("Danh sách mật khẩu đã lưu tại:")
            print(duong_dan)

            print()
            print(
                "File CSV chứa mật khẩu ban đầu."
            )
            print(
                "Không tải lên GitHub hoặc chia sẻ công khai."
            )
        else:
            print(
                "Không có tài khoản mới cần cấp."
            )

    except Exception as exc:
        # Nếu transaction thất bại,
        # không giữ lại file chứa mật khẩu.
        if tep_da_tao:
            try:
                duong_dan.unlink(missing_ok=True)
            except OSError:
                pass

        print()
        print("CẤP TÀI KHOẢN THẤT BẠI:")
        print(str(exc))


if __name__ == "__main__":
    cap_tai_khoan()
