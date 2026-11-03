"""Bộ nhận diện biển số xe máy hai hàng - bản thử nghiệm V3.

Chạy độc lập với giao diện V1/V2 và PostgreSQL. Không sửa hàm nhận diện đang hoạt động.
Phương pháp: YOLO -> ROI -> tìm tứ giác sáng -> chỉnh phối cảnh -> bỏ viền
-> EasyOCR riêng hai hàng -> kiểm tra cấu trúc và so sánh các phương án.
"""
from __future__ import annotations

import re
from time import perf_counter

import cv2
import numpy as np

from app.hardware.nhan_dien_bien_so import NhanDienBienSo


# Bản thử nghiệm dành riêng cho biển số xe máy HAI HÀNG.
# Đây là bước kiểm tra cú pháp, KHÔNG khẳng định biển số thật hay giả.
MAU_DONG_TREN = re.compile(r"^\d{2}[A-Z]{1,2}[A-Z0-9]{0,2}$")
MAU_DONG_DUOI = re.compile(r"^\d{4,5}$")
KY_TU_TREN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"
KY_TU_DUOI = "0123456789."


def chuan_hoa(chuoi: str) -> str:
    return "".join(c for c in chuoi.upper() if c.isascii() and c.isalnum())


def sap_xep_bon_goc(bon_goc):
    diem = np.asarray(bon_goc, dtype=np.float32).reshape(4, 2)
    tong = diem.sum(axis=1)
    hieu = np.diff(diem, axis=1).ravel()
    return np.array(
        [
            diem[np.argmin(tong)],
            diem[np.argmin(hieu)],
            diem[np.argmax(tong)],
            diem[np.argmax(hieu)],
        ],
        dtype=np.float32,
    )


def phat_hien_tu_giac(vung_cat):
    """Ưu tiên đúng quy trình đã thành công với ảnh 15-P1.

    Mặt nạ chỉ dùng để xác định bốn góc; OCR đọc ảnh MÀU được warp.
    Nếu không tìm thấy, thử thêm vài ngưỡng để kiểm tra biển khác.
    """
    gray = cv2.cvtColor(vung_cat, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if min(h, w) < 25:
        return None

    # Cấu hình đã đọc đúng ảnh thử nghiệm 011714.
    # Các cấu hình sau chỉ là dự phòng, không ép kết quả nếu sai tứ giác.
    thu_nghiem = [
        (225, 9),
        (215, 5),
        (185, 5),
        (215, 9),
        (205, 9),
        (185, 9),
        (225, 5),
    ]

    for nguong, kich_thuoc in thu_nghiem:
        _, mask = cv2.threshold(gray, nguong, 255, cv2.THRESH_BINARY)
        mask = cv2.morphologyEx(
            mask,
            cv2.MORPH_CLOSE,
            cv2.getStructuringElement(
                cv2.MORPH_RECT, (kich_thuoc, kich_thuoc)
            ),
        )
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        contours = sorted(contours, key=cv2.contourArea, reverse=True)
        for vien in contours:
            dien_tich = cv2.contourArea(vien)
            # Tránh vật rất nhỏ hoặc cả vùng nền sáng.
            if not 0.10 <= dien_tich / (h * w) <= 0.92:
                continue
            chu_vi = cv2.arcLength(vien, True)
            if chu_vi <= 0:
                continue
            bon_goc = cv2.approxPolyDP(vien, 0.025 * chu_vi, True)
            if len(bon_goc) != 4 or not cv2.isContourConvex(bon_goc):
                continue
            diem = sap_xep_bon_goc(bon_goc)
            ngang = (np.linalg.norm(diem[0]-diem[1]) +
                     np.linalg.norm(diem[3]-diem[2])) / 2
            doc = (np.linalg.norm(diem[0]-diem[3]) +
                   np.linalg.norm(diem[1]-diem[2])) / 2
            if not 0.75 <= ngang / max(doc, 1) <= 3.4:
                continue
            return diem
    return None


def chinh_phoi_canh(vung_cat, bon_goc, w=420, h=240):
    dich = np.array(
        [[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]],
        dtype=np.float32,
    )
    mat = cv2.getPerspectiveTransform(bon_goc, dich)
    return cv2.warpPerspective(vung_cat, mat, (w, h))


def hai_dong(anh, bo_vien_trai=0.035):
    """Cắt theo TỶ LỆ nên không phụ thuộc ảnh gốc 420x240."""
    h, w = anh.shape[:2]
    x0 = max(0, int(w * bo_vien_trai))
    x1 = min(w, int(w * 0.965))
    # Cắt sát vùng chữ, bỏ viền trên/dưới để không nhận nhầm 1, I.
    tren = anh[int(h * 0.035):int(h * 0.49), x0:x1]
    duoi = anh[int(h * 0.51):int(h * 0.965), x0:x1]
    return tren, duoi


def co_dai_do_ben_trai(anh):
    """Nhận biết dải đỏ ở phía trái một số biển số xe máy."""
    h, w = anh.shape[:2]
    if h < 30 or w < 30:
        return False
    hsv = cv2.cvtColor(anh, cv2.COLOR_BGR2HSV)
    trai = hsv[:, :max(1, int(w * 0.20))]
    h_ch, s_ch, v_ch = cv2.split(trai)
    do = (((h_ch <= 12) | (h_ch >= 170)) &
          (s_ch >= 95) & (v_ch >= 50))
    return float(np.mean(do)) > 0.13


def doc_chu(ocr, anh, allowlist):
    if anh is None or anh.size == 0:
        return "", 0.0
    # Đọc từng dòng riêng, ghép các hộp từ trái sang phải.
    o = ocr.readtext(
        anh, detail=1, paragraph=False, allowlist=allowlist
    )
    o = sorted(
        o, key=lambda m: min(p[0] for p in m[0])
    )
    chu = "".join(str(m[1]) for m in o).upper()
    diem = min((float(m[2]) for m in o), default=0.0)
    return chu, diem


class NhanDienBienSoV3(NhanDienBienSo):
    """Phiên bản THỬ NGHIỆM, giữ nguyên API của bộ nhận diện cũ.

    Trả về ket_qua['hop_le_dinh_dang'] để đánh giá; không tự phê duyệt
    giao dịch chỉ dựa vào kết quả OCR hay chỉ dựa vào regex.
    """

    def nhan_dien_cu(self, khung_hinh):
        return super().nhan_dien(khung_hinh)

    def nhan_dien(self, khung_hinh):
        bat_dau = perf_counter()
        if khung_hinh is None or khung_hinh.size == 0:
            return None

        # Hạ ngưỡng chỉ để THỬ NGHIỆM phương án cắt ảnh;
        # KHÔNG dùng ngưỡng 0.15 để tự ghi xe vào PostgreSQL.
        ket_qua = self.yolo.predict(
            source=khung_hinh, imgsz=960, conf=0.15,
            device="cpu", verbose=False,
        )[0]
        if len(ket_qua.boxes) == 0:
            # Thử lại trên ảnh có kích thước lớn hơn chỉ khi YOLO thất bại.
            # Phương án này tốn thêm thời gian, KHÔNG dùng để tự duyệt xe.
            ket_qua = self.yolo.predict(
                source=khung_hinh, imgsz=1280, conf=0.10,
                device="cpu", verbose=False,
            )[0]
            if len(ket_qua.boxes) == 0:
                return None
        idx = int(ket_qua.boxes.conf.argmax().item())
        hop = ket_qua.boxes[idx]
        x1, y1, x2, y2 = map(int, hop.xyxy[0].tolist())
        h, w = khung_hinh.shape[:2]
        pad_x = int((x2 - x1) * 0.15)
        pad_y = int((y2 - y1) * 0.15)
        roi = khung_hinh[
            max(0, y1 - pad_y):min(h, y2 + pad_y),
            max(0, x1 - pad_x):min(w, x2 + pad_x),
        ]
        if roi.size == 0:
            return None

        phuong_an = []
        bon_goc = phat_hien_tu_giac(roi)
        if bon_goc is not None:
            anh_thang = chinh_phoi_canh(roi, bon_goc)
            phuong_an.append(("chinh_phoi_canh", anh_thang))

        # Phương án dự phòng: crop thông thường nếu tìm sai 4 góc.
        # Không bóp méo tỷ lệ: chỉ dùng ảnh resize khi đọc OCR.
        phuong_an.append(("crop_goc", roi))

        thu = []
        for ten, crop in phuong_an:
            # Có hai cách cắt bên trái cho biển có dải đỏ.
            cat_trai = 0.16 if co_dai_do_ben_trai(crop) else 0.035
            tren, duoi = hai_dong(crop, bo_vien_trai=cat_trai)
            if tren.size == 0 or duoi.size == 0:
                continue
            # Phóng to ảnh dòng chữ nếu ảnh đầu vào còn nhỏ.
            if tren.shape[0] < 100:
                scale = max(1.0, 110.0 / tren.shape[0])
                tren = cv2.resize(tren, None, fx=scale, fy=scale,
                                  interpolation=cv2.INTER_CUBIC)
                duoi = cv2.resize(duoi, None, fx=scale, fy=scale,
                                  interpolation=cv2.INTER_CUBIC)

            chu_tren, diem_tren = doc_chu(self.ocr, tren, KY_TU_TREN)
            chu_duoi, diem_duoi = doc_chu(self.ocr, duoi, KY_TU_DUOI)
            s_tren = chuan_hoa(chu_tren)
            s_duoi = chuan_hoa(chu_duoi)
            hop_le = bool(MAU_DONG_TREN.fullmatch(s_tren)) and bool(
                MAU_DONG_DUOI.fullmatch(s_duoi)
            )
            tin_cay = min(diem_tren, diem_duoi)
            thu.append({
                "bien_so": s_tren + s_duoi,
                "cac_dong": [chu_tren, chu_duoi],
                "do_tin_cay_ocr": tin_cay,
                "hop_le_dinh_dang": hop_le,
                "phuong_phap": ten,
                "anh_cat": crop,
            })
            # Tiết kiệm thời gian: nếu phối cảnh đã cho cấu trúc
            # phù hợp và OCR cao thì không chạy thêm phương án khác.
            if ten == "chinh_phoi_canh" and hop_le and tin_cay >= 0.90:
                break

        if not thu:
            return None
        # Chọn ưu tiên cú pháp hợp lệ trước, OCR confidence sau.
        # Đây CHỈ là ứng viên; regex không khẳng định biển số đúng.
        tot_nhat = max(
            thu,
            key=lambda m: (int(m["hop_le_dinh_dang"]), m["do_tin_cay_ocr"]),
        )
        return {
            "bien_so": tot_nhat["bien_so"],
            "cac_dong": tot_nhat["cac_dong"],
            "do_tin_cay_ocr": tot_nhat["do_tin_cay_ocr"],
            "do_tin_cay_yolo": float(hop.conf[0]),
            "toa_do": tuple(map(int, hop.xyxy[0].tolist())),
            "hop_le_dinh_dang": tot_nhat["hop_le_dinh_dang"],
            "phuong_phap": tot_nhat["phuong_phap"],
            "thoi_gian_ms": round((perf_counter() - bat_dau) * 1000, 1),
            "anh_cat": tot_nhat["anh_cat"],
        }
