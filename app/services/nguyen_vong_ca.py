"""Doc nguyen vong ca tu Google Sheets; khong ghi vao PHAN_CONG."""

import csv
import json
import os
import re
import tempfile
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from unicodedata import normalize
from zoneinfo import ZoneInfo


def _chuan(v):
    s = normalize("NFD", str(v or "").strip().lower())
    return "".join(c for c in s if not ("\u0300" <= c <= "\u036f")).replace("đ", "d")


def _doc_hang(tep):
    tep = Path(tep)
    if tep.suffix.lower() == ".csv":
        with tep.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.reader(f))
    if tep.suffix.lower() == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as e:
            raise ValueError("Hãy cài openpyxl hoặc tải dữ liệu dưới dạng CSV.") from e
        wb = load_workbook(tep, read_only=True, data_only=True)
        try:
            return list(wb.active.values)
        finally:
            wb.close()
    raise ValueError("Chỉ hỗ trợ CSV và XLSX.")


def _ngay_tuan(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    # Google Sheets API tra ngay duoi dang so serial khi doc UNFORMATTED_VALUE.
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if 1 <= v <= 2958465 and int(v) == v:
            return date(1899, 12, 30) + timedelta(days=int(v))
        raise ValueError("Ngày bắt đầu trong Google Sheets không hợp lệ.")
    for mau in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(str(v or "").strip(), mau).date()
        except ValueError:
            pass
    raise ValueError("Tuần bắt đầu phải là ngày thứ Hai, định dạng YYYY-MM-DD.")


def _tuan_hien_tai():
    hom_nay = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    return hom_nay - timedelta(days=hom_nay.weekday())


def _giu_tuan_chua_qua(du_lieu):
    moc = _tuan_hien_tai()
    # Khoa bat thuong khong duoc tu dong xoa.
    kq = {}
    for khoa, ds in du_lieu.items():
        try:
            tuan = date.fromisoformat(khoa)
        except (TypeError, ValueError):
            kq[khoa] = ds
            continue
        if tuan.weekday() != 0 or tuan >= moc:
            kq[khoa] = ds
    return kq


def doc_nguyen_vong(tep, danh_muc):
    """Tra ve ({tuan ISO: {ma_nv: lich}}, so phan hoi lap)."""
    return doc_nguyen_vong_tu_hang(_doc_hang(tep), danh_muc)


def doc_nguyen_vong_tu_hang(rows, danh_muc):
    """Dung chung cho Google Sheets API va tep CSV/XLSX."""
    if not rows:
        raise ValueError("Bảng đăng ký chưa có dữ liệu.")
    headers = [_chuan(x) for x in rows[0]]
    cot_nv_ds = [i for i, h in enumerate(headers) if h in ("ma nhan vien", "nhan vien")]
    if len(cot_nv_ds) != 1:
        raise ValueError("Cần đúng một cột Nhân viên hoặc Mã nhân viên.")
    cot_nv = cot_nv_ds[0]
    thu = ["thu hai", "thu ba", "thu tu", "thu nam", "thu sau", "thu bay", "chu nhat"]
    form_chung = "tuan bat dau" in headers
    if form_chung:
        if headers.count("tuan bat dau") != 1 or any(headers.count(t) != 1 for t in thu):
            raise ValueError("Cần cột Tuần bắt đầu và đủ 7 cột Thứ Hai đến Chủ nhật.")
        cot_tuan = headers.index("tuan bat dau")
        cot = [headers.index(t) for t in thu]
    else:
        cot_ngay = {}
        for i, h in enumerate(headers):
            m = re.fullmatch(r"ca (\d{4}-\d{2}-\d{2})", h)
            if m:
                d = date.fromisoformat(m.group(1))
                if d in cot_ngay:
                    raise ValueError("Có cột ngày trùng lặp.")
                cot_ngay[d] = i
        ngay = sorted(cot_ngay)
        if len(ngay) != 7 or ngay[0].weekday() != 0 or any(
            d != ngay[0] + timedelta(days=i) for i, d in enumerate(ngay)
        ):
            raise ValueError("Cần mẫu dùng chung hoặc đủ 7 cột Ca YYYY-MM-DD của một tuần.")
        tuan_co_dinh = ngay[0]
        cot = [cot_ngay[d] for d in ngay]

    nv_hop_le = {str(x["MaNV"]).upper(): str(x["MaNV"]) for x in danh_muc["nhan_vien"]}
    ca_map = {}
    for ca in danh_muc["ca"]:
        ten = _chuan(ca["TenCa"]).removeprefix("ca ")
        if ten in ("sang", "chieu", "dem"):
            ca_map[ten] = str(ca["MaCa"])
    if set(ca_map) != {"sang", "chieu", "dem"}:
        raise ValueError("Danh mục ca phải có ca sáng, chiều và đêm.")

    ket_qua = {}
    lap = 0
    moc = _tuan_hien_tai()
    for stt, row in enumerate(rows[1:], 2):
        if not any(str(x or "").strip() for x in row):
            continue
        def cell(i):
            return row[i] if i < len(row) else None
        try:
            tuan = _ngay_tuan(cell(cot_tuan)) if form_chung else tuan_co_dinh
        except ValueError as e:
            raise ValueError(f"Dòng {stt}: {e}") from e
        if tuan.weekday() != 0:
            raise ValueError(f"Dòng {stt}: {tuan:%d/%m/%Y} không phải thứ Hai.")
        if tuan < moc:
            continue
        ma = str(cell(cot_nv) or "").strip().upper()
        m = re.fullmatch(r".+\s+[–—-]\s+(NV\d+)", ma)
        if m:
            ma = m.group(1)
        if ma not in nv_hop_le:
            # Phan hoi cu cua nguoi da nghi viec khong duoc dung de xep lich.
            if re.fullmatch(r"NV\d+", ma):
                continue
            raise ValueError(f"Dòng {stt}: mã nhân viên không hợp lệ: {ma}")
        nv = nv_hop_le[ma]
        lich = {}
        for i, c in enumerate(cot):
            d = tuan + timedelta(days=i)
            v = _chuan(cell(c))
            if v == "khong the lam":
                lich[d.isoformat()] = []
                continue
            ds = [x.strip() for x in re.split(r"[,;+]", v) if x.strip()]
            if not ds or any(x not in ca_map for x in ds):
                raise ValueError(f"Dòng {stt}, {d:%d/%m/%Y}: chọn ca hợp lệ hoặc Không thể làm riêng.")
            lich[d.isoformat()] = sorted({ca_map[x] for x in ds})
        nhom = ket_qua.setdefault(tuan.isoformat(), {})
        if nv in nhom:
            lap += 1
        nhom[nv] = lich
    if not ket_qua:
        raise ValueError("Bảng đăng ký chưa có phản hồi của tuần hiện tại hoặc các tuần sắp tới.")
    return ket_qua, lap


def _duong_dan():
    # Du lieu ca nhan chi luu cuc bo, thu muc data da duoc gitignore.
    db = os.getenv("DB_NAME", "default")
    khoa = sha256(db.encode("utf-8")).hexdigest()[:16]
    return Path(__file__).resolve().parents[2] / "data" / "nguyen_vong" / f"{khoa}.json"


def tai_nguyen_vong():
    p = _duong_dan()
    if not p.exists():
        return {}
    with p.open(encoding="utf-8") as f:
        kq = json.load(f)
    if not isinstance(kq, dict):
        raise ValueError("Dữ liệu nguyện vọng cục bộ không hợp lệ.")
    moi = _giu_tuan_chua_qua(kq)
    if moi != kq:
        _ghi_nguyen_vong(moi)
    return moi


def _ghi_nguyen_vong(tong):
    p = _duong_dan()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=p.parent, delete=False) as f:
            tmp = Path(f.name)
            json.dump(tong, f, ensure_ascii=False, indent=2)
        os.replace(tmp, p)
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()
    return tong


def luu_nhieu_tuan(du_lieu):
    """Cap nhat snapshot, chi giu tuan hien tai va cac tuan chua qua."""
    tong = tai_nguyen_vong()
    tong.update(du_lieu)
    return _ghi_nguyen_vong(_giu_tuan_chua_qua(tong))


def ca_dang_ky(du_lieu, ma_nv, ngay):
    """None = chua phan hoi; [] = khong the lam; list = ca co the lam."""
    dau = ngay - timedelta(days=ngay.weekday())
    if dau < _tuan_hien_tai():
        return None
    return du_lieu.get(dau.isoformat(), {}).get(ma_nv, {}).get(ngay.isoformat())
