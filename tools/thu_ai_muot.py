# CAM AI MƯỢT (2.29.1) — anh Huan 15/12/2026: "đang nhảy bước chứ không chạy theo xe, đẩy tốc độ lên 3–5 lần để ô vuông chạy cùng đối tượng".
# Đạt khi: quét nhanh hơn 3–5 lần (1,9 → 6–10 lần/giây) · giữa hai lần quét khung TRƯỢT theo xe, không đứng rồi nhảy · đếm giờ / báo vẫn đúng.
# Xe là MÔ PHỎNG (trễ model 120 ms, rung hộp 4%, hụt 20%). Lớp trượt chạy bằng đúng mã Java của app (TruotKhung.java).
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

# ---- M4–M6: lớp trượt thật của app
tam = tempfile.mkdtemp(prefix="camlink_truot_")
p = subprocess.run(["javac", "-encoding", "UTF-8", "-d", tam, os.path.join(GOC, "../app/src/main/java/vn/vinalite/camlink/TruotKhung.java"), os.path.join(GOC, "ThuTruot.java")], capture_output=True, text=True)
kt("M4: lớp trượt khung của app biên dịch được", p.returncode == 0)
TRE = 0.12
def ve_xe(v, w, hat, nhip, truot=True, hut=0.2):
    """→ (lệch tâm so với xe thật tính theo bề rộng xe, bước nhảy lớn nhất giữa 2 khung màn hình liền nhau tính theo bề rộng xe)."""
    ket = chay_xe(v, w, hat, nhip, hut); lenh = []; moc = []
    su = [(t + TRE, 0, t, k) for t, k in ket] + [(i / 60, 1, None, None) for i in range(int(ket[-1][0] * 60))]
    cuoi = ket[0][1][0]["id"]; giu = None; cu = []
    for den, loai, t, k in sorted(su, key=lambda x: (x[0], x[1])):
        if loai == 0:
            lenh.append(f"N {round(den * 1000)} {len(k)} " + " ".join(f"{d['id']} {round(d['thay'] * 1000)} {d['x'] - d['w'] / 2:.5f} {d['y'] - d['h']:.5f} {d['x'] + d['w'] / 2:.5f} {d['y']:.5f} {d['v'][0]:.5f} {d['v'][1]:.5f}" for d in k))
            cuoi = k[-1]["id"]; giu = k[-1]["x"]
        else: lenh.append(f"V {cuoi} {round(den * 1000)}"); moc.append(den); cu.append(giu)
    if truot:
        o = subprocess.run(["java", "-cp", tam, "ThuTruot"], input="\n".join(lenh), capture_output=True, text=True).stdout.split("\n")
        tam_x = [None if s in ("-", "") else (float(s.split()[0]) + float(s.split()[2])) / 2 for s in o[:len(moc)]]
    else: tam_x = cu      # cách cũ: đứng yên tới lần quét sau
    c = [(m, x) for m, x in zip(moc, tam_x) if m > 1.0 and x is not None]
    return sum(abs(x - (0.05 + v * m)) for m, x in c) / len(c) / w, max(abs(b[1] - a[1]) for a, b in zip(c, c[1:])) / w
ca = [(v, w, h) for v, w in ((0.15, .14), (0.3, .14), (0.2, .07)) for h in range(4)]
cu = [ve_xe(v, w, h, 0.5, truot=False, hut=0) for v, w, h in ca]; moi = [ve_xe(v, w, h, 0.1) for v, w, h in ca]; cham = [ve_xe(v, w, h, 0.2) for v, w, h in ca]
tb = lambda l, i: sum(x[i] for x in l) / len(l)
print(f"   bản 2.29.0 (2 lần/giây): khung lệch xe {tb(cu, 0):.0%} bề rộng xe, mỗi bước nhảy tới {max(x[1] for x in cu):.0%}")
print(f"   bản mới, 10 lần/giây:    khung lệch xe {tb(moi, 0):.0%}, bước lớn nhất {max(x[1] for x in moi):.0%}")
print(f"   bản mới, máy chậm 5 lần/giây: khung lệch xe {tb(cham, 0):.0%}, bước lớn nhất {max(x[1] for x in cham):.0%}")
kt("M5: khung chạy CÙNG xe — lệch trung bình ≤ 10% bề rộng xe (kể cả máy chỉ quét được 5 lần/giây: ≤ 15%)", tb(moi, 0) <= .10 and tb(cham, 0) <= .15)
kt("M6: không nhảy bước — giữa 2 khung màn hình liền nhau khung đi ≤ 10% bề rộng xe", max(x[1] for x in moi + cham) <= .10)

# ---- M7: xe đi mất / model hụt lâu thì khung không chạy tiếp mãi một mình
o = subprocess.run(["java", "-cp", tam, "ThuTruot"], input="N 1000 1 1 1000 0.1 0.1 0.2 0.2 0.3 0\nV 1 1300\nV 1 1700\nV 1 3000\nN 3100 0\nV 1 3101", capture_output=True, text=True).stdout.split("\n")
kt(f"M7: mất dấu thì khung chỉ đoán tiếp tối đa 0,7 giây rồi đứng; hết trong danh sách thì bỏ — {o[:4]}", abs(float(o[1].split()[0]) - .31) < .01 and o[2] == o[1] and o[3] == "-")
o = subprocess.run(["java", "-cp", tam, "ThuTruot"], input="N 1120 1 1 1000 0.1 0.1 0.2 0.2 0.3 0\nT 1 1500\nT 1 2300\nT 2 2300", capture_output=True, text=True).stdout.split("\n")
kt(f"M7b: biết khung đã bao lâu chưa thấy lại (tính từ lúc CHỤP) để tắt khung xám cũ khi máy quét chậm — {o[:3]}", o[:3] == ["500", "1300", str(2**63 - 1)])
shutil.rmtree(tam, True)

# ---- M8: khung xám không chớp tắt khi model hụt một nhịp
dc = A.DongCo(A.tao_luat("duong", None, None, {})); b = A.BamVet(); hien = []
for i in range(20):
    ds = quet(b, [] if i % 4 == 3 else [hop(.2 + i * .01, .5, .14, .15)], i * .1); dc.nhan({"luc": i * .1, "ds": ds})
    hien.append([d["hien"] for d in A.mo_ta_khung({"luat": []}, dc, ds, i * .1)["ds"]])
kt(f"M8: model hụt 1 nhịp → khung vẫn hiện, không chớp tắt — {hien[2:9]}", all(h == [True] for h in hien))
b.nhan([], 3.0); k = A.mo_ta_khung({"luat": []}, dc, b.nhan([], 3.0), 3.0)["ds"]
kt("M8b: hụt hẳn hơn 0,7 giây → khung xám tắt", all(not d["hien"] for d in k))
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_ai_muot · xe mô phỏng, chưa đo trên cam thật")
