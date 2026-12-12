"""Dong bo lich chinh thuc sang mot Google Sheets rieng, moi tuan mot tab."""
import os
import re
from datetime import timedelta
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


def dong_bo_tuan(service, tuan):
    if tuan.weekday() != 0:
        raise ValueError("Tuần phải bắt đầu từ thứ Hai.")
    sid = os.getenv("QLBX_GOOGLE_SCHEDULE_ID", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        raise ValueError("Chưa cấu hình QLBX_GOOGLE_SCHEDULE_ID trong .env.")
    url = "https://sheets.googleapis.com/v4/spreadsheets/" + sid
    title = f"Lich {tuan:%Y-%m-%d}"
    with _ket_noi() as http:
        res = http.get(url, params={"fields": "properties(title),sheets(properties(sheetId,title,gridProperties)" + ")"}, timeout=30)
        if not res.ok:
            raise ValueError(f"Không đọc được Google Sheets (HTTP {res.status_code}). Kiểm tra API, ID và quyền.")
        obj = res.json()
        if obj.get("properties", {}).get("title") != TEN_FILE:
            raise ValueError(f"Chỉ đồng bộ vào file riêng có tên chính xác: {TEN_FILE}. Không dùng bảng nguyện vọng.")
        # Doc lai CSDL sau khi xac thuc, chi gui lich da commit.
        dm = service.lay_danh_muc()
        kq = service.lay_lich_khoang(tuan, tuan+timedelta(days=6))
        rows = tao_bang_tuan(tuan, dm, kq["lich"], kq["hien_tai"])
        props = [x["properties"] for x in obj.get("sheets", [])]
        p = next((x for x in props if x["title"] == title), None)
        requests = []
        nr = max(40, len(rows))
        if p is None:
            used = {x["sheetId"] for x in props}
            gid = int(tuan.strftime("%Y%m%d"))
            while gid in used:
                gid += 1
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
        # stringValue khong thuc thi cong thuc tu ten nhan vien.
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
        res = http.post(url + ":batchUpdate", json={"requests": requests}, timeout=30)
        if not res.ok:
            raise ValueError(f"Không cập nhật được Google Sheets (HTTP {res.status_code}). Hãy thử đồng bộ lại.")
    return f"https://docs.google.com/spreadsheets/d/{sid}/edit#gid={gid}"
