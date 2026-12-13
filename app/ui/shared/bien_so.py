"""Chuẩn hóa cách hiển thị biển số ngay khi nhân viên nhập."""


def gan_chuan_hoa_bien_so(o_nhap):
    """Viết hoa, bỏ dấu phân cách, giữ vị trí con trỏ khi chỉnh giữa chuỗi."""
    def chuan_hoa(chuoi):
        return "".join(c for c in chuoi.upper() if c not in " .-")

    def khi_nhap(chuoi):
        moi = chuan_hoa(chuoi)
        if moi == chuoi:
            return
        vi_tri = len(chuan_hoa(chuoi[:o_nhap.cursorPosition()]))
        o_nhap.setText(moi)
        o_nhap.setCursorPosition(min(vi_tri, len(moi)))

    # textChanged cũng hỗ trợ dán từ clipboard; lần phát tín hiệu
    # sau setText tự kết thúc vì chuỗi đã chuẩn hóa.
    o_nhap.textChanged.connect(khi_nhap)
