
from pathlib import Path

import cv2
import easyocr
from ultralytics import YOLO


class NhanDienBienSo:
    """
    Nhan dien bien so xe bang YOLO va EasyOCR.

    Chi xu ly hinh anh.
    Khong tu ghi du lieu vao co so du lieu.
    """

    def __init__(self):
        thu_muc_goc = Path(__file__).resolve().parents[2]

        duong_dan_model = (
            thu_muc_goc / "models" / "bien_so_vn.pt"
        )

        if not duong_dan_model.is_file():
            raise FileNotFoundError(
                f"Khong tim thay model: {duong_dan_model}"
            )

        print("Dang tai mo hinh YOLO...")
        self.yolo = YOLO(str(duong_dan_model))

        print("Dang khoi tao EasyOCR...")
        self.ocr = easyocr.Reader(
            ["en"],
            gpu=False,
        )

        print("Bo nhan dien bien so da san sang.")

    def nhan_dien(self, khung_hinh):
        """
        Nhan mot khung hinh OpenCV (BGR).

        Tra ve None neu khong phat hien bien so.

        Neu phat hien, tra ve:
        {
            "bien_so": "...",
            "do_tin_cay_yolo": 0.0,
            "do_tin_cay_ocr": 0.0,
            "cac_dong": [...],
            "toa_do": (x1, y1, x2, y2)
        }
        """

        if khung_hinh is None or khung_hinh.size == 0:
            return None

        ket_qua = self.yolo.predict(
            source=khung_hinh,
            imgsz=960,
            conf=0.25,
            device="cpu",
            verbose=False,
        )[0]

        if len(ket_qua.boxes) == 0:
            return None

        # Tam thoi chon bien so co do tin cay cao nhat.
        chi_so = int(
            ket_qua.boxes.conf.argmax().item()
        )

        hop = ket_qua.boxes[chi_so]

        x1, y1, x2, y2 = (
            int(v) for v in hop.xyxy[0].tolist()
        )

        chieu_cao, chieu_rong = khung_hinh.shape[:2]

        # Toa do goc de ve khung tren giao dien.
        toa_do = (x1, y1, x2, y2)

        # Mo rong vung cat mot chut.
        le = 5

        x1 = max(0, x1 - le)
        y1 = max(0, y1 - le)
        x2 = min(chieu_rong, x2 + le)
        y2 = min(chieu_cao, y2 + le)

        anh_bien_so = khung_hinh[y1:y2, x1:x2]

        if anh_bien_so.size == 0:
            return None

        # Phong to de EasyOCR nhan dien de hon.
        anh_bien_so = cv2.resize(
            anh_bien_so,
            None,
            fx=3,
            fy=3,
            interpolation=cv2.INTER_CUBIC,
        )

        ket_qua_ocr = self.ocr.readtext(
            anh_bien_so,
            detail=1,
            paragraph=False,
            allowlist=(
                "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                "0123456789-"
            ),
        )

        if not ket_qua_ocr:
            return None

        # Sap xep chu tu tren xuong duoi.
        ket_qua_ocr.sort(
            key=lambda muc: (
                min(diem[1] for diem in muc[0]),
                min(diem[0] for diem in muc[0]),
            )
        )

        cac_dong = []
        cac_do_tin_cay = []

        for _, noi_dung, do_tin_cay in ket_qua_ocr:
            cac_dong.append(noi_dung.upper())
            cac_do_tin_cay.append(float(do_tin_cay))

        # Loai bo dau gach ngang, dau cach...
        bien_so = "".join(
            ky_tu
            for dong in cac_dong
            for ky_tu in dong
            if ky_tu.isalnum()
        )

        if not bien_so:
            return None

        return {
            "bien_so": bien_so,
            "do_tin_cay_yolo": float(hop.conf[0]),
            "do_tin_cay_ocr": min(cac_do_tin_cay),
            "cac_dong": cac_dong,
            "toa_do": toa_do,
        }
