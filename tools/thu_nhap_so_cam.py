# CÀI THỦ CÔNG: NHẬP SỐ CAM, KHÔNG QUÉT ĐỂ ĐẾM (anh Huan 18/12/2026 16:29 + 17:02 "code luôn"):
# bấm "Cài điểm này" → nhập số cam của điểm → app đổi IP đúng bấy nhiêu cam rồi làm tiếp, không quét lại IP gốc để đếm. Chỉ cài TỰ ĐỘNG mới quét đếm.
#  S1 nhập 2, điểm có 2 cam mới cùng IP gốc → cài xong 2 cam, không có bước quét lại IP gốc sau cam thứ 2, và nhanh hơn lượt tự đếm
#  S2 nhập 2 mà chỉ có 1 cam → báo thiếu 1 cam, số cam của điểm vẫn 2
#  S3 nhập 1 mà thực tế 2 cam → chỉ làm 1 cam, không báo gì thêm; cam kia không bị đụng
#  S4 không nhập (cài tự động) → vẫn quét tới khi IP gốc hết cam như cũ
#  S5 số đã nhập là số người dùng chốt (lượt sau, kiểm từ xa đều theo số này); không còn hiệu lực cho lượt cài sau nếu không nhập lại
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_trung import *          # noqa: F401,F403
QL = lambda: [l for l in nk if "tìm cam kế tiếp" in l or "Quét lại IP gốc" in l]


def canh(n_cam, so=1):
    het(); du_an(so); sach(*[CamThat(f"cam{i + 1}", X, cham=6) for i in range(n_cam)], so=so)


canh(2); t0 = time.time(); d = bam("tự cài theo GPS"); t_tu = time.time() - t0
kt(f"S4: tự động, 2 cam → xong 2 cam, có quét lại IP gốc tới khi hết ({len(QL())} lượt quét lại)", not d and ip3() == DU3[:2] and any("Quét lại IP gốc" in l for l in nk) and len(QL()) >= 3)
canh(2); kt("S1: nhập 2 cam", K.dat_so_cam_nhap("tt", "44", 2) == "")
t0 = time.time(); d = bam("bấm Cài điểm này"); t_tay = time.time() - t0
print("   ", QL())
kt(f"S1: nhập 2, có 2 cam → cài xong 2 cam — {ip3()} · {d}", not d and ip3() == DU3[:2])
kt("S1: không quét lại IP gốc để đếm sau cam thứ 2", len(QL()) == 1 and not any("Quét lại IP gốc" in l for l in nk))
kt(f"S1: nhanh hơn lượt tự đếm ({t_tay:.0f} giây so với {t_tu:.0f} giây)", t_tay < t_tu - 3)
x = K._doc_du_an("tt")["diem"]["44"]
kt(f"S5: số đã nhập là số người dùng chốt — so {x.get('so')} · so_tay {x.get('so_tay')}", int(x["so"]) == 2 and x.get("so_tay") is True and C.SO_NHAP == 0)
canh(1); K.dat_so_cam_nhap("tt", "44", 2); d = bam("bấm Cài điểm này")
kt(f"S2: nhập 2 mà chỉ có 1 cam → báo thiếu 1 cam — {d.get('loai')} · {str(d.get('cau'))[:60]}", d.get("loai") == "thieu_cam" and int(K._doc_du_an("tt")["diem"]["44"]["so"]) == 2)
canh(2); K.dat_so_cam_nhap("tt", "44", 1); d = bam("bấm Cài điểm này")
kt(f"S3: nhập 1 mà thực tế 2 cam → chỉ làm 1 cam, không dừng — {ip3()} · {d}", not d and sorted(c.ip for c in CAM) == sorted(["127.0.8.200", X]))
kt("S3: không báo gì thêm về cam dư, không quét lại IP gốc", not QL() and not any("hơn 1 cam" in l or "tối đa mỗi điểm" in l for l in nk) and not C.KQ_CUOI.get("viec_con"))
canh(2); K.dat_so_cam_nhap("tt", "44", 1); bam("bấm Cài điểm này"); d = bam("cài lại / quét lại")      # app chạy lại sau khi nhập lại mật khẩu
kt(f"S6: cài lại cùng điểm (vd sau khi nhập lại mật khẩu) vẫn theo số vừa nhập, không quay sang quét đếm — {sorted(c.ip for c in CAM)}", sorted(c.ip for c in CAM) == sorted(["127.0.8.200", X]) and not QL())
canh(2, so=1); d = bam("tự cài theo GPS")
kt(f"S5: lượt sau không nhập thì app lại tự đếm (điểm đang ghi 1, thật 2 → làm đủ 2) — {ip3()}", ip3() == DU3[:2])
het()
print(f"KẾT QUẢ: {G.dat} mục đạt — thu_nhap_so_cam")
