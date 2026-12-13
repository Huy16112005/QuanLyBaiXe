"""Quy tắc biển số của hệ thống bãi xe (không xác minh đăng ký xe)."""

import re


def kiem_tra_bien_so(bien_so):
    """Chuẩn hóa rồi kiểm tra: 6–12 ký tự ASCII, có cả chữ và số."""
    goc = str(bien_so or "").strip()
    if not goc:
        raise ValueError("Vui lòng nhập biển số xe.")
    if not re.fullmatch(r"[A-Za-z0-9 .-]+", goc):
        raise ValueError("Biển số xe chỉ được chứa chữ cái A–Z và chữ số 0–9.")
    chuan = re.sub(r"[ .-]", "", goc).upper()
    if not 6 <= len(chuan) <= 12:
        raise ValueError("Biển số xe phải có từ 6 đến 12 ký tự.")
    if not re.search(r"[A-Z]", chuan) or not re.search(r"[0-9]", chuan):
        raise ValueError("Biển số xe phải có cả chữ cái và chữ số.")
    return chuan
