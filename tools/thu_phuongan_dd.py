# LẬP PHƯƠNG ÁN — dự án MỘT ĐỊA ĐIỂM (loại B có đầu ghi / C cam lẻ), GĐ1 anh Huan chốt 09/12/2026.
# Hàm thuần camlink_diadiem.lap_phuong_an(thiet_bi, tuy_chon): từ kết quả quét → IP tĩnh, cổng, luật mở modem, kênh đầu ghi, việc app tự làm.
#  P1  15 cam: 1 đầu ghi 16 kênh, 12 cam PoE sau đầu ghi, 3 cam LAN → xem qua đầu ghi: chỉ mở cổng đầu ghi (web, video, dịch vụ hãng), cam LAN vào kênh 13–15
#  P2  tick "mở cổng riêng" 1 cam → cam đó có web+video riêng, không trùng cổng đầu ghi
#  P3  100 cam: 1 đầu ghi 128 kênh, 96 cam LAN, modem tự cấp hết .2–.254 → khối IP tĩnh liền nhau, dải tự cấp thu hẹp KHÔNG chạm khối; 18 cam trùng IP xuất xưởng mỗi con 1 IP riêng
#  P4  loại C: 10 cam không đầu ghi → 10 IP + 10 cặp cổng, không cặp nào trùng
#  P5  cam đang đúng IP tĩnh trong khối, không trùng ai → giữ nguyên (không đổi IP)
#  P6  đầu ghi còn ít kênh hơn số cam LAN → báo rõ "đầu ghi hết kênh", không gán kênh vượt
#  P7  cổng đang có luật khác trên modem (vd 8080 của thiết bị khác) → né, không đè
#  P8  đếm việc app tự làm: kích hoạt, đổi IP, thử lại mật khẩu, tìm cam thiếu (so với số dự kiến)
import os, sys, ipaddress
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_diadiem as D

hong = []
def kt(ten, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + ten + (f" — {them}" if them and not dk else ""))
    if not dk:
        hong.append(ten)

def cong_ngoai(pa):
    return [l["ngoai"] for l in pa["modem_luat"]]

MODEM = {"ip": "192.168.1.1", "dhcp": [2, 254]}
# ---- P1/P2: xưởng 15 cam (bản vẽ màn 4–5)
dg16 = {"id": "dg1", "ip": "192.168.1.64", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": 16, "kenh_dung": 12}
lan3 = [{"id": "c1", "ip": "192.168.1.108", "http": 80, "rtsp": 554, "hang": "dahua", "trang_thai": "chua_kich_hoat"},
        {"id": "c2", "ip": "192.168.1.65", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "sai_mk"},
        {"id": "c3", "ip": "192.168.1.120", "http": 80, "rtsp": 554, "hang": "onvif", "trang_thai": "ok"}]
tb15 = {"modem": dict(MODEM, dhcp=[2, 150]), "dau_ghi": [dg16], "cam": lan3, "sau_dau_ghi": 12}
pa = D.lap_phuong_an(tb15, {"che_do": "qua_dau_ghi", "so_du_kien": 16})
dg = pa["dau_ghi"][0]
kt("P1: đầu ghi IP tĩnh ngoài dải tự cấp", int(dg["ip_moi"].split(".")[-1]) > 150, dg["ip_moi"])
kt("P1: chỉ mở cổng của đầu ghi (web, video, dịch vụ Hik 8000)", sorted(l["trong_ip"] for l in pa["modem_luat"]) == [dg["ip_moi"]] * 3
   and sorted(l["trong_cong"] for l in pa["modem_luat"]) == [80, 554, 8000], str(pa["modem_luat"]))
kt("P1: 3 cam LAN vào kênh 13, 14, 15", [c["kenh"] for c in pa["cam"]] == [13, 14, 15], str([c.get("kenh") for c in pa["cam"]]))
kt("P1: 12 cam PoE sau đầu ghi không đổi gì, khách xem 15 cam", pa["tom_tat"]["xem_qua_dau_ghi"] == 15, str(pa["tom_tat"]))
pa2 = D.lap_phuong_an(tb15, {"che_do": "qua_dau_ghi", "cam_rieng": ["c2"], "so_du_kien": 16})
c2 = next(c for c in pa2["cam"] if c["id"] == "c2")
ng = cong_ngoai(pa2)
kt("P2: cam tick cổng riêng có web + video riêng", c2["mo_cong"] and c2["http_ngoai"] and c2["rtsp_ngoai"], str(c2))
kt("P2: không cổng ngoài nào trùng", len(ng) == len(set(ng)), str(ng))

# ---- P3: công ty 100 cam (bản vẽ hàng 2)
cam96 = []
for i in range(96):
    ip = "192.168.1.64" if i < 18 else f"192.168.1.{100 + i}" if i < 60 else f"192.168.1.{10 + i}"
    cam96.append({"id": f"k{i}", "ip": ip, "http": 80, "rtsp": 554, "hang": "hik",
                  "trang_thai": "ok"})
for c in cam96[:37]:
    c["trang_thai"] = "chua_kich_hoat"
for c in cam96[37:40]:
    c["trang_thai"] = "sai_mk"
dg128 = {"id": "dg", "ip": "192.168.1.250", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": 128, "kenh_dung": 0}
pa3 = D.lap_phuong_an({"modem": MODEM, "dau_ghi": [dg128], "cam": cam96, "sau_dau_ghi": 0}, {"che_do": "qua_dau_ghi", "so_du_kien": 100})
ips = [c["ip_moi"] for c in pa3["cam"]] + [pa3["dau_ghi"][0]["ip_moi"]]
so = sorted(int(x.split(".")[-1]) for x in ips)
kt("P3: 97 IP tĩnh khác nhau, không trùng modem", len(set(ips)) == 97 and "192.168.1.1" not in ips, f"{len(set(ips))} IP")
kt("P3: khối IP tĩnh liền nhau", so[-1] - so[0] == 96, f"{so[0]}–{so[-1]}")
dh = pa3.get("dhcp_moi")
kt("P3: dải tự cấp mới không chạm khối IP tĩnh và còn ≥ 50 địa chỉ", dh and (dh[0] > so[-1] or dh[1] < so[0]) and dh[1] - dh[0] + 1 >= 50, f"dải mới {dh}, khối {so[0]}–{so[-1]}")
kt("P3: 18 cam trùng IP xuất xưởng → mỗi con IP riêng", len({c["ip_moi"] for c in pa3["cam"] if c["ip"] == "192.168.1.64"}) == 18)
kt("P3: kênh 1–96, mở modem 3 cổng", sorted(c["kenh"] for c in pa3["cam"]) == list(range(1, 97)) and len(pa3["modem_luat"]) == 3, str(len(pa3["modem_luat"])))

# ---- P4: loại C, 10 cam lẻ
cam10 = [{"id": f"l{i}", "ip": "192.168.1.108", "http": 80, "rtsp": 554, "hang": "dahua", "trang_thai": "ok"} for i in range(10)]
pa4 = D.lap_phuong_an({"modem": dict(MODEM, dhcp=[2, 99]), "dau_ghi": [], "cam": cam10, "sau_dau_ghi": 0}, {"che_do": "tung_cam"})
ng4 = cong_ngoai(pa4)
kt("P4: 10 IP riêng + 20 luật modem (web + video mỗi cam)", len({c["ip_moi"] for c in pa4["cam"]}) == 10 and len(pa4["modem_luat"]) == 20, f"{len(pa4['modem_luat'])} luật")
kt("P4: không cổng ngoài nào trùng", len(ng4) == len(set(ng4)), str(sorted(ng4)))

# ---- P5: cam đang đúng thì giữ
giu = [{"id": "g1", "ip": "192.168.1.201", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok", "tinh": True},
       {"id": "g2", "ip": "192.168.1.108", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok"}]
pa5 = D.lap_phuong_an({"modem": dict(MODEM, dhcp=[2, 150]), "dau_ghi": [dict(dg16, ip="192.168.1.200", tinh=True)], "cam": giu, "sau_dau_ghi": 12}, {"che_do": "qua_dau_ghi"})
g1 = next(c for c in pa5["cam"] if c["id"] == "g1")
kt("P5: cam đã đúng IP tĩnh trong khối → giữ nguyên", g1["ip_moi"] == "192.168.1.201" and "doi_ip" not in g1["viec"], str(g1))
kt("P5: đầu ghi đã đúng .200 → giữ", pa5["dau_ghi"][0]["ip_moi"] == "192.168.1.200")
g2 = next(c for c in pa5["cam"] if c["id"] == "g2")
kt("P5: cam còn lại không lấy trùng IP đang giữ", g2["ip_moi"] not in ("192.168.1.200", "192.168.1.201"), g2["ip_moi"])

# ---- P6: hết kênh
pa6 = D.lap_phuong_an({"modem": dict(MODEM, dhcp=[2, 150]), "dau_ghi": [dict(dg16, kenh_dung=14)], "cam": lan3, "sau_dau_ghi": 14}, {"che_do": "qua_dau_ghi"})
kt("P6: đầu ghi 16 kênh đã dùng 14, 3 cam LAN → báo hết kênh, không gán kênh > 16",
   any("hết kênh" in l for l in pa6["loi"]) and all((c.get("kenh") or 0) <= 16 for c in pa6["cam"]), str(pa6["loi"]))

# ---- P7: né cổng đang có luật khác
pa7 = D.lap_phuong_an(dict(tb15, cong_ngoai_dang_dung=[8080, 554]), {"che_do": "qua_dau_ghi"})
kt("P7: không đè cổng 8080 / 554 đang có luật khác", not ({8080, 554} & set(cong_ngoai(pa7))), str(cong_ngoai(pa7)))

# ---- P8
t = pa3["tu_lam"]
kt("P8: đếm việc tự làm 100 cam: kích hoạt 37, thử lại mật khẩu 3, tìm thiếu 4", t.get("kich_hoat") == 37 and t.get("thu_lai_mk") == 3 and t.get("tim_thieu") == 4, str(t))
kt("P8: có đổi IP và thu hẹp dải tự cấp", t.get("doi_ip", 0) > 0 and t.get("thu_hep_dhcp"), str(t))

if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Lập phương án một địa điểm: đạt")
