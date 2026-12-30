# Chạy trong CI (maychu.yml): app (camlink_server) nối server vừa cài, bật 2 cam giả, chờ đủ cảnh báo, đọc đồng hồ sức chứa.
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../app/src/main/python"))
import camlink_server as S, camlink_viec as V
ma = S.ma_noi("127.0.0.1", 8443, "khoa-bi-mat-32-ky-tu-cho-bai-thu")
lan = lambda a, b: [{"vung": [[0, .2], [1, .2], [1, 1], [0, 1]], "huong": [[a, .6], [b, .6]]}]
cam = lambda i, u, viec, l: {"ma": f"d|{i}|1", "ten": "Cam 1", "diem": f"TT{i}", "rtsp": "rtsp://127.0.0.1:8554/" + u, "luat": V.tao("duong", viec, l)}
q = S.goi(ma, "GET", "/suc"); print("SỨC lúc mới cài:", q)
ds = [cam(1, "cam2", [{"loai": "nguoc_chieu"}], lan(.8, .2)), cam(2, "cam2", [{"loai": "nguoc_chieu"}, {"loai": "tai_nan"}, {"loai": "un_tac"}], lan(.2, .8))]
S.goi(ma, "POST", "/cam", {"cho_phep": True, "cam": ds[:max(1, min(2, q["chua"]))]})
time.sleep(160); q = S.goi(ma, "GET", "/suc"); print("SỨC sau khi chạy thật:", q)
cb = S.goi(ma, "GET", "/canhbao")["ds"]; print("CẢNH BÁO:", sorted({(x["diem"], x["ten"]) for x in cb}), len(cb))
anh = S.goi(ma, "GET", "/anh/" + cb[0]["anh"], tho=True) if cb else b""
if {(x["diem"], x["loai"]) for x in cb} != {("TT1", "nguoc_chieu")} or len(anh) < 5000 or q["quet"] < 3.6: sys.exit("✖ TRƯỢT")
# 2.42.0 — bật theo dõi biển số trên server THẬT (model thật, đúng chip này): máy đọc phải có, và server vẫn phải quét đủ nhịp
BS = {"ds": [{"bien": "59F-234.78", "ghi_chu": "xe thử"}]}
try: r = S.goi(ma, "POST", "/bien", BS)
except S.LoiServer as e:      # máy yếu: server phải TỪ CHỐI rõ ràng chứ không nhận rồi đuối → rút bớt một cam rồi bật lại
    print("SERVER TỪ CHỐI (đúng thiết kế):", e)
    if "bỏ bớt cam hoặc nâng server" not in str(e): sys.exit("✖ TRƯỢT: từ chối không rõ lý do")
    S.goi(ma, "POST", "/cam/tat", {"ma": ["d|2|1"]}); r = S.goi(ma, "POST", "/bien", BS)
time.sleep(75); q2 = S.goi(ma, "GET", "/suc")
print("ĐỌC BIỂN: có máy đọc", r["co_may_doc"], "· quét", q2["quet"], "lần/giây · đuối", q2["duoi"], "·", [x.get("bien") for x in S.goi(ma, "GET", "/cam")["ds"]])
if not r["co_may_doc"] or q2["quet"] < 3.0 or q2["duoi"] or [x for x in S.goi(ma, "GET", "/canhbao")["ds"] if x["loai"].startswith("bien")]: sys.exit("✖ TRƯỢT: đọc biển số")
print(f"KẾT QUẢ: đạt — {q['nhan']} nhân, quét {q['quet']} lần/giây, canh được {q['chua']} cam")
