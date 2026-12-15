# 2.30.0 — Cam AI bắt đúng việc + canh 24/7 trên server (anh Huan duyệt 15/12/2026 16:40)

Đạt khi:
- A. Bắt ≥ 8/10 xe, người nhìn rõ trên ảnh cam thật; người ngồi xe máy không bị tính là người đứng.
- B. 5 việc giao thông; tick gì thì màn ngoài khoanh đúng việc đó; thiếu mũi tên làn thì không cho lưu việc "ngược chiều".
- C. Server: cam nào bật thì canh đủ ≥ 4 lần quét/giây; hết chỗ thì TỪ CHỐI và nói "bỏ bớt cam hoặc nâng server"; đang chạy mà đuối / cam rớt thì báo; tin Telegram ≤ 10 giây kèm ảnh. Không lưu video, ảnh cảnh báo giữ 7 ngày, tài khoản cam mã hoá.
- D. App: chuyển từng cam / cả dự án; đồng hồ sức chứa.
- Không lưu tài khoản cam lên server khi người dùng chưa xác nhận đã được chủ cam cho phép.

Chia mã: `camlink_viec.py` (danh mục việc + gộp người-xe + động cơ) dùng CHUNG cho app và server. `maychu_cam/` (server). Cam đã cài kiểu cũ (2.25–2.29) giữ nguyên động cơ cũ tới khi người dùng mở ra lưu lại.
