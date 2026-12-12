"""Dong bo hai tuan gan nhat sang hai tab co dinh."""
import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

THU_MUC = Path(__file__).resolve().parents[2] / "data" / "google_forms"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
TEN_FILE = "LỊCH LÀM VIỆC CHÍNH THỨC"


def _ket_noi():
    from google.auth.transport.requests import AuthorizedSession, Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    client = THU_MUC / "client_secret.json"
    token = THU_MUC / "token_sheets.json"
    if not client.is_file():
        raise ValueError("Thiếu client_secret.json.")
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if not creds or not creds.valid:
        if creds and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds or not creds.valid:
            flow = InstalledAppFlow.from_client_secrets_file(str(client), SCOPES)
            creds = flow.run_local_server(port=0, timeout_seconds=180)
        fd = os.open(str(token), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
        os.chmod(token, 0o600)
    return AuthorizedSession(creds)


def tao_bang_tuan(tuan, danh_muc, lich, hien_tai):
    ngay = [tuan + timedelta(days=i) for i in range(7)]
    ca = danh_muc["ca"]
    vt = danh_muc["vi_tri"]
    nhom = {}
    for x in lich:
        nhom.setdefault((x["Ngay"], x["MaCa"], x["MaViTri"]), []).append(
            f'{x["HoTen"]} ({x["MaNV"]})'
        )
    rows = [[f"LỊCH LÀM VIỆC {tuan:%d/%m/%Y} – {ngay[-1]:%d/%m/%Y}"],
            [f"Cập nhật: {hien_tai:%d/%m/%Y %H:%M:%S}"],
            ["Ca", "Vị trí"] + [f"{t} {d:%d/%m}" for t, d in zip(["T2","T3","T4","T5","T6","T7","CN"], ngay)]]
    for c in ca:
        for v in vt:
            rows.append([c["TenCa"], v["TenViTri"]] + [
                " / ".join(nhom.get((d, c["MaCa"], v["MaViTri"]), [])) or "Chưa phân công"
                for d in ngay
            ])
    return rows


def dong_bo_lich(service):
    """Cap nhat ca hai tab; khong xoa tab khac, khong ghi CSDL."""
    sid = os.getenv("QLBX_GOOGLE_SCHEDULE_ID", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        raise ValueError("Chưa cấu hình QLBX_GOOGLE_SCHEDULE_ID trong .env.")
    url = "https://sheets.googleapis.com/v4/spreadsheets/" + sid
    with _ket_noi() as http:
        res = http.get(url, params={"fields": "properties(title),sheets(properties(sheetId,title,gridProperties))"}, timeout=30)
        if not res.ok:
            raise ValueError(f"Không đọc được Google Sheets (HTTP {res.status_code}). Kiểm tra API, ID và quyền.")
        obj = res.json()
        if obj.get("properties", {}).get("title") != TEN_FILE:
            raise ValueError(f"Chỉ đồng bộ vào file riêng có tên chính xác: {TEN_FILE}. Không dùng bảng nguyện vọng.")
        hom_nay = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
        dau = hom_nay - timedelta(days=hom_nay.weekday())
        dm = service.lay_danh_muc()
        kq = service.lay_lich_khoang(dau, dau + timedelta(days=13))
        # Lay moc tuan tu dong ho CSDL neu vua chuyen sang tuan moi.
        ngay_db = kq["hien_tai"].date()
        dau_db = ngay_db - timedelta(days=ngay_db.weekday())
        if dau_db != dau:
            dau = dau_db
            kq = service.lay_lich_khoang(dau, dau + timedelta(days=13))
        props = [x["properties"] for x in obj.get("sheets", [])]
        used = {x["sheetId"] for x in props}
        requests = []
        for offset, title, suggested_id in [(0, "Tuần hiện tại", 910001), (7, "Tuần tiếp theo", 910002)]:
            tuan = dau + timedelta(days=offset)
            rows = tao_bang_tuan(tuan, dm, kq["lich"], kq["hien_tai"])
            p = next((x for x in props if x["title"] == title), None)
            # Tai su dung tab cu cua dung tuan neu co: giu gid/link.
            if p is None:
                old = f"Lich {tuan:%Y-%m-%d}"
                p = next((x for x in props if x["title"] == old and x["sheetId"] == int(tuan.strftime("%Y%m%d"))), None)
                if p is not None:
                    requests.append({"updateSheetProperties": {"properties": {"sheetId": p["sheetId"], "title": title}, "fields": "title"}})
            nr = max(40, len(rows))
            if p is None:
                gid = suggested_id
                while gid in used:
                    gid += 1
                used.add(gid)
                requests.append({"addSheet": {"properties": {"sheetId": gid, "title": title,
                    "gridProperties": {"rowCount": nr, "columnCount": 9, "frozenRowCount": 3, "frozenColumnCount": 2}}}})
            else:
                gid = p["sheetId"]
                grid = p.get("gridProperties", {})
                nr = max(nr, grid.get("rowCount", 0))
                if grid.get("rowCount", 0) < nr or grid.get("columnCount", 0) < 9:
                    requests.append({"updateSheetProperties": {"properties": {"sheetId": gid,
                        "gridProperties": {"rowCount": nr, "columnCount": max(9, grid.get("columnCount", 0))}},
                        "fields": "gridProperties(rowCount,columnCount)"}})
            data = [{"values": [{"userEnteredValue": {"stringValue": str(v)}} for v in row]} for row in rows]
            requests.append({"updateCells": {"range": {"sheetId": gid, "startRowIndex": 0,
                "endRowIndex": nr, "startColumnIndex": 0, "endColumnIndex": 9},
                "rows": data, "fields": "userEnteredValue"}})
            requests.append({"repeatCell": {"range": {"sheetId": gid, "startRowIndex": 0,
                "endRowIndex": 3, "startColumnIndex": 0, "endColumnIndex": 9},
                "cell": {"userEnteredFormat": {"textFormat": {"bold": True},
                "backgroundColor": {"red": 0.87, "green": 0.95, "blue": 0.95}}},
                "fields": "userEnteredFormat(textFormat,backgroundColor)"}})
            for start, end, px in [(0,1,100),(1,2,175),(2,9,200)]:
                requests.append({"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS",
                    "startIndex": start, "endIndex": end}, "properties": {"pixelSize": px}, "fields": "pixelSize"}})
        # Ca hai tab cap nhat trong cung mot batch, tranh chi cap nhat mot nua.
        res = http.post(url + ":batchUpdate", json={"requests": requests}, timeout=30)
        if not res.ok:
            raise ValueError(f"Không cập nhật được Google Sheets (HTTP {res.status_code}). Hãy thử đồng bộ lại.")
    return {"url": f"https://docs.google.com/spreadsheets/d/{sid}/edit",
            "tuan_hien_tai": dau, "tuan_tiep_theo": dau + timedelta(days=7)}


def doc_phan_hoi_google_sheets(danh_muc):
    """Chi doc bang phan hoi; tu nhan dien tab theo tieu de cot."""
    from urllib.parse import quote
    from app.services.nguyen_vong_ca import _chuan, doc_nguyen_vong_tu_hang

    sid = os.getenv("QLBX_GOOGLE_RESPONSE_SHEET_ID", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        raise ValueError("Chưa cấu hình QLBX_GOOGLE_RESPONSE_SHEET_ID trong .env.")
    if sid == os.getenv("QLBX_GOOGLE_SCHEDULE_ID", "").strip():
        raise ValueError("Bảng tổng hợp đăng ký phải khác bảng lịch chính thức.")
    url = "https://sheets.googleapis.com/v4/spreadsheets/" + sid
    can = {"tuan bat dau", "thu hai", "thu ba", "thu tu", "thu nam", "thu sau", "thu bay", "chu nhat"}
    with _ket_noi() as http:
        res = http.get(url, params={"fields": "properties(title),sheets(properties(title,sheetType)" + ")"}, timeout=30)
        if not res.ok:
            raise ValueError(f"Không đọc được bảng tổng hợp đăng ký (HTTP {res.status_code}). Kiểm tra ID và quyền Google Sheets.")
        meta = res.json()
        if meta.get("properties", {}).get("title") == TEN_FILE:
            raise ValueError("Đây là bảng lịch chính thức, không phải bảng tổng hợp đăng ký.")
        tabs = [x["properties"]["title"] for x in meta.get("sheets", [])
                if x.get("properties", {}).get("sheetType") == "GRID"]
        if not tabs:
            raise ValueError("Bảng tổng hợp không có trang tính.")
        def a1(ten):
            return "'" + ten.replace("'", "''") + "'"
        params = [("ranges", a1(t) + "!1:1") for t in tabs]
        params.append(("valueRenderOption", "UNFORMATTED_VALUE"))
        res = http.get(url + "/values:batchGet", params=params, timeout=30)
        if not res.ok:
            raise ValueError(f"Không đọc được tiêu đề bảng phản hồi (HTTP {res.status_code}).")
        phu_hop = []
        for ten, v in zip(tabs, res.json().get("valueRanges", [])):
            rows = v.get("values", [])
            h = {_chuan(x) for x in rows[0]} if rows else set()
            if can <= h and h & {"nhan vien", "ma nhan vien"}:
                phu_hop.append(ten)
        if len(phu_hop) != 1:
            raise ValueError("Cần đúng một trang phản hồi có cột Nhân viên, Tuần bắt đầu và đủ 7 ngày.")
        res = http.get(url + "/values/" + quote(a1(phu_hop[0]), safe=""),
                       params={"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "SERIAL_NUMBER"},
                       timeout=30)
        if not res.ok:
            raise ValueError(f"Không đọc được dữ liệu đăng ký (HTTP {res.status_code}).")
        return doc_nguyen_vong_tu_hang(res.json().get("values", []), danh_muc)
