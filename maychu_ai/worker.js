// Máy chủ AI của CamLink (Cloudflare Worker). Giữ khoá Anthropic ở phía máy chủ — app KHÔNG chứa khoá.
// App (camlink_dotrang.ai_tim) gửi: {muc_tieu, trang (đã che mật khẩu), duong, lich_su, cho_giu}
// Máy chủ trả MỘT bước: {lam:"get"|"post", duong:"/...", du_lieu:{...}, muc:"dang_nhap"|"them_nat"}
//                      | {lam:"xong", doc_nat:{duong:"/..."}} | {lam:"bo"}
// Biến môi trường (secret): ANTHROPIC_API_KEY; tuỳ chọn: MA_APP (chuỗi bí mật, app gọi AI_URL?k=MA_APP), MODEL.
const NGUY_HIEM = /logout|log_out|signout|dangxuat|dang_xuat|đăng xuất|reboot|restart|khoi_dong|khởi động|reset|restore|factory|upgrade|firmware|nang_cap|nâng cấp|delete|xoa|xoá|xóa/i;
const KHOA_BUOC = new Set(["lam", "duong", "du_lieu", "an_tu", "muc"]);
const TRANG_TOI_DA = 30000;

const HUONG_DAN = `Bạn điều khiển một trình duyệt chỉ-HTTP để vào trang quản trị modem gia đình và tìm cách THÊM LUẬT MỞ PORT (NAT / Virtual Server / Port Forwarding).
Mỗi lượt bạn nhận trang hiện tại (HTML, mật khẩu đã bị che) và lịch sử các bước. Trả về ĐÚNG MỘT đối tượng JSON, không chữ nào khác:
- {"lam":"post"|"get","duong":"/đường-dẫn","du_lieu":{"tên_ô":"giá_trị"},"muc":"dang_nhap"} để đăng nhập (dùng {user} và {pw} làm giá trị, không bao giờ tự điền mật khẩu).
- {"lam":"get","duong":"/...","muc":"dang_nhap"} để mở trang tiếp theo đi tới mục NAT.
- {"lam":"post","duong":"/...","du_lieu":{...},"muc":"them_nat"} là bước THÊM một luật; dùng {port} cho cổng ngoài/trong, {ip} cho IP máy trong, {ten} cho tên luật. Bước này KHÔNG được chạy ngay, chỉ ghi lại.
- {"lam":"xong","doc_nat":{"duong":"/..."}} khi đã có cách đăng nhập + bước thêm luật; doc_nat là trang liệt kê các luật để đọc lại kiểm tra.
- {"lam":"bo"} nếu không tìm được.
CẤM: đường dẫn đăng xuất, khởi động lại, khôi phục, nâng cấp, xoá; không đổi bất kỳ cài đặt nào khác; không tạo tài khoản. "duong" phải bắt đầu bằng "/". Chỉ dùng các giá trị giữ chỗ được phép: `;

function hopLe(b) {
  if (!b || typeof b !== "object") return false;
  if (b.lam === "bo") return true;
  if (b.lam === "xong") return !!(b.doc_nat && typeof b.doc_nat.duong === "string" && b.doc_nat.duong.startsWith("/") && !NGUY_HIEM.test(b.doc_nat.duong));
  if (!["get", "post"].includes(b.lam) || typeof b.duong !== "string" || !b.duong.startsWith("/") || NGUY_HIEM.test(b.duong)) return false;
  if (!Object.keys(b).every(k => KHOA_BUOC.has(k))) return false;
  if (b.muc && !["dang_nhap", "them_nat"].includes(b.muc)) return false;
  const d = b.du_lieu || {};
  return typeof d === "object" && Object.entries(d).every(([k, v]) => typeof k === "string" && typeof v === "string");
}

function layJson(chu) {
  const a = chu.indexOf("{"), z = chu.lastIndexOf("}");
  if (a < 0 || z <= a) return null;
  try { return JSON.parse(chu.slice(a, z + 1)); } catch { return null; }
}

export default {
  async fetch(req, env) {
    const tl = (o, st = 200) => new Response(JSON.stringify(o), { status: st, headers: { "content-type": "application/json; charset=utf-8" } });
    if (req.method !== "POST") return tl({ loi: "chỉ nhận POST" }, 405);
    if (env.MA_APP && new URL(req.url).searchParams.get("k") !== env.MA_APP) return tl({ loi: "sai mã app" }, 403);
    let v;
    try { v = await req.json(); } catch { return tl({ lam: "bo" }); }
    const giu = Array.isArray(v.cho_giu) ? v.cho_giu.filter(x => typeof x === "string").join(", ") : "{user}, {pw}, {port}, {ip}, {ten}";
    const noiDung = `Mục tiêu: ${v.muc_tieu || ""}\nĐường hiện tại: ${v.duong || "/"}\nLịch sử: ${JSON.stringify(v.lich_su || []).slice(0, 8000)}\n\nTrang hiện tại:\n${String(v.trang || "").slice(0, TRANG_TOI_DA)}`;
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json" },
      body: JSON.stringify({ model: env.MODEL || "claude-sonnet-5-5", max_tokens: 800, system: HUONG_DAN + giu, messages: [{ role: "user", content: noiDung }] }),
    });
    if (!r.ok) return tl({ lam: "bo", ly_do: `AI HTTP ${r.status}` });
    const kq = await r.json();
    const b = layJson((kq.content || []).map(c => c.text || "").join(""));
    return tl(hopLe(b) ? b : { lam: "bo", ly_do: "AI trả bước không hợp lệ" });
  },
};
