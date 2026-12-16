# KHUNG DÍNH VÀO XE (2.32.0) — anh Huan 16/12/2026, ảnh TT22: quét 8–9,4 lần/giây mà khung vẫn nằm PHÍA TRƯỚC xe; video "Đang tải 98%".
# Gốc lỗi: app đoán chỗ xe theo ĐỒNG HỒ, còn hình tới lúc nhanh lúc khựng. Nay: hình chiếu chậm một nhịp, khung lấy từ chính hình đó, không đoán trước.
# Đạt khi: đo trên khung hình ĐANG CHIẾU, khung ôm đúng xe ≥ 95% thời gian kể cả video khựng; không khung ma; hình không chậm thêm quá ~0,5 giây. Xe MÔ PHỎNG.
import os, random, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_ai as A, camlink_viec as V
GOC = os.path.dirname(os.path.abspath(__file__)); dat = 0; J = os.path.join(GOC, "../app/src/main/java/vn/vinalite/camlink")
def kt(ten, dk):
    global dat
    if not dk: raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1; print("✓", ten, flush=True)
tam = tempfile.mkdtemp(prefix="camlink_dinh_")
p = subprocess.run(["javac", "-encoding", "UTF-8", "-d", tam, os.path.join(J, "DongBo.java"), os.path.join(GOC, "ThuDongBo.java")], capture_output=True, text=True)
kt("D0: lớp đồng bộ hình – khung của app biên dịch được" + (p.stderr[-300:] if p.returncode else ""), p.returncode == 0)
class May:      # một bộ đồng bộ thật của app, nói chuyện từng dòng
    def __init__(self): self.p = subprocess.Popen(["java", "-Xshare:auto", "-XX:TieredStopAtLevel=1", "-cp", tam, "ThuDongBo"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    def __call__(self, l): self.p.stdin.write(l + "\n"); self.p.stdin.flush(); return self.p.stdout.readline().strip()
    def het(self): self.p.stdin.close(); self.p.wait()
G0 = 1_000_000
def toi(T, khung, kieu, r):
    """Giờ từng khung hình tới màn hình (giây). 'khung' = mỗi 2 giây hình đứng 0,6 giây rồi dồn tới, như cam qua 4G."""
    ra = []; tre = 0.0
    for i in range(int(T * khung)):
        t = i / khung
        if kieu == "khung" and t % 2.0 < 1 / khung and i: tre = .6
        if kieu == "rung": tre = r.uniform(0, .05)
        a = t + tre; ra.append(max(a, ra[-1] + 1 / 60 if ra else 0)); tre = max(0.0, tre - (1 / khung - 1 / 60)) if kieu == "khung" else tre
    return ra
def cho_xe(goc, u):      # u 0..1 → x, chân, rộng, cao
    if goc == "ngang": return .05 + .9 * u, .6, .08, .2
    k = (1 / (4 - 3 * u) - .25) / .75; return (.42 + .25 * k, .15 + .95 * k, .04 + .10 * k, .12 + .36 * k)
def trung(a, q):
    g = max(0, min(a[2], q[2]) - max(a[0], q[0])) * max(0, min(a[3], q[3]) - max(a[1], q[1])); return g / ((a[2] - a[0]) * (a[3] - a[1]) + (q[2] - q[0]) * (q[3] - q[1]) - g)
def ca(goc, T, nhip, tre, kieu, hat, khung=15, xe_sau=True):
    """goc: ngang / toi (lao về cam) / di (chạy ra xa). → (ôm đúng xe, khung thừa, mã/xe, hình chậm thêm (giây), bước nhảy lớn nhất của khung SO VỚI XE)"""
    r = random.Random(hat); j = lambda: r.uniform(-.04, .04); den = toi(T + 1.6, khung, kieu, r)
    cho = lambda k, i: cho_xe("toi" if goc == "di" else goc, max(0, min(1, (lambda q: 1 - q if goc == "di" else q)((i / khung - k * 1.5) / T))))
    so_xe = 2 if xe_sau else 1; co = lambda k, i: 0 <= (i / khung - k * 1.5) / T <= 1
    m = May(); phim = []; b = V._Bam(); ids = set(); ra = []; viec = None; nghi = 0.0; ve = [i / 60 for i in range(int(den[-1] * 60))]
    def quet_khung(i):
        ds = []
        for k in range(so_xe):
            if not co(k, i): continue
            x, y, w, h = cho(k, i); o = lambda lop, x, y, w, h: {"lop": lop, "do_tin": .7, "x1": (x - w / 2 + j() * w) * 960, "x2": (x + w / 2 + j() * w) * 960, "y1": (y - h + j() * h) * 540, "y2": (y + j() * h) * 540}
            if r.random() > .2: ds.append(o("person", x, y - .25 * h, w * .75, h * .75))
            if r.random() > .3: ds.append(o("motorcycle", x, y, w, h * .6))
        tho = A.tu_model(ds, 960, 540)
        for d in tho: d["dang"] = 1.4
        lt = phim[i]; q = b.nhan(V.gop(tho, b.vet, lt), lt); ids.update(d["id"] for d in q); q = [d for d in q if A.con_hien(d, lt)]
        return f"{len(q)} " + " ".join(f"{d['id']} {int(d['thay'] == lt)} {d['x'] - d['w'] / 2:.5f} {d['y'] - d['h']:.5f} {d['x'] + d['w'] / 2:.5f} {d['y']:.5f} " + " ".join(f"{v:.5f}" for v in d["vc"]) for d in q)
    i = 0
    for v in ve:      # chạy từng nhịp màn hình như app thật
        while i < len(den) and den[i] <= v: phim.append(float(m(f"K {round(G0 + den[i] * 1000)}").split()[1]) / 1000); i += 1
        if viec and v >= viec[0]: m(f"Q {viec[1]} {round(G0 + v * 1000)} {quet_khung(viec[1])}"); viec = None
        if not viec and v >= nghi:
            q = int(m("S"))
            if q >= 0: viec = (v + tre, q); nghi = v + nhip
        ra.append(m(f"C {round(G0 + v * 1000)}"))
    m.het()
    dung = tong = thua = 0; cham = []; lech = {}; nhay = 0
    for v, l in zip(ve, ra):
        l = l.split(); i = int(l[0])
        if i < 0 or i / khung < .5: continue
        cham.append(v - den[i]); hop = [[float(z) for z in q.split(":")[1].split(",")] for q in l[1:]]
        dinh = 0
        for k in range(so_xe):
            if not co(k, i) or not .08 < (i / khung - k * 1.5) / T < .97: dinh += co(k, i); continue
            x, y, w, h = cho(k, i); q = (x - w / 2, y - h, x + w / 2, y); tong += 1; g = max([(trung(a, q), a) for a in hop], default=(0, None)); dung += g[0] >= .5; dinh += 1
            if g[0] >= .5:
                le = ((g[1][0] + g[1][2]) / 2 - x) / w
                if k in lech: nhay = max(nhay, abs(le - lech[k]))
                lech[k] = le
        thua += max(0, len(hop) - dinh)
    return dung / tong, thua / len(cham), len(ids) / so_xe, sorted(cham)[len(cham) // 2], nhay
def do(*a): q = [ca(*a, h) for h in range(8)]; return [sum(z) / len(q) for z in zip(*q)]
TEN = {"ngang": "chạy ngang", "toi": "lao về cam", "di": "chạy ra xa"}; KIEU = {"deu": "video đều", "rung": "video rung", "khung": "video khựng"}; B = {}
for goc in TEN:
    for kieu in KIEU:
        for T, n in ((4, (.11, .1)), (2.5, (.11, .1)), (2.5, (.167, .16)), (4, (.25, .22))):
            m = B[goc, kieu, T, n[0]] = do(goc, T, *n, kieu); print(f"   {TEN[goc]} · {KIEU[kieu]} · qua khung {T} giây · quét {1 / n[0]:.0f} lần/giây: ôm đúng {m[0]:.0%} · thừa {m[1]:.2f} · {m[2]:.1f} mã/xe · hình chậm thêm {m[3]:.2f} giây · giật {m[4]:.0%}")
nhanh = {k: m for k, m in B.items() if k[3] < .2}; may = {k: m for k, m in B.items() if k[3] == .11}
kt("D1: máy quét 9 lần/giây (máy anh Huan 8–9,4), kể cả video khựng, xe nhanh → khung ôm đúng xe trên hình đang chiếu ≥ 95% thời gian", all(m[0] >= .95 for m in may.values()))
kt("D1b: máy quét 6 lần/giây → ≥ 92%", all(m[0] >= .92 for m in nhanh.values()))
kt("D2: máy chậm 4 lần/giây, xe qua khung 4 giây → vẫn ≥ 90%", all(m[0] >= .9 for k, m in B.items() if k[3] == .25))
kt("D3: không khung ma — ≤ 0,08 khung thừa mỗi lúc", all(m[1] <= .08 for m in B.values()))
kt("D4: hình chậm thêm ≤ 0,5 giây khi quét 9 lần/giây, ≤ 0,6 giây khi quét 6 lần/giây", all(m[3] <= .5 for m in may.values()) and all(m[3] <= .6 for m in nhanh.values()))
kt("D5: khung không giật so với xe — bước lệch giữa hai lần vẽ ≤ 35% bề rộng xe", all(m[4] <= .35 for m in nhanh.values()))
# hình đứng hẳn thì khung cũng đứng
m = May(); o = [m(l) for l in [f"K {G0 + i * 66}" for i in range(30)] + [f"Q {i} {G0 + i * 66 + 100} 1 1 1 {.1 + i * .01} .4 {.2 + i * .01} .6 .15 0 .15 0" for i in range(0, 30, 2)] + [f"C {G0 + t}" for t in (3000, 4000, 9000)]][-3:]; m.het()
kt(f"D6: hình đứng thì khung đứng theo, không trôi tiếp một mình — {o[0][:24]}", o[0] == o[1] == o[2] and o[0].startswith("29 1:"))
shutil.rmtree(tam, True)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_ai_dinh · xe mô phỏng, chưa đo trên cam thật")
