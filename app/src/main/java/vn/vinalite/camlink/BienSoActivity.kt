package vn.vinalite.camlink

import android.app.Activity
import android.app.AlertDialog
import android.os.Bundle
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

/** Theo dõi biển số (2.42.0): danh sách biển server đang canh, lần thấy gần nhất, lộ trình qua các cam. */
class BienSoActivity : Activity() {
    private val u by lazy { UiToi(this) }
    private lateinit var goc: LinearLayout

    override fun onCreate(s: Bundle?) { super.onCreate(s); tai() }

    private fun tai() {
        goc = u.khung("🚘 Theo dõi biển số")
        val cho = u.chu("Đang hỏi server…", mau = UiToi.MO); goc.addView(cho)
        u.goi("camlink_aiserver", "bien_json") { r -> goc.removeView(cho); ve(r) }
    }

    private fun ve(r: JSONObject) {
        if (!r.optBoolean("ok")) {
            goc.addView(u.chu("✖ " + r.optString("loi"), 14f, true, "#FF8A80")); u.them(goc, u.nut("Thử lại", true) { tai() }); return
        }
        if (!r.optBoolean("noi")) { goc.addView(u.chu("Chưa nối server canh cam. Biển số do server đọc suốt ngày đêm nên phải nối server trước.", 13f)); return }
        if (!r.optBoolean("co_may_doc")) {
            goc.addView(u.chu("Server này cài từ bản cũ, chưa có phần đọc biển số. Vào Server canh cam, chép lại lệnh cài rồi chạy lại trên server.", 13f, false, "#FFD27A")); return
        }
        goc.addView(u.chu("Xe mang biển trong danh sách đi qua cam AI nào thì server nhắn Telegram kèm ảnh, và ghi vào mục Cảnh báo. Biển của xe khác không được lưu lại.", 13f, false, UiToi.MO))
        goc.addView(u.muc("Thêm biển cần theo dõi"))
        val oB = u.oNhap("Biển số, ví dụ 59U1-161.24"); goc.addView(oB)
        val oG = u.oNhap("Ghi chú (không bắt buộc), ví dụ xe tải vàng"); u.them(goc, oG)
        u.them(goc, u.nut("Thêm", true) {
            u.goi("camlink_aiserver", "bien_them_json", oB.text.toString(), oG.text.toString()) { k -> if (k.optBoolean("ok")) tai() else u.bao("Chưa thêm được", k.optString("loi")) }
        })
        val ds = r.optJSONArray("ds") ?: JSONArray()
        goc.addView(u.muc("Đang theo dõi ${ds.length()} biển"))
        for (i in 0 until ds.length()) {
            val x = ds.getJSONObject(i); val h = u.hop(); val bien = x.optString("bien"); val hien = x.optString("hien")
            h.addView(u.chu(hien, 18f, true))
            if (x.optString("ghi_chu").isNotEmpty()) h.addView(u.chu(x.optString("ghi_chu"), 13f, false, UiToi.MO))
            val c = x.optJSONObject("lan_cuoi")
            h.addView(u.chu(if (c == null) "Chưa thấy ở cam nào" else "Thấy gần nhất: ${c.optString("gio")} · ${c.optString("diem")} · ${c.optString("cam")}", 13f, false, if (c == null) UiToi.MO else "#36D399"))
            u.them(h, u.nut("Xem lộ trình") { loTrinh(bien) })
            u.them(h, u.nutNguy("Thôi theo dõi biển này") {
                AlertDialog.Builder(this).setMessage("Thôi theo dõi biển $hien? Các lần đã thấy vẫn còn trong mục Cảnh báo.").setNegativeButton("Giữ", null).setPositiveButton("Thôi theo dõi") { _, _ ->
                    u.goi("camlink_aiserver", "bien_xoa_json", bien) { k -> if (k.optBoolean("ok")) tai() else u.bao("Chưa bỏ được", k.optString("loi")) }
                }.show()
            })
            u.them(goc, h)
        }
        u.them(goc, u.nut("↻ Làm mới") { tai() }, 18)
    }

    private fun loTrinh(bien: String) {
        u.goi("camlink_aiserver", "bien_lo_trinh_json", bien) { r ->
            if (!r.optBoolean("ok")) { u.bao("Chưa xem được", r.optString("loi")); return@goi }
            val ds = r.optJSONArray("ds") ?: JSONArray()
            val chu = if (ds.length() == 0) "Chưa cam nào thấy biển này trong 7 ngày qua." else (0 until ds.length()).joinToString("\n\n") { "${it + 1}. " + ds.getJSONObject(it).optString("chu") }
            u.bao("Lộ trình ${r.optString("hien")}", chu)
        }
    }
}
