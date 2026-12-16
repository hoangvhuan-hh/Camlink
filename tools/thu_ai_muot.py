# CAM AI MƯỢT (2.29.1) — anh Huan 15/12/2026: "đang nhảy bước chứ không chạy theo xe, đẩy tốc độ lên 3–5 lần để ô vuông chạy cùng đối tượng".
# Đạt khi: quét nhanh hơn 3–5 lần (1,9 → 6–10 lần/giây) · giữa hai lần quét khung TRƯỢT theo xe, không đứng rồi nhảy · đếm giờ / báo vẫn đúng.
# Xe là MÔ PHỎNG (trễ model 120 ms, rung hộp 4%, hụt 20%). Phần khung dính vào xe trên màn hình: tools/thu_ai_dinh.py.
import math, os, random, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_ai as A
GOC = os.path.dirname(os.path.abspath(__file__)); dat = 0
def kt(ten, dk):
    global dat
    if not dk: raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1; print("✓", ten, flush=True)
def hop(x, y, w, h, lop="car", tin=0.8): return {"lop": lop, "do_tin": tin, "x1": (x - w / 2) * 640, "x2": (x + w / 2) * 640, "y1": (y - h) * 360, "y2": y * 360}
def quet(b, ds, t): return b.nhan(A.tu_model(ds, 640, 360), t)

# ---- M1–M3: bám ở 10 lần/giây
def chay_xe(v, w, hat, nhip=0.1, hut=0.2, bien=0.04, lop="car"):
    """Một xe chạy ngang → [(lúc, vết)] của từng lần quét."""
    r = random.Random(hat); b = A.BamVet(); out = []; t = 0.0
    while True:
        x = 0.05 + v * t
        if x > 0.95: return out
        ds = [] if t and r.random() < hut else [hop(x + r.uniform(-bien, bien) * w, 0.6, w * (1 + r.uniform(-bien, bien)), 0.15, lop)]
        out.append((t, quet(b, ds, t))); t = round(t + nhip, 3)
ma = [(v, w, h, len({d["id"] for _, k in chay_xe(v, w, h) for d in k})) for v, w in ((0.1, .14), (0.25, .14), (0.45, .14), (0.2, .06), (0.35, .06)) for h in range(20)]
do = sum(1 for m in ma if m[3] == 1)
kt(f"M1: xe chạy ngang (chậm → nhanh, ô tô → xe máy), model hụt 20% → một xe giữ MỘT mã từ đầu tới cuối — {do}/{len(ma)} lượt", do >= 0.97 * len(ma))
lech = []
for v in (0.1, 0.25, 0.45):
    for h in range(10):
        for t, k in chay_xe(v, .14, h):
            if t > 0.8: lech.append(abs(k[-1]["v"][0] - v) / v)
kt(f"M2: vận tốc bám được lệch trung bình {sum(lech) / len(lech):.0%} so với xe thật (≤ 15%)", sum(lech) / len(lech) <= 0.15)
r = random.Random(1); b = A.BamVet(); vs = set()
for i in range(300):
    for d in quet(b, [hop(0.7 + r.uniform(-.04, .04) * .14, .8, .14 * (1 + r.uniform(-.04, .04)), .15)], i * .1): vs.add(tuple(d["v"]))
kt(f"M3: xe ĐỖ, hộp rung 4% → vận tốc đúng bằng 0, khung không trôi — {vs}", vs == {(0.0, 0.0)})

# M4–M7, M9–M12 (lớp trượt khung theo đồng hồ, 2.29.1–2.31) thay bằng tools/thu_ai_dinh.py: đo trên hình ĐANG CHIẾU, có cả video khựng.

# ---- M8: khung xám không chớp tắt khi model hụt một nhịp
dc = A.DongCo(A.tao_luat("duong", None, None, {})); b = A.BamVet(); hien = []
for i in range(20):
    ds = quet(b, [] if i % 4 == 3 else [hop(.2 + i * .01, .5, .14, .15)], i * .1); dc.nhan({"luc": i * .1, "ds": ds})
    hien.append([d["hien"] for d in A.mo_ta_khung({"luat": []}, dc, ds, i * .1)["ds"]])
kt(f"M8: model hụt 1 nhịp → khung vẫn hiện, không chớp tắt — {hien[2:9]}", all(h == [True] for h in hien))
b.nhan([], 3.0); k = A.mo_ta_khung({"luat": []}, dc, b.nhan([], 3.0), 3.0)["ds"]
kt("M8b: hụt hẳn hơn 0,7 giây → khung xám tắt", all(not d["hien"] for d in k))
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_ai_muot · xe mô phỏng, chưa đo trên cam thật")
