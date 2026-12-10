# Máy chủ AI của CamLink

App gọi máy chủ này khi gặp modem đời lạ (không có trong kho hồ sơ, bộ dò "như người" cũng không ra).
Khoá Anthropic nằm ở máy chủ, không nằm trong app. Mật khẩu modem được app che trước khi gửi.

Triển khai (Cloudflare Workers):
1. `npx wrangler secret put ANTHROPIC_API_KEY`
2. `npx wrangler secret put MA_APP` (chuỗi bí mật bất kỳ)
3. `npx wrangler deploy`
4. Đặt `AI_URL = "https://camlink-ai.<tài-khoản>.workers.dev/?k=<MA_APP>"` trong `camlink_dotrang.py`.

Chưa triển khai thì `AI_URL` để trống → app bỏ qua tầng AI, vẫn chạy hồ sơ có sẵn + bộ dò.

## Kho nhận mẫu thiết bị (2.19.0)

Cùng Worker này nhận file mẫu app tự gửi khi lượt cài bị kẹt (`POST /mau?k=<MA_APP>`), lưu ở KV `KHO_MAU`.
Xem / tải mẫu cần mã quản trị riêng (`/mau/ds?k=<MA_QUAN_TRI>`, `/mau/tai?k=<MA_QUAN_TRI>&ma=...`).

Bật kho (không cần khoá Anthropic):
1. `npx wrangler kv namespace create KHO_MAU` → dán `id` vào `wrangler.toml` (mục `[[kv_namespaces]]`).
2. `npx wrangler secret put MA_APP` và `npx wrangler secret put MA_QUAN_TRI`.
3. `npx wrangler deploy`
4. Đặt `MAU_URL = "https://camlink-ai.<tài-khoản>.workers.dev/mau?k=<MA_APP>"` trong `camlink_core.py` → ra bản mới.

Chưa bật thì `MAU_URL` trống → app vẫn tự thu mẫu, mẫu nằm hàng chờ trên máy và tự gửi sau khi kho được bật.
