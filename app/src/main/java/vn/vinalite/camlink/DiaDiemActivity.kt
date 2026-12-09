package vn.vinalite.camlink

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.wifi.WifiManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import com.chaquo.python.Python
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * 2.18.0 — Dự án MỘT ĐỊA ĐIỂM (nhà / xưởng: có đầu ghi hoặc cam lẻ). Tách hẳn khỏi loại A (diện rộng): màn riêng, dữ liệu riêng (camlink_diadiem).
 * Luồng anh Huan chốt 09/12/2026: điền 3 ô → app tự quét → tick Đồng ý → app tự chạy hết.
 * Chỉ dừng hỏi khi lỗi WiFi hoặc modem; lỗi cam thì bỏ qua, chạy ngầm vòng 2.
 */
class DiaDiemActivity : Activity() {
    private val ui = Handler(Looper.getMainLooper())
    private lateinit var khung: LinearLayout
    private var ma = ""
    private var dangChay = false
    private var thanh: ProgressBar? = null
    private var chuBuoc: TextView? = null
    private var chuNhatKy: TextView? = null

    private val NEN = "#0F161C"; private val THE = "#172029"; private val CHU = "#EEF1F4"; private val MO = "#9AA7B3"
    private val LAM = "#0F5D8C"; private val LUC = "#1D7A46"; private val CAM = "#B9741C"

    private fun dd() = Python.getInstance().getModule("camlink_diadiem")
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    inner class NhatKy {
        fun ghi(s: String) {
            ui.post {
                if (s.startsWith("TIEN_DO ")) {
                    val x = s.substring(8)
                    val pct = x.substringBefore("|").trim().toIntOrNull() ?: 0
                    thanh?.progress = pct
                    chuBuoc?.text = "$pct% · " + x.substringAfter("|", "")
                } else {
                    val t = chuNhatKy ?: return@post
                    val cu = t.text.toString().split("\n").takeLast(7)
                    t.text = (cu + s).joinToString("\n")
                }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val sv = ScrollView(this)
        sv.setBackgroundColor(Color.parseColor(NEN))
        sv.isFillViewport = true
        khung = LinearLayout(this)
        khung.orientation = LinearLayout.VERTICAL
        khung.setPadding(dp(18), dp(18), dp(18), dp(24))
        sv.addView(khung)
        setContentView(sv)
        manDanhSach()
    }

    override fun onBackPressed() {
        if (dangChay) { Toast.makeText(this, "App đang chạy — chờ xong hoặc để app chạy nền", Toast.LENGTH_SHORT).show(); return }
        if (ma.isNotEmpty()) { ma = ""; manDanhSach() } else super.onBackPressed()
    }

    // ---------------------------------------------------------------- các viên gạch giao diện
    private fun chu(s: String, co: Float = 15f, mau: String = CHU, dam: Boolean = false): TextView {
        val t = TextView(this)
        t.text = s; t.textSize = co; t.setTextColor(Color.parseColor(mau))
        if (dam) t.setTypeface(null, Typeface.BOLD)
        val lp = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        lp.topMargin = dp(6)
        t.layoutParams = lp
        return t
    }

    private fun the(nen: String = THE, vien: String? = null): LinearLayout {
        val l = LinearLayout(this)
        l.orientation = LinearLayout.VERTICAL
        l.setPadding(dp(14), dp(12), dp(14), dp(14))
        l.background = GradientDrawable().apply {
            setColor(Color.parseColor(nen)); cornerRadius = dp(14).toFloat()
            if (vien != null) setStroke(dp(1), Color.parseColor(vien))
        }
        val lp = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        lp.topMargin = dp(12)
        l.layoutParams = lp
        return l
    }

    private fun nut(s: String, mau: String = LAM, bam: () -> Unit): Button {
        val b = Button(this)
        b.text = s; b.isAllCaps = false; b.textSize = 16f; b.setTextColor(Color.WHITE)
        b.background = GradientDrawable().apply { setColor(Color.parseColor(mau)); cornerRadius = dp(14).toFloat() }
        val lp = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(54))
        lp.topMargin = dp(16)
        b.layoutParams = lp
        b.setOnClickListener { bam() }
        return b
    }

    private fun o(goiY: String, giaTri: String = "", matKhau: Boolean = false, so: Boolean = false): EditText {
        val e = EditText(this)
        e.hint = goiY; e.setText(giaTri); e.textSize = 16f
        e.setTextColor(Color.parseColor(CHU)); e.setHintTextColor(Color.parseColor("#6F7C88"))
        e.inputType = when {
            so -> InputType.TYPE_CLASS_NUMBER
            matKhau -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            else -> InputType.TYPE_CLASS_TEXT
        }
        e.setPadding(dp(14), dp(12), dp(14), dp(12))
        e.background = GradientDrawable().apply { setColor(Color.parseColor(THE)); cornerRadius = dp(12).toFloat(); setStroke(dp(1), Color.parseColor("#2C3A47")) }
        val lp = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        lp.topMargin = dp(6)
        e.layoutParams = lp
        return e
    }

    private fun dau(nho: String, to: String) {
        khung.removeAllViews()
        if (nho.isNotEmpty()) khung.addView(chu(nho, 12f, MO))
        khung.addView(chu(to, 21f, CHU, true))
    }

    private fun mangWifi(): Pair<String, String> {
        val wm = applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        val d = wm.dhcpInfo ?: return Pair("", "")
        fun ip(v: Int) = if (v == 0) "" else "${v and 255}.${v shr 8 and 255}.${v shr 16 and 255}.${v shr 24 and 255}"
        return Pair(ip(d.ipAddress), ip(d.gateway))
    }

    private fun nen(viec: () -> String, xong: (String) -> Unit) {
        dangChay = true
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        Thread {
            val r = try { viec() } catch (e: Exception) { "LOI:" + (e.message ?: e.toString()).take(300) }
            ui.post {
                dangChay = false
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                if (!isFinishing) xong(r)
            }
        }.start()
    }

    // ---------------------------------------------------------------- 1 · danh sách
    private fun manDanhSach() {
        dau("CamLink", "Nhà / xưởng (một địa điểm)")
        khung.addView(chu("Một modem, có đầu ghi hoặc cam lẻ. Dự án diện rộng nhiều điểm vẫn ở trang chủ như cũ.", 13f, MO))
        val ds = try { JSONArray(dd().callAttr("dd_ds").toString()) } catch (_: Exception) { JSONArray() }
        for (i in 0 until ds.length()) {
            val p = ds.getJSONObject(i)
            val t = the()
            t.addView(chu(p.optString("ten"), 16f, CHU, true))
            t.addView(chu((if (p.optString("loai") == "C") "Cam lẻ" else "Có đầu ghi") + " · " + p.optString("tom_tat"), 13f, MO))
            t.setOnClickListener {
                ma = p.optString("ma")
                val kq = try { dd().callAttr("dd_ket_qua", ma).toString() } catch (_: Exception) { "" }
                if (kq.isNotEmpty() && JSONObject(kq).optString("dung", "null") == "null") manKetQua(JSONObject(kq)) else batDauQuet()
            }
            khung.addView(t)
        }
        khung.addView(nut("+ Tạo dự án") { manThongTin() })
    }

    // ---------------------------------------------------------------- 2 · thông tin (3 ô)
    private fun manThongTin() {
        dau("Tạo dự án", "Thông tin công trình")
        khung.addView(chu("Tên dự án", 13f, MO)); val ten = o("VD: Xưởng cơ khí Bình Dương"); khung.addView(ten)
        khung.addView(chu("Mật khẩu đầu ghi / cam (user admin)", 13f, MO)); val mk = o("Mật khẩu", matKhau = true); khung.addView(mk)
        khung.addView(chu("Số cam dự kiến (không bắt buộc)", 13f, MO)); val so = o("VD: 16", so = true); khung.addView(so)
        val gap = the()
        gap.addView(chu("Tên miền DDNS (nếu có) ▾", 14f, "#C9D3DC"))
        val dom = o("VD: xuong.ddns.net"); val du = o("Tài khoản No-IP"); val dpw = o("Mật khẩu No-IP", matKhau = true)
        for (v in listOf(dom, du, dpw)) { v.visibility = View.GONE; gap.addView(v) }
        gap.setOnClickListener { for (v in listOf(dom, du, dpw)) v.visibility = View.VISIBLE }
        khung.addView(gap)
        khung.addView(chu("Không nhập tên miền thì app kiểm bằng IP của điểm.", 12f, MO))
        khung.addView(nut("Vào WiFi điểm này rồi quét") {
            if (ten.text.toString().trim().isEmpty() || mk.text.toString().isEmpty()) {
                Toast.makeText(this, "Nhập tên dự án và mật khẩu đầu ghi / cam", Toast.LENGTH_SHORT).show(); return@nut
            }
            ma = try {
                dd().callAttr("dd_tao", ten.text.toString(), "B", mk.text.toString(), so.text.toString().toIntOrNull() ?: 0,
                    dom.text.toString(), du.text.toString(), dpw.text.toString()).toString()
            } catch (e: Exception) { Toast.makeText(this, "Chưa tạo được dự án: ${e.message}", Toast.LENGTH_LONG).show(); return@nut }
            batDauQuet()
        })
    }

    // ---------------------------------------------------------------- 3 · quét (tự chạy)
    private fun batDauQuet() {
        val (may, gw) = mangWifi()
        if (may.isEmpty() || gw.isEmpty()) { manDung("wifi", "Điện thoại chưa vào WiFi của điểm này") { batDauQuet() }; return }
        dau("Mạng $gw", "Đang quét mạng…")
        val pb = ProgressBar(this); khung.addView(pb)
        chuNhatKy = chu("", 13f, MO); khung.addView(chuNhatKy)
        khung.addView(chu("Không cần bấm gì. Quét xong app tự lập phương án. Lúc quét app chỉ đọc, chưa đổi gì trên thiết bị.", 13f, MO))
        nen({ dd().callAttr("dd_quet", ma, may, gw, NhatKy()).toString() }) { r ->
            if (r.startsWith("LOI:") || r.isEmpty()) {
                dau("", "Chưa quét được")
                khung.addView(chu(r.removePrefix("LOI:"), 14f, "#F5B860"))
                khung.addView(nut("Quét lại") { batDauQuet() })
            } else manPhuongAn(JSONObject(r))
        }
    }

    // ---------------------------------------------------------------- 4 · phương án + tick đồng ý
    private fun manPhuongAn(pa: JSONObject) {
        dau(pa.optString("thiet_bi"), pa.optString("tieu_de"))
        if (pa.optInt("so_cam") == 0) {
            khung.addView(chu("Không thấy cam hay đầu ghi nào trong mạng này. Kiểm tra dây mạng, nguồn cam và mật khẩu đã nhập.", 14f, "#F5B860"))
            khung.addView(nut("Quét lại") { batDauQuet() }); return
        }
        val t = the()
        val dong = pa.optJSONArray("dong") ?: JSONArray()
        for (i in 0 until dong.length()) {
            val d = dong.getJSONArray(i)
            t.addView(chu(d.getString(0), 12f, MO)); t.addView(chu(d.getString(1), 15f, CHU, true))
        }
        khung.addView(t)
        val loi = pa.optJSONArray("loi") ?: JSONArray()
        for (i in 0 until loi.length()) khung.addView(chu("⚠ " + loi.getString(i), 14f, "#F5B860"))
        val tu = pa.optJSONArray("tu_lam") ?: JSONArray()
        if (tu.length() > 0) {
            khung.addView(chu("App sẽ tự làm, không hỏi", 13f, MO).apply { (layoutParams as LinearLayout.LayoutParams).topMargin = dp(14) })
            val t2 = the()
            for (i in 0 until tu.length()) { val d = tu.getJSONArray(i); t2.addView(chu(d.getString(0) + ":  " + d.getString(1), 14f)) }
            khung.addView(t2)
        }
        val ct = pa.optJSONArray("chi_tiet") ?: JSONArray()
        val gap = the()
        gap.addView(chu("Xem IP và cổng từng thiết bị (${ct.length()}) ▾", 14f, "#C9D3DC"))
        val chiTiet = chu((0 until ct.length()).joinToString("\n") { ct.getString(it) }, 12f, MO); chiTiet.visibility = View.GONE
        gap.addView(chiTiet); gap.setOnClickListener { chiTiet.visibility = if (chiTiet.visibility == View.GONE) View.VISIBLE else View.GONE }
        khung.addView(gap)
        val tick = CheckBox(this)
        tick.text = "Tôi đồng ý phương án này"; tick.textSize = 16f; tick.setTextColor(Color.parseColor(CHU))
        tick.setPadding(dp(8), dp(14), dp(8), dp(14))
        val lpT = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT); lpT.topMargin = dp(14)
        tick.layoutParams = lpT
        tick.background = GradientDrawable().apply { setColor(Color.parseColor("#0F2F45")); cornerRadius = dp(14).toFloat() }
        khung.addView(tick)
        khung.addView(nut("Bắt đầu — app tự chạy hết", LUC) {
            if (!tick.isChecked) { Toast.makeText(this, "Tick \"Tôi đồng ý phương án này\" trước", Toast.LENGTH_SHORT).show(); return@nut }
            batDauCai()
        })
        khung.addView(nut("Quét lại", "#2C3A47") { batDauQuet() })
    }

    // ---------------------------------------------------------------- 5 · đang cài (không hỏi gì, trừ WiFi / modem)
    private fun batDauCai() {
        val (may, gw) = mangWifi()
        if (may.isEmpty() || gw.isEmpty()) { manDung("wifi", "Điện thoại chưa vào WiFi của điểm này") { batDauCai() }; return }
        dau("Có thể cất điện thoại, xong app báo", "Đang cài…")
        val pb = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal)
        pb.max = 100; pb.progress = 2
        val lp = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(10)); lp.topMargin = dp(14); pb.layoutParams = lp
        thanh = pb; khung.addView(pb)
        chuBuoc = chu("2% · Bắt đầu", 15f, CHU, true); khung.addView(chuBuoc)
        val t = the(); chuNhatKy = chu("", 12f, MO); t.addView(chuNhatKy); khung.addView(t)
        khung.addView(chu("Cam nào lỗi app bỏ qua và tự xử lý ở vòng 2 (chạy ngầm). Chỉ dừng hỏi khi không vào được WiFi hoặc modem.", 13f, MO))
        nen({ dd().callAttr("dd_cai", ma, may, gw, NhatKy()).toString() }) { r ->
            if (r.startsWith("LOI:") || r.isEmpty()) {
                dau("", "Lượt cài bị ngắt")
                khung.addView(chu(r.removePrefix("LOI:"), 14f, "#F5B860"))
                khung.addView(nut("Chạy lại (chỉ làm phần còn thiếu)") { batDauQuet() })
                return@nen
            }
            val kq = JSONObject(r)
            val dung = kq.optString("dung", "null")
            if (dung == "wifi" || dung == "modem") manDung(dung, kq.optString("cau")) { batDauCai() } else manKetQua(kq)
        }
    }

    // ---------------------------------------------------------------- 6 · màn dừng DUY NHẤT: WiFi / modem
    private fun manDung(loai: String, cau: String, chayTiep: () -> Unit) {
        dau("Tạm dừng — cần anh xử lý", if (loai == "wifi") "Chưa vào WiFi của điểm" else "Không vào được modem")
        val t = the("#2A1E0E", CAM)
        t.addView(chu(cau, 15f, "#F5B860"))
        if (loai == "wifi") {
            t.addView(chu("Vào WiFi của modem đang cắm đầu ghi / cam rồi bấm chạy tiếp.", 14f))
            khung.addView(t)
            khung.addView(nut("Mở cài đặt WiFi", "#2C3A47") { try { startActivity(Intent(android.provider.Settings.ACTION_WIFI_SETTINGS)) } catch (_: Exception) {} })
            khung.addView(nut("Chạy tiếp") { chayTiep() })
        } else {
            t.addView(chu("App đã thử mật khẩu in trên tem modem. Nhập mật khẩu QUẢN TRỊ modem (không phải mật khẩu WiFi):", 14f))
            val u = o("User modem", "admin"); val p = o("Mật khẩu quản trị modem", matKhau = true)
            t.addView(u); t.addView(p)
            khung.addView(t)
            khung.addView(nut("Chạy tiếp từ bước 2") {
                if (p.text.toString().isEmpty()) { Toast.makeText(this, "Nhập mật khẩu modem", Toast.LENGTH_SHORT).show(); return@nut }
                try {
                    dd().callAttr("dd_dat", ma, "modem_user", u.text.toString().trim().ifEmpty { "admin" })
                    dd().callAttr("dd_dat", ma, "modem_pw", p.text.toString())
                } catch (_: Exception) {}
                chayTiep()
            })
        }
        khung.addView(chu("Chỉ 2 lỗi làm app dừng hỏi: WiFi và modem. Lỗi ở cam thì app tự xử lý.", 13f, MO))
    }

    // ---------------------------------------------------------------- 7 · kết quả
    private fun oSo(so: Int, nhan: String, nen: String, mau: String): LinearLayout {
        val l = LinearLayout(this)
        l.orientation = LinearLayout.VERTICAL; l.gravity = Gravity.CENTER
        l.setPadding(dp(4), dp(12), dp(4), dp(12))
        l.background = GradientDrawable().apply { setColor(Color.parseColor(nen)); cornerRadius = dp(14).toFloat() }
        val a = TextView(this); a.text = so.toString(); a.textSize = 26f; a.setTextColor(Color.parseColor(mau)); a.setTypeface(null, Typeface.BOLD); a.gravity = Gravity.CENTER
        val b = TextView(this); b.text = nhan; b.textSize = 12f; b.setTextColor(Color.parseColor(mau)); b.gravity = Gravity.CENTER
        l.addView(a); l.addView(b)
        val lp = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f); lp.setMargins(dp(3), 0, dp(3), 0)
        l.layoutParams = lp
        return l
    }

    private fun manKetQua(kq: JSONObject) {
        val len = kq.optInt("len_hinh"); val tong = kq.optInt("tong")
        dau(if (kq.optInt("vong2") > 0) "Đã chạy vòng 2: ${kq.optInt("vong2")} lượt" else "", "Xong · $len/$tong cam lên hình")
        val hang = LinearLayout(this); hang.orientation = LinearLayout.HORIZONTAL
        val lpH = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT); lpH.topMargin = dp(14); hang.layoutParams = lpH
        hang.addView(oSo(len, "lên hình", "#12351F", "#8FD6A8"))
        hang.addView(oSo(kq.optInt("chua_duoc"), "chưa được", "#3A1512", "#F29A92"))
        hang.addView(oSo(kq.optInt("thieu"), "không thấy", "#23303C", "#C9D3DC"))
        khung.addView(hang)
        if (!kq.optBoolean("ngoai_ok")) khung.addView(chu("⚠ Kiểm từ ngoài chưa đạt đủ cổng — xem nhật ký, hoặc bấm Cài tiếp sau vài phút.", 14f, "#F5B860"))
        val con = kq.optJSONArray("con") ?: JSONArray()
        if (con.length() > 0 || kq.optInt("thieu") > 0) {
            khung.addView(chu("Còn lại (không bắt buộc xử lý ngay)", 13f, MO).apply { (layoutParams as LinearLayout.LayoutParams).topMargin = dp(14) })
            val t = the()
            for (i in 0 until con.length()) t.addView(chu("• " + con.getString(i), 14f))
            if (kq.optInt("thieu") > 0) t.addView(chu("• ${kq.optInt("thieu")} cam chưa thấy trên mạng (chưa cắm / chưa có nguồn)", 14f))
            val mk = o("Mật khẩu khác để thử cho cam sai mật khẩu", matKhau = true); t.addView(mk)
            khung.addView(t)
            khung.addView(nut("Cài tiếp — chỉ làm phần còn thiếu") {
                if (mk.text.toString().isNotEmpty()) try { dd().callAttr("dd_dat", ma, "mk_them", mk.text.toString()) } catch (_: Exception) {}
                val (may, gw) = mangWifi()
                if (may.isEmpty()) { manDung("wifi", "Điện thoại chưa vào WiFi của điểm này") { batDauQuet() }; return@nut }
                dau("", "Đang quét lại…"); khung.addView(ProgressBar(this)); chuNhatKy = chu("", 13f, MO); khung.addView(chuNhatKy)
                nen({ dd().callAttr("dd_quet", ma, may, gw, NhatKy()).toString() }) { r -> if (r.startsWith("LOI:") || r.isEmpty()) batDauQuet() else batDauCai() }
            })
        }
        if (len > 0) khung.addView(nut("Xem $len cam đang lên", LUC) { moGiamSat() })
        khung.addView(nut("Về danh sách", "#2C3A47") { ma = ""; manDanhSach() })
    }

    private fun moGiamSat() {
        val s = try { dd().callAttr("dd_giam_sat", ma).toString() } catch (e: Exception) { Toast.makeText(this, "Chưa mở được Giám sát: ${e.message}", Toast.LENGTH_LONG).show(); return }
        val f = File(cacheDir, "giamsat_dd.json")
        f.writeText(s)
        startActivity(Intent(this, GiamSatActivity::class.java).putExtra("file", f.absolutePath).putExtra("ma", ""))
    }
}
