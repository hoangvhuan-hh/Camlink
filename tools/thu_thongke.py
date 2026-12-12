# 2.22.1 — APP TỰ ĐO: tỉ lệ điểm cài trọn ngay lần đầu + số phút mỗi điểm (anh Huan giao 12/12/2026 "còn lại làm đi")
#  Vì sao: điểm "cài tự động" đang được chấm theo cảm nhận và nhật ký lẻ; phải có con số do chính app đếm từ mọi lượt cài thật.
#  Đạt khi:
#   K1  mỗi lượt cài (bấm tay / tự động / cài lại) ghi lại: dự án, điểm, đạt hay chưa, mất bao lâu, do đâu khởi động — lượt bị từ chối vì đang bận KHÔNG tính
#   K2  thống kê đúng: số điểm đã thử, số điểm trọn NGAY lần đầu, tỉ lệ %, phút trung bình của lượt đạt; tách theo dự án
#   K3  chưa có lượt nào → nói rõ chưa có số liệu, không hiện 0% gây hiểu lầm
#   K4  file ghi lượt không nằm trong ketqua/ (không lẫn vào file gửi đi), không chứa mật khẩu, giữ tối đa 500 lượt
#   K5  màn hình: một dòng trong tab Thêm mở đúng nội dung thống kê, gọi lõi ở luồng nền
# Chạy: python3 tools/thu_thongke.py
import os, sys, json, shutil, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
GOC_KHO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(GOC_KHO, "app/src/main/python"))
G = os.path.join(tempfile.gettempdir(), "camlink_thu", "thongke"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
import camlink_core as K, camlink_dt as C
K.khoi_tao(G)
cd = C.doc_cai_dat(); cd.update(cam_user="admin", cam_pw="MkCam@9", modem_pw="MkModem@9"); C.ghi_cai_dat(cd)
hong = []
def kt(ten, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + ten + (f"   [{them}]" if them and not dk else ""))
    if not dk:
        hong.append(ten)
def du_an(ten, n):
    ma = K._ma(K._ten_tu_file(ten + ".xlsx"))
    K._ghi_du_an(ma, {"ten": ten, "diem": {str(i): {"ten": f"Điểm {i}", "domain": f"d{i}.ddns.net", "u": "u", "p": "p", "so": 1} for i in range(1, n + 1)}, "toa_do": {}, "da_xong": {}, "ho_so": {}})
    return ma
tt = du_an("Tan Trieu", 6); pl = du_an("Phu Ly", 3)

kt("K3-: lõi có thong_ke_cai() và thong_ke_cai_chu()", callable(getattr(K, "thong_ke_cai", None)) and callable(getattr(K, "thong_ke_cai_chu", None)))
if hong:
    print("\nKẾT QUẢ: HỎNG (chưa có hàm)"); sys.exit(1)
tk0 = json.loads(K.thong_ke_cai()); chu0 = K.thong_ke_cai_chu()
kt("K3: chưa có lượt cài nào → 0 lượt, không có tỉ lệ; câu chữ nói 'chưa có lượt cài nào' chứ không hiện 0%", tk0["luot"] == 0 and tk0["ti_le"] is None and "Chưa có lượt cài nào" in chu0 and "%" not in chu0, (tk0, chu0))

# đồng hồ giả + lượt cài giả: đặt trước mỗi lượt mất bao nhiêu giây và có đạt không
gio = [1000.0]
K._dong_ho = lambda: gio[0]
kich_ban = {}
def _gia(ma, stt, may_ip, gw, log, nguon=""):
    giay, dat = kich_ban[(ma, str(stt))].pop(0)
    gio[0] += giay
    da = K._doc_du_an(ma)
    if dat:
        da.setdefault("da_xong", {})[str(stt)] = "x"
    else:
        (da.get("da_xong") or {}).pop(str(stt), None)
    K._ghi_du_an(ma, da)
K._chay_that = _gia
def cai(ma, stt, giay, dat, nguon="bấm Cài điểm này"):
    kich_ban.setdefault((ma, str(stt)), []).append((giay, dat))
    return K.chay(ma, str(stt), "", "", lambda s: None, nguon)
# Tân Triều: điểm 1,2,3 trọn ngay lần đầu (4, 6, 8 phút); điểm 4 hỏng lần đầu rồi đạt lần hai; điểm 5 hỏng 2 lần chưa đạt
cai(tt, 1, 240, True); cai(tt, 2, 360, True, "tự cài theo GPS"); cai(tt, 3, 480, True)
cai(tt, 4, 300, False); cai(tt, 4, 600, True, "cài lại")
cai(tt, 5, 200, False); cai(tt, 5, 220, False, "cài lại")
# Phú Lý: điểm 1 trọn lần đầu (10 phút)
cai(pl, 1, 600, True)
# lượt bị từ chối vì đang có lượt khác chạy
K._KHOA_CAI.acquire(); K._DANG_CAI.update(ma=tt, stt="1")
r = K.chay(tt, "6", "", "", lambda s: None, "bấm Cài điểm này")
K._DANG_CAI.clear(); K._KHOA_CAI.release()
tk = json.loads(K.thong_ke_cai())
kt("K1a: 8 lượt cài thật được ghi; lượt bị từ chối vì đang bận KHÔNG tính", r.startswith("BAN|") and tk["luot"] == 8, tk)
kt("K2a: 6 điểm đã thử · 4 điểm trọn NGAY lần đầu · tỉ lệ 67%", (tk["diem"], tk["tron_lan_dau"], tk["ti_le"]) == (6, 4, 67), tk)
kt("K2b: 5 điểm hiện đã đạt (kể cả điểm 4 đạt ở lần hai); phút trung bình của lượt ĐẠT = (4+6+8+10+10)/5 = 7,6", tk["dat"] == 5 and abs(tk["phut_tb"] - 7.6) < 0.05, tk)
d = {x["ma"]: x for x in tk["du_an"]}
kt("K2c: tách theo dự án — Tân Triều 5 điểm thử, 3 trọn lần đầu (60%), 7 lượt; Phú Lý 1 điểm, 1 trọn lần đầu (100%)",
   (d[tt]["diem"], d[tt]["tron_lan_dau"], d[tt]["ti_le"], d[tt]["luot"]) == (5, 3, 60, 7) and (d[pl]["diem"], d[pl]["tron_lan_dau"], d[pl]["ti_le"]) == (1, 1, 100), d)
kt("K1b: ghi cả nguồn khởi động (đếm được bao nhiêu lượt tự cài theo GPS)", tk["theo_nguon"].get("tự cài theo GPS") == 1 and tk["theo_nguon"].get("cài lại") == 2, tk.get("theo_nguon"))
chu = K.thong_ke_cai_chu(); print("   MÀN THỐNG KÊ:"); [print("     " + x) for x in chu.splitlines()]
kt("K2d: câu chữ màn hình có đủ: 4/6 điểm trọn ngay lần đầu (67%), 7,6 phút, từng dự án; và ghi rõ điểm cài tay ngoài app không được tính",
   all(x in chu for x in ("4/6 điểm", "67%", "7,6 phút", "Tan Trieu", "Phu Ly", "không tính")), chu)
f = os.path.join(G, "luot_cai.json")
kt("K4a: file ghi lượt nằm ngoài ketqua/ và không chứa mật khẩu", os.path.exists(f) and not os.path.exists(os.path.join(G, "ketqua", "luot_cai.json"))
   and "MkCam@9" not in open(f, encoding="utf-8").read() and "MkModem@9" not in open(f, encoding="utf-8").read())
for i in range(520):
    cai(pl, 2, 60, i == 519)
kt("K4b: giữ tối đa 500 lượt gần nhất", len(json.load(open(f, encoding="utf-8"))) == 500)
src = open(os.path.join(GOC_KHO, "app/src/main/java/vn/vinalite/camlink/MainActivity.kt"), encoding="utf-8").read()
i = src.find('"Tỉ lệ cài trọn"')
kt("K5: tab Thêm có đúng MỘT dòng 'Tỉ lệ cài trọn', mở hộp thoại lấy chữ từ thong_ke_cai_chu ở luồng nền", src.count('them("📊", "Tỉ lệ cài trọn"') == 1 and "thong_ke_cai_chu" in src[i:i + 700] and "thread" in src[i:i + 400])
print(f"\nKẾT QUẢ: {'ĐẠT' if not hong else 'HỎNG ' + str(len(hong)) + ' mục'} — số liệu dựng bằng lượt cài giả; màn hình chưa thử trên thiết bị thật")
sys.exit(1 if hong else 0)
