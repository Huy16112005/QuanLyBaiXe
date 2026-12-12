-- Chay bang chu so huu CSDL, truoc khi khoi dong code moi.
-- Khong them bang, khong xoa phan cong hay gio dang nhap/xuat.
BEGIN;
ALTER TABLE public."PHAN_CONG"
    ADD COLUMN IF NOT EXISTS "DaXacNhanCong" boolean NOT NULL DEFAULT FALSE;
-- DuCa=true la cac ca da duoc quan ly duyet tu truoc.
-- DuCa=false cu khong phan biet vang mat / chua duyet, giu cho xac nhan.
UPDATE public."PHAN_CONG"
SET "DaXacNhanCong" = TRUE
WHERE "DuCa" IS TRUE AND "DaXacNhanCong" IS FALSE;
COMMIT;
