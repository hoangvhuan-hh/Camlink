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
        fun ip(v: Int) = if (v == 0) "" else "${v and 255}.${v shr 8 and 255}.${v shr 16 and 255}.${v shr 24 and 255}"
        val d = wm.dhcpInfo
        var may = if (d == null) "" else ip(d.ipAddress)
        // 30/12 · mạng không có modem (đầu ghi + switch) thường phải đặt IP tay cho điện thoại → máy không báo qua DHCP: tự đọc IP đang có của cổng WiFi / dây
        if (may.isEmpty()) may = ipNoiBo()
        return Pair(may, if (d == null) "" else ip(d.gateway))
    }

    private fun ipNoiBo(): String {
        try {
            val ds = java.net.NetworkInterface.getNetworkInterfaces() ?: return ""
            for (ni in java.util.Collections.list(ds)) {
                if (!ni.isUp || ni.isLoopback) continue
                val ten = ni.name.lowercase()
                if (!(ten.startsWith("wlan") || ten.startsWith("eth"))) continue
                for (a in java.util.Collections.list(ni.inetAddresses)) {
                    if (a is java.net.Inet4Address && a.isSiteLocalAddress) return a.hostAddress ?: ""
                }
            }
        } catch (_: Exception) {}
        return ""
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
        val nhom = try { JSONArray(dd().callAttr("dd_chuoi").toString()) } catch (_: Exception) { JSONArray() }
        for (n in 0 until nhom.length()) {
            val g = nhom.getJSONObject(n)
            if (g.optString("ten").isNotEmpty())      // 2.21.0 chuỗi chi nhánh: một dòng tổng cho cả chuỗi
                khung.addView(chu("${g.optString("ten")} · ${g.optInt("so_dia_diem")} địa điểm · ${g.optInt("len")}/${g.optInt("tong")} cam lên", 13f, "#8FD6A8", true)
                    .apply { (layoutParams as LinearLayout.LayoutParams).topMargin = dp(12) })
            val ds = g.optJSONArray("dia_diem") ?: JSONArray()
            for (i in 0 until ds.length()) {
                val p = ds.getJSONObject(i)
                val loai = p.optString("loai")
                val t = the()
                t.addView(chu(p.optString("ten"), 16f, CHU, true))
                t.addView(chu((when (loai) { "C" -> "Cam lẻ · "; "E" -> ""; else -> "Có đầu ghi · " }) + p.optString("tom_tat"), 13f, MO))
                t.setOnClickListener {
                    ma = p.optString("ma")
                    if (loai == "E") { manGiamSatE(); return@setOnClickListener }
                    val kq = try { dd().callAttr("dd_ket_qua", ma).toString() } catch (_: Exception) { "" }
                    if (kq.isNotEmpty() && JSONObject(kq).optString("dung", "null") == "null") manKetQua(JSONObject(kq)) else batDauQuet()
                }
                khung.addView(t)
            }
        }
        khung.addView(nut("+ Tạo dự án") { manThongTin() })
        khung.addView(nut("+ Chỉ giám sát hệ có sẵn (không cài)", "#2C3A47") { manThongTinE() })
    }

    // ---------------------------------------------------------------- 2.21.0 · loại E: chỉ giám sát hệ có sẵn
    private fun manThongTinE() {
        dau("Không cài gì — chỉ xem và theo dõi", "Giám sát hệ có sẵn")
        khung.addView(chu("Tên", 13f, MO)); val ten = o("VD: Kho Long An"); khung.addView(ten)
        khung.addView(chu("Chuỗi / chi nhánh (không bắt buộc)", 13f, MO)); val chuoi = o("VD: Chuỗi kho ABC"); khung.addView(chuoi)
        khung.addView(chu("Tên miền hoặc IP WAN", 13f, MO)); val dom = o("VD: kho.ddns.net"); khung.addView(dom)
        khung.addView(chu("User / mật khẩu xem (do chủ hệ thống cấp)", 13f, MO)); val us = o("User", "admin"); khung.addView(us); val mk = o("Mật khẩu", matKhau = true); khung.addView(mk)
        val dg = CheckBox(this); dg.text = "Xem qua đầu ghi (bỏ tick = cam lẻ, mỗi cam một cổng)"; dg.isChecked = true; dg.setTextColor(Color.parseColor(CHU)); khung.addView(dg)
        val dahua = CheckBox(this); dahua.text = "Đầu ghi Dahua / KBVision (bỏ tick = Hikvision và hãng dùng chung kiểu)"; dahua.setTextColor(Color.parseColor(CHU)); khung.addView(dahua)
        khung.addView(chu("Cổng web · cổng hình (RTSP) · số kênh / số cam", 13f, MO))
        val http = o("Cổng web", "80", so = true); khung.addView(http); val rtsp = o("Cổng hình", "554", so = true); khung.addView(rtsp); val so = o("Số kênh / cam", "4", so = true); khung.addView(so)
        khung.addView(nut("Lưu và kiểm ngay", LUC) {
            if (ten.text.toString().trim().isEmpty() || dom.text.toString().trim().isEmpty()) { Toast.makeText(this, "Nhập tên và tên miền / IP WAN", Toast.LENGTH_SHORT).show(); return@nut }
            ma = try {
                dd().callAttr("dd_tao_giam_sat", ten.text.toString(), dom.text.toString(), us.text.toString(), mk.text.toString(), if (dg.isChecked) "dau_ghi" else "cam_le",
                    http.text.toString().toIntOrNull() ?: 80, rtsp.text.toString().toIntOrNull() ?: 554, so.text.toString().toIntOrNull() ?: 1, if (dahua.isChecked) "dahua" else "hik").toString()
            } catch (e: Exception) { Toast.makeText(this, "Chưa lưu được: ${e.message}", Toast.LENGTH_LONG).show(); return@nut }
            if (chuoi.text.toString().trim().isNotEmpty()) try { dd().callAttr("dd_dat", ma, "chuoi", chuoi.text.toString()) } catch (_: Exception) {}
            manGiamSatE()
        })
        khung.addView(nut("Về danh sách", "#2C3A47") { ma = ""; manDanhSach() })
    }

    private fun manGiamSatE() {
        dau("Đang kiểm từng kênh từ ngoài (chỉ đọc)", "Đang kiểm…")
        khung.addView(ProgressBar(this))
        nen({ dd().callAttr("dd_kiem_giam_sat", ma).toString() }) { r ->
            val j = try { JSONObject(r) } catch (_: Exception) { JSONObject() }
            dau("Chỉ giám sát — app không cài gì ở hệ này", "${j.optInt("len_hinh")}/${j.optInt("tong")} đang lên hình")
            if (r.startsWith("LOI:")) khung.addView(chu(r.removePrefix("LOI:"), 14f, "#F5B860"))
            khung.addView(nut("Xem lưới Giám sát", LUC) { moGiamSat() })
            khung.addView(nut("Hồ sơ theo kênh (PDF)") { guiHoSo() })
            khung.addView(nut("Kiểm lại", "#2C3A47") { manGiamSatE() })
            khung.addView(nut("Về danh sách", "#2C3A47") { ma = ""; manDanhSach() })
        }
    }

    private fun guiHoSo() = guiTep("dd_ho_so", "application/pdf", "Gửi hồ sơ hệ thống camera", "Chưa lập được hồ sơ", "Hồ sơ đã lưu")

    // 30/12 · danh sách bàn giao: kênh, IP, model, số seri từng cam (không có mật khẩu)
    private fun guiDanhSach() = guiTep("dd_danh_sach", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "Gửi danh sách camera", "Chưa xuất được danh sách", "Danh sách đã lưu")

    private fun guiTep(ham: String, kieu: String, tieuDe: String, cauLoi: String, cauLuu: String) {
        nen({ dd().callAttr(ham, ma).toString() }) { r ->
            val f = File(r)
            if (r.startsWith("LOI:") || !f.exists()) { Toast.makeText(this, cauLoi + ": " + r.removePrefix("LOI:"), Toast.LENGTH_LONG).show(); return@nen }
            try {
                val i = Intent(Intent.ACTION_SEND); i.type = kieu
                i.putExtra(Intent.EXTRA_STREAM, androidx.core.content.FileProvider.getUriForFile(this, BuildConfig.APPLICATION_ID + ".files", f))
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                startActivity(Intent.createChooser(i, tieuDe))
            } catch (e: Exception) { Toast.makeText(this, "$cauLuu: ${f.name}", Toast.LENGTH_LONG).show() }
        }
    }

    // 2.21.0 · nhà mạng thay modem: mở lại toàn bộ cổng theo phương án đã lưu, không đụng cam / đầu ghi
    private fun moLaiCong() {
        val (may, gw) = mangWifi()
        if (may.isEmpty() || gw.isEmpty()) { manDung("wifi", "Điện thoại chưa vào WiFi của điểm này") { moLaiCong() }; return }
        dau("Modem mới — không đụng cam / đầu ghi", "Đang mở lại cổng…")
        khung.addView(ProgressBar(this)); chuNhatKy = chu("", 13f, MO); khung.addView(chuNhatKy)
        nen({ dd().callAttr("dd_mo_lai_cong", ma, may, gw, NhatKy()).toString() }) { r ->
            val j = try { JSONObject(r) } catch (_: Exception) { JSONObject().put("cau", r.removePrefix("LOI:")) }
            val dung = j.optString("dung", "null")
            if (dung == "wifi" || dung == "modem") { manDung(dung, j.optString("cau")) { moLaiCong() }; return@nen }
            dau("", if (j.optBoolean("ngoai_ok")) "Đã mở lại cổng" else "Chưa đủ cổng")
            khung.addView(chu(j.optString("cau"), 15f, if (j.optBoolean("ngoai_ok")) "#8FD6A8" else "#F5B860"))
            khung.addView(nut("Về danh sách", "#2C3A47") { ma = ""; manDanhSach() })
        }
    }

    // 2.21.0 · cam hãng lạ không có ONVIF: thợ nhập IP + cổng, app chỉ mở cổng modem và kiểm từ ngoài
    private fun themCamTay() {
        val khungO = LinearLayout(this); khungO.orientation = LinearLayout.VERTICAL; khungO.setPadding(dp(20), dp(8), dp(20), 0)
        val ip = EditText(this); ip.hint = "IP cam trong mạng, vd 192.168.1.50"; ip.setSingleLine(); khungO.addView(ip)
        val http = EditText(this); http.hint = "Cổng web của cam"; http.setText("80"); http.inputType = InputType.TYPE_CLASS_NUMBER; khungO.addView(http)
        val rtsp = EditText(this); rtsp.hint = "Cổng hình (RTSP) của cam"; rtsp.setText("554"); rtsp.inputType = InputType.TYPE_CLASS_NUMBER; khungO.addView(rtsp)
        AlertDialog.Builder(this).setTitle("Thêm cam nhập tay")
            .setMessage("Dùng cho cam hãng lạ app không tự nhận ra. App không vào cam này, không đổi gì trên cam — chỉ mở cổng trên modem và kiểm từ ngoài.")
            .setView(khungO).setNegativeButton("Huỷ", null)
            .setPositiveButton("Thêm") { _, _ ->
                val r = try { dd().callAttr("dd_them_cam_tay", ma, ip.text.toString(), http.text.toString().toIntOrNull() ?: 80, rtsp.text.toString().toIntOrNull() ?: 554).toString() }
                        catch (e: Exception) { Toast.makeText(this, "Chưa thêm được: ${e.message}", Toast.LENGTH_LONG).show(); "" }
                if (r.isNotEmpty()) manPhuongAn(JSONObject(r))
            }.show()
    }

    // ---------------------------------------------------------------- 2 · thông tin (3 ô)
    private fun manThongTin() {
        dau("Tạo dự án", "Thông tin công trình")
        khung.addView(chu("Tên dự án", 13f, MO)); val ten = o("VD: Xưởng cơ khí Bình Dương"); khung.addView(ten)
        khung.addView(chu("Mật khẩu đầu ghi / cam (user admin)", 13f, MO)); val mk = o("Mật khẩu", matKhau = true); khung.addView(mk)
        khung.addView(chu("Số cam dự kiến (không bắt buộc)", 13f, MO)); val so = o("VD: 16", so = true); khung.addView(so)
        khung.addView(chu("Chuỗi / chi nhánh (không bắt buộc)", 13f, MO)); val chuoi = o("VD: Chuỗi cửa hàng ABC"); khung.addView(chuoi)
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
            if (chuoi.text.toString().trim().isNotEmpty()) try { dd().callAttr("dd_dat", ma, "chuoi", chuoi.text.toString()) } catch (_: Exception) {}
            batDauQuet()
        })
    }

    // ---------------------------------------------------------------- 3 · quét (tự chạy)
    private fun batDauQuet() {
        val (may, gw) = mangWifi()
        if (may.isEmpty()) { manDung("wifi", "Điện thoại chưa vào WiFi của điểm này") { batDauQuet() }; return }
        dau(if (gw.isEmpty()) "Mạng nội bộ — không có modem" else "Mạng $gw", "Đang quét mạng…")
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
            khung.addView(nut("Quét lại") { batDauQuet() })
            khung.addView(nut("Cam hãng lạ app không nhận ra → nhập tay", "#2C3A47") { themCamTay() }); return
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
        khung.addView(nut("Thêm cam hãng lạ (nhập tay)", "#2C3A47") { themCamTay() })
        // 30/12 · điểm không ra Internet: chỉ cài cam + đầu ghi, bỏ modem / tên miền / mở cổng
        if (!pa.optBoolean("noi_bo")) khung.addView(nut("Điểm này không ra Internet → chỉ cài cam và đầu ghi", "#2C3A47") { datNoiBo(true) })
        else if (mangWifi().second.isNotEmpty()) khung.addView(nut("Điểm này CÓ modem ra Internet → lập lại phương án", "#2C3A47") { datNoiBo(false) })
    }

    private fun datNoiBo(bat: Boolean) {
        try { dd().callAttr("dd_dat", ma, "noi_bo", if (bat) "1" else "0") } catch (_: Exception) {}
        batDauQuet()
    }

    // ---------------------------------------------------------------- 5 · đang cài (không hỏi gì, trừ WiFi / modem)
    private fun batDauCai() {
        val (may, gw) = mangWifi()
        if (may.isEmpty()) { manDung("wifi", "Điện thoại chưa vào WiFi của điểm này") { batDauCai() }; return }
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
        if (mangWifi().first.isNotEmpty()) khung.addView(nut("Điểm này không có modem / không ra Internet → chỉ cài cam và đầu ghi", "#2C3A47") { datNoiBo(true) })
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
        val noiBo = kq.optBoolean("noi_bo")
        if (noiBo) khung.addView(chu("Điểm không ra Internet: số cam lên hình là số kênh app đã đọc lại thấy hình trên đầu ghi.", 13f, MO))
        else if (!kq.optBoolean("ngoai_ok")) khung.addView(chu("⚠ Kiểm từ ngoài chưa đạt đủ cổng — xem nhật ký, hoặc bấm Cài tiếp sau vài phút.", 14f, "#F5B860"))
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
        khung.addView(nut("Danh sách cam: kênh · IP · model · số seri (Excel)") { guiDanhSach() })
        if (!noiBo) {
            khung.addView(nut("Hồ sơ theo kênh (PDF)") { guiHoSo() })
            khung.addView(nut("Nhà mạng thay modem → mở lại cổng", "#2C3A47") { moLaiCong() })
        }
        khung.addView(nut("Về danh sách", "#2C3A47") { ma = ""; manDanhSach() })
    }

    private fun moGiamSat() {
        val s = try { dd().callAttr("dd_giam_sat", ma).toString() } catch (e: Exception) { Toast.makeText(this, "Chưa mở được Giám sát: ${e.message}", Toast.LENGTH_LONG).show(); return }
        val f = File(cacheDir, "giamsat_dd.json")
        f.writeText(s)
        startActivity(Intent(this, GiamSatActivity::class.java).putExtra("file", f.absolutePath).putExtra("ma", ""))
    }
}
