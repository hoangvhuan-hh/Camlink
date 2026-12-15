package vn.vinalite.camlink

import android.app.Activity
import android.app.AlertDialog
import android.os.Bundle
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Chuyển cam AI hàng loạt (2.30.0): tick sẵn mọi cam của dự án, bỏ bớt được; server không đủ chỗ thì nói ngay, không bật dở. */
class CamAiDuAnActivity : Activity() {
    private val u by lazy { UiToi(this) }
    private var ma = ""
    private var view = "duong"
    private val cam = ArrayList<Pair<JSONObject, CheckBox>>()
    private var tt: JSONObject? = null
    private lateinit var dem: TextView
    private lateinit var nutBat: Button
    private var oPhep: CheckBox? = null

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        ma = intent.getStringExtra("ma") ?: ""
        val goc = u.khung("🤖 Cam AI cả dự án")
        val kq = try { JSONObject(File(intent.getStringExtra("file") ?: "").readText()) } catch (e: Exception) { goc.addView(u.chu("Chưa đọc được danh sách cam: ${e.message}", mau = "#FF8A80")); return }
        goc.addView(u.muc("Các cam này nhìn gì?"))
        goc.addView(u.chonMot(listOf("duong" to "Mặt đường", "cong" to "Cổng", "san" to "Sân, kho", "cua" to "Cửa"), view) { view = it })
        goc.addView(u.chu("Cam đã cài việc riêng thì giữ nguyên.", 12f, false, UiToi.MO))
        dem = u.chu("", 15f, true)
        goc.addView(dem)
        val hop = u.hop()
        val chonHet = LinearLayout(this)
        chonHet.addView(u.nut("Chọn hết") { cam.forEach { it.second.isChecked = true } }, LinearLayout.LayoutParams(0, -2, 1f).apply { marginEnd = u.dp(6) })
        chonHet.addView(u.nut("Bỏ hết") { cam.forEach { it.second.isChecked = false } }, LinearLayout.LayoutParams(0, -2, 1f))
        u.them(goc, chonHet)
        val dsD = kq.optJSONArray("diem") ?: JSONArray(); var boQua = 0
        for (p in (0 until dsD.length()).map { dsD.getJSONObject(it) }.sortedBy { it.optString("stt").toIntOrNull() ?: 9999 }) {
            val cs = p.optJSONArray("cam") ?: continue
            for (i in 0 until cs.length()) {
                val c = cs.getJSONObject(i)
                if (c.optString("live").isEmpty()) { boQua++; continue }
                val x = JSONObject().put("stt", p.optString("stt")).put("cam", c.optInt("so")).put("url", c.optString("live")).put("ten", "Cam ${c.optInt("so")}").put("diem", p.optString("ten").ifEmpty { "Điểm ${soHien(p)}" }).put("ban_do", p.optString("map"))
                val o = u.o("${x.getString("diem")} · Cam ${c.optInt("so")}", true) { capNhat() }
                cam.add(x to o); hop.addView(o)
            }
        }
        u.them(goc, hop)
        if (boQua > 0) goc.addView(u.chu("$boQua cam chưa có luồng hình nên không chuyển được, kiểm tra lại cam rồi vào đây.", 12f, false, "#FFD27A"))
        val phep = u.o("Chủ cam đã cho phép đưa các cam này lên server", false) { capNhat() }; phep.visibility = android.view.View.GONE
        oPhep = phep; u.them(goc, phep, 14)
        nutBat = u.nut("", true) { bat() }; u.them(goc, nutBat)
        u.them(goc, u.nut("🖥 Server canh cam và Telegram") { startActivity(android.content.Intent(this, ServerAiActivity::class.java)) })
        u.them(goc, u.nutNguy("📷 Đưa các cam đã chọn về cam thường") { AlertDialog.Builder(this).setMessage("Đưa ${chon().size} cam đã chọn về cam thường? AI và server thôi canh; việc và làn đã cài vẫn giữ.").setNegativeButton("Không", null).setPositiveButton("Về cam thường") { _, _ -> tat() }.show() }, 18)
        capNhat()
    }

    override fun onResume() { super.onResume(); if (::nutBat.isInitialized) u.goi("camlink_aiserver", "trang_thai_json") { tt = it; capNhat() } }

    private fun chon() = cam.filter { it.second.isChecked }.map { it.first }
    private fun ds() = JSONArray().apply { chon().forEach { put(it) } }.toString()

    /** Số chỗ server còn thiếu cho các cam đang tick (0 = đủ chỗ hoặc chưa nối server). */
    private fun thieu(): Int {
        val s = tt?.optJSONObject("suc") ?: return 0; val co = tt?.optJSONObject("cam") ?: JSONObject()
        return (s.optInt("dang") + chon().count { !co.has("$ma|${it.getString("stt")}|${it.getInt("cam")}") } - s.optInt("chua")).coerceAtLeast(0)
    }

    private fun capNhat() {
        if (!::nutBat.isInitialized) return
        val n = chon().size; val s = tt?.optJSONObject("suc"); val t = thieu(); val noi = tt?.optBoolean("noi") == true
        dem.text = "Chọn $n/${cam.size} cam" + when {
            tt == null -> ""
            !noi -> ". Chưa nối server: AI chỉ canh khi đang mở xem."
            s == null -> ". Server không trả lời."
            t > 0 -> ". Server canh được ${s.optInt("chua")}, thiếu chỗ cho $t cam: bỏ bớt cam hoặc nâng server."
            else -> ". Server canh được ${s.optInt("chua")}, đủ chỗ."
        }
        dem.setTextColor(android.graphics.Color.parseColor(if (t > 0 || noi && s == null) "#FF8A80" else UiToi.SANG))
        oPhep?.visibility = if (noi) android.view.View.VISIBLE else android.view.View.GONE
        val duoc = n > 0 && t == 0 && tt != null && (!noi || s != null && oPhep?.isChecked == true)
        nutBat.text = "Chuyển $n cam sang AI"; nutBat.isEnabled = duoc; nutBat.alpha = if (duoc) 1f else .45f
    }

    private fun bat() {
        nutBat.isEnabled = false; nutBat.text = "Đang chuyển…"
        u.goi("camlink_aiserver", "bat_du_an_json", ma, ds(), view, oPhep?.isChecked == true) { r -> capNhat(); if (r.optBoolean("ok")) u.bao("Xong", r.optString("cau")) { finish() } else u.bao("Chưa chuyển cam nào", r.optString("loi")) }
    }

    private fun tat() = u.goi("camlink_aiserver", "tat_du_an_json", ma, ds()) { r -> if (r.optBoolean("ok")) u.bao("Xong", "Các cam đã chọn về cam thường.") { finish() } else u.bao("Chưa về cam thường được", r.optString("loi")) }
}
