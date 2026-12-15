# Server canh cam 24/7

cam → server (ffmpeg + model + đúng bộ luật `camlink_viec` của app) → Telegram kèm ảnh. Điện thoại chỉ để cài đặt và xem.

- Cài: `CAMLINK_KHOA=<khoá app tạo> bash caidat.sh` (Ubuntu 24.04+, máy Intel hoặc ARM). Chạy lại = cập nhật.
- Cổng 8443 phải mở ở tường lửa nhà cung cấp. Cam phải tới được từ server (cổng RTSP đã mở, có tên miền).
- Sức chứa tự đo lúc khởi động, sau 90 giây chạy thật thì chỉnh theo số đo thật. Đủ chỗ mới nhận cam.
- Không lưu video. Ảnh + nhật ký giữ 7 ngày. Địa chỉ cam, mã bot mã hoá bằng khoá chung; khoá nằm ở `/etc/camlink-cam.env` (chỉ root đọc). Ai có quyền root trên server thì đọc được → thuê máy riêng, không dùng chung.
- Chỉ đưa cam lên server khi chủ cam đã cho phép. App bắt xác nhận, server từ chối nếu thiếu.
- Xem nhật ký: `journalctl -u camlink-cam -f`
