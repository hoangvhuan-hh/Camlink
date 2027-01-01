"""Nối CamLink ↔ LiteMark (litemark.vn): lấy ghim thực tế của công trình, đẩy cảnh báo cam lỗi lên bản đồ LiteMark.

Hợp đồng API (phía LiteMark làm theo đúng tên trường):
  GET  /api/camlink/cong-trinh                 → {"cong_trinh":[{id, ten, dia_chi, so_diem, so_camera, trang_thai, cap_nhat}]}
  GET  /api/camlink/cong-trinh/{id}/diem       → {"id","ten","diem":[{stt, ten, lat, lng, so_camera, so_camera_bs, ghi_chu}]}
  POST /api/camlink/cong-trinh/{id}/canh-bao   ← {"luc","nguon":"camlink","phien_ban","khong_tin_cay","tong":{dat,tong},"diem":[...]}
  Header: Authorization: Bearer <khoá kết nối lấy trong Tài khoản LiteMark>
"""
import json, os, re, time, unicodedata, urllib.request, urllib.error

MAY_CHU = os.environ.get("CAMLINK_LITEMARK", "https://litemark.vn")
GOC = None


def khoi_tao(goc):
    global GOC
    GOC = goc
    os.makedirs(os.path.join(goc, "litemark"), exist_ok=True)


def _f(ten):
    return os.path.join(GOC, "litemark", ten)


def _doc(ten, mac_dinh):
    try:
        with open(_f(ten), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return mac_dinh


def _ghi(ten, du_lieu):
    with open(_f(ten), "w", encoding="utf-8") as fh:
        json.dump(du_lieu, fh, ensure_ascii=False)


def khoa():
    return _doc("khoa.json", {}).get("khoa", "")


def luu_khoa(k):
    k = (k or "").strip()
    # cho phép dán cả link/QR dạng  litemark://camlink?khoa=XYZ  hoặc  https://litemark.vn/camlink?khoa=XYZ
    m = re.search(r"[?&]khoa=([A-Za-z0-9_\-]+)", k)
    if m:
        k = m.group(1)
    _ghi("khoa.json", {"khoa": k, "luc": time.strftime("%d/%m/%Y %H:%M")})
    return k


def xoa_khoa():
    try:
        os.remove(_f("khoa.json"))
    except OSError:
        pass


def _goi(duong, du_lieu=None, cho=15):
    if not khoa():
        raise RuntimeError("Chưa có khoá kết nối LiteMark (lấy trong LiteMark → Tài khoản → Kết nối CamLink)")
    than = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8") if du_lieu is not None else None
    req = urllib.request.Request(MAY_CHU + duong, data=than, method="POST" if than else "GET",
                                 headers={"Authorization": "Bearer " + khoa(), "Content-Type": "application/json",
                                          "User-Agent": "CamLink"})
    try:
        with urllib.request.urlopen(req, timeout=cho) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise RuntimeError("LiteMark từ chối khoá kết nối (sai hoặc đã thu hồi) → tạo khoá mới trong LiteMark rồi dán lại")
        if e.code == 403:
            raise RuntimeError("Tài khoản LiteMark này không có quyền xem công trình đó")
        if e.code == 404:
            raise RuntimeError("LiteMark chưa có API kết nối CamLink (máy chủ chưa cập nhật) hoặc công trình không tồn tại")
        raise RuntimeError(f"LiteMark trả lỗi {e.code}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Không nối được litemark.vn ({getattr(e, 'reason', e)}) — kiểm tra 4G/WiFi")


def ds_cong_trinh():
    """Danh sách công trình tài khoản được xem — người dùng CHỌN để nối, không nhập tay."""
    kq = _goi("/api/camlink/cong-trinh")
    ds = kq.get("cong_trinh", [])
    thu_tu = {"dang_thi_cong": 0, "dang_khao_sat": 1, "da_khoa": 2, "xong": 3}
    ds.sort(key=lambda c: (thu_tu.get(c.get("trang_thai", ""), 9), -(len(c.get("cap_nhat") or ""))))
    _ghi("cong_trinh.json", {"luc": time.time(), "ds": ds})
    return ds


def _chuan(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def goi_y(ten_du_an, so_diem, ds=None):
    """Chấm điểm công trình LiteMark khớp với dự án CamLink (tên + số điểm) để gợi ý lên đầu."""
    ds = ds if ds is not None else _doc("cong_trinh.json", {}).get("ds", [])
    tu_da = set(_chuan(ten_du_an).split())
    out = []
    for c in ds:
        tu_ct = set(_chuan(c.get("ten")).split())
        chung = len(tu_da & tu_ct - {"camera", "cam", "cong", "trinh", "du", "an", "xa", "he", "thong"})
        diem = chung * 2 + (3 if int(c.get("so_diem") or 0) == int(so_diem) else 0)
        out.append((diem, c))
    out.sort(key=lambda x: -x[0])
    return [{"diem_khop": d, **c} for d, c in out]


def lien_ket(ma):
    return _doc(f"lk_{ma}.json", {})


def noi(ma, cong_trinh):
    """Gắn dự án CamLink `ma` với công trình LiteMark (dict có id, ten)."""
    lk = {"id": cong_trinh["id"], "ten": cong_trinh.get("ten", ""), "luc_noi": time.strftime("%d/%m/%Y %H:%M")}
    _ghi(f"lk_{ma}.json", lk)
    return lk


def ngat(ma):
    try:
        os.remove(_f(f"lk_{ma}.json"))
    except OSError:
        pass


def link_diem(ma, stt, da=None):
    lk = lien_ket(ma)
    if not lk.get("id"):
        return ""
    lm_stt = (da or {}).get("diem", {}).get(str(stt), {}).get("lm_stt") or stt
    return f"{MAY_CHU}/ct/{lk['id']}/diem/{lm_stt}"


def ghep_ghim(da, ghim):
    """Ghép điểm CamLink ↔ ghim LiteMark THEO VỊ TRÍ (số thứ tự hai bên KHÔNG trùng nhau: LiteMark đánh số lại theo tuyến).
    Ghép 1-1 theo khoảng cách tăng dần (toạ độ Excel của CamLink so với ghim); điểm đã ghép tay (lm_tay) giữ nguyên.
    Trả về {stt_camlink: {"lm_stt", "kc", "chac"}} và danh sách ghi chú."""
    goc = da.get("toa_do_goc") or da.get("toa_do") or {}
    ket, ghi_chu = {}, []
    da_dung = set()
    for stt, d in da["diem"].items():
        if d.get("lm_tay") and str(d["lm_tay"]) in ghim:
            ket[stt] = {"lm_stt": str(d["lm_tay"]), "kc": 0, "chac": True, "tay": True}
            da_dung.add(str(d["lm_tay"]))
    cap = []
    for stt, d in da["diem"].items():
        if stt in ket or stt not in goc:
            continue
        for g_stt, g in ghim.items():
            cap.append((_khoang_cach(goc[stt][0], goc[stt][1], float(g["lat"]), float(g["lng"])), stt, g_stt))
    cap.sort()
    for kc, stt, g_stt in cap:
        if stt in ket or g_stt in da_dung:
            continue
        ket[stt] = {"lm_stt": g_stt, "kc": int(kc), "chac": kc <= 300}
        da_dung.add(g_stt)
    con_lai = [g for g in ghim if g not in da_dung]
    for stt in da["diem"]:
        if stt not in ket:   # không có toạ độ Excel hoặc ghim đã hết: lấy ghim còn trống đầu tiên, đánh dấu chưa chắc
            if con_lai:
                ket[stt] = {"lm_stt": con_lai.pop(0), "kc": -1, "chac": False}
            else:
                ghi_chu.append(f"Điểm {stt} ({da['diem'][stt].get('ten', '')}): không còn ghim LiteMark nào để ghép")
    for stt, k in ket.items():
        if k.get("tay"):
            continue
        if not k["chac"]:
            ghi_chu.append(f"Điểm {stt} ({da['diem'][stt].get('ten', '')}) ↔ ghim LiteMark {k['lm_stt']}: "
                           + (f"cách {k['kc']} m — CHƯA CHẮC" if k["kc"] >= 0 else "không có toạ độ Excel — CHƯA CHẮC")
                           + " → mở điểm trong màn giám sát, so ảnh khảo sát LiteMark với hình live rồi bấm 'Sai ghim? chọn lại' nếu cần")
    for g in con_lai:
        ghi_chu.append(f"Ghim LiteMark {g} ({ghim[g].get('ten', '')}) không ghép với điểm CamLink nào")
    return ket, ghi_chu


def _ten_rieng(t):
    """Tên ghim dùng để nhận diện được; tên tự đặt theo số ("Điểm 5") thì không, vì số ghim hay đổi."""
    c = _chuan(t)
    return "" if not c or re.fullmatch(r"(diem|ghim|cam|camera|vi tri)?\s*\d*", c) else c


def so_cam_ghim(g):
    """(số cam, trong đó cam biển số) của một ghim LiteMark. so_camera ĐÃ GỒM cam biển số ("2 cam: 2 cam biển số" → 2 / 2) — không cộng hai số."""
    so, bs = int(g.get("so_camera") or 0), int(g.get("so_camera_bs") or 0)
    return max(so, bs), bs


def sua_dem_trung(da, st, g, thay):
    """2.33.2 — bản cũ lưu số cam = tổng + biển số. Chỉ sửa đúng dấu vết đó (số đang lưu nằm giữa số đúng và số cộng trùng), không hạ dưới số cam đang thật sự thấy (`thay`).
    Số người dùng sửa tay ở ngoài khoảng đó giữ nguyên. Trả True nếu đã sửa."""
    d = da["diem"][st]
    so, bs = so_cam_ghim(g)
    cu = int(d.get("so") or 0)
    if not bs or not so or d.get("so_tay") or not so < cu <= int(g.get("so_camera") or 0) + bs:
        return False
    moi = max(so, thay)
    if moi >= cu:
        return False
    d.setdefault("hieu_chinh", []).append({"luc": time.strftime("%d/%m/%Y %H:%M"), "ly_do": "LiteMark: số cam đã gồm cam biển số, bản cũ cộng hai lần", "cu": cu, "moi": moi})
    d["so"], d["bs"], d["lm_so"] = moi, bs, so
    if d.get("so_thuc"):
        d["so_thuc"] = moi
    return True


def dong_bo_an_toan(da, ds, thay=None):
    """2.32.2 — dự án nhận từ LiteMark: cập nhật tên, vị trí, số ghim cho từng điểm. Sửa thẳng vào da, trả báo cáo.
    KHÔNG ghép theo số ghim (LiteMark đánh số lại là trật). Thứ tự tin: mã cố định của ghim → mã TT → tên → chỗ cũ ≤ 30 m. Mỗi ghim một điểm.
    Không đụng tên miền, user/pass, hồ sơ cài. Không xoá điểm nào. Ghép được dưới một nửa số điểm → coi như sai công trình, không đổi gì."""
    ds = [g for g in ds if g.get("stt") is not None and g.get("lat") and g.get("lng")]
    if not ds:
        raise RuntimeError("LiteMark trả về danh sách ghim rỗng → giữ nguyên dữ liệu trên máy")
    dm, cu = da["diem"], {s: (da.get("toa_do_goc") or {}).get(s) or (da.get("toa_do") or {}).get(s) for s in da["diem"]}
    vt = lambda g: [float(g["lat"]), float(g["lng"])]
    xa = lambda s, g: _khoang_cach(cu[s][0], cu[s][1], *vt(g)) if cu.get(s) else 1e9
    ghep, dung = {}, set()

    def lay(s, i):
        ghep[s] = i
        dung.add(i)
    def theo(khoa_d, khoa_g):
        gom = {}
        for i, g in enumerate(ds):
            if i not in dung and khoa_g(g):
                gom.setdefault(khoa_g(g), []).append(i)
        diem = {}
        for s, d in dm.items():
            if s not in ghep and khoa_d(d):
                diem.setdefault(khoa_d(d), []).append(s)
        for k, ss in diem.items():
            ii = gom.get(k, [])
            if len(ss) == 1 and len(ii) == 1:
                lay(ss[0], ii[0])
            elif ii:      # trùng mã / trùng tên: lấy cái đúng chỗ cũ, không có thì để đó báo lại
                for m, s, i in sorted((xa(s, ds[i]), s, i) for s in ss for i in ii):
                    if m <= 30 and s not in ghep and i not in dung:
                        lay(s, i)
    theo(lambda d: str(d.get("lm_id") or ""), lambda g: str(g.get("id") or ""))
    theo(lambda d: _ma_vt(d.get("ten")) or _ma_vt(d.get("lm_ten")), lambda g: _ma_vt(g.get("ten")))
    theo(lambda d: _ten_rieng(d.get("ten")), lambda g: _ten_rieng(g.get("ten")))
    for m, s, i in sorted((xa(s, g), s, i) for s in dm if s not in ghep for i, g in enumerate(ds) if i not in dung):
        a, b = _ma_vt(dm[s].get("ten")), _ma_vt(ds[i].get("ten"))
        if m <= 30 and s not in ghep and i not in dung and not (a and b and a != b):
            lay(s, i)
    if len(ghep) * 2 < min(len(dm), len(ds)) or not ghep:
        raise RuntimeError(f"Danh sách ghim LiteMark chỉ khớp {len(ghep)}/{len(dm)} điểm → có vẻ nhầm công trình, giữ nguyên dữ liệu trên máy")
    bc = {"giam_cam": [], "khop": len(ghep), "doi_ten": [], "doi_vi_tri": [], "them": [], "khong_thay": [], "nghi": [], "doi": False}
    truoc = json.dumps([da.get("toa_do"), dm], sort_keys=True, ensure_ascii=False)
    for s, d in dm.items():      # 2.33.3: điểm không còn trên LiteMark → giữ dữ liệu nhưng không tính vào tiến độ
        if s not in ghep and (d.get("lm_stt") or d.get("lm_mat")):
            d["lm_mat"] = True
    for s, i in ghep.items():
        g, d = ds[i], dm[s]
        d.pop("lm_mat", None)
        d["lm_hien"] = so_cam_ghim(g)[0]      # số cam hồ sơ LiteMark hiện tại, kể cả 0 (chưa ghi)
        ten = str(g.get("ten") or "").strip()
        if ten and ten != d.get("ten"):
            bc["doi_ten"].append(f"{d.get('ten', '')} → {ten}")
            d["ten"] = ten
        hien = (da.get("toa_do") or {}).get(s)
        if hien and _khoang_cach(hien[0], hien[1], *vt(g)) > 5:
            bc["doi_vi_tri"].append(f"{d['ten']}: dời {int(_khoang_cach(hien[0], hien[1], *vt(g)))} m")
        da.setdefault("toa_do", {})[s] = vt(g)
        da.setdefault("toa_do_goc", {})[s] = vt(g)
        d["lm_stt"] = d["lm_tay"] = d["so_lm"] = str(g["stt"])
        d["lm_chac"], d["lm_kc"], d["lm_ten"], d["lm_anh"] = True, 0, g.get("ten") or "", g.get("anh_dai_dien", d.get("lm_anh", ""))
        if g.get("id"):
            d["lm_id"] = str(g["id"])
        if sua_dem_trung(da, s, g, int((thay or {}).get(s) or 0)):
            bc["giam_cam"].append(s)
        so, _ = so_cam_ghim(g)      # 2.33.1: tổng cam dự án theo LiteMark hiện tại
        if int(d.get("lm_so") or 0) == int(g.get("so_camera") or 0) + int(g.get("so_camera_bs") or 0) and so > 0:
            d["lm_so"] = so      # mốc LiteMark lần trước cũng bị cộng trùng → đưa về đúng, không coi là LiteMark vừa đổi số
        if so > 0 and so != int(d.get("lm_so") or 0):      # chỉ khi LiteMark ĐỔI số: số người dùng chốt tay / đếm thực tế trong app thì giữ
            d["lm_so"] = so
            d["so"] = max(so, int(d.get("so_thuc") or 0))
    co_mien = {str(d.get("domain") or "").lower() for d in dm.values()} - {""}
    so = max([int(k) for k in dm if str(k).isdigit()] or [0])
    for i, g in enumerate(ds):
        if i in dung:
            continue
        so += 1
        cam, bs = so_cam_ghim(g)
        mien = str(g.get("tm_domain") or "").lower()
        dm[str(so)] = {"ten": g.get("ten") or f"Điểm {g['stt']}", "domain": "" if mien in co_mien else mien, "u": "", "p": "", "so": cam, "bs": bs, "map": "", "lm_stt": str(g["stt"]), "so_lm": str(g["stt"]),
                       "lm_tay": str(g["stt"]), "lm_chac": True, "lm_ten": g.get("ten", ""), "lm_anh": g.get("anh_dai_dien", ""), "lm_so": cam, "lm_hien": cam, **({"lm_id": str(g["id"])} if g.get("id") else {})}
        da["toa_do"][str(so)] = vt(g)
        da["toa_do_goc"][str(so)] = vt(g)
        bc["them"].append(dm[str(so)]["ten"])
    bc["khong_thay"] = [dm[s].get("ten", s) for s in dm if s not in ghep and str(dm[s].get("lm_stt") or "") and int(s if str(s).isdigit() else 0) <= so - len(bc["them"])]
    for k in da.get("kho_ddns") or []:      # tên miền theo file bên cấp thuộc TT nào mà đang nằm ở điểm TT khác → chỉ báo
        a = _ma_vt(k.get("ma"))
        s = next((s for s, d in dm.items() if k.get("domain") and d.get("domain") == k["domain"]), None)
        if a and s and _ma_vt(dm[s].get("ten")) and _ma_vt(dm[s]["ten"]) != a:
            bc["nghi"].append(f"{k['domain']}: file bên cấp ghi {k.get('ma')}, app đang để ở {dm[s]['ten']} → kiểm lại, app không tự đổi")
    bc["doi"] = json.dumps([da.get("toa_do"), dm], sort_keys=True, ensure_ascii=False) != truoc
    da.setdefault("litemark", {})["ghim"] = {str(g["stt"]): {"ten": g.get("ten", ""), "lat": g["lat"], "lng": g["lng"]} for g in ds}
    return bc


def ke_dong_bo(bc):
    """Báo cáo đồng bộ thành từng dòng cho người đọc."""
    return (([f"Sửa số cam {len(bc['giam_cam'])} điểm: trước đây cộng cam biển số hai lần"] if bc.get("giam_cam") else []) + [f"Đổi tên: {x}" for x in bc["doi_ten"]] + [f"Đổi vị trí: {x}" for x in bc["doi_vi_tri"]] + [f"Thêm điểm mới: {x}" for x in bc["them"]]
            + [f"{x}: không còn trên LiteMark, CamLink vẫn giữ điểm này" for x in bc["khong_thay"]] + [f"Tên miền cần xem: {x}" for x in bc["nghi"]])


def doi_hang_doi(ma, da):
    """Tin "đã cài" đang chờ gửi xếp theo số ghim cũ → xếp lại theo số ghim hiện tại của đúng điểm mang tên miền đó."""
    cho = _doc(f"gan_{ma}.json", {})
    so = {str(d.get("domain") or "").lower(): str(d["lm_stt"]) for d in da["diem"].values() if d.get("domain") and d.get("lm_stt")}
    moi = {so.get(str(v.get("domain") or "").lower(), g): v for g, v in cho.items()}
    if moi != cho:
        _ghi(f"gan_{ma}.json", moi)


def _so_ghim_hien(da, so_cu, ghim):
    """Ghim người dùng đã chốt tay theo số → sau khi LiteMark đánh số lại thì nay mang số mấy. None = không chắc."""
    c = ((da.get("litemark") or {}).get("ghim") or {}).get(str(so_cu))
    if not c:
        return str(so_cu) if str(so_cu) in ghim else None
    gan = [g for g, v in ghim.items() if _khoang_cach(float(c["lat"]), float(c["lng"]), float(v["lat"]), float(v["lng"])) <= 30]
    ten = [g for g, v in ghim.items() if _ten_rieng(c.get("ten")) and _ten_rieng(v.get("ten")) == _ten_rieng(c.get("ten"))]
    for x in ([g for g in gan if g in ten], ten, gan):
        if len(x) == 1:
            return x[0]
        if str(so_cu) in x:
            return str(so_cu)
    return None


def dong_bo_ghim(ma, da, log=print, thay=None):
    """Lấy ghim LiteMark về: ghép theo vị trí, dùng toạ độ ghim làm toạ độ chính; giữ toạ độ Excel ở toa_do_goc để đối chiếu."""
    lk = lien_ket(ma)
    if not lk.get("id"):
        raise RuntimeError("Dự án chưa nối với công trình LiteMark")
    kq = _goi(f"/api/camlink/cong-trinh/{lk['id']}/diem")
    ghim = {str(d.get("stt")): d for d in kq.get("diem", []) if d.get("lat") and d.get("lng")}
    if not ghim:
        raise RuntimeError("Công trình LiteMark chưa có ghim nào")
    if da.get("nguon") == "litemark":
        bc = dong_bo_an_toan(da, list(ghim.values()), thay)
        ghi_chu = ke_dong_bo(bc)
        da["litemark"].update(id=lk["id"], ten=kq.get("ten") or lk.get("ten", ""), luc_dong_bo=time.strftime("%d/%m/%Y %H:%M"), so_ghim=len(ghim), ghi_chu=ghi_chu, bao_cao=bc,
                              bang_ghep=[f"{d.get('ten', '')[:34]} ↔ ghim LM {d.get('lm_stt')}" for d in da["diem"].values()])
        log(f"🔗 LiteMark «{da['litemark']['ten']}»: khớp {bc['khop']}/{len(da['diem'])} điểm" + ("" if ghi_chu else ", không có gì phải đổi"))
        for g in ghi_chu:
            log("   · " + g)
        return da, ghi_chu
    for d in da["diem"].values():      # 2.32.2: ghim chốt tay trước đây nhớ bằng SỐ → đổi sang số hiện tại của đúng ghim đó
        if d.get("lm_tay"):
            n = _so_ghim_hien(da, d["lm_tay"], ghim)
            if n is None:
                d["lm_tay_cu"] = d.pop("lm_tay")
            else:
                d["lm_tay"] = n
    da.setdefault("toa_do_goc", dict(da.get("toa_do", {})))
    ket, ghi_chu = ghep_ghim(da, ghim)
    toa_do = {}
    bang = []
    for stt, d in da["diem"].items():
        k = ket.get(stt)
        if not k:
            if stt in da["toa_do_goc"]:
                toa_do[stt] = da["toa_do_goc"][stt]
            continue
        g = ghim[k["lm_stt"]]
        toa_do[stt] = [float(g["lat"]), float(g["lng"])]
        d["lm_stt"], d["lm_kc"], d["lm_chac"] = k["lm_stt"], k["kc"], k["chac"]
        d["lm_ten"], d["lm_anh"] = g.get("ten", ""), g.get("anh_dai_dien", "")
        so_lm = g.get("so_camera")
        if so_lm not in (None, ""):
            d["lm_so"] = int(so_lm)
            if int(so_lm) != int(d.get("so") or 0):
                ghi_chu.append(f"Điểm {stt} (ghim LM {k['lm_stt']}): LiteMark ghi {so_lm} camera, hồ sơ CamLink {d.get('so')} → đối chiếu khi kiểm")
        bang.append(f"CamLink {stt} «{d.get('ten', '')[:28]}» ↔ ghim LM {k['lm_stt']}" + ("" if k["kc"] <= 0 else f" ({k['kc']} m)") + ("" if k["chac"] else " ⚠ chưa chắc"))
    da["toa_do"] = toa_do
    da["litemark"] = {"id": lk["id"], "ten": kq.get("ten", lk.get("ten", "")), "luc_dong_bo": time.strftime("%d/%m/%Y %H:%M"),
                      "so_ghim": len(ghim), "ghi_chu": ghi_chu, "bang_ghep": bang,
                      "ghim": {g: {"ten": v.get("ten", ""), "lat": v["lat"], "lng": v["lng"]} for g, v in ghim.items()}}
    log(f"🔗 LiteMark «{da['litemark']['ten']}»: {len(ghim)} ghim, ghép theo vị trí {len(ket)} điểm" + (f"; {len(ghi_chu)} ghi chú" if ghi_chu else ""))
    for b in bang:
        log("   · " + b)
    for g in ghi_chu:
        log("   ⚠ " + g)
    return da, ghi_chu


def dat_ghim_tay(ma, da, stt, lm_stt):
    """Người dùng chốt: điểm CamLink `stt` chính là ghim LiteMark `lm_stt` (sau khi so ảnh khảo sát với live)."""
    da["diem"][stt]["lm_tay"] = str(lm_stt)
    return da


def _khoang_cach(a1, o1, a2, o2):
    import math
    r = 6371000.0
    p1, p2 = math.radians(a1), math.radians(a2)
    dp, dl = math.radians(a2 - a1), math.radians(o2 - o1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def goi_canh_bao(ma, kq, phien_ban, log=print, da=None):
    """Đẩy kết quả kiểm lên LiteMark theo SỐ GHIM LITEMARK (đã ghép theo vị trí). Chỉ gửi điểm có vấn đề + danh sách điểm đạt
    để LiteMark xoá cảnh báo cũ; điểm đạt không tô màu (trạng thái hoàn thành của LiteMark đã nói đủ).
    Không gửi được → xếp hàng, lần sau gửi bù (bản mới nhất thắng)."""
    lk = lien_ket(ma)
    if not lk.get("id"):
        return False
    if not int(kq.get("tong_cam") or 0) and not kq.get("diem"):
        # Chưa kiểm được cam nào (0/0, không điểm nào): KHÔNG gửi. Bản trống từng làm LiteMark hiện nhầm "đạt hết"
        # cho công trình chưa lắp cam (Tân Triều 10/11/2026). Không xếp hàng đợi, không đè bản thật đang chờ gửi.
        log("🔗 Chưa kiểm được cam nào — không gửi cảnh báo lên LiteMark")
        return False
    dm = (da or {}).get("diem", {})
    def lm(p):
        if p.get("lm_stt_that"):   # tên miền đổi: báo theo ghim của điểm thật (nhận diện bằng MAC/IP)
            return str(p["lm_stt_that"])
        return str(dm.get(str(p["stt"]), {}).get("lm_stt") or p["stt"])
    def cam_gui(c):
        return {"so": c["so"], "http": c["http"], "muc": c["muc"], "nhan": c.get("nhan", ""),
                "nguyen_nhan": c.get("nguyen_nhan", ""), "viec": c.get("viec", [])[:3]}
    import camlink_tuxa as T
    diem_dat, diem_loi = [], []
    for p in kq.get("diem", []):
        d0 = dm.get(str(p["stt"]), {})
        if not p.get("lm_stt_that"):
            # 27/12: điểm KHÔNG CÒN GHIM trên LiteMark vẫn nhớ số ghim cũ, số đó nay là của ghim khác (TT42 nhớ số 20 = ghim TT32) → không gửi gì thay nó.
            if d0.get("lm_mat"):
                continue
            # Kết quả đo theo tên miền CŨ (điểm vừa được đổi / gỡ tên miền): không còn nói gì về điểm → xoá cảnh báo cũ trên ghim, lượt quét sau báo theo tên miền mới.
            tm_do, tm_nay = str(p.get("domain") or "").lower(), str(d0.get("domain") or "").lower()
            da_chuyen = not tm_nay and "đã chuyển sang điểm" in str(d0.get("dom_nguon") or "")      # tên miền của điểm này người dùng vừa chuyển cho điểm khác
            if da and tm_do and tm_do != tm_nay and (tm_nay or da_chuyen) and not (d0.get("chung") or {}).get("stt"):
                diem_dat.append(lm(p))
                continue
        mp = T.cam_chung(da, p["stt"]) if da else {}      # {số cam: ghim khác đang mang cam đó}
        if not mp:      # điểm thường (mọi cam ở đúng ghim đặt modem): bản tin giữ nguyên như trước
            if p["muc"] == "xanh":
                diem_dat.append(lm(p))
            else:
                diem_loi.append({"stt": lm(p), "stt_camlink": p["stt"], "ten": p["ten"], "domain": p.get("domain", ""), "muc": p["muc"], "tong": p["tong"],
                                 "chua_chac_ghim": not dm.get(str(p["stt"]), {}).get("lm_chac", True), "cam": [cam_gui(c) for c in p["cam"]]})
            continue
        # điểm có cam nằm ở ghim khác (dùng chung modem): tách theo ghim — mỗi ghim chỉ mang cam của mình, mức = mức xấu nhất của các cam đó
        nhom = {}
        for c in p["cam"]:
            nhom.setdefault(mp.get(int(c.get("so") or 0)) or str(p["stt"]), []).append(c)
        nhom.setdefault(str(p["stt"]), [])
        for g, cs in nhom.items():
            so_lm = lm(p) if g == str(p["stt"]) else str(dm.get(g, {}).get("lm_stt") or g)
            if cs:
                muc = max((c["muc"] for c in cs), key=lambda m: {"xanh": 0, "vang": 1, "do": 2}.get(m, 2))
            else:
                muc = p["muc"]      # không đo được cam nào của ghim này (điểm rớt hẳn) → theo mức của cả điểm
            if muc == "xanh":
                diem_dat.append(so_lm)
            else:
                dat_n = sum(1 for c in cs if c["muc"] == "xanh")
                diem_loi.append({"stt": so_lm, "stt_camlink": p["stt"], "ten": dm.get(g, {}).get("ten", p["ten"]), "domain": p.get("domain", ""), "muc": muc,
                                 "tong": f"{dat_n}/{len(cs)} cam đạt" if cs else p["tong"],
                                 "chua_chac_ghim": not dm.get(g, {}).get("lm_chac", True), "cam": [cam_gui(c) for c in cs]})
    # 27/12: điểm người dùng đánh dấu ĐÃ BỎ / DỜI không còn được quét nên không có trong bản tin → cảnh báo cũ nằm lại trên ghim LiteMark mãi.
    # Đưa ghim của nó vào danh sách "xoá cảnh báo cũ" ở MỌI bản tin; không bao giờ báo lỗi cho ghim đó.
    # 27/12 (2.40.2): chỉ ghim CÒN THẬT của điểm đã bỏ; số ghim mà một điểm đang chạy cũng mang thì là của điểm đó (không che lỗi thật của nó).
    song = {str(d.get("lm_stt") or k) for k, d in dm.items() if not d.get("da_bo") and not d.get("lm_mat")}
    bo = {str(d.get("lm_stt") or k) for k, d in dm.items() if d.get("da_bo") and not d.get("lm_mat")} - song
    if bo:
        diem_loi = [x for x in diem_loi if str(x["stt"]) not in bo]
        diem_dat = list(dict.fromkeys([*diem_dat, *sorted(bo)]))
    co_loi = {str(x["stt"]) for x in diem_loi}
    diem_dat = [g for g in dict.fromkeys(diem_dat) if g not in co_loi]      # một ghim không vừa "xoá cảnh báo" vừa "có lỗi"
    than = {"luc": time.strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":" + time.strftime("%z")[-2:], "nguon": "camlink", "phien_ban": phien_ban,
            "khong_tin_cay": kq.get("khong_tin_cay", ""), "tong": {"dat": kq.get("dat", 0), "tong": kq.get("tong_cam", 0)},
            "chi_bao_loi": True, "diem_dat": diem_dat, "diem": diem_loi}
    _ghi(f"cho_{ma}.json", than)   # hàng đợi: luôn ghi bản mới nhất
    return gui_bu(ma, log)


def gui_bu(ma, log=print):
    lk = lien_ket(ma)
    than = _doc(f"cho_{ma}.json", None)
    if not lk.get("id") or not than:
        return False
    try:
        _goi(f"/api/camlink/cong-trinh/{lk['id']}/canh-bao", than)
        os.remove(_f(f"cho_{ma}.json"))
        log(f"🔗 Đã đẩy cảnh báo {than['tong']['dat']}/{than['tong']['tong']} cam lên bản đồ LiteMark «{lk.get('ten', '')}»")
        return True
    except Exception as e:
        log(f"⚠ Chưa đẩy được lên LiteMark ({str(e)[:90]}) — sẽ gửi bù ở lần kiểm sau")
        return False


# ---------------- XÁC MINH VỊ TRÍ THEO SỰ THẬT (hình cam nhìn thấy, chỗ người đứng) — không tin tên miền / Excel ----------------
def _anh_nho(duong):
    """dHash 8x8 của ảnh (so hai ảnh có giống nhau không — chỉ là GỢI Ý, người quyết)."""
    try:
        from PIL import Image
        im = Image.open(duong).convert("L").resize((9, 8))
        px = list(im.getdata())
        bits = [1 if px[r * 9 + c] > px[r * 9 + c + 1] else 0 for r in range(8) for c in range(8)]
        return bits
    except Exception:
        return None


def _giong(a, b):
    if not a or not b:
        return -1
    return int(100 * (1 - sum(x != y for x, y in zip(a, b)) / 64))


def _tai_anh_ghim(url):
    """Tải ảnh khảo sát LiteMark về bộ nhớ đệm (kèm khoá nếu cùng máy chủ)."""
    if not url:
        return ""
    import hashlib
    f = _f("anh_" + hashlib.md5(url.encode()).hexdigest()[:12] + ".jpg")
    if os.path.exists(f):
        return f
    try:
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + khoa(), "User-Agent": "CamLink"} if url.startswith(MAY_CHU) else {"User-Agent": "CamLink"})
        with urllib.request.urlopen(req, timeout=15) as r, open(f, "wb") as fh:
            fh.write(r.read())
        return f
    except Exception:
        return ""


def xac_minh(ma, da, kq_gan_nhat):
    """Với mỗi điểm: ảnh cam vừa chụp + các ghim LiteMark ứng viên (gần nhất trước) kèm ảnh khảo sát và độ giống gợi ý.
    Người nhìn hình quyết định cam thật sự đứng ở ghim nào → dat_ghim_tay."""
    lk = lien_ket(ma)
    if not lk.get("id"):
        raise RuntimeError("Dự án chưa nối LiteMark")
    kq = _goi(f"/api/camlink/cong-trinh/{lk['id']}/diem")
    ghim = {str(d.get("stt")): d for d in kq.get("diem", []) if d.get("lat") and d.get("lng")}
    anh_ghim = {g: _tai_anh_ghim(v.get("anh_dai_dien", "")) for g, v in ghim.items()}
    hash_ghim = {g: _anh_nho(f) for g, f in anh_ghim.items() if f}
    goc = da.get("toa_do_goc") or da.get("toa_do") or {}
    diem_kq = {p["stt"]: p for p in (kq_gan_nhat or {}).get("diem", [])}
    out = []
    for stt, d in da["diem"].items():
        p = diem_kq.get(stt, {})
        anh = next((c["anh"] for c in p.get("cam", []) if c.get("anh") and os.path.exists(c["anh"])), "")
        h = _anh_nho(anh) if anh else None
        uv = []
        for g, v in ghim.items():
            kc = int(_khoang_cach(goc[stt][0], goc[stt][1], float(v["lat"]), float(v["lng"]))) if stt in goc else -1
            uv.append({"lm_stt": g, "ten": v.get("ten", ""), "kc": kc, "anh": anh_ghim.get(g, ""), "giong": _giong(h, hash_ghim.get(g)),
                       "da_ghep_voi": next((s for s, x in da["diem"].items() if x.get("lm_stt") == g and s != stt), "")})
        uv.sort(key=lambda x: (x["kc"] if x["kc"] >= 0 else 10 ** 9))
        out.append({"stt": stt, "ten": d.get("ten", ""), "domain": d.get("domain", ""), "anh": anh, "tong": p.get("tong", ""),
                    "lm_stt": d.get("lm_stt", ""), "lm_chac": d.get("lm_chac", False), "lm_tay": d.get("lm_tay", ""), "ung_vien": uv})
    return out


def dung_tai_day(ma, da, stt, lat, lng):
    """Người đứng tại điểm (GPS điện thoại) → ghim LiteMark gần nhất = sự thật cho điểm này."""
    gh = da.get("litemark", {}).get("ghim", {})
    if not gh:
        raise RuntimeError("Chưa đồng bộ ghim LiteMark")
    g, kc = min(((g, _khoang_cach(lat, lng, float(v["lat"]), float(v["lng"]))) for g, v in gh.items()), key=lambda x: x[1])
    if kc > 150:
        raise RuntimeError(f"Ghim LiteMark gần nhất (ghim {g}) cách chỗ đứng {int(kc)} m — quá xa, không chốt. Đứng sát cột cam rồi bấm lại.")
    da["diem"][str(stt)]["lm_tay"] = str(g)
    da["diem"][str(stt)]["lm_nguon"] = f"GPS tại chỗ {time.strftime('%d/%m %H:%M')} (cách ghim {int(kc)} m)"
    return g, int(kc)


# ---------------- DẤU VẾT ĐIỂM: MAC cam → IP → tên miền (tên miền chỉ là nhãn, người quản lý có thể đổi) ----------------
def cap_nhat_vet(da, kq):
    """Sau mỗi lần kiểm: ghi dấu vết mỗi điểm — MAC/serial các cam (bền nhất), IP công cộng đã thấy (bền vừa), tên miền (nhãn)."""
    vet = da.setdefault("vet", {})
    luc = time.strftime("%Y-%m-%d %H:%M")
    for p in kq.get("diem", []):
        if p.get("gianh"):      # 18/12: đang thấy cam + IP của điểm khác qua tên miền này → không ghi làm dấu vết của điểm
            continue
        v = vet.setdefault(str(p["stt"]), {"mac": [], "ip": [], "domain": []})
        for c in p.get("cam", []):
            k = (c.get("serial") or c.get("mac") or "").upper()
            if k and k not in v["mac"]:
                v["mac"].append(k)
        if p.get("ip") and not any(x["ip"] == p["ip"] for x in v["ip"]):
            v["ip"].append({"ip": p["ip"], "luc": luc})
        v["ip"] = v["ip"][-10:]
        if p.get("domain") and p["domain"] not in v["domain"]:
            v["domain"].append(p["domain"])
        v["luc"] = luc
    return da


def doi_chieu_vet(da, kq, log=print):
    """Trước khi gửi cảnh báo: nhận diện điểm theo MAC trước, IP sau, tên miền cuối.
    Tên miền nay trỏ về cam (MAC) hoặc IP vốn thuộc điểm khác → điểm thật là điểm đó: cảnh báo/ghim theo điểm thật, ghi rõ."""
    vet = da.get("vet", {})
    if not vet:
        return []
    mac_cua = {m: stt for stt, v in vet.items() for m in v.get("mac", [])}
    ip_cua = {}
    for stt, v in vet.items():
        for x in v.get("ip", []):
            ip_cua.setdefault(x["ip"], set()).add(stt)
    doi = []
    for p in kq.get("diem", []):
        stt = str(p["stt"])
        macs = {(c.get("serial") or c.get("mac") or "").upper() for c in p.get("cam", []) if c.get("serial") or c.get("mac")}
        chu = {mac_cua[m] for m in macs if m in mac_cua}
        that, can_cu = None, ""
        if chu and chu != {stt}:
            if len(chu) == 1:
                that, can_cu = chu.pop(), "MAC cam"
            else:
                p.setdefault("canh_bao", []).append(f"Tên miền {p['domain']} đang thấy cam của nhiều điểm ({', '.join(sorted(chu))}) — cam bị dời/gộp, cần xác minh tại chỗ.")
        elif not macs and p.get("ip") and stt not in ip_cua.get(p["ip"], set()) and len(ip_cua.get(p["ip"], set())) == 1:
            that, can_cu = next(iter(ip_cua[p["ip"]])), "IP công cộng (IP nhà mạng có thể đổi — độ tin vừa)"
        if that and that != stt:
            d_that = da["diem"].get(that, {})
            p["diem_that"], p["lm_stt_that"] = that, d_that.get("lm_stt", "")
            p.setdefault("canh_bao", []).insert(0, f"Theo {can_cu}: tên miền {p['domain']} hiện trỏ về thiết bị của ĐIỂM {that} «{d_that.get('ten', '')}» "
                                                   f"(ghim LiteMark {d_that.get('lm_stt', '?')}), không phải điểm {stt} như hồ sơ → cảnh báo và dẫn đường theo điểm {that}. "
                                                   f"Tên miền đã được đổi/đặt lại; hồ sơ nên cập nhật.")
            doi.append((stt, that, can_cu))
            log(f"🔁 {p['domain']}: theo {can_cu} là điểm {that} (hồ sơ ghi điểm {stt}) → báo theo điểm {that}")
    return doi


def thu_canh_bao(ma, da, stt, bat, phien_ban, log=print):
    """Thử đường dây CamLink → LiteMark: tô ĐỎ một điểm (ghi rõ THỬ) để xem LiteMark sáng đúng ghim nào; bat=False → gỡ."""
    lk = lien_ket(ma)
    if not lk.get("id"):
        raise RuntimeError("Dự án chưa nối LiteMark")
    d = da["diem"].get(str(stt), {})
    lm_stt = str(d.get("lm_stt") or stt)
    tat_ca = [str(x.get("lm_stt") or s) for s, x in da["diem"].items()]
    if bat:
        than = {"luc": time.strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":" + time.strftime("%z")[-2:], "nguon": "camlink", "phien_ban": phien_ban,
                "khong_tin_cay": "", "thu": True, "tong": {"dat": len(tat_ca) - 1, "tong": len(tat_ca)}, "chi_bao_loi": True,
                "diem_dat": [g for g in tat_ca if g != lm_stt],
                "diem": [{"stt": lm_stt, "stt_camlink": str(stt), "ten": d.get("ten", ""), "domain": d.get("domain", ""), "muc": "do",
                          "tong": "THỬ KẾT NỐI — không phải lỗi thật",
                          "cam": [{"so": 1, "http": 0, "muc": "do", "nhan": "THỬ", "nguyen_nhan": f"CamLink thử đường dây: điểm CamLink {stt} «{d.get('ten', '')}» ({d.get('domain', '')}) → ghim LiteMark {lm_stt}. Gỡ thử trong CamLink.", "viec": []}]}]}
    else:
        than = {"luc": time.strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":" + time.strftime("%z")[-2:], "nguon": "camlink", "phien_ban": phien_ban,
                "khong_tin_cay": "", "thu": True, "tong": {"dat": len(tat_ca), "tong": len(tat_ca)}, "chi_bao_loi": True, "diem_dat": tat_ca, "diem": []}
    _goi(f"/api/camlink/cong-trinh/{lk['id']}/canh-bao", than)
    log(("🧪 Đã tô THỬ ghim LiteMark " + lm_stt) if bat else "🧪 Đã gỡ thử, LiteMark về trạng thái đạt hết")
    return lm_stt


# =============== DỰ ÁN TẠO TỪ LITEMARK (ghim = vị trí thật) + TÊN MIỀN TỪ FILE BÊN CẤP ===============
def ds_cho_nhan(cac_ma_da_noi):
    """Công trình LiteMark đã bấm 'Chuyển sang CamLink' mà máy này chưa nhận."""
    ds = ds_cong_trinh()
    da_noi = {lien_ket(m).get("id") for m in cac_ma_da_noi}
    return [c for c in ds if c.get("san_sang_camlink") and c.get("id") not in da_noi]


def ma_da_noi_voi(id_ct, cac_ma):
    return next((m for m in cac_ma if lien_ket(m).get("id") == id_ct), None)


def _ma_vt(t):
    m = re.search(r"\b([A-Za-z]{1,4})\s*-?\s*0*(\d{1,3})\b", str(t or ""))
    return (m.group(1).upper() + str(int(m.group(2)))) if m and m.group(1).upper() not in ("CAM", "DIEM", "ĐIEM", "HL") else ""


def so_cam_moi(da, stt, log=print):
    """2.17.5 — trước khi cài một điểm: hỏi LiteMark số cam MỚI NHẤT của đúng ghim đó (ghép theo mã vị trí, không có mã thì theo toạ độ ≤ 30 m;
    LiteMark đánh số lại cũng không lệch). Trả (số cam, ghim) hoặc None nếu không hỏi được / không ghép được."""
    import math
    id_ct = (da.get("litemark") or {}).get("id")
    if not id_ct:
        return None
    try:
        ds = _goi(f"/api/camlink/cong-trinh/{id_ct}/diem", cho=6).get("diem", [])
    except Exception as e:
        log(f"   ⚠ Chưa hỏi được LiteMark số cam mới nhất ({e}) → dùng số đang lưu")
        return None
    g, ma = ghim_moi_cua(da, stt, ds)
    if g is None:
        log(f"   ⚠ Không ghép được điểm {stt} với ghim LiteMark nào (mã «{ma or '—'}») → dùng số cam đang lưu")
        return None
    return so_cam_ghim(g)[0], g


def ghim_moi_cua(da, stt, ds):
    """Ghép điểm CamLink `stt` với ghim LiteMark trong danh sách MỚI NHẤT `ds`: theo mã vị trí (duy nhất), không có thì toạ độ ≤ 30 m (duy nhất).
    Trả (ghim hoặc None, mã)."""
    import math
    d = da["diem"][stt]
    ma = _ma_vt(d.get("lm_ten") or d.get("ten"))
    g = None
    if ma:
        trung = [x for x in ds if _ma_vt(x.get("ten")) == ma]
        g = trung[0] if len(trung) == 1 else None
    td = (da.get("toa_do") or {}).get(stt)
    if g is None and td:
        def kc(x):
            try:
                la, ln = float(x["lat"]), float(x["lng"])
            except (KeyError, TypeError, ValueError):
                return 1e9
            return math.hypot((la - td[0]) * 111320, (ln - td[1]) * 111320 * math.cos(math.radians(td[0])))
        gan = sorted(ds, key=kc)
        if gan and kc(gan[0]) <= 30 and (len(gan) == 1 or kc(gan[1]) > 30):
            g = gan[0]
    return g, ma


def tao_du_an_tu_lm(id_ct, ten_ct, log=print):
    """Dựng dự án CamLink từ ghim LiteMark: số điểm, toạ độ, số cam lấy y nguyên — số điểm hai bên TRÙNG NHAU."""
    kq = _goi(f"/api/camlink/cong-trinh/{id_ct}/diem")
    ten = kq.get("ten") or ten_ct or id_ct
    diem, toa_do = {}, {}
    for g in kq.get("diem", []):
        stt = str(g.get("stt"))
        so, bs = so_cam_ghim(g)
        diem[stt] = {"ten": g.get("ten") or f"Điểm {stt}", "domain": (g.get("tm_domain") or "").lower(), "u": "", "p": "",
                     "so": so, "bs": bs, "map": "", "lm_stt": stt, "lm_chac": True, "lm_tay": stt, "lm_ten": g.get("ten", ""),
                     "lm_anh": g.get("anh_dai_dien", ""), "lm_so": so}
        if g.get("lat") and g.get("lng"):
            toa_do[stt] = [float(g["lat"]), float(g["lng"])]
    if not diem:
        raise RuntimeError("Công trình LiteMark chưa có ghim nào")
    da = {"ten": ten, "nguon": "litemark", "diem": diem, "toa_do": toa_do, "toa_do_goc": dict(toa_do), "da_xong": {}, "ho_so": {},
          "kho_ddns": [],
          "litemark": {"id": id_ct, "ten": ten, "luc_dong_bo": time.strftime("%d/%m/%Y %H:%M"), "so_ghim": len(diem), "ghi_chu": [],
                       "ghim": {s: {"ten": d["ten"], "lat": toa_do[s][0], "lng": toa_do[s][1]} for s, d in diem.items() if s in toa_do}}}
    log(f"🔗 Nhận dự án từ LiteMark «{ten}»: {len(diem)} điểm, {sum(d['so'] for d in diem.values())} cam, "
        f"{len(toa_do)} điểm có toạ độ. Chưa có tên miền — nạp file DDNS của bên cấp để ghép.")
    return da


KC_GAN_TOI_DA = 100   # m — dòng file có toạ độ: chỉ TỰ GÁN khi ≤ 100 m và là dòng DUY NHẤT trong 100 m quanh ghim
KC_CHO_TOI_DA = 150   # m — anh Huan 16/12: ngoài 150 m thì không được lên danh sách chờ để chọn


def toa_do_ten_mien(da, k):
    """Tên miền này thuộc chỗ nào: toạ độ trong file → ghim cùng mã TT → toạ độ tra theo tên chỗ. (None, "") = không biết."""
    if k.get("toa_do"):
        return k["toa_do"], "file"
    ma = _ma_vt(k.get("ma")) or _ma_vt(k.get("ten"))
    if ma:
        cung = [s for s, d in da["diem"].items() if _ma_vt(d.get("ten") or d.get("lm_ten")) == ma]
        if len(cung) == 1 and (da.get("toa_do") or {}).get(cung[0]):
            return da["toa_do"][cung[0]], "cung_ma"
    return (k["toa_do_uoc"], "ten_cho") if k.get("toa_do_uoc") else (None, "")


def dang_chay_noi_khac(k):
    """Tên miền đã có điểm khác chạy (theo DNS, xem camlink_core.soat_ten_mien). Trỏ về đúng modem chỗ đứng thì là của điểm này."""
    return bool(k.get("dang_chay")) and not k["dang_chay"].get("day")


def _so_cam(v):
    """Số cam trong một ô: số nguyên / số thực / chữ số ("2", "2 cam"). Ô chữ khác (địa chỉ…) hoặc trống → None, không làm hỏng việc đọc file."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v) if v == v and 0 <= v < 100 else None
    t = str(v).strip()
    m = re.fullmatch(r"(\d{1,2})(?:[.,]0+)?(?:\s*(?:cam|camera|mắt|con))?", t, re.IGNORECASE)
    return int(m.group(1)) if m else None


def doc_file_ddns(duong_dan, toa_do_tu_link, log=print):
    """Đọc file của bên cấp DDNS: mỗi dòng có tên miền (bắt buộc), user/pass No-IP, tên vị trí, link bản đồ, số cam."""
    import openpyxl
    wb = openpyxl.load_workbook(duong_dan, data_only=True)
    chuan = lambda s: re.sub(r"\s+", " ", str(s or "")).strip().lower()
    for ws in wb.worksheets:
        hang = None
        for r in range(1, min(ws.max_row, 15) + 1):
            cot = {}
            for c in range(1, ws.max_column + 1):   # tiêu đề trùng (vd bảng phụ bên phải cũng có "STT"): lấy cột đứng ĐẦU, không để cột sau đè lên
                if ws.cell(r, c).value is not None:
                    cot.setdefault(chuan(ws.cell(r, c).value), c)
            if any(k.startswith("domain") or k.startswith("tên miền") or k == "ddns" for k in cot):
                hang = r
                break
        if not hang:
            continue

        def tim(*ten):
            for t in ten:
                for k, v in cot.items():
                    if k == t or k.startswith(t):
                        return v
        c_no, c_ten = tim("no", "stt"), tim("tên bản vẽ", "tên", "vị trí")
        c_ma = tim("mã vị trí", "mã điểm", "mã")   # cột mã vị trí (vd TT46) — khoá ghép chắc nhất với tên ghim LiteMark
        c_map = next((c for c in range(1, ws.max_column + 1)
                      if any(re.search(r"goo\.gl|google\.[a-z.]+/maps|maps\.app|^-?\d{1,2}\.\d{3,}\s*,\s*-?\d{2,3}\.\d{3,}", str(ws.cell(x, c).value or "").strip())
                             for x in range(hang + 1, min(ws.max_row, hang + 15) + 1))), None)
        c_cam, c_bs = tim("camera"), tim("camera bs")
        # cột "camera…" có thể chứa chữ (địa chỉ, ghi chú) thay vì số cam → chỉ dùng khi đa số ô là số; còn lại coi như không có
        def la_cot_so(c):
            if not c:
                return None
            v = [ws.cell(x, c).value for x in range(hang + 1, min(ws.max_row, hang + 40) + 1) if ws.cell(x, c).value not in (None, "")]
            return c if (not v or sum(1 for z in v if _so_cam(z) is not None) * 2 >= len(v)) else None
        if c_cam and not la_cot_so(c_cam) and not c_ten:   # cột "Camera" chứa tên chỗ (chữ) → dùng làm tên vị trí
            c_ten = c_cam
        c_cam, c_bs = la_cot_so(c_cam), la_cot_so(c_bs)
        c_dom, c_u, c_p = tim("domain", "tên miền", "ddns"), tim("user"), tim("pw", "pass")
        dong = []
        for rr in range(hang + 1, ws.max_row + 1):
            g = lambda c: ws.cell(rr, c).value if c else None
            dom = str(g(c_dom) or "").strip().lower()
            if "." not in dom:
                continue
            ln = ws.cell(rr, c_map).hyperlink.target if c_map and ws.cell(rr, c_map).hyperlink else str(g(c_map) or "")
            td = None
            m = re.match(r"^\s*(-?\d{1,2}\.\d{3,})\s*,\s*(-?\d{2,3}\.\d{3,})", ln or "")
            if m:
                td = [float(m.group(1)), float(m.group(2))]
            elif ln.startswith("http"):
                try:
                    td = toa_do_tu_link(ln)
                except Exception:
                    td = None
            dong.append({"no": str(g(c_no) or len(dong) + 1).strip(), "ma": str(g(c_ma) or "").strip(), "ten": str(g(c_ten) or "").strip(), "domain": dom,
                         "u": str(g(c_u) or ""), "p": str(g(c_p) or ""), "so": (_so_cam(g(c_cam)) or 0) + (_so_cam(g(c_bs)) or 0),
                         "bs": _so_cam(g(c_bs)) or 0, "map": ln, "toa_do": td, "dung": ""})
        if dong:
            log(f"File tên miền: {len(dong)} dòng, {sum(1 for d in dong if d['toa_do'])} dòng có toạ độ")
            return dong
    raise ValueError("Không thấy cột tên miền (Domain) trong file.")


def ghep_ddns(da, dong, log=print):
    """Ghép dòng file ↔ ghim theo toạ độ. Chỉ tự gán khi CHẮC (≤ 100 m và không có dòng khác cũng trong 100 m quanh ghim đó).
    Phần còn lại vào kho, chốt tại cột lúc cài. Không gán một tên miền cho hai điểm."""
    toa_do = da.get("toa_do", {})
    da_co = {d.get("domain") for d in da["diem"].values() if d.get("domain")}
    for d in dong:   # tên miền đã gắn sẵn (ghi ngược từ LiteMark / lần trước) → đánh dấu đã dùng
        for s, x in da["diem"].items():
            if x.get("domain") and x["domain"] == d["domain"]:
                d["dung"] = s
    gan, trung, chua_chac = [], [], []
    # LỚP 1 — mã vị trí (vd TT24) có ở CẢ tên ghim LiteMark lẫn dòng file → ghép theo mã, kiểm lại bằng toạ độ
    def ma_vt(t):
        m = re.search(r"\b([A-Za-z]{1,4})\s*-?\s*0*(\d{1,3})\b", str(t or ""))
        return (m.group(1).upper() + str(int(m.group(2)))) if m and m.group(1).upper() not in ("CAM", "DIEM", "ĐIEM", "HL") else ""
    ma_ghim = {}
    for st, x in da["diem"].items():
        k = ma_vt(x.get("lm_ten") or x.get("ten"))
        if k:
            ma_ghim.setdefault(k, []).append(st)
    for d in dong:
        if d["dung"]:
            continue
        k = ma_vt(d.get("ma")) or ma_vt(d["ten"]) or ma_vt(d["no"])
        ghim_k = ma_ghim.get(k, []) if k else []
        if len(ghim_k) != 1:
            continue
        st = ghim_k[0]
        x = da["diem"][st]
        if x.get("domain") or d["domain"] in da_co:
            continue
        td = toa_do.get(st)
        kc = int(_khoang_cach(d["toa_do"][0], d["toa_do"][1], td[0], td[1])) if (d["toa_do"] and td) else -1
        if kc > 150:
            chua_chac.append((st, [(d["no"], kc)]))
            d["lech_ma"] = f"cùng mã {k} nhưng cách ghim {kc} m"
            continue
        x.update(domain=d["domain"], u=d["u"], p=d["p"], dom_nguon=f"file dòng {d['no']} «{d['ten']}» — cùng mã {k}" + (f", cách ghim {kc} m" if kc >= 0 else ""))
        if d["so"] and d["so"] != x.get("so"):
            x["so_file"] = d["so"]
        d["dung"] = st
        da_co.add(d["domain"])
        gan.append((st, d["no"], kc))
    # LỚP 2 — còn lại: ghép theo toạ độ
    gan_ghim = {}
    for i, d in enumerate(dong):
        if d["dung"] or not d["toa_do"]:
            continue
        kc = sorted((_khoang_cach(d["toa_do"][0], d["toa_do"][1], v[0], v[1]), s) for s, v in toa_do.items())
        if kc:
            gan_ghim.setdefault(kc[0][1], []).append((kc[0][0], i))
            d["gan_nhat"] = [{"stt": s, "kc": int(m)} for m, s in kc[:3]]
    for s, ds in gan_ghim.items():
        ds.sort()
        if da["diem"][s].get("domain"):
            continue
        sat = [x for x in ds if x[0] <= KC_GAN_TOI_DA]
        if len(sat) == 1:
            m, i = sat[0]
            d = dong[i]
            if d["domain"] in da_co:
                continue
            x = da["diem"][s]
            x.update(domain=d["domain"], u=d["u"], p=d["p"], dom_nguon=f"file dòng {d['no']} «{d['ten']}» (cách ghim {int(m)} m)")
            if d["so"] and d["so"] != x.get("so"):
                x["so_file"] = d["so"]
            d["dung"] = s
            da_co.add(d["domain"])
            gan.append((s, d["no"], int(m)))
        elif len(sat) > 1:
            trung.append((s, [dong[i]["no"] for _, i in sat]))
        else:
            chua_chac.append((s, [(dong[i]["no"], int(m)) for m, i in ds]))
    moi = {d["domain"]: d for d in dong}
    for k in da.get("kho_ddns") or []:      # 2.32.2: nạp file mới không làm mất tên miền đã dán / nhập tay, không làm mất user/pass đã có
        n = moi.get(k.get("domain"))
        if n is None:
            dong.append(k)
        elif n is not k:
            if k.get("u") and not n.get("u"):
                n["u"], n["p"] = k["u"], k.get("p", "")
            for x in ("toa_do_uoc", "dia_chi_uoc", "dang_chay"):
                if k.get(x) and not n.get(x):
                    n[x] = k[x]
    da["kho_ddns"] = dong
    thieu = [s for s, x in da["diem"].items() if not x.get("domain")]
    khong_ghim = [d["no"] for d in dong if not d["dung"] and not d.get("gan_nhat")]
    bc = {"tong_dong": len(dong), "tong_diem": len(da["diem"]), "tu_gan": len(gan), "trung": trung, "chua_chac": chua_chac,
          "diem_thieu": thieu, "dong_khong_toa_do": khong_ghim,
          "chenh_cam": [(s, x["so"], x["so_file"]) for s, x in da["diem"].items() if x.get("so_file")]}
    log(f"Ghép tên miền: tự gán chắc {len(gan)}/{len(da['diem'])} điểm · trùng {len(trung)} · chưa chắc {len(chua_chac)} · "
        f"còn {len(thieu)} điểm chưa có tên miền (chốt tại cột lúc cài)")
    return da, bc


def ung_vien_ten_mien(da, stt):
    """Dòng file CHƯA dùng, gần ghim `stt` nhất trước (kèm khoảng cách); dòng không toạ độ xếp cuối."""
    td = da.get("toa_do", {}).get(str(stt))
    out = []
    for i, d in enumerate(da.get("kho_ddns", [])):
        if d.get("dung") or dang_chay_noi_khac(d):
            continue
        vt = toa_do_ten_mien(da, d)[0]
        kc = int(_khoang_cach(td[0], td[1], vt[0], vt[1])) if td and vt else -1
        if kc < 0 and td and not (d.get("dang_chay") or {}).get("day"):      # không biết tên miền này ở đâu → không đưa lên, muốn chọn thì vào "Xem tất cả"
            continue
        if kc > KC_CHO_TOI_DA and not d.get("lech_ma"):   # dòng có toạ độ mà cách ghim > 100 m: loại, không cho chọn (trừ dòng CÙNG MÃ với ghim nhưng lệch chỗ — giữ để người dùng quyết)
            continue
        out.append({"i": i, "no": d["no"], "ten": d["ten"], "domain": d["domain"], "kc": kc, "so": d.get("so", 0)})
    out.sort(key=lambda x: (x["kc"] < 0, x["kc"]))
    return out


def gan_ten_mien(da, stt, i, ly_do="chốt tại cột"):
    d = da["kho_ddns"][int(i)]
    if d.get("dung") and d["dung"] != str(stt):
        raise RuntimeError(f"Tên miền {d['domain']} đã gán cho điểm {d['dung']}")
    x = da["diem"][str(stt)]
    cu = x.get("domain")
    if cu:   # trả tên miền cũ về kho
        for k in da["kho_ddns"]:
            if k["domain"] == cu:
                k["dung"] = ""
    x.update(domain=d["domain"], u=d["u"], p=d["p"], dom_nguon=f"{ly_do} {time.strftime('%d/%m %H:%M')}: file dòng {d['no']} «{d['ten']}»")
    d["dung"] = str(stt)
    return d["domain"]


def xep_ten_mien(ma, da, stt):
    """2.40.2 — tên miền của điểm vừa đổi / gỡ, hoặc điểm vừa bỏ / khôi phục: xếp hàng ghi lại dòng "Tên miền" của ghim LiteMark theo hiện trạng.
    Điểm đã bỏ hoặc không còn tên miền → ghi trống. Điểm không còn ghim trên LiteMark → không ghi (số ghim nó nhớ nay là của ghim khác)."""
    d = (da.get("diem") or {}).get(str(stt)) or {}
    if not lien_ket(ma).get("id") or not d.get("lm_stt") or d.get("lm_mat"):
        return False
    dom = "" if d.get("da_bo") else str(d.get("domain") or "")
    hs = ((da.get("ho_so") or {}).get(str(stt)) or {}) if dom else {}
    cho = _doc(f"gan_{ma}.json", {})
    cho[str(d["lm_stt"])] = {"domain": dom, "mac": [c.get("mac", "") for c in hs.get("cam", []) if c.get("mac")], "ip": hs.get("wan", ""), "so_cam_thuc": len(hs.get("cam", [])),
                             "luc": time.strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":" + time.strftime("%z")[-2:], "nguon": "camlink"}
    _ghi(f"gan_{ma}.json", cho)
    return True


def gan_nguoc(ma, da, stt, ho_so, log=print):
    """Sau khi cài: ghi tên miền + MAC + IP về ghim LiteMark (xếp hàng, gửi bù khi có mạng)."""
    lk = lien_ket(ma)
    if not lk.get("id"):
        return False
    x = da["diem"].get(str(stt), {})
    than = {"domain": x.get("domain", ""), "mac": [c.get("mac", "") for c in (ho_so or {}).get("cam", []) if c.get("mac")],
            "ip": (ho_so or {}).get("wan", ""), "so_cam_thuc": len((ho_so or {}).get("cam", [])),
            "luc": time.strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":" + time.strftime("%z")[-2:], "nguon": "camlink"}
    cho = _doc(f"gan_{ma}.json", {})
    cho[str(x.get("lm_stt") or stt)] = than
    _ghi(f"gan_{ma}.json", cho)
    return gui_bu_gan(ma, log)


def gui_bu_gan(ma, log=print):
    lk = lien_ket(ma)
    cho = _doc(f"gan_{ma}.json", {})
    if not lk.get("id") or not cho:
        return False
    con = {}
    for g, than in cho.items():
        try:
            _goi(f"/api/camlink/cong-trinh/{lk['id']}/diem/{g}/gan", than)
            log(f"🔗 Đã ghi tên miền {than['domain']} vào ghim LiteMark {g}")
        except Exception:
            con[g] = than
    _ghi(f"gan_{ma}.json", con)
    return not con
