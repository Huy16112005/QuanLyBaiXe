"""Du lieu GIA LAP chi cho quan_ly_bai_xe_test. Chay tu thu muc goc.
Mac dinh chi xem truoc; --apply moi ghi. Khong sua/xoa phan cong cu.
"""
import argparse
import sys
from pathlib import Path
from datetime import date, datetime, timedelta
from collections import Counter, defaultdict
import random

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.database.ket_noi import SessionLocal
from app.services.quan_ly_ca_lam import QuanLyCaLamService, ten_khong_dau
from app.services.de_xuat_lich import de_xuat, _khoang, _xung_dot
from app.services.tinh_luong import DichVuTinhLuong

def run(session, apply):
    if session.execute(text("SELECT current_database()")).scalar_one() != "quan_ly_bai_xe_test":
        raise RuntimeError("Chi duoc tao du lieu trong quan_ly_bai_xe_test.")
    session.execute(text("SELECT pg_advisory_xact_lock(48120518)"))
    now = session.execute(text("SELECT CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'")).scalar_one()
    # Moc demo co dinh; khong cham cong ca tuong lai.
    start, end = date(2026,11,1), date(2026,12,13)
    if now.date() < end:
        raise RuntimeError("Du lieu demo nay danh cho ngay 13/12/2026 tro di.")
    session.execute(text('SELECT "DaXacNhanCong" FROM "PHAN_CONG" LIMIT 0'))
    manager = dict(session.execute(text("""
        SELECT tk."MaTK", tk."MaNV", tk."VaiTro" FROM "TAI_KHOAN" tk
        JOIN "NHAN_VIEN" nv ON nv."MaNV" = tk."MaNV"
        WHERE tk."VaiTro" = 'QuanLy' AND tk."TrangThai" = 'HoatDong'
        AND nv."TrangThaiLamViec" = 'DangLam' LIMIT 1
    """)).mappings().one())
    dm = QuanLyCaLamService(manager).lay_danh_muc()
    ca = {x["MaCa"]: x for x in dm["ca"]}
    if len(dm["nhan_vien"]) < 28 or len(ca) != 3 or len(dm["vi_tri"]) != 8:
        raise RuntimeError("Can it nhat 28 nhan vien, 3 ca va 8 vi tri.")
    lich = [dict(x) for x in session.execute(text("""
        SELECT pc."Ngay", pc."MaNV", pc."MaCa", pc."MaViTri",
               ca."GioBatDau", ca."GioKetThuc"
        FROM "PHAN_CONG" pc JOIN "CA_LAM" ca ON ca."MaCa" = pc."MaCa"
        WHERE pc."Ngay" BETWEEN :tu AND :den
    """), {"tu":start-timedelta(days=7),"den":end+timedelta(days=7)}).mappings()]
    moi = []
    first_week = start - timedelta(days=start.weekday())
    for k in range((end-first_week).days//7+1):
        week = first_week + timedelta(days=7*k)
        # Nguyen vong gia lap tat ca ca, khong doc/ghi Google Forms.
        # Thoi diem gia lap truoc tuan chi dung trong solver.
        rows, optimal = de_xuat(week, dm, lich, datetime.combine(week-timedelta(days=1), datetime.min.time()), {},
                                tra_nguyen_vong=lambda _,nv,d: [str(c) for c in ca] if start <= d <= end else [])
        rows = [x for x in rows if start <= x["Ngay"] <= end]
        target = len(rows)
        if any(not x["MaNV"] for x in rows):
            raise RuntimeError(f"Tuan {week}: khong du {target} vi tri. Khong ghi du lieu.")
        new = [x for x in rows if not x["DaLuu"]]
        print(f"Tuan {week:%d/%m}: {len(new)} moi, {target-len(new)} giu nguyen, du {target}/{target}.", flush=True)
        for x in new:
            y = {**x, **{k:ca[x["MaCa"]][k] for k in ("GioBatDau","GioKetThuc")}}
            lich.append(y)
            moi.append(y)
    # Kiem tra lai toan bo phan cong lien quan, ke ca lich tuan ke tiep.
    theo_nv = defaultdict(list)
    slots = set()
    for x in lich:
        if x["Ngay"] < start or x["Ngay"] > end:
            theo_nv[x["MaNV"]].append(x)
            continue
        slot = (x["Ngay"], x["MaCa"], x["MaViTri"])
        if slot in slots:
            raise RuntimeError(f"Trung vi tri {slot}")
        slots.add(slot)
        theo_nv[x["MaNV"]].append(x)
    for nv, ds in theo_nv.items():
        ds.sort(key=lambda x:_khoang(x["Ngay"],x)[0])
        days = Counter(x["Ngay"] for x in ds)
        weeks = Counter(x["Ngay"]-timedelta(days=x["Ngay"].weekday()) for x in ds)
        if any(v>1 for d,v in days.items() if start<=d<=end) or any(v>6 for d,v in weeks.items() if start<=d<=end):
            raise RuntimeError(f"Lich vi pham gioi han ngay/tuan: {nv}")
        for a,b in zip(ds,ds[1:]):
            if (start<=a["Ngay"]<=end or start<=b["Ngay"]<=end) and _xung_dot(_khoang(a["Ngay"],a),_khoang(b["Ngay"],b)):
                raise RuntimeError(f"Lich vi pham nghi 8 gio: {nv}")
    for nam, thang, muc_tieu in [(2026,11,720),(2026,12,312)]:
        so = sum(d.year == nam and d.month == thang for d, _, _ in slots)
        if so != muc_tieu:
            raise RuntimeError(f"Thang {thang}/{nam}: {so}/{muc_tieu}, chua du lich.")
        print(f"Thang {thang}/{nam}: du {so}/{muc_tieu} luot phan cong.")
    rng = random.Random(20261213)
    counts = Counter()
    for x in sorted(moi,key=lambda x:(x["Ngay"],str(x["MaCa"]),str(x["MaViTri"]))):
        d,c = x["Ngay"],x["MaCa"]
        ended = _khoang(d,x)[1] <= now
        # Giu 11-12/12 va ngay 13/12 de thu cham cong thu cong.
        confirmed = ended and d < date(2026,12,11)
        present = confirmed and rng.random() >= .035
        counts["co_mat" if present else "vang" if confirmed else "chua"] += 1
        if apply:
            session.execute(text("""
                INSERT INTO "PHAN_CONG" ("MaNV","MaCa","Ngay","MaViTri","DuCa","DaXacNhanCong")
                VALUES (:nv,:ca,:ngay,:vt,:mat,:xac)
            """), {"nv":x["MaNV"],"ca":c,"ngay":d,"vt":x["MaViTri"],"mat":present,"xac":confirmed})
    print(f"Moi: {len(moi)} | Co mat: {counts['co_mat']} | Vang: {counts['vang']} | Chua xac nhan: {counts['chua']}")
    # Kiem tra don gia cho cac ngay demo, khong tu tao don gia.
    missing = session.execute(text("""
        SELECT COUNT(*) FROM "PHAN_CONG" pc WHERE pc."Ngay" BETWEEN :tu AND :den
        AND NOT EXISTS (SELECT 1 FROM "DON_GIA_CA" dg WHERE dg."MaCa"=pc."MaCa"
                         AND dg."NgayApDungDGC"<=pc."Ngay")
    """), {"tu":start,"den":end}).scalar_one()
    if missing:
        print(f"CANH BAO: {missing} phan cong chua co don gia hieu luc, can kiem tra.")
    if apply:
        for y,m in [(2026,11),(2026,12)]:
            data = DichVuTinhLuong(manager).thong_ke_thang(y,m,session=session)
            print(f"Luong du kien {m}/{y}: {sum(n['TongLuongDuKien'] for n in data['nhan_vien']):,.0f} VND")
    print("Khong ghi bang luong: dung nut Luu bang luong trong giao dien de test.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true")
    args = parser.parse_args()
    with SessionLocal.begin() as session:
        run(session,args.apply)
    print("Da commit du lieu gia lap." if args.apply else "Chi xem truoc, chua ghi. Chay lai voi --apply de luu.")
