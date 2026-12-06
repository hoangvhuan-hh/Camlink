# Máy chủ AI của CamLink

App gọi máy chủ này khi gặp modem đời lạ (không có trong kho hồ sơ, bộ dò "như người" cũng không ra).
Khoá Anthropic nằm ở máy chủ, không nằm trong app. Mật khẩu modem được app che trước khi gửi.

Triển khai (Cloudflare Workers):
1. `npx wrangler secret put ANTHROPIC_API_KEY`
2. `npx wrangler secret put MA_APP` (chuỗi bí mật bất kỳ)
3. `npx wrangler deploy`
4. Đặt `AI_URL = "https://camlink-ai.<tài-khoản>.workers.dev/?k=<MA_APP>"` trong `camlink_dotrang.py`.

Chưa triển khai thì `AI_URL` để trống → app bỏ qua tầng AI, vẫn chạy hồ sơ có sẵn + bộ dò.
