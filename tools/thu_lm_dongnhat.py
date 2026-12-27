# 27/12/2026 — anh Huan mở LiteMark (Tân Triều 2): ghim 46 TT50 vẫn ghi "Tên miền: …duongso7kcn · cài lúc 18/12" dù bên CamLink đã bỏ / đổi;
# lỗi của TT42 (không còn ghim trên LiteMark, CamLink còn nhớ số 20) từng hiện trên ghim 20 của TT32; và bản 2.40.1 còn che lỗi thật của ghim 20.
# Chốt 22:28: (1) đổi / gắn tên miền hoặc bỏ điểm → dòng "Tên miền" trên ghim đổi theo ngay; (2) điểm không còn ghim thì không gửi gì lên số ghim cũ,
# không che lỗi thật của ghim đang mang số đó; (3) vừa đổi tên miền là cảnh báo theo tên miền cũ trên ghim được xoá, không chờ lượt quét sau.
# Dữ liệu dựng theo đúng dạng file Xuất Excel 25/12 17:49 (hai điểm cùng số 20). Không gọi mạng: hàm gửi được thay bằng hàm ghi lại.
import os, sys, json, shutil
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../app/src/main/python'))
import camlink_tuxa as T, camlink_core as K, camlink_litemark as L

G = os.path.join(__import__("tempfile").gettempdir(), "camlink_thu", "lmdongnhat"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
K.khoi_tao(G)
dat = 0
def kt(ten, dk):
    global dat
    assert dk, "HỎNG: " + ten
    dat += 1; print("✓", ten)

gui = []
L._goi = lambda duong, than=None, *a, **k: (gui.append((duong, json.loads(json.dumps(than)))), {"ok": True})[1]
ma = "dn"
def diem(ten, dom, so, lm, **them):
    return {"ten": ten, "domain": dom, "so": so, "bs": 0, "u": "", "p": "", "lm_stt": lm, "so_lm": lm, "lm_chac": True, **them}
da = {"ten": "DN", "nguon": "litemark",
      "diem": {"32": diem("TT32", "bhx.ddns.net", 3, "20", lm_id="g32"),
               "42": diem("TT42", "congquandoi.ddns.net", 1, "20", lm_mat=True),          # không còn ghim trên LiteMark, còn nhớ số 20
               "50": diem("TT50", "duongso7.ddns.net", 2, "46", lm_id="g50"),
               "14": diem("TT14", "xomrach1.ddns.net", 2, "47", lm_id="g14")},
      "kho_ddns": [{"no": "1", "ten": "bhx", "domain": "bhx.ddns.net", "u": "", "p": "", "dung": "32"}, {"no": "2", "ten": "cqd", "domain": "congquandoi.ddns.net", "u": "", "p": "", "dung": "42"},
                   {"no": "3", "ten": "ds7", "domain": "duongso7.ddns.net", "u": "", "p": "", "dung": "50"}, {"no": "4", "ten": "xr1", "domain": "xomrach1.ddns.net", "u": "", "p": "", "dung": "14"},
                   {"no": "5", "ten": "xr2", "domain": "xomrach2.ddns.net", "u": "", "p": "", "dung": ""}],
      "toa_do": {"32": [10.98, 106.84], "42": [10.95, 106.81], "50": [11.04, 106.82], "14": [11.03, 106.81]}}
K._ghi_du_an(ma, da)
L.noi(ma, {"id": "ct1", "ten": "DN"})

def p(stt, ten, dom, muc, n):
    return {"stt": stt, "ten": ten, "domain": dom, "muc": muc, "tong": f"{n if muc == 'xanh' else 0}/{n} cam đạt",
            "cam": [{"so": i + 1, "http": 8080 + i, "muc": muc, "nhan": "", "nguyen_nhan": "", "viec": []} for i in range(n)]}
def kq(*ds):
    return {"diem": list(ds), "tong_cam": sum(len(x["cam"]) for x in ds), "dat": sum(len(x["cam"]) for x in ds if x["muc"] == "xanh")}
def tin(k):
    gui.clear()
    L.goi_canh_bao(ma, k, "thu", lambda *_: None, K._doc_du_an(ma))
    return [x[1] for x in gui if x[0].endswith("/canh-bao")][-1]
loi = lambda t: {str(x["stt"]): x for x in t["diem"]}

# ---- (2) điểm không còn ghim trên LiteMark
t = tin(kq(p("32", "TT32", "bhx.ddns.net", "xanh", 3), p("42", "TT42", "congquandoi.ddns.net", "do", 1), p("50", "TT50", "duongso7.ddns.net", "do", 2), p("14", "TT14", "xomrach1.ddns.net", "xanh", 2)))
kt("D1: điểm không còn ghim (TT42, nhớ số 20 cũ) hỏng → KHÔNG gửi lỗi lên ghim 20 đang là của TT32", "20" not in loi(t) and "20" in t["diem_dat"])
kt("D1: ghim còn thật (46) vẫn báo lỗi của chính nó như cũ", loi(t).get("46", {}).get("domain") == "duongso7.ddns.net")
t = tin(kq(p("32", "TT32", "bhx.ddns.net", "do", 3), p("42", "TT42", "congquandoi.ddns.net", "do", 1)))
kt("D2: TT32 hỏng thật → ghim 20 mang lỗi của TT32, không lẫn tên miền của TT42", loi(t).get("20", {}).get("domain") == "bhx.ddns.net" and "20" not in t["diem_dat"])
K.bo_diem(ma, "42"); K._LM_BO and K._LM_BO.join(10)
kt("D3: bấm 'Điểm đã bỏ' cho điểm không còn ghim → không ghi gì lên ghim số 20 (ghim đó là của TT32)", not [x for x in gui if "/diem/20/gan" in x[0]])
t = tin(kq(p("32", "TT32", "bhx.ddns.net", "do", 3)))
kt("D4: TT42 đã bỏ + TT32 hỏng thật → lỗi của ghim 20 KHÔNG bị che (lỗi của bản 2.40.1)", "20" in loi(t) and "20" not in t["diem_dat"])

# ---- (1) + (3) bỏ điểm còn ghim, đổi tên miền
T.ghi_lich_su(G, ma, kq(p("32", "TT32", "bhx.ddns.net", "xanh", 3), p("50", "TT50", "duongso7.ddns.net", "do", 2), p("14", "TT14", "xomrach1.ddns.net", "xanh", 2)))
gui.clear()
K.bo_diem(ma, "50"); K._LM_BO.join(10)
g = [x[1] for x in gui if x[0].endswith("/diem/46/gan")]
kt("D5: bỏ điểm còn ghim (46) → ghi ngay lên ghim 46: tên miền trống (dòng 'Tên miền' cũ không nằm lại)", len(g) == 1 and g[0]["domain"] == "" and g[0]["mac"] == [])
cb = [x[1] for x in gui if x[0].endswith("/canh-bao")]
kt("D5: và cảnh báo của ghim 46 được xoá như 2.40.1", cb and "46" in cb[-1]["diem_dat"] and "46" not in loi(cb[-1]))
gui.clear()
K.khoi_phuc_diem(ma, "50"); K._LM_BO.join(10)
g = [x[1] for x in gui if x[0].endswith("/diem/46/gan")]
kt("D6: khôi phục → ghim 46 có lại tên miền của điểm", len(g) == 1 and g[0]["domain"] == "duongso7.ddns.net")

gui.clear()
r = K.dat_ten_mien_tay(ma, "50", "xomrach9.ddns.net"); K._LM_BO.join(10)
g = [x[1] for x in gui if x[0].endswith("/diem/46/gan")]
kt("D7: nhập tay tên miền mới cho điểm → ghim 46 đổi theo ngay", r == "" and len(g) == 1 and g[0]["domain"] == "xomrach9.ddns.net")
cb = [x[1] for x in gui if x[0].endswith("/canh-bao")]
kt("D8: cảnh báo đỏ theo tên miền CŨ trên ghim 46 được xoá ngay, không chờ lượt quét sau", cb and "46" in cb[-1]["diem_dat"] and "46" not in loi(cb[-1]))
kt("D8: ghim khác (20, 47) giữ nguyên trạng thái", "20" in cb[-1]["diem_dat"] and "47" in cb[-1]["diem_dat"])
t = tin(kq(p("50", "TT50", "xomrach9.ddns.net", "do", 2)))
kt("D9: quét lại bằng tên miền MỚI mà vẫn hỏng → ghim 46 báo lỗi thật (không che)", loi(t).get("46", {}).get("domain") == "xomrach9.ddns.net")

gui.clear()
i = next(i for i, k in enumerate(K._doc_du_an(ma)["kho_ddns"]) if k["domain"] == "xomrach2.ddns.net")
K.gan_ten_mien(ma, "50", i); K._LM_BO.join(10)
g = [x[1] for x in gui if x[0].endswith("/diem/46/gan")]
kt("D10: chọn tên miền trong danh sách → ghim 46 đổi theo", len(g) == 1 and g[0]["domain"] == "xomrach2.ddns.net")
gui.clear()
i = next(i for i, k in enumerate(K._doc_du_an(ma)["kho_ddns"]) if k["domain"] == "xomrach1.ddns.net")
K.chuyen_ten_mien(ma, "50", i); K._LM_BO.join(10)
g = {x[0].split("/diem/")[1].split("/")[0]: x[1] for x in gui if x[0].endswith("/gan")}
kt("D11: chuyển tên miền từ điểm khác sang → ghim nhận (46) có tên mới, ghim mất (47) thành trống", g.get("46", {}).get("domain") == "xomrach1.ddns.net" and g.get("47", {}).get("domain") == "")
T.ghi_lich_su(G, ma, kq(p("14", "TT14", "xomrach1.ddns.net", "do", 2), p("50", "TT50", "xomrach1.ddns.net", "xanh", 2)))
t = tin(T.doc_lich_su(G, ma))
kt("D11b: điểm vừa bị chuyển mất tên miền (47) → cảnh báo cũ theo tên miền đó được xoá, không nằm lại mãi (điểm không còn được quét)", "47" in t["diem_dat"] and "47" not in loi(t))
dx = K._doc_du_an(ma); dx["diem"]["9"] = {"ten": "TT13", "domain": "", "so": 2, "bs": 0, "u": "", "p": "", "lm_stt": "43", "so_lm": "43"}; K._ghi_du_an(ma, dx)
t = tin(kq(p("9", "TT13", "loichinh.ddns.net", "do", 2)))
kt("D11c: điểm chưa gắn tên miền trong app (kiểu TT13) mà có kết quả kiểm hỏng → vẫn báo lỗi như cũ, không tự xoá", "43" in loi(t))
kt("D12: không lần nào ghi lên số ghim 20 thay cho điểm không còn ghim", not [x for x in gui if "/diem/20/gan" in x[0]])
print(f"KẾT QUẢ: {dat} mục đạt — thu_lm_dongnhat")
