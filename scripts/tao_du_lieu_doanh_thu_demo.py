"""Du lieu luot gui GIA LAP thang 11/2026, chi cho quan_ly_bai_xe_test.
Mac dinh xem truoc, --apply ghi du lieu. Khong sua/xoa luot cu.
"""
import argparse
import sys
import random
import re
import unicodedata
from collections import defaultdict, Counter
from datetime import datetime, date, timedelta, time
from decimal import Decimal
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.database.ket_noi import SessionLocal
from app.services.thanh_toan import PaymentService

START = datetime(2026,11,1)
END = datetime(2026,12,1)
PREFIX = "LGDM2611"
LOAI = {"LX01":"Xe may","LX02":"Xe khach","LX03":"Xe tai","LX04":"Container"}

def norm(v):
    return "".join(c for c in unicodedata.normalize("NFD", str(v).lower().replace("đ","d")) if not unicodedata.combining(c))

def tram(row):
    ma, ten = str(row["MaViTri"]).lower(), norm(row["TenViTri"])
    for code in ("v1","v2","r1","r2"):
        if re.search(r"(?<![a-z0-9])"+code+r"(?![a-z0-9])",ma+" "+ten):
            return code
    # Ten vi tri co the khong chua ma tram.
    if "khu" in ten:
        return None
    huong = "v" if "vao" in ten else "r" if "ra" in ten else None
    if huong and "xe may" in ten:
        return huong+"1"
    if huong and any(x in ten for x in ("xe lon","xe khach","xe tai","container","o to")):
        return huong+"2"
    return None

def run(s, apply):
    if s.execute(text("SELECT current_database()")).scalar_one() != "quan_ly_bai_xe_test":
        raise RuntimeError("Chi chay tren quan_ly_bai_xe_test.")
    if s.execute(text("SELECT LOCALTIMESTAMP")).scalar_one() < END:
        raise RuntimeError("Thang 11/2026 chua ket thuc.")
    if apply:
        s.execute(text('LOCK TABLE "LUOT_GUI" IN SHARE ROW EXCLUSIVE MODE'))
    old = s.execute(text('SELECT COUNT(*) FROM "LUOT_GUI" WHERE "MaLuot" LIKE :p'),{"p":PREFIX+"%"}).scalar_one()
    if old:
        print(f"Da co {old} luot demo cua script nay. Khong tao trung.")
        return
    slots=defaultdict(list)
    for r in s.execute(text("""
        SELECT cd."MaCho", kv."MaLoai"
        FROM "CHO_DAU" cd JOIN "KHU_VUC" kv ON kv."MaKhu"=cd."MaKhu"
        ORDER BY cd."MaCho"
    """)).mappings():
        slots[r["MaLoai"]].append(r["MaCho"])
    cards=list(s.execute(text("""
        SELECT "MaThe" FROM "THE_RFID"
        WHERE "TrangThai"='Trong' ORDER BY "MaThe"
    """)).scalars())
    if not cards or any(not slots[k] for k in LOAI):
        raise RuntimeError("Thieu the RFID trong hoac suc chua cua mot loai xe.")
    staff=defaultdict(list)
    positions=s.execute(text('SELECT "MaViTri","TenViTri" FROM "VI_TRI"')).mappings().all()
    mapping={r["MaViTri"]:tram(r) for r in positions}
    print("Vi tri cong:", {str(k):v for k,v in mapping.items() if v})
    if set(v for v in mapping.values() if v) != {"v1","v2","r1","r2"}:
        raise RuntimeError("Khong nhan dien du 4 vi tri cong: "+str([dict(r) for r in positions]))
    for r in s.execute(text("""
        SELECT pc."Ngay",pc."MaNV",pc."MaViTri",ca."GioBatDau",ca."GioKetThuc"
        FROM "PHAN_CONG" pc JOIN "CA_LAM" ca ON ca."MaCa"=pc."MaCa"
        WHERE pc."Ngay" BETWEEN :tu AND :den
        AND pc."DaXacNhanCong"=TRUE AND pc."DuCa"=TRUE
    """),{"tu":START.date()-timedelta(days=1),"den":END.date()}).mappings():
        code=mapping.get(r["MaViTri"])
        if not code:
            continue
        a=datetime.combine(r["Ngay"],r["GioBatDau"])
        b=datetime.combine(r["Ngay"],r["GioKetThuc"])
        if b<=a:
            b+=timedelta(days=1)
        staff[code].append((a,b,r["MaNV"]))
    def nv(code, t):
        match=[n for a,b,n in staff[code] if a<=t<b]
        return match[0] if len(match)==1 else None
    if any(not staff[k] for k in ("v1","v2","r1","r2")):
        raise RuntimeError("Thieu lich cham cong co mat tai cong thang 11.")
    used_slots,used_cards=defaultdict(list),defaultdict(list)
    existing_plates=set(s.execute(text('SELECT DISTINCT "BienSoVao" FROM "LUOT_GUI"')).scalars())
    for r in s.execute(text("""
        SELECT "MaCho","MaThe","GioVao","GioRa"
        FROM "LUOT_GUI" WHERE "GioVao"<:den AND ("GioRa" IS NULL OR "GioRa">:tu)
    """),{"tu":START,"den":END}).mappings():
        a,b=r["GioVao"],r["GioRa"] or END
        used_slots[r["MaCho"]].append((a,b))
        used_cards[r["MaThe"]].append((a,b))
    def free(book,key,a,b):
        return all(b<=x or a>=y for x,y in book[key])
    rng=random.Random(261101)
    candidates=[]
    for day in range(30):
        d=START+timedelta(days=day)
        # 30-65 yeu cau/ngay, cuoi tuan thay doi; gio cao diem sang/chieu.
        n=rng.randint(40,65) if d.weekday()<5 else rng.randint(30,48)
        for i in range(n):
            kind=rng.choices(list(LOAI),[55,15,20,10])[0]
            hour=rng.choices([rng.randint(6,10),rng.randint(11,16),rng.randint(17,22),rng.randint(0,5)],[35,30,30,5])[0]
            a=d+timedelta(hours=hour,minutes=rng.randrange(60),seconds=rng.randrange(60))
            if kind=="LX01":
                mins=rng.randint(60,720) if rng.random()<.8 else rng.randint(721,2000)
            else:
                mins=rng.randint(240,1440) if rng.random()<.75 else rng.randint(1441,3200)
            b=a+timedelta(minutes=mins,seconds=rng.randrange(60))
            if b<END:
                candidates.append((a,b,kind,day,i))
    svc=PaymentService()
    rows=[]
    skipped=Counter()
    for a,b,kind,day,i in sorted(candidates):
        lane="1" if kind=="LX01" else "2"
        n1,n2=nv("v"+lane,a),nv("r"+lane,b)
        if not n1 or not n2:
            skipped["vang hoac thieu ca"]+=1
            continue
        slot=next((x for x in slots[kind] if free(used_slots,x,a,b)),None)
        card=next((x for x in cards if free(used_cards,x,a,b)),None)
        if slot is None or card is None:
            skipped["het suc chua hoac the"]+=1
            continue
        # Dung bien so gia lap, khong trung voi du lieu cu.
        while True:
            letters={"LX01":"B1","LX02":"B","LX03":"C","LX04":"R"}[kind]
            plate=f"65{letters}{rng.randrange(10000,100000)}"
            if plate not in existing_plates:
                existing_plates.add(plate)
                break
        fee=svc.tinh_phi_gui_xe(kind,a,b)["PhiGuiXe"]
        ident=PREFIX+uuid5(NAMESPACE_URL,f"qlbx-demo-202611-{day}-{i}").hex[:12].upper()
        rows.append(dict(ma=ident,the=card,cho=slot,loai=kind,nv=n1,thu=n2,bien=plate,vao=a,ra=b,tien=fee))
        used_slots[slot].append((a,b))
        used_cards[card].append((a,b))
    if not rows:
        raise RuntimeError("Khong tao duoc luot nao, kiem tra lich va suc chua.")
    print(f"Du kien {len(rows)} luot gia lap da thanh toan.")
    print("Bo qua:",dict(skipped))
    for kind, name in LOAI.items():
        ds=[r for r in rows if r["loai"]==kind]
        print(f"{name}: {len(ds)} luot | {sum((r['tien'] for r in ds),Decimal(0)):,.0f} VND")
    days=Counter(r["ra"].date() for r in rows)
    print("So ngay co doanh thu moi:",len(days),"/30")
    print("Tong doanh thu moi:",f"{sum((r['tien'] for r in rows),Decimal(0)):,.0f} VND")
    if apply:
        s.execute(text("""
            INSERT INTO "LUOT_GUI" ("MaLuot","MaThe","MaCho","MaLoai","MaNV","MaNVThu",
                "BienSoVao","BienSoRa","GioVao","GioRa","SoTien","TrangThai","KetQuaDoiChieu")
            VALUES (:ma,:the,:cho,:loai,:nv,:thu,:bien,:bien,:vao,:ra,:tien,'DaRa','TrungKhop')
        """), rows)
        print("Da chen cac luot gia lap. Khong thay doi trang thai cho/the hien tai.")
    else:
        print("Chi xem truoc. Chay lai voi --apply de ghi.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apply",action="store_true")
    args=p.parse_args()
    with SessionLocal.begin() as session:
        run(session,args.apply)
