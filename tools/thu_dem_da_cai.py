# SỐ a/b Ở TRANG CHỦ — anh Huan 16/12/2026 15:43 + 17:44: "a là số cam đã cấu hình (dù đang mất điện, mất mạng), b là tổng cam dự án theo hồ sơ"; màn hiện 52/94 là sai.
#  b sai: hồ sơ LiteMark hiện tại 85 cam, app cộng cả điểm KHÔNG CÒN trên LiteMark (TT40, TT23 cũ) và số cũ của điểm nay chưa ghi số.
#  a sai: lượt cài sau bị dừng xoá mất cam đã cài lượt trước; cam xem được qua tên miền sau khi cài không được tính; kiểm lại một điểm chưa nằm trong lần quét thì kết quả bị bỏ.
import os, sys, re, json, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K; K.khoi_tao(tempfile.mkdtemp(prefix="camlink_dc_"))
import camlink_litemark as L, camlink_tuxa as T, camlink_dt as C
dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten, flush=True)
goc = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "thu_tantrieu.py"), encoding="utf-8").read()
P = eval(re.search(r"^P\s*=\s*(.+?)(?=^\w)", goc, re.S | re.M).group(1))      # 49 ghim thật lúc app nhận dự án (08/12)
# 50 ghim thật trên LiteMark lúc 16/12 17:26
N="""1,TT24,1.0135,.8535,1 2,TT25,1.0137,.8547,3 3,TT43,1.0140,.8568,2 4,TT26,1.0135,.8542,1 5,TT22,1.0124,.8460,4 6,TT21,1.0118,.8423,1 7,TT20,1.0117,.8421,1 8,TT29,0.9849,.8466,3 9,TT31,0.9785,.8473,2 10,TT30,0.9784,.8478,2 11,-,0.9756,.8503,2 12,-,0.9727,.8525,2 13,TT37,0.9664,.8518,1 14,TT49,0.9650,.8442,2 15,TT36,0.9645,.8437,2 16,TT38,0.9639,.8415,1 17,TT48,0.9636,.8402,1 18,TT39,0.9631,.8376,3 19,TT47,0.9625,.8358,1 20,TT32,0.9802,.8400,3 21,CAM_TAM_CAO_2,0.9867,.8224,0 22,TT41,0.9769,.8004,2 23,TT08,0.9813,.7993,1 24,TT07,0.9815,.7991,2 25,TT28,0.9875,.7999,3 26,TT09,0.9941,.8019,3 27,TT35,0.9963,.8046,2 28,TT05,0.9987,.8065,1 29,TT06,0.9994,.8066,1 30,TT04,0.9992,.8072,1 31,TT03,0.9991,.8095,2 32,TT01,0.9972,.8132,2 33,TT02,0.9974,.8132,2 34,TT34,1.0046,.8204,2 35,TT33,1.0044,.8208,2 36,TT18,1.0098,.8297,2 37,TT17,1.0115,.8296,1 38,TT16,1.0125,.8295,1 39,TT11,1.0072,.8034,1 40,TT10,1.0074,.8029,1 41,TT46,1.0078,.7802,2 42,TT12,1.0291,.8162,1 43,TT13,1.0295,.8165,2 44,-,1.0322,.8306,0 45,TT44,1.0353,.8438,2 46,TT50,1.0428,.8215,2 47,TT14,1.0385,.8153,1 48,TT15,1.0381,.8147,1 49,TT27,1.0451,.8171,2 50,TT45,1.0564,.8014,2"""
G=[]
for x in N.split():
    a,t,la,lo,n=x.split(',')
    G.append({"stt":int(a),"id":"g"+a,"ten":"" if t=="-" else t,"lat":10+float(la),"lng":106+float(lo),"so_camera":int(n),"so_camera_bs":0})

K.luu_cai_dat("admin", "Thu@12345", "admin", "Thu@12345")
L._goi = lambda *a, **k: {"ten": "Tân Triều 2", "diem": [{"stt": p[0], "ten": p[5], "lat": p[1], "lng": p[2], "so_camera": p[3], "so_camera_bs": p[4]} for p in P]}
ma = "tan-trieu-2"
da = L.tao_du_an_tu_lm("f7", "", lambda s: None); da["ten"] = "Tân Triều 2"; K._ghi_du_an(ma, da)
L._goi = lambda *a, **k: {"ten": "Tân Triều 2", "diem": G}
stt = lambda ten: next(s for s, d in K._doc_du_an(ma)["diem"].items() if d["ten"] == ten)
cu40 = stt("TT40"); x = K._doc_du_an(ma); x["ho_so"] = {cu40: {"cam": [{"so": 1, "ok": True}]}}; K._ghi_du_an(ma, x)
K.lam_moi_so_ghim(ma, lambda s: None, ep=True)
td = lambda: json.loads(K.tien_do_du_an(ma))
kt("B1: tổng b = đúng 85 cam của hồ sơ LiteMark hiện tại", td()["tong"] == 85, td()["tong"])
ct = json.loads(K.chi_tiet_tien_do(ma))
kt("B2: điểm không còn trên LiteMark (TT40, TT23) không tính vào a lẫn b, vẫn hiện riêng kèm số cam từng cài", {r["ten"]: r["cai"] for r in ct if r["mat"]} == {"TT40": 1, "TT42": 0, "TT23": 0} and td()["da_cai"] == 0, [r for r in ct if r["mat"]])
kt("B3: điểm LiteMark chưa ghi số cam được nêu ra", td()["chua_ghi_so"] == 2)
kt("B4: danh sách từng điểm cộng lại đúng bằng a/b", sum(r["tong"] for r in ct if not r["mat"]) == 85)
kt("B5: không xoá dữ liệu điểm cũ", "TT40" in [d["ten"] for d in K._doc_du_an(ma)["diem"].values()])
# a: một điểm 2 cam cài trọn, lượt sau dừng giữa chừng
def luot(s, cam, dung):
    def chay(*a, **k):
        C.KQ_CUOI.clear(); C.KQ_CUOI.update(stt=s, domain="", cam=cam, bao_cao=[]); C.DUNG.clear(); C.DUNG.update(dung)
    cu, C.chay = C.chay, chay
    try: K.chay(ma, s, "", "", lambda t: None)
    finally: C.chay = cu
x = K._doc_du_an(ma)
for t in ("TT31", "TT30", "TT25", "TT22"): x["diem"][stt(t)].update(domain=t.lower() + ".ddns.net", u="u", p="p")
K._ghi_du_an(ma, x)
c = lambda i, ok=True: {"so": i, "ip": f"192.168.1.{199 + i}", "mac": f"m{i}", "ok": ok}
s31 = stt("TT31"); luot(s31, [c(1), c(2)], {})
kt("A1: cài trọn 2 cam → a = 2", td()["da_cai"] == 2, td())
luot(s31, [], {"buoc": "wifi", "loai": "loi", "cau": "mất WiFi"})
kt("A2: lần sau vào cài lại bị dừng giữa chừng → 2 cam đã cấu hình vẫn tính", td()["da_cai"] == 2, td())
s25 = stt("TT25"); luot(s25, [c(1), c(2), c(3, False)], {"buoc": "cau_hinh", "loai": "rtsp", "cau": "x"})
kt("A3: điểm 3 cam mới cấu hình được 2 → tính 2", td()["da_cai"] == 4, td())
# cam cài tay: xem được qua tên miền / kiểm lại một điểm chưa từng nằm trong lần quét
s30 = stt("TT30"); json.dump({"domain": "tt30.ddns.net", "cam": [{"so": 1, "ngoai": True}, {"so": 2, "ngoai": True}]}, open(K._file_so_do(ma, s30), "w"))
kt("A4: cam đã xem được qua tên miền của điểm → tính là đã cài", td()["da_cai"] == 6, td())
s22 = stt("TT22"); T.ghi_lich_su(K.GOC, ma, {"luc": "15/12/2026 17:49", "diem": []})
T.kiem_du_an = lambda *a, **k: {"luc": "16/12 18:00", "diem": [{"stt": s22, "ten": "TT22", "muc": "do", "cam": [{"so": i, "muc": "xanh" if i < 4 else "do"} for i in (1, 2, 3, 4)]}]}
K.ho_so_tu_dong = lambda *a, **k: None
K.tuxa_kiem_diem(ma, s22, lambda t: None)
kt("A5: kiểm lại một điểm chưa có trong lần quét trước → 3 cam lên được tính, không bị bỏ", td()["da_cai"] == 9, td())
T.sua_lich_su(K.GOC, ma, lambda ls: [y.update(muc="do") for q in ls["diem"] + list((ls.get("ngoai_luot") or {}).values()) for y in q["cam"]] and None)
kt("A6: sau đó mất điện cả điểm → vẫn 9 cam đã cài", td()["da_cai"] == 9, td())
kt("A7: điểm chưa cài không bị tính là 'điểm lỗi'; điểm đã cài mà rớt thì có", (lambda: (T.sua_lich_su(K.GOC, ma, lambda ls: ls["diem"].append({"stt": stt("TT45"), "ten": "TT45", "muc": "do", "cam": [{"so": 1, "muc": "do"}]})), td()["diem_loi"] == 1 and [r["stt"] for r in json.loads(K.diem_loi_tat_ca())] == [s22])[1])(), td())
# người dùng sửa tay
K.dat_da_cai(ma, s30, 1); kt("T1: sửa tay số cam đã cài của một điểm", td()["da_cai"] == 8)
K.dat_da_cai(ma, s30, 9); kt("T2: không vượt số cam hồ sơ", td()["da_cai"] == 9)
K.dat_da_cai(ma, s30, 0); luot(s30, [c(1), c(2)], {}); kt("T3: cài lại bằng app thì theo kết quả cài", td()["da_cai"] == 9)
r = next(r for r in json.loads(K.chi_tiet_tien_do(ma)) if r["stt"] == s31)
kt("T4: mỗi dòng nói rõ dựa vào đâu", r["cai"] == 2 and r["tong"] == 2 and r["can_cu"], r)
m = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink/MainActivity.kt"), encoding="utf-8").read()
kt("M1: Trang chủ bấm vào số là ra từng điểm, bấm điểm là sửa được", '"chi_tiet_tien_do"' in m and '"dat_da_cai"' in m)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_dem_da_cai")
