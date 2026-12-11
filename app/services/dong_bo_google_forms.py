"""Dong bo danh sach nhan vien len Google Forms bang OAuth desktop."""

import json
import os
import re
from pathlib import Path

THU_MUC = Path(__file__).resolve().parents[2] / "data" / "google_forms"
SCOPES = ["https://www.googleapis.com/auth/forms.body"]


def dong_bo_nhan_vien(danh_sach):
    """Chi gui ho ten va ma NV; khong ghi CSDL hay thay doi phan hoi."""
    try:
        from google.auth.transport.requests import AuthorizedSession, Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as e:
        raise ValueError("Cần cài google-auth-oauthlib và requests.") from e

    form_id = os.getenv("QLBX_GOOGLE_FORM_ID", "").strip()
    if not form_id:
        raise ValueError("Chưa cấu hình QLBX_GOOGLE_FORM_ID trong .env.")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", form_id):
        raise ValueError("Form ID không hợp lệ; lấy ID từ đường dẫn chỉnh sửa /forms/d/ID/edit.")
    client = THU_MUC / "client_secret.json"
    token = THU_MUC / "token.json"
    if not client.is_file():
        raise ValueError("Thiếu data/google_forms/client_secret.json (OAuth Desktop).")
    lua_chon = sorted(
        {f'{x["HoTen"]} – {x["MaNV"]}' for x in danh_sach},
        key=str.casefold
    )
    if not lua_chon:
        raise ValueError("Không có nhân viên đang làm việc để đồng bộ.")

    creds = None
    if token.exists():
        creds = Credentials.from_authorized_user_file(str(token), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(client), SCOPES)
            creds = flow.run_local_server(port=0, timeout_seconds=180)
        fd = os.open(str(token), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
        os.chmod(token, 0o600)

    url = "https://forms.googleapis.com/v1/forms/" + form_id
    with AuthorizedSession(creds) as http:
        res = http.get(url, timeout=30)
        if not res.ok:
            raise ValueError(f"Không đọc được Google Forms (HTTP {res.status_code}). Kiểm tra ID, API và quyền.")
        form = res.json()
        items = form.get("items", [])
        matches = [(i, item) for i, item in enumerate(items)
                   if item.get("title") in ("Mã nhân viên", "Nhân viên")]
        if len(matches) != 1:
            raise ValueError("Form cần đúng một câu hỏi Nhân viên hoặc Mã nhân viên.")
        i, item = matches[0]
        q = item.get("questionItem", {}).get("question", {})
        choice = q.get("choiceQuestion", {})
        if choice.get("type") != "DROP_DOWN":
            raise ValueError("Hãy chuyển câu hỏi Mã nhân viên sang loại Danh sách thả xuống trên Google Forms trước.")
        choice["options"] = [{"value": s} for s in lua_chon]
        body = {"requests": [{"updateItem": {
            "item": item, "location": {"index": i},
            "updateMask": "questionItem.question.choiceQuestion.options"
        }}]}
        if form.get("revisionId"):
            body["writeControl"] = {"requiredRevisionId": form["revisionId"]}
        res = http.post(url + ":batchUpdate", json=body, timeout=30)
        if not res.ok:
            raise ValueError(f"Không cập nhật được Google Forms (HTTP {res.status_code}). Kiểm tra quyền hoặc thử lại.")
    return len(lua_chon)
