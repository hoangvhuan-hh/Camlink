# CAM AI "NHÌN THẤY ĐƯỢC" (2.29.0) — anh Huan chốt 15/12/2026. Thuần logic, không mạng, không cam thật.
# Đạt khi (đã chốt): viền vùng khớp hình · xe đỗ đủ 120 giây báo đúng 1 lần · xe đi ngang 10 phút không báo lần nào.
#   T1–T5: bám từng đối tượng bằng mã riêng (dòng xe khác nhau ≠ một xe đỗ; hụt vài khung vẫn đếm tiếp)
#   V1–V6: dữ liệu để vẽ lên video (vùng, khung, đồng hồ, màu, câu trạng thái)
#   L1–L3: ảnh kèm cảnh báo + không hứa thứ model không nhận được
# Dòng xe là MÔ PHỎNG (tốc độ, hụt 20%, rung khung), chưa phải số đo từ cam TT05.
import json, os, random, sys, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_ai as A
import camlink_core as K
dat = 0
def kt(ten, dk):
    global dat
    if not dk: raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1; print("✓", ten, flush=True)

g = tempfile.mkdtemp(prefix="camlink_ainhin_"); K.khoi_tao(g); os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
K._ghi_du_an("d", {"ten": "D", "diem": {"1": {"ten": "TT05", "so": 1}}})
W, H = 640, 360
VUNG = [[0.5, 0.0], [1, 0.0], [1, 1], [0.5, 1]]
so = [0]
def moi(view="duong", vung=VUNG, **tc):
    so[0] += 1
    K.ai_luu("d", "1", so[0], A.tao_luat(view, vung, None, {"doi_tuong": ["nguoi", "xe"], **tc})); return so[0]
def hop(x, y, w=0.12, h=0.14, lop="car", tin=0.8):           # x,y = tâm đáy chuẩn hoá
    return {"lop": lop, "do_tin": tin, "x1": (x - w / 2) * W, "x2": (x + w / 2) * W, "y1": (y - h) * H, "y2": y * H}
T0 = 1_000_000.0
def khung(cam, bb, t): return json.loads(K.ai_khung_ve_json("d", "1", cam, json.dumps(bb), W, H, T0 + t))
def rung(b, r, bien=0.06):
    w, h = b["x2"] - b["x1"], b["y2"] - b["y1"]
    return {**b, **{k: b[k] + r.uniform(-bien, bien) * (w if k[0] == "x" else h) for k in ("x1", "x2", "y1", "y2")}}

class Dong:
    """Dòng xe/người chạy ngang khung: mỗi đối tượng tốc độ riêng, vào ngẫu nhiên; model hụt 20%."""
    def __init__(s, hat, mat_do): s.r = random.Random(hat); s.ds = []; s.md = mat_do; s.t = 0.0
    def toi(s, t):
        dt = t - s.t; s.t = t
        if s.r.random() < s.md * dt:
            l = s.r.choice(["car", "motorcycle", "motorcycle", "truck", "person"]); c = s.r.choice([1, -1])
            v = s.r.uniform(0.04, 0.08) if l == "person" else s.r.uniform(0.10, 0.45)
            s.ds.append([l, -0.1 if c > 0 else 1.1, s.r.choice([0.45, 0.6, 0.75]), c * v])
        for d in s.ds: d[1] += d[3] * dt
        s.ds = [d for d in s.ds if -0.2 < d[1] < 1.2]
        co = {"car": (.14, .16), "truck": (.2, .24), "motorcycle": (.06, .12), "person": (.035, .13)}
        return [rung(hop(d[1], d[2], *co[d[0]], lop=d[0]), s.r) for d in s.ds if 0 < d[1] < 1 and s.r.random() > 0.2]

# ---- T: bám đối tượng
tong = []
for hat in range(12):
    for buoc in (0.1, 0.5, 1.0) if hat < 4 else (0.5, 1.0):      # 2.29.1: 10 lần/giây cũng phải đúng
        c = moi(); d = Dong(hat, 0.8)
        for i in range(int(600 / buoc)): tong += [(hat, buoc, round(i * buoc), x["ten"]) for x in khung(c, d.toi(i * buoc), i * buoc)["canh_bao"] if x["loai"] != "tu_tap"]
kt(f"T1: đường đông, xe + người đi ngang 10 phút × 28 lượt → KHÔNG báo đỗ lâu / lảng vảng lần nào — {tong[:4]}", tong == [])
c = moi(); bao = []
for i in range(160): bao += khung(c, [hop(0.55 + (i * 0.073) % 0.3, 0.8)], i)["canh_bao"]
kt(f"T1b: mỗi giây một xe KHÁC ở chỗ khác trong vùng suốt 160 giây (lỗi 2.28.1 báo 'xe đỗ lâu') → không báo — {bao}", bao == [])
c = moi(); bao = []
for i in range(0, 200):
    bao += [(i, x["ten"]) for x in khung(c, [] if i % 20 in (7, 8, 9) else [hop(0.75, 0.8)], i)["canh_bao"]]
kt(f"T2: một xe đỗ thật, model hụt 3 khung liền mỗi 20 giây → vẫn báo, đúng 1 lần, ở giây 118–125 — {bao}", len(bao) == 1 and 118 <= bao[0][0] <= 125)
kq = []
for hat in range(12):
    c = moi(); d = Dong(100 + hat, 0.5); r = random.Random(hat); b = []
    for i in range(240):
        kh = d.toi(i) + ([rung(hop(0.78, 0.95), r)] if r.random() > 0.2 else [])
        b += [i for x in khung(c, kh, i)["canh_bao"] if x["loai"] == "do_xe_lau"]
    kq.append(b)
kt(f"T3: xe đỗ thật GIỮA dòng xe chạy, hụt 20% (12 lượt) → lượt nào cũng báo đúng 1 lần, ở giây 118–130 — {kq}", all(len(b) == 1 and 118 <= b[0] <= 130 for b in kq))
c = moi(); bao = []
for i in range(300): bao += khung(c, [hop(0.75, 0.8)] if (i % 80) < 45 else [], i)["canh_bao"]
kq = []
for hat in range(3):
    c = moi(); d = Dong(300 + hat, 0.5); r = random.Random(hat); b = []
    for i in range(1400):
        kh = d.toi(i * .1) + ([rung(hop(0.78, 0.95), r)] if r.random() > 0.2 else [])
        b += [i / 10 for x in khung(c, kh, i * .1)["canh_bao"] if x["loai"] == "do_xe_lau"]
    kq.append(b)
kt(f"T3b: như T3 nhưng quét 10 lần/giây → vẫn đúng 1 lần, ở giây 118–130 — {kq}", all(len(b) == 1 and 118 <= b[0] <= 130 for b in kq))
kt(f"T4: xe dừng đèn đỏ 45 giây rồi đi, hết tốp này tới tốp khác cùng chỗ → không cộng dồn thành 'đỗ lâu' — {bao}", bao == [])
c = moi(); bao = []
for i in range(60): bao += [(i, x["loai"]) for x in khung(c, [hop(0.6 + 0.25 * abs((i % 20) / 10 - 1), 0.8, 0.05, 0.25, "person")], i)["canh_bao"]]
kt(f"T5: một người đi đi lại lại trong vùng → vẫn là MỘT người, báo lảng vảng 1 lần ở ~30 giây — {bao}", len(bao) == 1 and bao[0][1] == "lang_vang" and 29 <= bao[0][0] <= 33)

def bao_tin(tin, lop="person", co=(0.05, 0.25)):
    c = moi(); b = []
    for i in range(45): b += [x["loai"] for x in khung(c, [hop(0.75, 0.8, *co, lop, tin)], i)["canh_bao"]]
    return b
kt(f"T6: người đứng lì, model chỉ chắc 52% nhưng thấy ĐỀU (điện thoại ảo 15/12: có khung mà không bao giờ báo) → vẫn báo — {bao_tin(0.52)}", bao_tin(0.52) == ["lang_vang"])
_do = [0.457, 0.457, 0.477, 0.477, 0.5, 0.523]      # số model THẬT chấm cho một người đứng rõ trong hình (điện thoại ảo 15/12)
c = moi(); bao = []
for i in range(45): bao += [x["loai"] for x in khung(c, [hop(0.75, 0.8, 0.12, 0.44, "person", _do[i % 6])], i)["canh_bao"]]
kt(f"T6b: người đứng lì, độ tin đo thật 46–52% → báo đúng 1 lần — {bao}", bao == ["lang_vang"])
kt(f"T7: model chỉ ngờ ngợ 42% (dễ là vật giống người) → không báo — {bao_tin(0.42)}", bao_tin(0.42) == [])

# ---- V: dữ liệu vẽ
c = moi(); k = khung(c, [], 0)
kt(f"V1: chưa có ai vẫn trả vùng đã vẽ + màu xanh + câu nói đúng thực tế — {k['cau']}", k["vung"] == VUNG and k["muc"] == "xanh" and "Vùng canh đang trống" in k["cau"])
k = khung(c, [hop(0.2, 0.5, lop="motorcycle"), hop(0.75, 0.8)], 1); k = khung(c, [hop(0.4, 0.5, lop="motorcycle"), hop(0.75, 0.8)], 46)
k = None
c = moi()
for i in range(46): k = khung(c, [hop(0.2 + (i % 5) * .05, 0.5, lop="motorcycle"), hop(0.75, 0.8)], i)
oto = k["ds"][0]
kt(f"V2: ô tô đỗ 45 giây trong vùng → vàng, nhãn '45/120 giây'; xe máy NGOÀI vùng → không hiện, không đếm vào câu tóm tắt (anh Huan 15/12: chỉ dồn sức cho vùng cần canh) — {[d['nhan'] for d in k['ds']]} · {k['cau']}",
   len(k["ds"]) == 1 and oto["muc"] == "vang" and "45/120 giây" in oto["nhan"] and k["muc"] == "vang" and "xe máy" not in k["cau"].lower())
kt(f"V3: khung trả toạ độ chuẩn hoá đúng hộp model thấy — {oto['hop']}", all(abs(a - b) < 0.01 for a, b in zip(oto["hop"], [0.69, 0.66, 0.81, 0.8])))
for i in range(46, 125): k = khung(c, [hop(0.75, 0.8)], i)
kt(f"V4: đủ 120 giây → đỏ, và GIỮ đỏ khi xe còn đó (không chớp một khung rồi mất) — {k['muc']} · {k['cau']}", k["muc"] == "do" and k["ds"][0]["muc"] == "do" and "Đã báo" in k["cau"])
for i in range(125, 140): k = khung(c, [], i)
kt(f"V5: xe đi rồi → hết khung, về xanh — {k['ds']}", k["ds"] == [] and k["muc"] == "xanh")
c = moi(vung=None); kt("V6: không vẽ vùng → vung = null (màn hình viền cả khung), cam chưa bật AI → bat = false", khung(c, [], 0)["vung"] is None and khung(999, [], 0)["bat"] is False)
c = moi(doi_tuong=["nguoi"])
for i in range(20): k = khung(c, [hop(0.75, 0.8)], i)
kt(f"V7: khách bỏ 'Xe' → xe vẫn có khung nhưng xám, không đếm giờ — {k['ds'][0]['nhan']}", k["ds"][0]["muc"] == "xam" and "/" not in k["ds"][0]["nhan"])

c = moi(); mau = set()
for i in range(6): mau |= {d["muc"] for d in khung(c, [hop(0.5 + i * 0.09, 0.8)], i)["ds"]}
kt(f"V8: xe chạy ngang qua vùng → khung xám, không nháy vàng đồng hồ — {mau}", mau == {"xam"})

# ---- Q: chỉ quét vùng cần canh
def o_quet(cam): return json.loads(K.ai_o_quet_json("d", "1", cam))
c = moi(vung=[[0.6, 0.5], [0.9, 0.5], [0.9, 0.9], [0.6, 0.9]]); o = o_quet(c)
kt(f"Q1: có vẽ vùng → ô quét ôm sát vùng, chừa lề (phía trên nhiều hơn, vì chân xe ở trong vùng thì thân xe nhô lên trên) — {o}",
   o[0] <= .55 and o[1] <= .35 and .95 <= o[2] <= 1 and .93 <= o[3] <= 1 and (o[2] - o[0]) * (o[3] - o[1]) < .45)
kt("Q2: KHÔNG vẽ vùng → mặc nhiên quét hết khung hình, ngoài vùng không có khái niệm → mọi xe đều hiện", o_quet(moi(vung=None)) == [0, 0, 1, 1])
kt("Q3: vùng vẽ gần hết khung → quét cả khung cho gọn", o_quet(moi(vung=[[.05, .05], [.95, .05], [.95, .95], [.05, .95]])) == [0, 0, 1, 1])
# model trả hộp theo ảnh ĐÃ CẮT → phải quy về đúng chỗ trên khung hình đầy đủ
cw, ch = (o[2] - o[0]) * W, (o[3] - o[1]) * H; full = hop(0.75, 0.8)
cat = [{**full, "x1": full["x1"] - o[0] * W, "x2": full["x2"] - o[0] * W, "y1": full["y1"] - o[1] * H, "y2": full["y2"] - o[1] * H}]
k = json.loads(K.ai_khung_ve_json("d", "1", c, json.dumps(cat), cw, ch, T0, json.dumps(o)))
kt(f"Q4: hộp trên ảnh cắt quy đúng về khung hình đầy đủ — {k['ds'][0]['hop']}", all(abs(a - b) < .01 for a, b in zip(k["ds"][0]["hop"], [.69, .66, .81, .8])))
so[0] += 1; K.ai_luu("d", "1", so[0], A.tao_luat("cong", None, {"a": [.3, .5], "b": [.3, .9], "huong": "ab"}, {"doi_tuong": ["nguoi", "xe"]}))
kt(f"Q5: chỉ kẻ vạch (không vùng) → vẫn quét cả khung, vì các luật khác của cam canh cả khung — {o_quet(so[0])}", o_quet(so[0]) == [0, 0, 1, 1])

# ---- G: lỗi lộ ra khi quay phim xe chạy trên điện thoại ảo 15/12
c = moi(); cuoi = None
for i in range(90):
    t = i * .1; k = khung(c, [hop(0.75, 0.8, .05, .25, "person")] if t < 3 else [], t)
    if t >= 4: cuoi = cuoi or [d["nhan"] for d in k["ds"] if d["hien"]]
kt(f"G1: người đứng 3 giây rồi đi mất → khung tắt trong 1 giây, đồng hồ KHÔNG đếm tiếp cho người không còn đó — {cuoi}", not cuoi)
c = moi(); gio = []
for i in range(40): k = khung(c, [hop(0.75, 0.8)] if i < 20 else [], i * 1.0 if i < 20 else 19 + (i - 19) * .25); gio += [d["nhan"] for d in k["ds"]][:1]
kt(f"G1b: xe đỗ bị che tạm thì giữ khung, đồng hồ đứng ở số giây lúc còn thấy — {gio[19]} → {gio[-1]}", gio[19] == gio[-1] == "Ô tô · 19/120 giây")
c = moi(); bao = []
for i in range(60): bao += khung(c, [hop(x, 0.8, .05, .25, "person") for x in (.6, .72, .84)][: 3 if i > 2 else 2], i)["canh_bao"]
kt(f"G2: 3 người cùng đứng lâu → MỘT tin 'lảng vảng', không phải 3 tin dồn dập — {[b['loai'] for b in bao]}", [b["loai"] for b in bao].count("lang_vang") == 1)

# ---- L: ảnh cảnh báo + lời hứa
p = os.path.join(g, "a.jpg"); open(p, "wb").write(b"x"); c = moi(); b = []
for i in range(125):
    r_ = khung(c, [hop(0.75, 0.8)], i)
    if r_["canh_bao"]: K.ai_gan_anh("d", "1", c, r_["canh_bao"][0]["luc"], p)
kt("L1: cảnh báo trong nhật ký có kèm ảnh", K.ai_log_doc("d")[0]["anh"] == p and K.ai_log_doc("d")[0]["cam"] == c)
for i in range(205): K.ai_ghi_canh_bao("d", "1", c, {"loai": "x", "ten": "x", "luc": i})
kt("L2: nhật ký cắt bớt mục cũ thì xoá luôn ảnh của mục đó (không đầy máy)", not os.path.exists(p))
mt = " ".join(v["mo_ta"] for v in A.danh_sach_view()).lower()
kt(f"L3: mô tả kiểu cam KHÔNG hứa thứ model chưa nhận được (lửa/khói, gói hàng, mất đồ) — {mt}", not any(x in mt for x in ("lửa", "khói", "gói hàng", "đồ,", "mất đồ")))
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_ai_nhin · dòng xe mô phỏng, chưa đo trên cam thật")
