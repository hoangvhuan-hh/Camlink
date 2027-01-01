package vn.vinalite.camlink

import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject

/** Server canh cam 24/7 (2.30.0): tạo / nối server, đồng hồ sức chứa, cam đang canh, Telegram. */
class ServerAiActivity : Activity() {
    private val u by lazy { UiToi(this) }
    private lateinit var goc: LinearLayout

    override fun onCreate(s: Bundle?) { super.onCreate(s); tai() }

    private fun tai(tu: (() -> Unit)? = null) {
        goc = u.khung("🖥 Server canh cam")
        val cho = u.chu("Đang hỏi server…", mau = UiToi.MO); goc.addView(cho)
        u.goi("camlink_aiserver", "trang_thai_json") { t -> goc.removeView(cho); if (t.optBoolean("noi")) daNoi(t) else chuaNoi(); tu?.invoke() }
    }

    private fun chep(t: String, noi: String) {
        getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("CamLink", t)); Toast.makeText(this, noi, Toast.LENGTH_LONG).show()
    }
    private fun mo(l: String) = try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(l))) } catch (_: android.content.ActivityNotFoundException) { chep(l, "Đã chép link, dán vào trình duyệt") }

    // ---- chưa nối ----
    private fun chuaNoi() {
        goc.addView(u.chu("Server canh cam suốt ngày đêm, tắt điện thoại vẫn canh, có việc thì nhắn Telegram kèm ảnh.", 13f, false, UiToi.MO))
        goc.addView(u.muc("Tạo server miễn phí (Oracle)"))
        val h = u.hop()
        val buoc = listOf(
            "1. Đăng ký tài khoản, Home Region chọn Singapore.", "2. Bấm nút dưới để tạo máy: Image chọn Ubuntu 24.04, Shape chọn Ampere A1.Flex, 2 OCPU, 12 GB.",
            "3. Mở Advanced options → Management → Paste cloud-init script, dán lệnh cài rồi bấm Create.",
            "4. Vào Networking của máy → Security List → thêm Ingress Rule: Source 0.0.0.0/0, TCP, port 8443.", "5. Chờ 5 phút, chép Public IP của máy vào ô bên dưới.")
        for (b in buoc) h.addView(u.chu(b, 13f))
        u.them(h, u.nut("Mở trang đăng ký Oracle") { mo("https://www.oracle.com/cloud/free/") })
        u.them(h, u.nut("Mở trang tạo máy") { mo("https://cloud.oracle.com/compute/instances/create") })
        u.them(h, u.nut("📋 Chép lệnh cài", true) {
            try { chep(com.chaquo.python.Python.getInstance().getModule("camlink_aiserver").callAttr("lenh_cai").toString(), "Đã chép. Lệnh có khoá riêng, đừng gửi cho người khác.") } catch (e: Exception) { u.bao("Chưa tạo được lệnh", e.message ?: "") }
        })
        u.them(goc, h)
        goc.addView(u.chu("Dùng máy thuê hoặc máy tính chạy Ubuntu 24.04: chạy đúng lệnh trên bằng quyền root.", 12f, false, UiToi.MO))
        goc.addView(u.muc("Nối server"))
        val o = u.oNhap("Public IP của máy, hoặc mã nối CAMLINK1…"); goc.addView(o)
        u.them(goc, u.nut("Nối", true) {
            val b = u.chu("Đang nối…", 13f, false, UiToi.MO); goc.addView(b)
            u.goi("camlink_aiserver", "noi_json", o.text.toString()) { r -> goc.removeView(b)
                if (r.optBoolean("ok")) { CanhServerJob.dat(this); tai() } else u.bao("Chưa nối được", r.optString("loi")) }
        })
        goc.addView(u.chu("Nối xong, màn này có thêm: Telegram nhận tin, danh sách cam đang canh và 🚘 Theo dõi biển số.", 13f, false, UiToi.MO))
    }

    // ---- đã nối ----
    private fun daNoi(t: JSONObject) {
        CanhServerJob.dat(this)
        val suc = t.optJSONObject("suc")
        if (suc == null) {
            goc.addView(u.chu("✖ " + t.optString("loi"), 14f, true, "#FF8A80"))
            goc.addView(u.chu("Các cam AI hiện không được canh.", 13f))
            u.them(goc, u.nut("Thử lại", true) { tai() })
        } else {
            val h = u.hop(); val day = suc.optInt("dang") >= suc.optInt("chua")
            h.addView(u.chu("Đang canh ${suc.optInt("dang")}/${suc.optInt("chua")} cam", 22f, true, if (suc.optBoolean("duoi")) "#FF8A80" else if (day) "#FFD27A" else "#36D399"))
            if (suc.optInt("dang") > 0) h.addView(u.chu("Quét ${suc.optDouble("quet").toString().replace('.', ',')} / ${suc.optInt("nhip")} lần mỗi giây, mỗi cam", 13f))
            if (suc.optBoolean("duoi")) h.addView(u.chu("⚠ Server không theo kịp, có thể sót cảnh báo. Bỏ bớt cam hoặc nâng server.", 13f, true, "#FF8A80"))
            else if (day) h.addView(u.chu("Hết chỗ. Muốn thêm cam thì bỏ bớt cam khác hoặc nâng server.", 13f, false, "#FFD27A"))
            u.them(goc, h)
            telegram(suc)
            u.them(goc, u.nut("🚘 Theo dõi biển số") { startActivity(Intent(this, BienSoActivity::class.java)) }, 14)
            cam(t)
            u.them(goc, u.nut("↻ Làm mới") { tai() }, 18)
        }
        u.them(goc, u.nut("📋 Chép mã nối cho máy khác") { AlertDialog.Builder(this).setMessage("Ai có mã này đều xem và điều khiển được server. Chỉ gửi cho người của mình.").setNegativeButton("Thôi", null).setPositiveButton("Chép") { _, _ -> chep(t.optString("ma"), "Đã chép mã nối") }.show() })
        u.them(goc, u.nutNguy("Ngắt máy này khỏi server") {
            AlertDialog.Builder(this).setMessage("Điện thoại này thôi theo dõi server. Server vẫn canh các cam đang có; muốn dừng hẳn thì bấm Rút từng cam trước.").setNegativeButton("Không", null)
                .setPositiveButton("Ngắt") { _, _ -> u.goi("camlink_aiserver", "bo_json") { CanhServerJob.bo(this); tai() } }.show()
        })
    }

    private fun telegram(suc: JSONObject) {
        goc.addView(u.muc("Telegram"))
        val h = u.hop(); u.them(goc, h, 2)
        fun thu() = u.goi("camlink_aiserver", "tele_thu_json") { r -> if (r.optBoolean("ok")) tai { u.bao("Đã gửi thử", "Mở Telegram xem “${r.optString("noi")}” đã có tin chưa.") } else u.bao("Chưa gửi được", r.optString("loi")) }
        if (!suc.isNull("tele")) {
            h.addView(u.chu("✔ Gửi cảnh báo kèm ảnh tới “${suc.optString("tele")}”", 14f, true, "#36D399"))
            u.them(h, u.nut("Gửi thử") { thu() })
        } else if (suc.optBoolean("co_bot")) {
            h.addView(u.chu("Đã có bot. Mở bot trong Telegram bấm Bắt đầu, hoặc thêm bot vào nhóm rồi nhắn một câu, xong bấm Gửi thử.", 13f))
            u.them(h, u.nut("Gửi thử", true) { thu() })
        } else h.addView(u.chu("Miễn phí. Mở @BotFather trong Telegram, gõ /newbot, đặt tên, rồi dán mã bot nó đưa vào đây.", 13f))
        if (!suc.optBoolean("co_bot")) u.them(h, u.nut("Mở BotFather") { mo("https://t.me/BotFather") })
        val o = u.oNhap(if (suc.optBoolean("co_bot")) "Dán mã bot khác để đổi" else "Mã bot, dạng 123456:ABC…"); h.addView(o)
        u.them(h, u.nut("Lưu bot") {
            if (o.text.isBlank()) return@nut
            u.goi("camlink_aiserver", "tele_json", o.text.toString()) { r -> if (r.optBoolean("ok")) tai() else u.bao("Chưa lưu được", r.optString("loi")) }
        })
        h.addView(u.chu("Zalo, SMS: chưa có, sẽ là gói trả phí.", 12f, false, UiToi.MO))
    }

    private fun cam(t: JSONObject) {
        val ds = t.optJSONObject("cam") ?: JSONObject()
        goc.addView(u.muc("Cam đang canh (${ds.length()})"))
        if (ds.length() == 0) goc.addView(u.chu("Chưa có cam nào. Mở Giám sát → “🤖 Cam AI cả dự án”, hoặc bấm nút cam AI ở từng cam.", 13f, false, UiToi.MO))
        for (k in ds.keys()) {
            val c = ds.getJSONObject(k); val h = u.hop()
            val im = c.optInt("im")
            val (tt, mau) = when (c.optString("tt")) { "canh" -> "✔ đang canh" to "#36D399"; "mat_hinh" -> "✖ mất hình ${im / 60} phút" to "#FF8A80"; else -> "⏳ đang nối cam" to "#FFD27A" }
            h.addView(u.chu("${c.optString("diem")} · ${c.optString("ten")}", 14f, true)); h.addView(u.chu(tt, 13f, false, mau))
            val v = c.optJSONArray("viec") ?: JSONArray(); h.addView(u.chu((0 until v.length()).joinToString(" · ") { v.getString(it) }, 12f, false, UiToi.MO))
            c.optJSONObject("bien")?.let { b -> h.addView(u.chu("🚘 " + b.optString("chu"), 12f, false, if (b.optString("ma") == "doc_duoc") "#36D399" else "#FFD27A")) }
            u.them(h, u.nut("Rút khỏi server") {
                val p = k.split("|"); if (p.size != 3) return@nut
                u.goi("camlink_aiserver", "tat_json", p[0], JSONArray().put(JSONObject().put("stt", p[1]).put("cam", p[2].toInt())).toString()) { r -> if (r.optBoolean("ok")) tai() else u.bao("Chưa rút được", r.optString("loi")) }
            })
            u.them(goc, h)
        }
    }
}
