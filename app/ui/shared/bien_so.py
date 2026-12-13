"""Chuẩn hóa cách hiển thị biển số ngay khi nhân viên nhập."""


def gan_chuan_hoa_bien_so(o_nhap, *, khi_nao=None):
    """Chỉ giữ chữ cái ASCII và chữ số, viết hoa, giữ vị trí con trỏ."""
    def chuan_hoa(chuoi):
        return "".join(c.upper() for c in chuoi if ("a" <= c <= "z" or "A" <= c <= "Z" or "0" <= c <= "9"))

    def khi_nhap(chuoi):
        if khi_nao is not None and not khi_nao():
            return
        moi = chuan_hoa(chuoi)
        if moi == chuoi:
            return
        vi_tri = len(chuan_hoa(chuoi[:o_nhap.cursorPosition()]))
        o_nhap.setText(moi)
        o_nhap.setCursorPosition(min(vi_tri, len(moi)))

    # textChanged cũng hỗ trợ dán từ clipboard; lần phát tín hiệu
    # sau setText tự kết thúc vì chuỗi đã chuẩn hóa.
    o_nhap.textChanged.connect(khi_nhap)
