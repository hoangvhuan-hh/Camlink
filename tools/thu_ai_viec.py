# CAM AI BẮT ĐÚNG VIỆC (2.30.0) — anh Huan duyệt 15/12/2026. Thuần logic, đường MÔ PHỎNG; chưa phải số đo trên cam thật.
# G*: gộp người + xe máy · N*: ngược chiều · D*: dừng lâu · B*: đi bộ dưới lòng đường · U*: ùn tắc · T*: nghi tai nạn · C*: cấu hình, màn ngoài
import json, os, random, sys, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_ai as A, camlink_core as K, camlink_viec as V
dat = 0
def kt(ten, dk):
    global dat
    if not dk: raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1; print("✓", ten, flush=True)
g = tempfile.mkdtemp(prefix="camlink_viec_"); K.khoi_tao(g); os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
K._ghi_du_an("d", {"ten": "D", "diem": {"1": {"ten": "TT05", "so": 1}}})
W, H = 960, 540
# đường ngang 2 làn: làn 1 (trên) đi sang TRÁI, làn 2 (dưới) đi sang PHẢI; ngoài y 0.3–0.9 là vỉa hè
LAN = [{"vung": [[0, .3], [1, .3], [1, .6], [0, .6]], "huong": [[.8, .45], [.2, .45]]}, {"vung": [[0, .6], [1, .6], [1, .9], [0, .9]], "huong": [[.2, .75], [.8, .75]]}]
so = [0]
def moi(*viec, lan=LAN, **kw):
    so[0] += 1; K.ai_luu("d", "1", so[0], V.tao("duong", [{"loai": v} if isinstance(v, str) else v for v in viec], lan, **kw)); return so[0]
def b(lop, x, y, w, h, tin=.7): return {"lop": lop, "do_tin": tin, "x1": (x - w / 2) * W, "x2": (x + w / 2) * W, "y1": (y - h) * H, "y2": y * H}
def oto(x, y): return [b("car", x, y, .13, .12)]
def bo(x, y): return [b("person", x, y, .025, .13)]
def xemay(x, y, r=None):                       # người ngồi trên xe: người ở trên, xe ở dưới; r → model hụt xe hoặc người ngẫu nhiên
    o = [b("person", x, y - .045, .045, .10), b("motorcycle", x, y, .06, .09)]
    return [i for i in o if r is None or r.random() > .3]
T0 = 1_000_000.0
def kh(c, bb, t, gio=None): return json.loads(K.ai_khung_ve_json("d", "1", c, json.dumps(bb), W, H, T0 + t))
def chay(c, ham, giay, nhip=.25):
    o = []
    for i in range(int(giay / nhip)):
        t = i * nhip
        o += [(round(t, 1), x["loai"], x.get("noi_dung", "")) for x in kh(c, ham(t), t)["canh_bao"]]
    return o

# ---- G: gộp người + xe
ds = V.gop(A.tu_model(xemay(.4, .7), W, H))
kt(f"G1: người ngồi trên xe máy + xe → MỘT đối tượng 'Xe máy', hộp ôm cả người lẫn xe — {[d['ten'] for d in ds]}", len(ds) == 1 and ds[0]["ten"] == "Xe máy" and ds[0]["h"] > .13)
ds = V.gop(A.tu_model(xemay(.4, .7) + [b("person", .41, .66, .03, .07)], W, H))
kt(f"G2: xe máy chở hai người → vẫn một xe — {[d['ten'] for d in ds]}", len(ds) == 1)
ds = V.gop(A.tu_model([b("motorcycle", .4, .7, .06, .09), b("person", .455, .705, .028, .15)], W, H))
kt(f"G3: người ĐỨNG cạnh xe máy đang dựng → người vẫn là người — {sorted(d['ten'] for d in ds)}", sorted(d["ten"] for d in ds) == ["Người", "Xe máy"])
ds = V.gop(A.tu_model(oto(.5, .5) + [b("truck", .502, .5, .128, .125, .5)] + [b("car", .48, .5, .07, .115, .45)], W, H))
kt(f"G4: hai mảnh ảnh cùng thấy một xe / xe bị cắt đôi → còn một — {[d['ten'] for d in ds]}", [d["ten"] for d in ds] == ["Ô tô"])

# ---- M: mắt — bỏ dải đen, cắt mảnh
kt(f"M1: khung 16:9 → quét 2 mảnh chồng nhau, phủ kín — {(m := V.manh(1280, 720))}", len(m) == 2 and m[0][0] == 0 and abs(m[1][0] + m[1][2] - 1) < 1e-6 and m[0][0] + m[0][2] > m[1][0] and all(q[3] == 1 for q in m))
kt(f"M2: luồng phụ 704×576 (hình 16:9 bị bóp) → vẫn 2 mảnh; ô vùng canh gần vuông → 1 mảnh — {V.manh(704, 576)}", len(V.manh(704, 576)) == 2 and V.manh(1280, 720, [0.2, 0.1, 0.6, 0.8]) == [[0, 0, 1, 1]])
kt("M3: ô vùng canh cao hẹp → cắt theo chiều đứng", (lambda m: len(m) == 2 and m[1][1] > 0 and m[0][2] == 1)(V.manh(1280, 720, [0.4, 0, 0.6, 1])))
nguoi_bop = lambda t: [{"lop": "person", "do_tin": .7, "x1": 340 + t, "x2": 340 + 23 + t, "y1": 300, "y2": 375}]      # 704×576: trải lại đúng tỉ lệ thì dáng = 75/(23×1,455) = 2,2
dc = V.CanhViec(V.tao("duong", [{"loai": "di_bo"}], LAN)); dc.khung(nguoi_bop(0), 704, 576, T0)
kt("M4: hình bị bóp ngang thì trả về đúng tỉ lệ trước khi xét dáng người", 2.1 < list(dc.nho.values())[0]["dang"] < 2.4)
import shutil, subprocess
if shutil.which("javac"):
    d = tempfile.mkdtemp(); goc = os.path.dirname(os.path.abspath(__file__))
    open(os.path.join(d, "T.java"), "w").write("import vn.vinalite.camlink.OAnh; public class T { public static void main(String[] a) { for (float[] q : new float[][]{{704,576,1,1,998,412},{1920,1080,1,1,998,412},{0,0,1,1,998,412},{704,576,16,11,998,412},{1920,1080,1,1,400,900}}) { float[] o = OAnh.tinh((int)q[0],(int)q[1],(int)q[2],(int)q[3],q[4],q[5]); System.out.println(o[0]+\" \"+o[1]+\" \"+o[2]+\" \"+o[3]); } System.out.println(OAnh.bop(704,576,1,1)+\" \"+OAnh.bop(352,288,0,0)+\" \"+OAnh.bop(704,576,16,11)+\" \"+OAnh.bop(1920,1080,1,1)+\" \"+OAnh.bop(640,480,1,1)); String r=\"\"; for (double ti : new double[]{16/9.0, 704/576.0, 4/3.0, 0, -1}) { int w=600,h=277; int[] p=new int[w*h]; java.util.Random g=new java.util.Random(5); int l=ti>0?(int)Math.round((w-h*ti)/2):0; for(int y=0;y<h;y++) for(int x=0;x<w;x++){ int v=ti<0?0:8+g.nextInt(30); if(x>=l&&x<w-l) p[y*w+x]=0xff000000|v<<16|v<<8|v; else p[y*w+x]=0xff000000; } int[] k=OAnh.doMep(p,w,h); r+=(k==null?\"khong\":k[0]+\"x\"+k[1])+\" \"; } System.out.println(r); System.out.println(OAnh.caoThat(640,368)+\" \"+OAnh.caoThat(1920,1088)+\" \"+OAnh.caoThat(1280,720)+\" \"+OAnh.caoThat(704,576)+\" \"+OAnh.caoThat(2560,1920)); } }")
    subprocess.run(["javac", "-encoding", "UTF-8", "-d", d, os.path.join(goc, "../app/src/main/java/vn/vinalite/camlink/OAnh.java"), os.path.join(d, "T.java")], check=True)
    ra = subprocess.run(["java", "-cp", d, "T"], capture_output=True, text=True).stdout.splitlines()
    ct = ra.pop(); kt(f"M8 (2.31.0): bộ phát báo cao 368, 1088 (làm tròn lên bội 16) → lấy lại 360, 1080 kẻo làn lệch — {ct}", ct == "360 1080 720 576 1920")
    mep = ra.pop(); kt(f"M7 (2.31.0, máy ảo 15/12: phóng to thì làn lệch ra dải đen vì bộ phát không cho biết cỡ video): tự đo mép hình, cả cảnh đêm tối; không có dải đen / hình đen thui thì không đoán bừa — {mep}", mep.split() == ["16x9", "704x576", "4x3", "khong", "khong"])
    kt(f"M6 (2.31.0): luồng phụ 704×576, 352×288 bị bóp ngang → nhận ra để chiếu lại đúng 16:9; luồng khác giữ nguyên — {ra[-1]}", ra[-1] == "true true false false false")
    o = [[float(x) for x in l.split()] for l in ra[:-1]]
    kt(f"M5: ô hình thật trong khung phát, đối chiếu ảnh 16:16 ngày 15/12 (cam 1 rộng 504, cam 2 rộng 734) — {[round(q[2] - q[0]) for q in o]}", abs(o[0][2] - o[0][0] - 504) < 3 and abs(o[1][2] - o[1][0] - 734) < 3 and o[2] == [0, 0, 998, 412] and abs(o[3][2] - o[3][0] - 732) < 4 and o[4][0] == 0 and abs(o[4][3] - o[4][1] - 225) < 1)

# ---- N: ngược chiều
kt(f"N1: xe máy đi sang phải ở làn 1 (làn sang trái) → báo 1 lần, trong 4 giây — {(x := chay(moi('nguoc_chieu'), lambda t: xemay(.05 + .1 * t, .5), 9))}", len(x) == 1 and x[0][1] == "nguoc_chieu" and x[0][0] <= 4 and "Xe máy" in x[0][2] and "làn 1" in x[0][2])
kt(f"N2: cùng xe đó đi đúng làn 2 → không báo — {(x := chay(moi('nguoc_chieu'), lambda t: xemay(.05 + .1 * t, .8), 9))}", x == [])
kt(f"N3: xe đứng yên, hộp rung → không báo — {(x := chay(moi('nguoc_chieu'), lambda t, r=random.Random(1): [{**oto(.5, .5)[0], 'x1': oto(.5, .5)[0]['x1'] + r.uniform(-6, 6)}], 60))}", x == [])
kt(f"N4: xe CẮT NGANG đường (qua đường) → không gọi là ngược chiều — {(x := chay(moi('nguoc_chieu'), lambda t: oto(.5, .32 + .08 * t), 7))}", x == [])
def dong(hat, md=.6, nguoc=False):
    r = random.Random(hat); s = {"ds": [], "t": 0.}
    def f(t):
        dt = t - s["t"]; s["t"] = t
        if r.random() < md * dt: l = r.choice([0, 1]); s["ds"].append([r.choice(["xm", "xm", "xm", "car"]), 1.05 if l == 0 else -.05, r.uniform(.42, .56) if l == 0 else r.uniform(.72, .86), (-1 if l == 0 else 1) * r.uniform(.06, .3)])
        for d in s["ds"]: d[1] += d[3] * dt
        s["ds"] = [d for d in s["ds"] if -.1 < d[1] < 1.1]; o = []
        for d in s["ds"]:
            if not 0 < d[1] < 1: continue
            for q in (xemay(d[1], d[2], r) if d[0] == "xm" else (oto(d[1], d[2]) if r.random() > .2 else [])):
                w = q["x2"] - q["x1"]; e = r.uniform(-.05, .05) * w; o.append({**q, "x1": q["x1"] + e, "x2": q["x2"] + e})
        return o
    return f
TAT = ("nguoc_chieu", "dung_lau", "di_bo", "un_tac", "tai_nan")
tong = {}
for hat in range(20):
    for x in chay(moi(*TAT), dong(hat), 300): tong[x[1]] = tong.get(x[1], 0) + 1
kt(f"N5 (QUAN TRỌNG): 20 lượt × 5 phút đường chạy bình thường, model hụt 20–30%, bật CẢ 5 việc → không báo nhầm việc nào — {tong}", tong == {})

def tron(hat):
    f, r = dong(hat, .8), random.Random(1000 + hat)
    return lambda t: f(t) + (xemay(.05 + .1 * (t - 10), .5, r) if 10 <= t < 19 else [])
trung = sum(any(x[1] == "nguoc_chieu" for x in chay(moi(*TAT), tron(h), 30)) for h in range(40))
kt(f"N6: lẫn giữa dòng xe, model hụt 30% → vẫn bắt được xe ngược chiều ≥ 90% lượt — {trung}/40", trung >= 36)
def den_do(hat):      # 10 chu kỳ đèn: 3 xe tới rải rác, phanh gấp, chờ 45 giây rồi đi
    r = random.Random(hat); lech = [[r.uniform(0, 4) for _ in range(3)] for _ in range(10)]; y = [.72, .79, .86]
    def f(t):
        c, u = int(t // 70), t % 70; o = []
        for i in range(3):
            q = u - lech[c % 10][i]
            x = min(.02 + .14 * q, .45 + i * .03) if u < 45 else .45 + i * .03 + .14 * (u - 45)
            if q > 0 and x < .97: o += xemay(x, y[i], r)
        return o
    return f
tong = {}
for h in range(8):
    for x in chay(moi(*TAT), den_do(h), 700): tong[x[1]] = tong.get(x[1], 0) + 1
kt(f"T0: 80 lượt dừng đèn đỏ, xe phanh gấp sát nhau → không báo nhầm — {tong}", tong == {})

# ---- D: dừng lâu
kt(f"D1: ô tô đỗ trong làn → báo đúng 1 lần ở ~120 giây — {(x := chay(moi('dung_lau'), lambda t: oto(.5, .8), 150, .5))}", len(x) == 1 and 119 <= x[0][0] <= 123 and "Ô tô" in x[0][2])
kt(f"D2: khách chỉnh còn 30 giây → báo ở ~30 giây — {(x := chay(moi({'loai': 'dung_lau', 'giay': 30}), lambda t: oto(.5, .8), 50, .5))}", len(x) == 1 and 29 <= x[0][0] <= 33)
kt(f"D3: ô tô đỗ trên VỈA HÈ, ngoài làn đã vẽ → không báo — {(x := chay(moi('dung_lau'), lambda t: oto(.5, .99), 150, .5))}", x == [])

# ---- V: vật lạ bị nhận nhầm là xe (ảnh TT05 19:04 ngày 15/12: thau xanh dưới cây dù thành "Ô tô · 20/120 giây"; đo lại trên ảnh: độ chắc 0,41–0,52)
def thau(t, r=random.Random(9)): return [b("car", .76, .8, .07, .09, r.uniform(.41, .52))] if r.random() > .1 else []
import camlink_ai as _A
def cu_ds(c, f, giay):
    k = None
    for i in range(int(giay / .25)): k = kh(c, f(i * .25), i * .25)
    return k
kt(f"V1: cái thau đứng yên, mờ mờ giống ô tô → không báo đỗ lâu — {(x := chay(moi('dung_lau'), thau, 200))}", x == [])
k = cu_ds(moi("dung_lau"), thau, 30); kt(f"V2: và không khoanh, không đếm nó là ô tô — {k['cau']}", k["ds"] == [])
so[0] += 1; K.ai_luu("d", "1", so[0], A.tao_luat("duong")); n0 = so[0]
kt("V3: cam còn cài kiểu cũ cũng vậy", chay(n0, thau, 200) == [] and cu_ds(n0, thau, 30)["ds"] == [])
kt(f"V4: ô tô thật ban đêm, cũng mờ 0,41–0,52, nhưng CHẠY TỚI rồi đỗ → vẫn báo — {(x := chay(moi('dung_lau'), lambda t, r=random.Random(4): [b('car', min(.1 + .12 * t, .6), .8, .12, .11, r.uniform(.41, .52))], 150))}", len(x) == 1 and x[0][1] == "dung_lau")
kt("V5: ô tô đỗ sẵn từ trước, thấy rõ (0,6 trở lên) → vẫn báo", len(chay(moi("dung_lau"), lambda t, r=random.Random(5): [b("car", .5, .8, .13, .12, r.uniform(.58, .75))], 150)) == 1)

for ten, n1 in (("cài theo việc", moi(*TAT)), ("cài kiểu cũ", n0)):
    for i in range(12): kh(n1, xemay(.5 + .04 * i, .8) + oto(.9 - .05 * i, .5), i * .16)
    k = kh(n1, [], 12 * .16 + .55); kt(f"V6 ({ten}; ảnh TT26 19:06 đường trống mà ghi '6 xe máy, 6 người, 1 ô tô'): xe đi khỏi nửa giây là hết đếm, hết khung — {k['cau']}", "Thấy" not in k["cau"] and not any(d["hien"] for d in k["ds"]))

# ---- B: đi bộ
kt(f"B1: người đi bộ dọc lòng đường → báo 1 lần trong 5 giây — {(x := chay(moi('di_bo'), lambda t: bo(.2 + .015 * t, .75), 20))}", len(x) == 1 and 3 <= x[0][0] <= 5)
kt(f"B2: người đi trên vỉa hè → không báo — {(x := chay(moi('di_bo'), lambda t: bo(.2 + .015 * t, .97), 20))}", x == [])
kt(f"B3: người ĐI XE MÁY chậm, model chỉ thấy người không thấy xe (ảnh TT 16:16 ngày 15/12) → không gọi là đi bộ — {(x := chay(moi('di_bo'), lambda t: [b('person', .2 + .04 * t, .75, .062, .13)], 15))}", x == [])
kt(f"B4: xe máy dừng chờ, model lúc thấy xe lúc không → không gọi là đi bộ — {(x := chay(moi('di_bo'), lambda t, r=random.Random(5): xemay(.5, .75, r), 40))}", x == [])

# ---- U: ùn tắc
def un(n, v): return lambda t: [q for i in range(n) for q in xemay(.08 + i * .1 + v * t, .5 if i % 2 else .8)]
kt(f"U1: 9 xe nhích chậm → báo ùn tắc 1 lần ở ~60 giây — {(x := chay(moi('un_tac'), un(9, 0.0003), 100, .5))}", [i[1] for i in x] == ["un_tac"] and 58 <= x[0][0] <= 66 and "9 xe" in x[0][2])
kt(f"U2: 4 xe dừng (dưới 8) → không gọi là ùn tắc — {(x := chay(moi('un_tac'), un(4, 0), 100, .5))}", x == [])

# ---- T: nghi tai nạn
def va(t):
    xa = min(.2 + .15 * t, .5); xb = max(.8 - .12 * t, .56) if t > 0 else .8
    return oto(xa, .75) + xemay(xb + .03, .77)
kt(f"T1: hai xe lao tới nhau rồi cùng khựng, nằm lại giữa làn → 'nghi tai nạn' 1 lần, ~10–16 giây — {(x := chay(moi('tai_nan'), va, 40))}", [i[1] for i in x] == ["tai_nan"] and 9 <= x[0][0] <= 17)
kt(f"T2: một xe từ từ tấp vào đỗ → không báo tai nạn — {(x := chay(moi('tai_nan'), lambda t: oto(.2 + .3 * (1 - 2.718 ** (-t / 5)), .75), 60))}", x == [])
kt(f"T3: cả đoàn 7 xe dừng đèn đỏ → không báo tai nạn — {(x := chay(moi('tai_nan'), lambda t: [q for i in range(7) for q in xemay(min(.02 + .12 * t, .4) + i * .075, .5 if i % 2 else .8)], 50))}", x == [])

# ---- C: cấu hình + màn ngoài
dm = V.danh_muc(); kt(f"C1: danh mục có đủ 5 việc giao thông + việc cũ, việc nào cũng có câu 'khi nào báo' — {[d['loai'] for d in dm]}", set(TAT) <= {d["loai"] for d in dm} and all(d["mo_ta"] for d in dm))
e = V.loi_cau_hinh(V.tao("duong", [{"loai": "nguoc_chieu"}, {"loai": "di_bo"}], []))
kt(f"C2: tick 'ngược chiều' mà chưa vẽ làn → nói rõ thiếu gì, không cho bật suông — {e}", len(e) == 2 and "mũi tên" in e[0])
kt("C2b: vẽ làn nhưng thiếu mũi tên → vẫn nhắc mũi tên", len(V.loi_cau_hinh(V.tao("duong", [{"loai": "nguoc_chieu"}], [{"vung": LAN[0]["vung"], "huong": None}]))) == 1)
kt("C2c: không tick việc nào → nhắc chọn ít nhất một việc", len(V.loi_cau_hinh(V.tao("duong", [], LAN))) == 1)
c = moi("dung_lau"); k = None
for i in range(10): k = kh(c, oto(.5, .8) + bo(.3, .75), i * .5)
kt(f"C3: chỉ tick việc của XE → màn ngoài không khoanh người — {[d['ten'] for d in k['ds']]} · nhãn việc {k['viec']}", [d["ten"] for d in k["ds"]] == ["Ô tô"] and k["viec"] == ["Xe dừng, đỗ lâu"])
c = moi("nguoc_chieu")
for i in range(16): k = kh(c, xemay(.05 + .025 * i, .5) + xemay(.1 + .025 * i, .8), i * .25)
do = [d for d in k["ds"] if d["muc"] == "do"]
kt(f"C4: khung đỏ ghi đúng VIỆC vi phạm; xe đi đúng chỉ khoanh mờ không nhãn — {[(d['muc'], d['nhan']) for d in k['ds']]}", len(do) == 1 and "ngược chiều" in do[0]["nhan"] and all(d["nhan"] == "" for d in k["ds"] if d["muc"] == "xam"))
kt("C5: màn ngoài nhận đủ các làn + mũi tên để vẽ", len(k["lan"]) == 2 and k["lan"][0]["huong"] == LAN[0]["huong"])
kt("C6: cam cài kiểu cũ (chưa lưu lại) vẫn chạy động cơ cũ", (K.ai_luu("d", "1", 900, A.tao_luat("duong")), "viec" not in json.loads(K.ai_khung_ve_json("d", "1", 900, "[]", W, H, T0)))[1])
c = moi("dung_lau", gio="dem"); import time as _t
kt("C7: chọn 'chỉ ban đêm' thì ban ngày không canh", V.CanhViec(K.ai_doc("d", "1", c)).dang_canh(12.0) is False and V.CanhViec(K.ai_doc("d", "1", c)).dang_canh(23.0) is True)
tin = V.soan_tin({"loai": "nguoc_chieu", "ten": "Xe đi ngược chiều", "noi_dung": "Xe máy, làn 1", "luc": 1797312441.0}, "Cam 1", "TT05", "https://maps.google.com/?q=11,107")
kt(f"C8: tin gửi đi đủ việc · chỗ · giờ · chi tiết · bản đồ — {tin!r}", all(x in tin for x in ("XE ĐI NGƯỢC CHIỀU", "TT05", "Cam 1", "Xe máy, làn 1", "maps.google")) and "2026" in tin)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_ai_viec · đường mô phỏng, chưa đo trên cam thật")
