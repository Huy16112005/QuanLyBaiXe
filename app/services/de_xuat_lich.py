"""De xuat lich tuan bang CP-SAT, khong ghi co so du lieu."""

from datetime import timedelta, datetime
from app.services.nguyen_vong_ca import ca_dang_ky


def _khoang(ngay, ca):
    bat = datetime.combine(ngay, ca["GioBatDau"])
    ket = datetime.combine(ngay, ca["GioKetThuc"])
    if ket <= bat:
        ket += timedelta(days=1)
    return bat, ket


def _xung_dot(a, b):
    return a[0] < b[1] + timedelta(hours=8) and b[0] < a[1] + timedelta(hours=8)


def de_xuat(tuan, danh_muc, lich, hien_tai, nguyen_vong, *, tra_nguyen_vong=ca_dang_ky):
    try:
        from ortools.sat.python import cp_model
    except ImportError as e:
        raise ValueError("Cần cài ortools: python -m pip install ortools") from e
    if tuan.weekday() != 0:
        raise ValueError("Chọn ngày thứ Hai.")
    ngay = [tuan + timedelta(days=i) for i in range(7)]
    cas = {c["MaCa"]: c for c in danh_muc["ca"]}
    vts = [v["MaViTri"] for v in danh_muc["vi_tri"]]
    nvs = [n["MaNV"] for n in danh_muc["nhan_vien"]]
    if len(cas) != 3 or len(vts) != 8:
        raise ValueError("Cần đúng 3 ca và 8 vị trí trực.")
    if not any(tra_nguyen_vong(nguyen_vong, nv, d) is not None for nv in nvs for d in ngay):
        raise ValueError("Tuần này chưa có nguyện vọng đăng ký.")

    co_dinh = {}
    lich_nv = {nv: [] for nv in nvs}
    for x in lich:
        nv, d, c, vt = x["MaNV"], x["Ngay"], x["MaCa"], x["MaViTri"]
        if nv in lich_nv:
            lich_nv[nv].append(x)
        if d in ngay and c in cas and vt in vts:
            key = (d, c, vt)
            if key in co_dinh:
                raise ValueError(f"Lịch đã lưu có nhiều người ở cùng vị trí {vt}, {d:%d/%m}, {c}. Hãy kiểm tra trước.")
            co_dinh[key] = nv

    model = cp_model.CpModel()
    slots = [(d, c, vt) for d in ngay for c in cas for vt in vts]
    khoang = {(d, c): _khoang(d, cas[c]) for d in ngay for c in cas}
    variables = {}
    by_nv = {nv: {} for nv in nvs}
    candidates = {}
    for d, c, vt in slots:
        key = (d, c, vt)
        if key in co_dinh or khoang[d, c][0] <= hien_tai:
            continue
        candidates[key] = []
        for nv in nvs:
            dk = tra_nguyen_vong(nguyen_vong, nv, d)
            if dk is None or str(c) not in dk:
                continue
            if any(x["Ngay"] == d or _xung_dot(khoang[d,c], _khoang(x["Ngay"], x))
                   for x in lich_nv[nv]):
                continue
            if sum(x["Ngay"] in ngay for x in lich_nv[nv]) >= 6:
                continue
            candidates[key].append(nv)
            var = model.NewBoolVar(f"x{len(variables)}")
            variables[key, nv] = var
            by_nv[nv].setdefault((d, c), []).append(var)
        if candidates[key]:
            model.Add(sum(variables[key, nv] for nv in candidates[key]) <= 1)

    fairness = []
    for nv, groups in by_nv.items():
        ca_vars = {}
        for dc, vs in groups.items():
            z = model.NewBoolVar(f"ca_{nv}_{dc}")
            model.Add(sum(vs) == z)
            ca_vars[dc] = z
        for d in ngay:
            model.Add(sum(v for (dd, c), v in ca_vars.items() if dd == d) <= 1)
        fixed = sum(x["Ngay"] in ngay for x in lich_nv[nv])
        model.Add(sum(ca_vars.values()) <= max(0, 6-fixed))
        keys = list(ca_vars)
        for i, a in enumerate(keys):
            for b in keys[i+1:]:
                if a[0] != b[0] and _xung_dot(khoang[a], khoang[b]):
                    model.Add(ca_vars[a] + ca_vars[b] <= 1)
        if not ca_vars:
            continue
        # Convex penalty favors spreading work and night shifts.
        total = model.NewIntVar(0, 6, f"total_{nv}")
        model.Add(total == fixed + sum(ca_vars.values()))
        cost = model.NewIntVar(0, 36, f"cost_{nv}")
        model.AddElement(total, [i*i for i in range(7)], cost)
        fairness.append(cost)
        night = lambda c: c["GioKetThuc"] <= c["GioBatDau"]
        fixed_night = sum(x["Ngay"] in ngay and night(x) for x in lich_nv[nv])
        total_night = model.NewIntVar(0, 6, f"night_{nv}")
        model.Add(total_night == fixed_night + sum(v for (d,c),v in ca_vars.items() if night(cas[c])))
        cost_night = model.NewIntVar(0, 36, f"night_cost_{nv}")
        model.AddElement(total_night, [i*i for i in range(7)], cost_night)
        fairness.append(cost_night)

    # A missing assignment always costs more than the entire fairness term.
    model.Maximize((72*len(nvs)+1)*sum(variables.values()) - sum(fairness))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 12
    solver.parameters.num_search_workers = 4
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValueError("Chưa tìm được lịch khả thi. Hãy thử lại.")
    rows = []
    for key in slots:
        d,c,vt = key
        nv = co_dinh.get(key)
        fixed = nv is not None
        if not fixed:
            nv = next((n for n in candidates.get(key, []) if solver.Value(variables[key,n])), None)
        rows.append({"Ngay":d,"MaCa":c,"MaViTri":vt,"MaNV":nv,
                     "DaLuu":fixed,"DaBatDau":khoang[d,c][0] <= hien_tai,
                     "UngVien":candidates.get(key, [])})
    return rows, status == cp_model.OPTIMAL
