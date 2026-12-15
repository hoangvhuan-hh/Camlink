# CAM AI — động cơ luật cảnh báo (anh Huan chốt 14/12/2026). Bài thử THUẦN logic, không mạng, không cam thật.
# Tiêu chí "đạt khi" đã chốt:
#   - Mặt tiền đường: dòng người/xe ĐI NGANG liên tục KHÔNG báo; chỉ dừng lâu / đỗ lâu / tụ tập mới báo.   (A3, A4)
#   - Cổng ban đêm: người vào VÙNG cổng mới báo, đi ngoài vùng không báo, ban ngày không báo.              (A5, A6)
#   - Mỗi cam đặt đủ 8 tham số (đối tượng, vùng, giờ, hướng, dai dẳng, chống lặp, độ tin, số lượng).        (A7–A12)
#   - Lưu = áp dụng ngay cho đúng cam; chọn nhiều cam bật theo preset.                                      (A13)
# Model on-device cắm sau: chỉ cần sinh `ds` cho mỗi khung; động cơ KHÔNG đổi. CHƯA thử trên cam thật.
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_ai as A

dat = 0


def kt(ten, dk):
    global dat
    if not dk:
        raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1
    print("✓", ten, flush=True)


def det(idd, obj, x, y, conf=0.9, w=0.12, h=0.25):
    return {"id": idd, "doi_tuong": obj, "x": x, "y": y, "w": w, "h": h, "do_tin": conf}


def chay(dc, khung_list):
    bao = []
    for k in khung_list:
        bao += dc.nhan(k)
    return bao


VUNG_CONG = [[0.4, 0.4], [0.6, 0.4], [0.6, 0.7], [0.4, 0.7]]      # ô vuông giữa khung = cổng

# ---------------- A1/A2 preset theo view
duong = A.preset_theo_view("duong")
kt(f"A1: preset 'Mặt tiền đường' chỉ có dừng lâu / đỗ xe / tụ tập — KHÔNG có 'vào vùng' (đi ngang không báo) — {[l['loai'] for l in duong['luat']]}",
   {l["loai"] for l in duong["luat"]} == {"lang_vang", "do_xe_lau", "tu_tap"})
cong = A.preset_theo_view("cong")
kt(f"A2: preset 'Cổng' có người ngoài giờ, vượt vạch, lảng vảng, đỗ xe, lửa/khói — {[l['loai'] for l in cong['luat']]}",
   {l["loai"] for l in cong["luat"]} == {"nguoi_ngoai_gio", "vuot_vach", "lang_vang", "do_xe_lau", "lua_khoi"})
kt("A2: mỗi luật có đủ 8 tham số", all(all(k in l for k in ("doi_tuong", "vung", "gio", "vach", "dai_dang_giay", "chong_lap_phut", "do_tin", "so_luong")) for l in cong["luat"]))

# ---------------- A3 (ĐẦU BÀI): mặt tiền đường — dòng người + xe ĐI NGANG liên tục → 0 báo
dc = A.DongCo(A.preset_theo_view("duong"))
kh = []
for t in range(60):            # mỗi 2 giây một người mới đi ngang (id khác nhau), xen xe chạy qua
    ds = [det(f"nguoi{t // 2}", "nguoi", 0.1 + (t % 20) * 0.04, 0.6)]
    if t % 5 == 0:
        ds.append(det(f"xe{t // 5}", "xe", 0.2 + (t % 10) * 0.06, 0.8, w=0.2, h=0.15))
    kh.append({"luc": float(t), "gio": 14, "ds": ds})
bao = chay(dc, kh)
kt(f"A3: mặt tiền đường, người/xe đi ngang suốt 60 giây → KHÔNG cảnh báo lần nào — {bao}", bao == [])

# ---------------- A4: cùng view đó — người DỪNG LÂU và xe ĐỖ LÂU → mới báo
dc = A.DongCo(A.preset_theo_view("duong"))
bao = chay(dc, [{"luc": float(t), "gio": 14, "ds": [det("ke_la", "nguoi", 0.5, 0.6)]} for t in range(36)])
kt(f"A4: người đứng lì 36 giây → báo đúng 1 lần 'lảng vảng / dừng lâu' — {[b['loai'] for b in bao]}",
   [b["loai"] for b in bao] == ["lang_vang"])
dc = A.DongCo(A.preset_theo_view("duong"))
bao = chay(dc, [{"luc": float(t), "gio": 14, "ds": [det("xe_do", "xe", 0.5, 0.75, w=0.2, h=0.15)]} for t in range(130)])
kt(f"A4: xe đỗ 130 giây → báo đúng 1 lần 'xe đỗ / dừng lâu' — {[b['loai'] for b in bao]}", [b["loai"] for b in bao] == ["do_xe_lau"])

# ---------------- A5: engine lọc VÙNG + GIỜ sạch (một luật) — đêm, người trong vùng báo, người ngoài vùng không
luat1 = {"luat": [A.luat_tu_loai("nguoi_ngoai_gio", vung=VUNG_CONG)]}
dc = A.DongCo(luat1)
kh = []
for t in range(60):
    ds = [det("khach_bo", "nguoi", 0.05, 0.9)]      # người đi NGOÀI vùng cổng
    if t >= 5:
        ds.append(det("ke_treo", "nguoi", 0.5, 0.6))  # vào TRONG vùng cổng từ giây 5, ở lại
    kh.append({"luc": float(t), "gio": 2, "ds": ds})
bao = chay(dc, kh)
kt(f"A5: đêm, người vào vùng cổng + người đi ngoài vùng → đúng 1 cảnh báo, của kẻ TRONG vùng — {[(b['loai'], b['id']) for b in bao]}",
   len(bao) == 1 and bao[0]["id"] == "ke_treo")

# ---------------- A5b: preset CỔNG đầy đủ, khách vẽ vùng cổng → mọi luật theo vùng; người NGOÀI vùng không bao giờ báo
luat = A.preset_theo_view("cong")
for l in luat["luat"]:
    if l.get("kieu") == "trong_vung":      # vẽ 1 vùng áp cho mọi luật không gian của cam
        l["vung"] = VUNG_CONG
dc = A.DongCo(luat)
bao = chay(dc, kh)
kt(f"A5b: preset cổng + vẽ vùng → KHÔNG cảnh báo nào của người đi ngoài vùng (khach_bo); có cảnh báo cho kẻ trong vùng — {sorted({(b['loai'], b['id']) for b in bao})}",
   bao and all(b["id"] != "khach_bo" for b in bao) and any(b["loai"] == "nguoi_ngoai_gio" and b["id"] == "ke_treo" for b in bao))

# ---------------- A6: cùng vậy nhưng BAN NGÀY (ngoài khung giờ đêm) → 0 báo
dc = A.DongCo(luat1)
bao = chay(dc, [{"luc": float(t), "gio": 14, "ds": [det("ke_treo", "nguoi", 0.5, 0.6)]} for t in range(20)])
kt(f"A6: người trong vùng cổng nhưng ban ngày (luật chỉ đêm 22h–5h) → không báo — {bao}", bao == [])

# ---------------- A7: dai dẳng — vào vùng chỉ 2 giây (<3) rồi ra → 0
l1 = A.luat_tu_loai("nguoi_ngoai_gio", vung=VUNG_CONG)
dc = A.DongCo({"luat": [l1]})
kh = [{"luc": 0.0, "gio": 2, "ds": [det("x", "nguoi", 0.5, 0.6)]},
      {"luc": 1.0, "gio": 2, "ds": [det("x", "nguoi", 0.5, 0.6)]},
      {"luc": 2.0, "gio": 2, "ds": [det("x", "nguoi", 0.05, 0.9)]}]      # đã ra khỏi vùng
kt(f"A7: vào vùng 2 giây (<3) rồi ra → không báo — {chay(dc, kh)}", chay(dc, kh) == [])

# ---------------- A8: độ tin thấp (0.4 < 0.6) → 0
dc = A.DongCo({"luat": [A.luat_tu_loai("nguoi_ngoai_gio", vung=VUNG_CONG)]})
bao = chay(dc, [{"luc": float(t), "gio": 2, "ds": [det("mo", "nguoi", 0.5, 0.6, conf=0.4)]} for t in range(10)])
kt(f"A8: phát hiện độ tin 0.4 < ngưỡng 0.6 → không báo — {bao}", bao == [])

# ---------------- A9: vượt vạch theo hướng
vach = {"a": [0.5, 0.0], "b": [0.5, 1.0], "huong": "ab"}
dc = A.DongCo({"luat": [A.luat_tu_loai("vuot_vach", vach=vach)]})
bao = chay(dc, [{"luc": 0.0, "gio": 12, "ds": [det("t1", "nguoi", 0.3, 0.5)]},
                {"luc": 1.0, "gio": 12, "ds": [det("t1", "nguoi", 0.7, 0.5)]}])      # trái -> phải = a→b
kt(f"A9: đi trái→phải qua vạch, hướng a→b → báo 1 — {[b['loai'] for b in bao]}", [b["loai"] for b in bao] == ["vuot_vach"])
dc = A.DongCo({"luat": [A.luat_tu_loai("vuot_vach", vach=vach)]})
bao = chay(dc, [{"luc": 0.0, "gio": 12, "ds": [det("t2", "nguoi", 0.7, 0.5)]},
                {"luc": 1.0, "gio": 12, "ds": [det("t2", "nguoi", 0.3, 0.5)]}])      # phải -> trái, ngược hướng
kt(f"A9: đi phải→trái (ngược hướng a→b) → không báo — {bao}", bao == [])
dc = A.DongCo({"luat": [A.luat_tu_loai("vuot_vach", vach={"a": [0.5, 0.0], "b": [0.5, 1.0], "huong": "ba"})]})
bao = chay(dc, [{"luc": 0.0, "gio": 12, "ds": [det("t3", "nguoi", 0.7, 0.5)]},
                {"luc": 1.0, "gio": 12, "ds": [det("t3", "nguoi", 0.3, 0.5)]}])
kt(f"A9: hướng b→a + đi phải→trái → báo 1 — {[b['loai'] for b in bao]}", [b["loai"] for b in bao] == ["vuot_vach"])

# ---------------- A10: tụ tập — < K không báo, ≥ K báo
dc = A.DongCo({"luat": [A.luat_tu_loai("tu_tap", vung=None, so_luong=3, dai_dang_giay=5)]})
bao = chay(dc, [{"luc": float(t), "gio": 12, "ds": [det("a", "nguoi", 0.3, 0.6), det("b", "nguoi", 0.5, 0.6)]} for t in range(10)])
kt(f"A10: 2 người (< ngưỡng 3) → không báo — {bao}", bao == [])
dc = A.DongCo({"luat": [A.luat_tu_loai("tu_tap", vung=None, so_luong=3, dai_dang_giay=5)]})
bao = chay(dc, [{"luc": float(t), "gio": 12, "ds": [det("a", "nguoi", 0.3, 0.6), det("b", "nguoi", 0.5, 0.6), det("c", "nguoi", 0.6, 0.6)]} for t in range(10)])
kt(f"A10: 3 người ở ≥5 giây → báo 'tụ tập' đúng 1 lần — {[b['loai'] for b in bao]}", [b["loai"] for b in bao] == ["tu_tap"])

# ---------------- A11: lửa/khói (xuất hiện, không cần vùng)
dc = A.DongCo({"luat": [A.luat_tu_loai("lua_khoi")]})
bao = chay(dc, [{"luc": float(t), "gio": 3, "ds": [det("k", "khoi", 0.5, 0.5, w=0.3, h=0.3)]} for t in range(8)])
kt(f"A11: khói xuất hiện ≥3 giây → báo 'lửa/khói' — {[b['loai'] for b in bao]}", [b["loai"] for b in bao] == ["lua_khoi"])

# ---------------- A12: chống báo lặp đúng N phút
dc = A.DongCo({"luat": [A.luat_tu_loai("lang_vang", vung=None, dai_dang_giay=3, chong_lap_phut=5)]})
bao = chay(dc, [{"luc": float(t), "gio": 12, "ds": [det("li", "nguoi", 0.5, 0.6)]} for t in range(200)])      # đứng lì > 3 phút
kt(f"A12: người đứng lì 200 giây, chống lặp 5 phút → đúng 1 báo (chưa tới mốc lặp) — {len(bao)}", len(bao) == 1)
dc = A.DongCo({"luat": [A.luat_tu_loai("lang_vang", vung=None, dai_dang_giay=3, chong_lap_phut=5)]})
bao = chay(dc, [{"luc": float(t), "gio": 12, "ds": [det("li", "nguoi", 0.5, 0.6)]} for t in range(400)])      # > 6 phút
kt(f"A12: đứng lì 400 giây (>6 phút) → báo lại lần 2 sau mốc 5 phút — {len(bao)}", len(bao) == 2)

# ---------------- A13: lưu = áp dụng (core, dự án tạm)
import camlink_core as K
g = tempfile.mkdtemp(prefix="camlink_ai_")
K.khoi_tao(g)
os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
K._ghi_du_an("d1", {"ten": "Dự án 1", "diem": {"1": {"ten": "Cổng", "so": 2}, "2": {"ten": "Sân", "so": 1}}})
kt("A13: chưa bật thì cam chưa có luật AI", K.ai_doc("d1", "1", 1) is None)
K.ai_luu("d1", "1", 1, K.ai_preset("cong"))
doc = K.ai_doc("d1", "1", 1)
kt(f"A13: lưu preset 'cổng' cho cam 1 điểm 1 → đọc lại đúng view + luật — {doc and doc.get('view')}",
   doc and doc.get("view") == "cong" and len(doc["luat"]) == 5)
kt("A13: cam khác (cam 2) không bị ảnh hưởng", K.ai_doc("d1", "1", 2) is None)
n = K.ai_bat_nhieu("d1", [("1", 2), ("2", 1)], "duong")
kt(f"A13: chọn nhiều cam bật 1 lượt theo view 'đường' → {n} cam, đọc lại đúng", n == 2 and K.ai_doc("d1", "2", 1)["view"] == "duong")
kt("A13: danh sách cam đã bật AI đủ 3 cam", set(K.ai_ds_bat("d1")) == {"1:1", "1:2", "2:1"})
K.ai_luu("d1", "1", 1, None)
kt("A13: lưu None = tắt AI cam đó, các cam khác còn", K.ai_doc("d1", "1", 1) is None and set(K.ai_ds_bat("d1")) == {"1:2", "2:1"})

# ---------------- B: kênh cảnh báo (đẩy Zalo / SMS / app) — anh Huan bổ sung 14/12
kt(f"B1: thư viện kênh có app, Zalo, SMS, Telegram — {[k['ma'] for k in A.kenh_thu_vien()]}",
   {k["ma"] for k in A.kenh_thu_vien()} == {"app", "zalo", "sms", "telegram"})
kt("B2: dự án chưa cấu hình kênh → mặc định Thông báo trong app (miễn phí), đang bật",
   K.ai_kenh_doc("d1") == [{"loai": "app", "bat": True}])
kt(f"B3: soạn nội dung cảnh báo có loại sự kiện + cam + điểm + giờ — {A.soan_tin({'ten': 'Người vào vùng cấm', 'luc': 0}, 'Cam 1', 'Cổng')}",
   "Người vào vùng cấm" in A.soan_tin({"ten": "Người vào vùng cấm", "luc": 0}, "Cam 1", "Cổng") and "Cam 1" in A.soan_tin({"ten": "x", "luc": 0}, "Cam 1"))
K.ai_kenh_luu("d1", [{"loai": "app", "bat": True}, {"loai": "zalo", "dia_chi": "0909000111", "bat": True}, {"loai": "sms", "dia_chi": "0909000111", "bat": False}])
kenh = K.ai_kenh_doc("d1")
kt(f"B4: liên kết Zalo (số ĐT) → lưu-đọc đúng, app vẫn bật, SMS tắt — {kenh}",
   len(kenh) == 3 and kenh[1]["loai"] == "zalo" and kenh[1]["dia_chi"] == "0909000111")
nhan = K.ai_dinh_tuyen("d1", {"loai": "nguoi_ngoai_gio", "luc": 0})
kt(f"B5: định tuyến 1 cảnh báo → chỉ các kênh đang bật nhận (app + Zalo), SMS tắt không nhận — {[k['loai'] for k in nhan]}",
   [k["loai"] for k in nhan] == ["app", "zalo"])

# ---------------- B6: nhãn chi phí để khách tự chọn (anh Huan chốt 14/12)
tv = {k["ma"]: k for k in A.kenh_thu_vien()}
kt(f"B6: app + Telegram miễn phí, Zalo + SMS trả phí — {[k['ma'] for k in A.kenh_thu_vien() if not k['mien_phi']]}",
   tv["app"]["mien_phi"] and tv["telegram"]["mien_phi"] and not tv["zalo"]["mien_phi"] and not tv["sms"]["mien_phi"] and set(A.kenh_tra_phi()) == {"zalo", "sms"})
kt("B6: 'Thông báo trong app' KHÔNG đẩy ra ngoài (nằm trong app); Telegram miễn phí nhưng khách phải cài app",
   tv["app"]["ngoai_app"] is False and tv["telegram"]["ngoai_app"] is True and tv["telegram"]["can_cai"] is True)
g2 = tempfile.mkdtemp(prefix="camlink_ai2_")
K.khoi_tao(g2)
os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
K._ghi_du_an("d2", {"ten": "D2", "diem": {"1": {"ten": "P", "so": 1}}})
nhan = K.ai_dinh_tuyen("d2", {"loai": "lua_khoi", "luc": 0})
kt(f"B6: khách KHÔNG chọn kênh ngoài nào → cảnh báo chỉ nằm trong app, không đẩy đi đâu — {[k['loai'] for k in nhan]}",
   [k["loai"] for k in nhan] == ["app"])

# ---------------- C: cổng JSON cho màn hình Kotlin (2.26.0)
import json as _json
vung = "[[0.4,0.4],[0.6,0.4],[0.6,0.7],[0.4,0.7]]"
lc = _json.loads(K.ai_tao_luat("cong", vung, ""))
kt("C1: tạo luật từ view + vùng khách vẽ → mọi luật không gian nhận đúng vùng đó",
   all(l["vung"] == _json.loads(vung) for l in lc["luat"] if l["kieu"] == "trong_vung") and lc["view"] == "cong")
K.ai_luu_json("d2", "1", 3, K.ai_tao_luat("duong", "", ""))
kt("C2: lưu qua cổng JSON → đọc lại đúng view", _json.loads(K.ai_doc_json("d2", "1", 3))["view"] == "duong")
kt("C3: cổng JSON của kênh đọc được thư viện + mặc định app",
   {k["ma"] for k in _json.loads(K.ai_kenh_thu_vien_json())} == {"app", "telegram", "zalo", "sms"}
   and _json.loads(K.ai_kenh_doc_json("d2"))[0]["loai"] in ("app", "zalo"))
K.ai_kenh_luu_json("d2", _json.dumps([{"loai": "app", "bat": True}, {"loai": "telegram", "dia_chi": "@huan", "bat": True}]))
kt("C4: lưu kênh qua cổng JSON (Telegram free) → đọc lại đúng",
   [k["loai"] for k in _json.loads(K.ai_kenh_doc_json("d2"))] == ["app", "telegram"])
va = "{\"a\":[0.5,0],\"b\":[0.5,1],\"huong\":\"ab\"}"
lc2 = _json.loads(K.ai_tao_luat("cong", vung, va))
kt("C5: vẽ thêm vạch → luật vượt vạch nhận đúng vạch + hướng",
   any(l["kieu"] == "vuot_vach" and l["vach"]["huong"] == "ab" for l in lc2["luat"]))

# ---------------- D: giảm báo rác — mô tả preset, lọc đối tượng, khung giờ, độ nhạy, nạp lại (2.26.0 UI)
vs = _json.loads(K.ai_view_json())
kt("D1: mỗi view có dòng mô tả 'sẽ báo gì' (không rỗng) để khách thấy trước khi chọn",
   all(v.get("mo_ta", "").strip() for v in vs) and len(vs) == 4)

tc_bo_xe = _json.dumps({"doi_tuong": ["nguoi"], "gio": "", "do_nhay": "vua"})
lcx = _json.loads(K.ai_tao_luat("cong", "", "", tc_bo_xe))
kt(f"D2: khách bỏ 'xe' → không còn luật nào canh xe — {[l['doi_tuong'] for l in lcx['luat']]}",
   all(l["doi_tuong"] != "xe" for l in lcx["luat"]) and any(l["doi_tuong"] == "nguoi" for l in lcx["luat"]))
kt("D2b: lọc đối tượng KHÔNG đụng tới lửa/khói (luôn giữ để an toàn)",
   any(l["doi_tuong"] == "khoi" for l in lcx["luat"]))

tc_dem = _json.dumps({"doi_tuong": ["nguoi", "xe"], "gio": "dem", "do_nhay": "vua"})
lcd = _json.loads(K.ai_tao_luat("san", "", "", tc_dem))
kt("D3: chọn 'chỉ ban đêm' → mọi luật đều gắn khung giờ đêm (không chạy ban ngày)",
   all(l.get("gio") and l["gio"]["tu"] == "18:00" for l in lcd["luat"]))
tc_ngay = _json.dumps({"doi_tuong": ["nguoi", "xe"], "gio": "", "do_nhay": "vua"})
lcn = _json.loads(K.ai_tao_luat("san", "", "", tc_ngay))
kt("D3b: để 'cả ngày' → không ép khung giờ (giữ mặc định của từng luật)",
   any(l.get("gio") is None for l in lcn["luat"]))

base = {l["loai"]: l.get("dai_dang_giay") for l in _json.loads(K.ai_tao_luat("san", "", "", _json.dumps({"doi_tuong":["nguoi","xe"],"gio":"","do_nhay":"vua"})))["luat"]}
cao = {l["loai"]: l.get("dai_dang_giay") for l in _json.loads(K.ai_tao_luat("san", "", "", _json.dumps({"doi_tuong":["nguoi","xe"],"gio":"","do_nhay":"cao"})))["luat"]}
thap = {l["loai"]: l.get("dai_dang_giay") for l in _json.loads(K.ai_tao_luat("san", "", "", _json.dumps({"doi_tuong":["nguoi","xe"],"gio":"","do_nhay":"thap"})))["luat"]}
k0 = next(l for l in base if base[l])
kt(f"D4: độ nhạy cao báo nhanh hơn, thấp báo chậm hơn (đứng lâu hơn mới báo) — {k0}: cao {cao[k0]} < vừa {base[k0]} < thấp {thap[k0]}",
   cao[k0] < base[k0] < thap[k0])

lc_chon = _json.loads(K.ai_tao_luat("cong", vung, "", _json.dumps({"doi_tuong": ["nguoi"], "gio": "dem", "do_nhay": "cao"})))
kt("D5: luật có kèm 'chon' (lựa chọn của khách) để mở lại màn khôi phục đúng",
   lc_chon.get("chon", {}).get("view") == "cong" and lc_chon["chon"]["gio"] == "dem"
   and lc_chon["chon"]["do_nhay"] == "cao" and lc_chon["chon"]["doi_tuong"] == ["nguoi"]
   and lc_chon["chon"].get("vung") == _json.loads(vung))
K.ai_luu_json("d2", "9", 1, _json.dumps(lc_chon))
lc_lai = _json.loads(K.ai_doc_json("d2", "9", 1))
kt("D5b: lưu rồi đọc lại → 'chon' còn nguyên (nạp lại form đúng ý khách)",
   lc_lai["chon"]["view"] == "cong" and lc_lai["chon"]["gio"] == "dem" and lc_lai["chon"]["doi_tuong"] == ["nguoi"])

# ---------------- E: nối model → cảnh báo (2.27.0) — A1 bộ chuyển
bbox = [
    {"lop": "person", "do_tin": 0.9, "x1": 100, "y1": 100, "x2": 200, "y2": 300},
    {"lop": "car", "do_tin": 0.8, "x1": 0, "y1": 0, "x2": 640, "y2": 480},
    {"lop": "dog", "do_tin": 0.7, "x1": 300, "y1": 300, "x2": 360, "y2": 400},
    {"lop": "chair", "do_tin": 0.95, "x1": 10, "y1": 10, "x2": 50, "y2": 50},
]
ds = K.ai_tu_model_py(bbox, 640, 480) if hasattr(K, "ai_tu_model_py") else __import__("camlink_ai").tu_model(bbox, 640, 480)
kt(f"E1: model→ds chỉ giữ người/xe/động vật (bỏ ghế); tâm ĐÁY chuẩn hoá đúng — {[d['doi_tuong'] for d in ds]}",
   [d["doi_tuong"] for d in ds] == ["nguoi", "xe", "dong_vat"]
   and abs(ds[0]["x"] - 150/640) < 1e-6 and abs(ds[0]["y"] - 300/480) < 1e-6
   and abs(ds[0]["w"] - 100/640) < 1e-6 and ds[0]["do_tin"] == 0.9)
kt("E1b: xe gộp từ nhiều lớp (car/truck/bus/motorcycle/bicycle)",
   all(__import__("camlink_ai").tu_model([{"lop": l, "do_tin": 0.8, "x1": 0, "y1": 0, "x2": 10, "y2": 10}], 100, 100)[0]["doi_tuong"] == "xe"
       for l in ("car", "truck", "bus", "motorcycle", "bicycle")))

# E: A2 — xử lý khung, giữ state per-cam, lọc + chống lặp (dùng dự án d2)
luat1 = {"view": "test", "luat": [{"loai": "lang_vang", "ten": "Lảng vảng", "kieu": "trong_vung",
         "doi_tuong": "nguoi", "bat": True, "vung": None, "gio": None,
         "dai_dang_giay": 3, "chong_lap_phut": 5, "do_tin": 0.5, "so_luong": 1, "min_area": 0.0}]}
K.ai_luu("d2", "1", 7, luat1)
def _nguoi(x=0.5, y=0.5):
    return [{"id": 1, "doi_tuong": "nguoi", "x": x, "y": y, "w": 0.1, "h": 0.2, "do_tin": 0.9}]
a0 = K.ai_xu_ly_khung("d2", "1", 7, _nguoi(), 0)
a1 = K.ai_xu_ly_khung("d2", "1", 7, _nguoi(), 2)
a2 = K.ai_xu_ly_khung("d2", "1", 7, _nguoi(), 3)
kt(f"E2: người đứng trong vùng đủ lâu (≥3s) mới ra 1 cảnh báo — 0s:{len(a0)} 2s:{len(a1)} 3s:{len(a2)}",
   len(a0) == 0 and len(a1) == 0 and len(a2) == 1 and a2[0]["loai"] == "lang_vang")
a3 = K.ai_xu_ly_khung("d2", "1", 7, _nguoi(), 4)
a4 = K.ai_xu_ly_khung("d2", "1", 7, _nguoi(), 60)
kt(f"E3: chống lặp — đứng tiếp không spam trong 5 phút — 4s:{len(a3)} 60s:{len(a4)}", len(a3) == 0 and len(a4) == 0)

K.ai_luu("d2", "1", 8, luat1)
b0 = K.ai_xu_ly_khung("d2", "1", 8, _nguoi(), 0)
b1 = K.ai_xu_ly_khung("d2", "1", 8, [], 1)
b2 = K.ai_xu_ly_khung("d2", "1", 8, _nguoi(), 2)
b3 = K.ai_xu_ly_khung("d2", "1", 8, _nguoi(), 3)
kt(f"E4: người chỉ lướt qua (biến mất rồi lại) → đồng hồ đứng reset, chưa đủ 3s liên tục → không báo — {len(b0)+len(b1)+len(b2)+len(b3)}",
   b0 == [] and b1 == [] and b2 == [] and b3 == [])
kt("E4b: cam chưa bật AI → xử lý khung trả rỗng (không báo)", K.ai_xu_ly_khung("d2", "9", 99, _nguoi(), 10) == [])

# E: A3 — nhật ký cảnh báo lưu/đọc được, mới nhất lên đầu, cắt bớt
log = K.ai_log_doc("d2")
kt(f"E5: cảnh báo E2 đã vào nhật ký dự án (đọc lại thấy, có cam + loại + giờ) — {len(log)} mục",
   any(x["cam"] == 7 and x["loai"] == "lang_vang" and x["luc"] == 3 for x in log))
import json as _j2
K.ai_luu("d2", "1", 5, luat1)
for t in range(3, 3 + 60 * 6 * 210, 60 * 6):   # nhiều cảnh báo (cách nhau 6 phút để qua chống lặp)
    K.ai_xu_ly_khung("d2", "1", 5, _nguoi(), t)
kt(f"E5b: nhật ký cắt còn tối đa 200 mục (mới nhất đứng đầu) — {len(K.ai_log_doc('d2', 9999))}",
   len(K.ai_log_doc("d2", 9999)) <= 200 and K.ai_log_doc("d2")[0]["luc"] >= K.ai_log_doc("d2")[1]["luc"])
kt("E5c: cổng JSON của nhật ký đọc được cho Kotlin", isinstance(_j2.loads(K.ai_log_doc_json("d2")), list))

# E6: cổng gộp bbox(model)→ds→xử lý khung, một lời gọi cho Kotlin
K.ai_luu("d2", "1", 11, luat1)
bb = [{"lop": "person", "do_tin": 0.9, "x1": 300, "y1": 200, "x2": 340, "y2": 440}]  # người giữa khung 640x480
import json as _j3
r0 = _j3.loads(K.ai_khung_tu_model_json("d2", "1", 11, _j3.dumps(bb), 640, 480, 0))
r1 = _j3.loads(K.ai_khung_tu_model_json("d2", "1", 11, _j3.dumps(bb), 640, 480, 5))
kt(f"E6: bbox model → (tu_model + xử lý khung) một lời gọi; đứng đủ lâu mới báo — 0s:{len(r0)} 5s:{len(r1)}",
   r0 == [] and len(r1) == 1 and r1[0]["loai"] == "lang_vang")
kt("E6b: khung không có đối tượng nào thuộc người/xe/động vật → không báo",
   K.ai_khung_tu_model_json("d2", "1", 11, _j3.dumps([{"lop": "chair", "do_tin": 0.9, "x1": 0, "y1": 0, "x2": 9, "y2": 9}]), 640, 480, 20) == "[]")

print(f"\nKẾT QUẢ: {dat} mục đạt — thu_ai · model on-device + gửi thật ZNS/SMS chưa nối (phần server), chưa thử trên cam thật")
