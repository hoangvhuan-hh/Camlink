# 16/12/2026 21:43 (anh Huan, điểm 43 TT13): cam thật của TT13 đang khai tên miền của TT12 nên app xếp nó vào điểm 42 "1/1",
# còn điểm 43 bị báo MẤT ĐIỆN trong khi tên miền …-loichinh vẫn ở IP lúc bên cấp tạo (58.187.119.15, mẫu 07/12 cũng vậy) = chưa cam nào giữ.
#  N1 tên miền chung IP với ≥ 2 tên miền khác → "TÊN MIỀN CHƯA GẮN LÊN CAM", không báo mất điện, không bảo gọi nhà mạng
#  N2 điểm cạnh bên có cam ở cổng CAM 2 dù điểm đó chỉ có 1 cam → nói rõ có thể là cam của điểm kia; không tự đổi gì, cam vẫn tính đạt
#  N3 mất điện thật (IP riêng) giữ nguyên; điểm xa không bị gán nhầm; N4 đi qua kiem_du_an thật
import os, sys, json, copy, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app/src/main/python"))
import camlink_tuxa as T
def kt(ten, dk, them=""):
    assert dk, "HỎNG: " + ten + " — " + str(them)
    print("✓ " + ten)
MD = "MẤT ĐIỆN / MẤT MẠNG CẢ ĐIỂM"
TAO = "58.187.119.15"
IP = {"tt-caubachdang2-loichinh.ddns.net": TAO, "tt-ngabaanphat2.ddns.net": TAO, "tt-chogan-xang26.ddns.net": TAO, "tt-caubachdang2.ddns.net": "14.167.203.55", "tt-mat.ddns.net": "14.1.1.1"}
da = {"ten": "Tân Triều", "diem": {
    "42": {"ten": "TT13", "domain": "tt-caubachdang2-loichinh.ddns.net", "so": 2, "so_lm": "43"},
    "43": {"ten": "TT12", "domain": "tt-caubachdang2.ddns.net", "so": 1, "so_lm": "42"},
    "47": {"ten": "TT11", "domain": "tt-ngabaanphat2.ddns.net", "so": 2}, "10": {"ten": "TT31", "domain": "tt-chogan-xang26.ddns.net", "so": 2},
    "5": {"ten": "TT99", "domain": "tt-mat.ddns.net", "so": 2}},
    "toa_do": {"42": [11.0300, 106.80], "43": [11.0310, 106.80], "47": [11.1300, 106.80], "10": [11.2, 106.8], "5": [11.031, 106.801]}}
def im(stt, n=2):
    d = da["diem"][stt]
    return {"stt": stt, "so_hien": d.get("so_lm", stt), "ten": d["ten"], "domain": d["domain"], "ip": IP[d["domain"]], "muc": "do", "tong": MD, "viec": ["Gọi VNPT"], "quet": {}, "web_modem": "",
            "cam": [{"so": i + 1, "http": 8080 + i, "rtsp": 554, "muc": "do", "nhan": MD, "nguyen_nhan": "x", "viec": ["Gọi VNPT"], "sua": [], "t_http": "im_lang"} for i in range(n)]}
def len_(stt, http):
    d = da["diem"][stt]
    return {"stt": stt, "so_hien": d.get("so_lm", stt), "ten": d["ten"], "domain": d["domain"], "ip": IP[d["domain"]], "muc": "xanh", "tong": "ĐẠT", "viec": [], "quet": {"so_quet": 1}, "web_modem": "",
            "cam": [{"so": 1, "http": http, "rtsp": 5541, "doi_port": 8080, "muc": "xanh", "nhan": "Đạt (cam đang ở port khác cấu hình)", "nguyen_nhan": "x", "viec": [], "sua": ["dat_port_http"], "t_http": "mo", "anh": "a.jpg"}]}
tra = lambda d: IP[d]
goc = copy.deepcopy(da)
ks = [im("42"), len_("43", 8081), im("5")]; T.soi_ten_mien(da, ks, tra)
p43, p42, p5 = ks
chu = json.dumps(p43, ensure_ascii=False)
kt("N1: TT13 báo tên miền chưa gắn lên cam, hết chữ mất điện / VNPT", p43["tong"] == "TÊN MIỀN CHƯA GẮN LÊN CAM" and "MẤT ĐIỆN" not in chu and "VNPT" not in chu and TAO in chu and all(c["nhan"] == p43["tong"] for c in p43["cam"]), chu)
c = p42["cam"][0]
kt("N2: cam ở điểm 42 cổng 8081 nói rõ có thể là cam của điểm 43 TT13, vẫn tính đạt, không cho sửa cổng mù", "điểm 43" in c["nhan"] and "TT13" in c["nhan"] and c["muc"] == "xanh" and not c["sua"] and "điểm 42" in chu, c)
kt("N2: chỉ báo, không đổi dữ liệu dự án", da == goc)
kt("N3: mất điện thật (IP riêng) giữ nguyên", p5["tong"] == MD and p5["viec"] == ["Gọi VNPT"])
ks = [im("47"), len_("43", 8081)]; T.soi_ten_mien(da, ks, tra)
kt("N3: điểm cách 11 km không bị gán nhầm cam", "điểm" not in ks[1]["cam"][0]["nhan"], ks[1]["cam"][0]["nhan"])
ks = [im("42"), len_("43", 8080)]; T.soi_ten_mien(da, ks, tra)
kt("N3: cam ở đúng cổng cam 1 thì không nghi", "điểm 43" not in ks[1]["cam"][0]["nhan"])
# N4 — đi qua kiem_du_an
g = tempfile.mkdtemp()
T.mang_dien_thoai_ok = lambda: True; T.cham = lambda *a, **k: "im_lang"; T.cham_tg = lambda *a, **k: ("im_lang", 1)
T.kiem_diem = lambda k, *a, **kw: len_("43", 8081) if k == "43" else im(k, int(da["diem"][k]["so"]))
import socket; socket.gethostbyname = lambda d: IP[d]
r = T.kiem_du_an(g, dict(copy.deepcopy(da), ho_so={}), "tt", {}, lambda t: None, chi_diem=["42", "43"], tu_sua=False)
d = {p["stt"]: p for p in r["diem"]}
kt("N4: kiểm thật 2 điểm → điểm 43 'TÊN MIỀN CHƯA GẮN LÊN CAM', điểm 42 chỉ sang điểm 43", d["42"]["tong"] == "TÊN MIỀN CHƯA GẮN LÊN CAM" and "điểm 43" in d["43"]["cam"][0]["nhan"], [(p["tong"], [c["nhan"] for c in p["cam"]]) for p in r["diem"]])
kt("N4: việc này thuộc người cài cam, không đổ cho nhà mạng", T.ai_xu_ly(d["42"], d["42"]["cam"][0]) != "Nhà mạng / điện lực")
print("KẾT QUẢ: đạt")
