# 16/12/2026 22:24 (anh Huan, điểm 42 TT12, hình + tên miền đúng của điểm): "app chỉ mới ghi nhận một điểm… kiểm tra chuyên sâu".
# GỐC: điểm ghi 1 cam (file hoặc hồ sơ lượt cài dở), cổng 8080 im, cổng 8081 có cam → app coi cam ở 8081 là "cam 1 đổi cổng", XOÁ chỗ cổng 8080 rồi báo 1/1 ĐẠT.
#   8081 là cổng quy ước của CAM 2 → phải giữ là cam 2, và báo cam 1 (8080) chưa thông + chỉ đúng nút mở thêm cam qua modem.
#  D1 điểm 1 cam: 8080 im + 8081 có cam → 2 ô: cam 1 chưa thông, cam 2 có hình; không báo ĐẠT / 1/1
#  D2 hồ sơ lượt cài dở chỉ có 1 cam → như D1;  D3 8080 từ chối cũng vậy
#  D4 người dùng đã xác nhận điểm chỉ có 1 cam (so_thuc) → giữ như cũ 1/1;  D5 cổng ngoài quy ước (8088, PTZ điểm 38) → giữ như cũ
#  D6 đủ 2 cam 8080 + 8081 → 2/2 đạt như cũ;  D7 app không đoán cam của điểm khác
import os, sys, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
G = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(G, "..", "app/src/main/python"))
import camlink_tuxa as T, camlink_dt as C, camlink_oryza, socket
def kt(ten, dk, them=""):
    assert dk, "HỎNG: " + ten + " — " + str(them)
    print("✓ " + ten)
MO, KIEU = set(), ["im_lang"]
T.cham_tg = lambda h, p, *a, **k: ("mo", 20) if p in MO else (KIEU[0], 4000)
T.cham = lambda h, p, *a, **k: "mo" if p in MO else KIEU[0]
T._ip_noi_bo = lambda ip: False; T.mang_dien_thoai_ok = lambda: True; T.time.sleep = lambda s: None
socket.gethostbyname = lambda d: "14.0.0.9"; camlink_oryza.la_oryza = lambda h, p, *a: p in MO and p != 4433
class Ov:      # cam trả lời ONVIF nhưng chậm → có ô cam thật, không cần hình cho bài này
    def __init__(s, h, p, *a, **k): s.p = p
    def co(s): return s.p in MO and s.p != 4433
    def thong_tin(s): raise TimeoutError("chậm")
C.Onvif = Ov
def chay(mo, d=None, ho_so=None, kieu="im_lang", cap=None):
    MO.clear(); MO.update(mo); KIEU[0] = kieu
    dm = dict({"ten": "TT12", "domain": "tt-a.ddns.net", "so": 1}, **(d or {}))
    r = T.kiem_du_an(tempfile.mkdtemp(), {"ten": "x", "diem": {"43": dm}, "ho_so": {"43": ho_so} if ho_so else {}, "cap_ip": {"43": cap} if cap else {}}, "x", {}, lambda t: None, tu_sua=False)
    return r["diem"][0]
def dung(p):
    c = {x["so"]: x for x in p["cam"]}
    return sorted(c) == [1, 2] and c[2]["http"] == 8081 and c[1]["http"] == 8080 and c[1]["muc"] != "xanh" and "8080" in c[1]["nguyen_nhan"] and \
        ("Mở thêm cam qua modem" if 4433 in MO else "Cài điểm này") in " ".join(c[1]["viec"]) and p["tong"] != "ĐẠT" and "doi_port" not in c[2]
for ten, a in (("D1: file ghi 1 cam, chỉ 8081 lên → cam 2 có hình, cam 1 (8080) chưa thông", {}), ("D2: hồ sơ lượt cài dở ghi 1 cam → như D1", {"ho_so": {"cam": [{"so": 2, "ip": "192.168.1.201"}]}}),
               ("D3: modem từ chối 8080 → như D1", {"kieu": "tu_choi"})):
    p = chay({8081, 5541}, **a); kt(ten, dung(p), [(c["so"], c["http"], c["nhan"], c["nguyen_nhan"], c["viec"]) for c in p["cam"]])
p = chay({8081, 5541, 4433}); kt("D1b: trang modem mở ở 4433 → chỉ đúng nút Mở thêm cam qua modem", False if not dung(p) else True, p["cam"])
p = chay({8081, 5541}, {"so_thuc": 1}); kt("D2b: số cam app TỰ ghi lúc cài dở không phải người dùng chốt → vẫn như D1", dung(p), p["cam"])
p = chay({8081, 5541}, {"so_thuc": 1, "so_tay": True}); kt("D4: đã xác nhận điểm chỉ có 1 cam → giữ 1 ô", len(p["cam"]) == 1 and p["cam"][0]["so"] == 1)
p = chay({8088, 554}); kt("D5: cổng ngoài quy ước 8088 → vẫn là cam 1 đổi cổng", len(p["cam"]) == 1 and p["cam"][0]["so"] == 1 and p["cam"][0]["http"] == 8088)
p = chay({8080, 8081, 554, 5541}, {"so": 2}); kt("D6: đủ 2 cam → cam 1, cam 2", [(c["so"], c["http"]) for c in p["cam"]] == [(1, 8080), (2, 8081)])
kt("D7: app không đoán cam của điểm khác", "có thể là cam" not in open(T.__file__, encoding="utf-8").read())
# 17/12/2026 07:26 (anh Huan: "có thể đã cài cam nhưng chưa lưu cấu hình nên app chỉ mới ghi nhận một điểm") — đúng: hồ sơ lượt cài dở ghi 1 cam thì app lấy luôn 1, bỏ số LiteMark
def hai(p): return [c["so"] for c in p["cam"]] == [1, 2] and p["tong"] != "ĐẠT" and p["cam"][0]["muc"] != "do"
HS1 = {"cam": [{"so": 1, "ip": "192.168.1.200"}]}
p = chay({8080, 554}, {"so": 2}, HS1); kt("E1: LiteMark ghi 2, lượt cài dở lưu 1 cam, chỉ 8080 lên → vẫn 2 ô, không báo 1/1 đạt", hai(p), [(c["so"], c["nhan"]) for c in p["cam"]])
p = chay({8080, 554}, {"so": 2, "so_thuc": 1}, HS1); kt("E2: số 1 do app TỰ đếm lúc cài dở không đè số 2 của LiteMark", hai(p), p["so"])
p = chay({8080, 554}, {"so": 1}, HS1, cap={"aa": {"so": 0, "xong": True}, "bb": {"so": 1, "xong": False}}); kt("E3: app bị tắt giữa lúc cài cam 2 (sổ cấp IP còn 2 cam) → 2 ô", hai(p), p["so"])
p = chay({8080, 554}, {"so": 1, "so_thuc": 1, "so_tay": True}, HS1, cap={"bb": {"so": 1}}); kt("E4: người dùng đã chốt 1 cam → giữ 1/1", len(p["cam"]) == 1, p["so"])
p = chay({8081, 5541, 4433}); kt("E5: modem mở 4433 → có nút Sửa từ xa tự thêm luật cho cam thiếu", p["cam"][0]["sua"] == ["them_nat"] and p.get("cua_modem") == 4433, p["cam"][0]["sua"])
p = chay({8081, 5541}); kt("E6: modem không mở ra ngoài → không mời Sửa từ xa", p["cam"][0]["sua"] == [])
print("KẾT QUẢ: đạt")
