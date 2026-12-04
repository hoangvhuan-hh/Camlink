"""2.15.1 — CHỌN TÊN MIỀN THEO GPS CHỖ ĐỨNG (anh Huan 04/12/2026 23:10): "bảo cài tự động mà 100 cái DDNS mò thì sao gọi tự động".
Đi NGƯỢC: điểm đứng có GPS → so với toạ độ của từng tên miền (ghim cùng mã, link bản đồ trong file, hoặc toạ độ ƯỚC TÍNH tra bản đồ
theo tên chỗ lúc nạp file) → trùng chắc thì TỰ LẤY, không chắc thì chỉ đưa ≤ 3 tên miền trong 100 m kèm số mét; chọn rồi thì ra khỏi danh sách chờ.
Dữ liệu: file DDNS THẬT của bên cấp Tân Triều 2 (tools/mau/ddns_tantrieu2.xlsx — 53 dòng, chỉ có mã + tên chỗ, KHÔNG có toạ độ).
Ghim dựng KHÔNG mang mã TT (như dự án không ghép được theo mã) để buộc app phải dùng GPS + tên chỗ."""
import os, sys, json, tempfile, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main", "python"))
import camlink_core as K
import camlink_litemark as L
import camlink_dt as C
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_chontm_"))
ok = 0


def kt(ten, dk, them=""):
    global ok
    if not dk:
        print("✖ TRƯỢT:", ten, them); sys.exit(1)
    ok += 1; print("✓", ten)


def doi(lat, lng, bac=0.0, dong=0.0):
    """Dời một toạ độ bac mét về phía bắc, dong mét về phía đông."""
    return [lat + bac / 111320.0, lng + dong / (111320.0 * math.cos(math.radians(lat)))]


F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mau", "ddns_tantrieu2.xlsx")
dong = L.doc_file_ddns(F, lambda u: None, lambda s: None)
GOC_TD = (10.9500, 107.0500)
# 50 ghim "Điểm 1..50" (KHÔNG có mã TT), mỗi ghim cách nhau 500 m theo hướng đông; ghim k ↔ dòng file k (TT0k) trên thực địa
toa_do = {str(k): doi(*GOC_TD, dong=500 * (k - 1)) for k in range(1, 51)}
da = {"ten": "Cam an ninh Tân Triều 2", "diem": {str(k): {"ten": f"Điểm {k}", "so": 1} for k in range(1, 51)}, "toa_do": toa_do, "da_xong": {}, "ho_so": {}}
da, bc = L.ghep_ddns(da, dong, lambda s: None)
K._ghi_du_an("tt2", da)
C.ghi_cai_dat({"cam_user": "admin", "cam_pw": "HeThong@2026"})
kt("T0: file thật không toạ độ, ghim không mã → không ghép được điểm nào (đúng tình huống phải 'mò')", bc["tu_gan"] == 0 and len(bc["diem_thieu"]) == 50)

# T1 — lúc nạp file: app biết những tên chỗ nào cần tra bản đồ, kèm khung tìm quanh dự án
can = json.loads(K.can_tra_ban_do("tt2"))
kt("T1: cần tra bản đồ đủ 53 tên chỗ, có khung tìm quanh vùng dự án", len(can["ds"]) == 53 and all(x["ten"] for x in can["ds"]) and len(can.get("khung") or []) == 4)

# T2 — kết quả tra bản đồ (giả lập dịch vụ bản đồ của điện thoại): 50 tên chỗ ra toạ độ lệch 30 m so với thực địa, 3 dòng "Tầm cao" không ra
kq = []
for x in can["ds"]:
    ma = x.get("ma", "")
    if ma.startswith("TT") and ma[2:].isdigit() and 1 <= int(ma[2:]) <= 50:
        lat, lng = doi(*toa_do[str(int(ma[2:]))], bac=30)
        kq.append({"i": x["i"], "lat": lat, "lng": lng, "dia_chi": f"gần {x['ten']}"})
bc2 = json.loads(K.luu_toa_do_uoc("tt2", json.dumps(kq)))
kt("T2: lưu toạ độ ước tính 50/53, báo đúng số tra được", bc2.get("tra_duoc") == 50 and bc2.get("tong") == 53)

# T3 — đứng tại ghim 15 (TT15): ra đúng 1 tên miền trong 100 m, TỰ LẤY, có số mét, nguồn 'ước tính theo tên chỗ'
uv = json.loads(K.ung_vien_gps("tt2", "15", *toa_do["15"]))
dom15 = next(d["domain"] for d in dong if d["ma"] == "TT15")
kt("T3: chỉ đưa ≤ 3 tên miền, đều trong 100 m, gần trước", 1 <= len(uv["ds"]) <= 3 and all(0 <= x["kc"] <= 100 for x in uv["ds"])
   and [x["kc"] for x in uv["ds"]] == sorted(x["kc"] for x in uv["ds"]), uv)
kt("T3: tên miền gần nhất là của TT15, cách ~30 m, nguồn ước tính theo tên chỗ", uv["ds"][0]["domain"] == dom15 and 20 <= uv["ds"][0]["kc"] <= 40
   and uv["ds"][0]["nguon"] == "ten_cho", uv["ds"][0])
kt("T3: trùng chắc → TỰ LẤY đúng tên miền TT15", uv["tu_lay"] == uv["ds"][0]["i"])

# T4 — hai tên miền cùng gần (30 m và 50 m) → KHÔNG tự lấy, đưa cả hai để chọn
da = K._doc_du_an("tt2")
i16 = next(i for i, d in enumerate(da["kho_ddns"]) if d["ma"] == "TT16")
da["kho_ddns"][i16]["toa_do_uoc"] = doi(*toa_do["15"], bac=-50)
K._ghi_du_an("tt2", da)
uv = json.loads(K.ung_vien_gps("tt2", "15", *toa_do["15"]))
kt("T4: hai tên miền cùng gần → không tự lấy, đưa đủ 2 cái kèm số mét", uv["tu_lay"] == -1 and len(uv["ds"]) == 2)

# T5 — chọn TT15 cho điểm 15 → tên miền đó RA KHỎI danh sách chờ của điểm kế bên
K.gan_ten_mien("tt2", "15", uv["ds"][0]["i"])
uv = json.loads(K.ung_vien_gps("tt2", "16", *toa_do["15"]))
kt("T5: tên miền đã chọn không còn trong danh sách chờ", all(x["domain"] != dom15 for x in uv["ds"]))

# T6 — đứng xa mọi tên miền (2 km ngoài vùng) → danh sách rỗng, không liệt kê dài
uv = json.loads(K.ung_vien_gps("tt2", "1", *doi(*GOC_TD, bac=2000)))
kt("T6: không có tên miền nào trong 100 m → danh sách rỗng", uv["ds"] == [] and uv["tu_lay"] == -1)

# T7 — CÀI TỰ ĐỘNG: đứng tại ghim 20 (chưa có tên miền) → tu_dong_xet tự lấy tên miền rồi cho cài, không đứng yên vì "chưa có tên miền"
r = json.loads(K.tu_dong_xet(*toa_do["20"]))
dom20 = next(d["domain"] for d in dong if d["ma"] == "TT20")
kt("T7: cài tự động không còn kẹt 'chưa có tên miền' — tự lấy đúng tên miền TT20 và cho cài", r["ok"] and r.get("tu_chon") == dom20
   and K._doc_du_an("tt2")["diem"]["20"].get("domain") == dom20, r)

# T8 — toạ độ ước tính KHÔNG đáng tin (so với ghim đã gán lệch xa) → không tự lấy theo tên chỗ, chỉ đưa để chọn
da = K._doc_du_an("tt2")
for k in range(21, 31):      # gán tay 10 điểm, nhưng toạ độ ước tính của chúng lệch 400 m so với ghim
    i = next(j for j, d in enumerate(da["kho_ddns"]) if d["ma"] == f"TT{k}")
    da["kho_ddns"][i]["toa_do_uoc"] = doi(*toa_do[str(k)], bac=400)
    L.gan_ten_mien(da, str(k), i)
K._ghi_du_an("tt2", da)
dg = json.loads(K.danh_gia_uoc("tt2"))
kt("T8: đo độ lệch toạ độ ước tính so với ghim đã gán, báo không đáng tin khi nhiều dòng lệch > 100 m", dg["mau"] >= 10 and dg["tin_cay"] is False, dg)
uv = json.loads(K.ung_vien_gps("tt2", "40", *doi(*toa_do["40"], bac=30)))
kt("T8: toạ độ ước tính không đáng tin → không tự lấy, vẫn đưa để chọn", uv["tu_lay"] == -1 and len(uv["ds"]) >= 1, uv)

print(f"\n✓ Chọn tên miền theo GPS (file DDNS thật Tân Triều 2): {ok}/{ok} đạt")
