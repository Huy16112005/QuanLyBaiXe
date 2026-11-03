"""Luu cac buoc anh xu ly YOLO -> cat -> mask -> chinh thang -> 2 dong.

Chay tai thu muc goc QuanLyBaiXe:
    python kiem_tra_tung_buoc_v3.py

Chi tao JPG de chan doan; khong sua AI V3, UI, RFID, PostgreSQL.
"""
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from app.hardware.nhan_dien_bien_so_v3 import (
    chinh_phoi_canh,
    co_dai_do_ben_trai,
    hai_dong,
    phat_hien_tu_giac,
)

GOC = Path("data/kiem_thu_ai")
RA = GOC / "xem_tung_buoc_v3"
RA.mkdir(parents=True, exist_ok=True)
MA_ANH = ("014406", "014415", "014426", "014457", "014503")
MODEL = Path("models/bien_so_vn.pt")

if not MODEL.is_file():
    raise SystemExit(f"Khong thay model: {MODEL}")

model = YOLO(str(MODEL))

for ma in MA_ANH:
    print(f"\n===== ANH {ma} =====", flush=True)
    p = GOC / f"camera_thuc_te_20261031_{ma}.jpg"
    anh = cv2.imread(str(p))
    if anh is None:
        print("Khong thay anh goc:", p)
        continue

    cv2.imwrite(str(RA / f"{ma}_00_anh_goc.jpg"), anh)

    ket_qua = None
    for imgsz, conf in ((960, 0.15), (1280, 0.10)):
        k = model.predict(anh, imgsz=imgsz, conf=conf,
                          device="cpu", verbose=False)[0]
        if len(k.boxes):
            ket_qua = k
            print(f"YOLO phat hien {len(k.boxes)} ung vien, imgsz={imgsz}")
            break

    if ket_qua is None:
        print("KHONG CO KHUNG YOLO: khong the tao anh cat/chinh thang/2 dong.")
        continue

    idx = int(ket_qua.boxes.conf.argmax().item())
    hop = ket_qua.boxes[idx]
    x1, y1, x2, y2 = map(int, hop.xyxy[0].tolist())
    h, w = anh.shape[:2]
    px = int((x2 - x1) * 0.15)
    py = int((y2 - y1) * 0.15)
    xa, ya = max(0, x1-px), max(0, y1-py)
    xb, yb = min(w, x2+px), min(h, y2+py)
    roi = anh[ya:yb, xa:xb]
    if roi.size == 0:
        print("LOI: Vung cat rong")
        continue

    khoanh = anh.copy()
    cv2.rectangle(khoanh, (x1,y1), (x2,y2), (0,255,0), 3)
    cv2.rectangle(khoanh, (xa,ya), (xb,yb), (255,0,0), 2)
    cv2.imwrite(str(RA / f"{ma}_01_khung_yolo.jpg"), khoanh)
    cv2.imwrite(str(RA / f"{ma}_02_vung_cat_mo_rong.jpg"), roi)
    print(f"YOLO confidence={float(hop.conf[0]):.1%}")

    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 225, 255, cv2.THRESH_BINARY)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE,
                            cv2.getStructuringElement(cv2.MORPH_RECT,(9,9)))
    cv2.imwrite(str(RA / f"{ma}_03_anh_nhi_phan_225.jpg"), mask)

    # Chup ca phuong an crop goc, de so sanh khi phoi canh that bai.
    crop_left = 0.16 if co_dai_do_ben_trai(roi) else 0.035
    tren_crop, duoi_crop = hai_dong(roi, bo_vien_trai=crop_left)
    cv2.imwrite(str(RA / f"{ma}_04_crop_dong_tren.jpg"), tren_crop)
    cv2.imwrite(str(RA / f"{ma}_05_crop_dong_duoi.jpg"), duoi_crop)

    bon_goc = phat_hien_tu_giac(roi)
    if bon_goc is None:
        print("KHONG TIM DUOC 4 GOC: khong co anh chinh thang.")
        continue

    ve_goc = roi.copy()
    cv2.polylines(ve_goc, [np.int32(bon_goc).reshape((-1,1,2))],
                   True, (0,255,0), 2)
    cv2.imwrite(str(RA / f"{ma}_06_bon_goc.jpg"), ve_goc)

    thang = chinh_phoi_canh(roi, bon_goc)
    cv2.imwrite(str(RA / f"{ma}_07_bien_so_chinh_thang.jpg"), thang)

    left = 0.16 if co_dai_do_ben_trai(thang) else 0.035
    tren, duoi = hai_dong(thang, bo_vien_trai=left)
    cv2.imwrite(str(RA / f"{ma}_08_dong_tren.jpg"), tren)
    cv2.imwrite(str(RA / f"{ma}_09_dong_duoi.jpg"), duoi)
    print("Da luu: anh cat, nhi phan, 4 goc, chinh thang, hai dong.")

print("\nHOAN THANH. Thu muc:", RA)
