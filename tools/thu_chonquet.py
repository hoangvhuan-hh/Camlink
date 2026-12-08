# CHỌN ĐIỂM QUÉT + HIỆN HÌNH SAU LƯỢT 1 — anh Huan chốt 07/12/2026:
#  Q1  dự án kiểu Tân Triều (nhiều điểm có tên miền nhưng mới cài vài điểm): danh sách chọn điểm TICK SẴN đúng các điểm đã cài
#  Q2  chỉ quét điểm được chọn (điểm không chọn không hề được chạm tới), app nhớ lựa chọn cho lần sau
#  Q3  có điểm im lặng: bảng (LUOT1_XONG) hiện NGAY khi xong lượt 1, có cam xanh kèm ảnh, TRƯỚC khi lượt 2 xong;
#      lượt 2 đo xong từng điểm thì gửi chi tiết (RADA_CT) để thẻ tự cập nhật
#  Q4  lịch sử kiểm không làm mất dấu "đã cài" của điểm không quét lần này
import os, sys, json, shutil, tempfile, time
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gialap_onvif as S, camlink_tuxa as T, camlink_core as K, camlink_dt as C

G = os.path.join(tempfile.gettempdir(), "camlink_thu", "chonquet"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
K.khoi_tao(G)
T.mang_dien_thoai_ok = lambda *a, **k: True
T.time.sleep = (lambda f: (lambda s: f(min(s, 1))))(T.time.sleep)
C.doc_cai_dat = lambda: {"cam_user": "admin", "cam_pw": "Abc@12345"}
hong = []
def kt(ten, dk):
    print(("✓ " if dk else "✖ TRƯỢT: ") + ten)
    if not dk:
        hong.append(ten)

# 10 điểm có tên miền: 1–3 có cam thật, 4–5 đã cài nhưng đang im lặng (mất mạng), 6–10 chưa cài (cũng im lặng)
IM = {f"127.0.8.{p}" for p in range(4, 11)}
for p in (1, 2, 3):
    c = S.Cam(f"127.0.8.{p}"); c.http, c.rtsp = 8080, 554; c.model = "OR-IPC-B4"; c.mac = "78:CE:A5:00:%02X:01" % p; S.bat(c)
diem = {str(p): {"ten": f"Điểm {p}", "domain": f"127.0.8.{p}", "so": 1, "u": "", "p": ""} for p in range(1, 11)}
ma = "cq"
da = {"ten": "Chọn quét", "diem": diem, "da_xong": {"1": "x"}, "vet": {"4": {"mac": "AA"}, "5": {"mac": "BB"}}}
K._ghi_du_an(ma, da)
with open(T._f_lich_su(G, ma), "w", encoding="utf-8") as fh:      # lần kiểm trước: điểm 2, 3 có cam lên
    json.dump({"luc": "08:00 07/12/2026", "diem": [{"stt": s, "domain": f"127.0.8.{s}", "muc": "xanh", "do_luc": 0,
               "cam": [{"so": 1, "http": 8080, "muc": "xanh"}]} for s in ("2", "3")]}, fh)

dem_cham = {}
_cham_goc = T.cham
def _cham(host, port, cho=4):
    dem_cham[host] = dem_cham.get(host, 0) + 1
    if host in IM:
        with T._GIOI_HAN:
            time.sleep(min(cho, 1.5))
        return "im_lang"
    return _cham_goc(host, port, cho)
T.cham = _cham

# Q1
ds = json.loads(K.tuxa_chon_diem(ma))
tick = sorted((x["stt"] for x in ds if x["tick"]), key=int)
kt(f"Q1: tick sẵn đúng 5 điểm đã cài (1 cài bằng app, 2–3 từng lên, 4–5 từng thấy MAC) — được {tick}", tick == ["1", "2", "3", "4", "5"])
kt("Q1: mỗi dòng nêu lý do đã cài / chưa cài để anh tự quyết tick thêm", all(("da_cai" in x) for x in ds) and len(ds) == 10)

# Q2 + Q3
NK = []
t0 = [0]
def log(s):
    NK.append((time.time(), s))
dem_cham.clear()   # 2.17.7: hộp chọn (Q1) được gõ nhanh 1 cổng; phần QUÉT sau đó không được chạm điểm không chọn
kq = json.loads(K.tuxa_kiem(ma, log, False, json.dumps(tick)))
cham_ngoai = sorted(h for h in dem_cham if h.startswith("127.0.8.") and int(h.split(".")[-1]) > 5)
kt(f"Q2: điểm không chọn (6–10) không bị chạm cổng nào — bị chạm: {cham_ngoai}", not cham_ngoai)
kt("Q2: kết quả chỉ gồm 5 điểm được chọn", sorted((p["stt"] for p in kq["diem"]), key=int) == tick)
kt("Q2: app nhớ lựa chọn", sorted((x["stt"] for x in json.loads(K.tuxa_chon_diem(ma)) if x["tick"]), key=int) == tick)
l1 = next(((t, s) for t, s in NK if s.startswith("LUOT1_XONG ")), None)
kt("Q3: có bảng sau lượt 1 (LUOT1_XONG)", l1 is not None)
if l1:
    b = json.loads(l1[1][11:])
    xanh = [p["stt"] for p in b["diem"] if any(c["muc"] == "xanh" and c.get("anh") for c in p["cam"])]
    kt(f"Q3: bảng lượt 1 có cam xanh kèm ảnh ở điểm 1–3 — được {sorted(xanh)}", sorted(xanh) == ["1", "2", "3"])
    kt("Q3: bảng lượt 1 báo số điểm còn đang đo lại", b.get("dang_luot2") == 2)
    cuoi = {}
    for t, s in NK:
        if s.startswith("RADA_CT 4|") or s.startswith("RADA_CT 5|"):
            cuoi[s[8]] = t
    i_l1 = next(i for i, (t, s) in enumerate(NK) if s.startswith("LUOT1_XONG "))
    i_l2 = next((i for i, (t, s) in enumerate(NK) if "Lượt 2: đo lại" in s and s.startswith("TIEN_DO")), -1)
    kt("Q3: bảng lượt 1 hiện TRƯỚC khi lượt 2 bắt đầu đo lại, chi tiết cuối của điểm im lặng (4, 5) gửi SAU đó",
       0 <= i_l1 < i_l2 and len(cuoi) == 2 and all(t >= l1[0] for t in cuoi.values()))
# Q4
ls = K._lich_su_kiem(ma)
kt("Q4: lịch sử vẫn giữ điểm 2, 3 'đã cài' dù lần sau anh bỏ tick", bool(K.diem_da_cai(K._doc_du_an(ma), "2", ls)))
# Q5: tự mở màn / vào từ thẻ điểm lỗi (không qua hộp chọn) → quét đúng các điểm đang tick, không quét điểm chưa cài
dem_cham.clear()
kq5 = json.loads(K.tuxa_kiem(ma, lambda s: None, False, None))
kt("Q5: tự mở (không chọn) → chỉ quét điểm đang tick", sorted((p["stt"] for p in kq5["diem"]), key=int) == tick
   and not [h for h, n in dem_cham.items() if int(h.split(".")[-1]) > 5 and n > 1])   # 2.17.7: chỉ được GÕ NHANH 1 cổng (tìm điểm cài tay), không quét
# Q6 (anh Huan 08/12 14:17): điểm thợ CÀI TAY, lần quét hôm qua cam chưa lên kịp nên bị đỏ (không có dấu hiệu "đã cài"), nay cam đã lên
#     → mở hộp chọn: app gõ nhanh tên miền, thấy cam trả lời → TỰ TICK, ghi lý do "cam đang trả lời"
c11 = S.Cam("127.0.8.11"); c11.http, c11.rtsp = 8080, 554; c11.model = "OR-IPC-B4"; c11.mac = "78:CE:A5:00:11:01"; S.bat(c11)
da = K._doc_du_an(ma)
da["diem"]["11"] = {"ten": "Điểm 11 (cài tay)", "domain": "127.0.8.11", "so": 1, "u": "", "p": ""}
K._ghi_du_an(ma, da)
import time as _t
t0 = _t.time()
ds6 = {x["stt"]: x for x in json.loads(K.tuxa_chon_diem(ma))}
kt(f"Q6: điểm cài tay cam đang lên → tự tick, lý do 'cam đang trả lời' — {ds6.get('11', {}).get('tick')} · {ds6.get('11', {}).get('da_cai', '')[:40]} · {round(_t.time() - t0, 1)} giây",
   ds6.get("11", {}).get("tick") is True and "trả lời" in ds6["11"].get("da_cai", ""))
kt("Q6: điểm im lặng không có dấu hiệu (6–10) vẫn để trống", all(not ds6[k]["tick"] for k in ("6", "7", "8", "9", "10")))
kt(f"Q6: gõ nhanh cả dự án không quá 8 giây — {round(_t.time() - t0, 1)}", _t.time() - t0 <= 8)
# Q7: Giám sát nói đúng phạm vi — kết quả mang số điểm có tên miền của dự án để tiêu đề ghi "đã quét X/Y điểm"
gs = json.loads(K.tuxa_gan_nhat(ma))
kt(f"Q7: kết quả cho Giám sát có số điểm có tên miền của dự án — {gs.get('so_diem_tm')}", gs.get("so_diem_tm") == 11)
S.tat_het()
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Chọn điểm quét + hiện hình sau lượt 1: đạt")
