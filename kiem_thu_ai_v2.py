"""So sánh AI cũ / AI V2 với đúng 5 ảnh có nhãn đã chụp.

Chạy từ thư mục gốc QuanLyBaiXe:
    python kiem_thu_ai_v2.py
Không ghi dữ liệu vào PostgreSQL; chỉ tạo báo cáo và ảnh debug.
"""
from __future__ import annotations

import csv
from pathlib import Path
from time import perf_counter

import cv2
from app.hardware.nhan_dien_bien_so_v2 import NhanDienBienSoV2

ANH_MAU = {
    "014406": "15P103737",
    "014415": "29AH77999",
    "014426": "59K230205",
    "014457": "29D233605",
    "014503": "66P181675",
}

GOC = Path("data/kiem_thu_ai")
THU_MUC_BAO_CAO = GOC / "ket_qua_v2"
THU_MUC_BAO_CAO.mkdir(parents=True, exist_ok=True)

ai = NhanDienBienSoV2()
bao_cao = []

for ma_anh, dap_an in ANH_MAU.items():
    p = GOC / f"camera_thuc_te_20261031_{ma_anh}.jpg"
    anh = cv2.imread(str(p))
    if anh is None:
        print("THIEU ANH:", p)
        continue

    t0 = perf_counter()
    cu = ai.nhan_dien_cu(anh)
    t_cu = 1000 * (perf_counter() - t0)

    t1 = perf_counter()
    moi = ai.nhan_dien(anh)
    t_moi = 1000 * (perf_counter() - t1)

    plate_cu = cu["bien_so"] if cu else "KHONG_PHAT_HIEN"
    plate_moi = moi["bien_so"] if moi else "KHONG_PHAT_HIEN"
    dung_cu = plate_cu == dap_an
    dung_moi = plate_moi == dap_an
    dong = {
        "anh": ma_anh,
        "bien_so_thuc_te": dap_an,
        "cu": plate_cu,
        "cu_dung": dung_cu,
        "cu_ms": round(t_cu, 1),
        "moi": plate_moi,
        "moi_dung": dung_moi,
        "moi_ms": round(t_moi, 1),
        "yolo": round(moi["do_tin_cay_yolo"], 3) if moi else "",
        "ocr": round(moi["do_tin_cay_ocr"], 3) if moi else "",
        "phuong_phap": moi["phuong_phap"] if moi else "",
        "dinh_dang_hop_le": moi["hop_le_dinh_dang"] if moi else False,
    }
    bao_cao.append(dong)
    if moi is not None:
        cv2.imwrite(
            str(THU_MUC_BAO_CAO / f"{ma_anh}_{moi['phuong_phap']}.jpg"),
            moi["anh_cat"],
        )
    print(f"\n{ma_anh} | Thuc te: {dap_an}")
    print(f"  Cu : {plate_cu} | {t_cu:.0f}ms | {'DUNG' if dung_cu else 'SAI'}")
    print(f"  Moi: {plate_moi} | {t_moi:.0f}ms | {'DUNG' if dung_moi else 'SAI'}")
    if moi:
        print(f"  Dong: {moi['cac_dong']}; "
              f"YOLO={moi['do_tin_cay_yolo']:.1%}; "
              f"OCR={moi['do_tin_cay_ocr']:.1%}; "
              f"Phuong phap={moi['phuong_phap']}")

if bao_cao:
    with (THU_MUC_BAO_CAO / "so_sanh.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(bao_cao[0]))
        writer.writeheader()
        writer.writerows(bao_cao)

    so_cu = sum(r["cu_dung"] for r in bao_cao)
    so_moi = sum(r["moi_dung"] for r in bao_cao)
    tb_cu = sum(r["cu_ms"] for r in bao_cao) / len(bao_cao)
    tb_moi = sum(r["moi_ms"] for r in bao_cao) / len(bao_cao)
    print("\n======= TONG KET =======")
    print(f"Dung: cu {so_cu}/{len(bao_cao)} | moi {so_moi}/{len(bao_cao)}")
    print(f"Thoi gian TB: cu {tb_cu:.0f}ms | moi {tb_moi:.0f}ms")
    print("Bao cao:", THU_MUC_BAO_CAO / "so_sanh.csv")
else:
    print("Khong co anh nao duoc doc. Kiem tra duong dan thu muc.")
