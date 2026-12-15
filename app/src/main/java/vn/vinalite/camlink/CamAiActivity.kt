package vn.vinalite.camlink

import android.app.Activity
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject

/**
 * Bật cam AI cho MỘT cam — mở từ ô cam trong Giám sát.
 * Chọn view (hiện "sẽ báo gì") → báo khi thấy gì (người/xe/động vật) → khi nào báo (giờ) → độ nhạy
 * → vẽ vùng/vạch trên ảnh chụp từ cam → chọn kênh → Lưu = áp dụng.
 * Mở lại màn này nạp đúng cấu hình đã lưu. Gửi thật ZNS/SMS nối sau (phần server).
 */
class CamAiActivity : Activity() {
    private val boPhat by lazy { BoPhat(this) }
    private lateinit var ma: String
    private lateinit var stt: String
    private var cam = 0
    private var url = ""
    private lateinit var vung: VungView

    private var viewChon = "cong"
    private val doiTuong = linkedSetOf("nguoi", "xe")   // mặc định báo người + xe
    private var gioChon = ""                            // "" giữ mặc định · dem · ngay
    private var doNhay = "vua"                           // cao · vua · thap
    private var huong = "ab"
    private var dangBat = false
    private val moTaView = HashMap<String, String>()
    private lateinit var tenView: TextView

    private val xanh = Color.parseColor("#1D7A46")
    private val chuThuong = "#9AA8B5"

    private fun core() = com.chaquo.python.Python.getInstance().getModule("camlink_core")
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
    private fun chu(t: String, sz: Float = 14f, dam: Boolean = false, mau: String = "#E7EDF2") = TextView(this).apply {
        text = t; textSize = sz; setTextColor(Color.parseColor(mau)); if (dam) setTypeface(typeface, Typeface.BOLD); setPadding(0, dp(8), 0, dp(2))
    }

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        ma = intent.getStringExtra("ma") ?: ""
        stt = intent.getStringExtra("stt") ?: ""
        cam = intent.getIntExtra("cam", 0)
        url = intent.getStringExtra("url") ?: ""
        val ten = intent.getStringExtra("ten") ?: "Cam $cam"

        docDaLuu()      // đọc TRƯỚC khi dựng nút, để nút sáng đúng cái đã lưu
        val sv = ScrollView(this)
        val goc = LinearLayout(this); goc.orientation = LinearLayout.VERTICAL
        goc.setBackgroundColor(Color.parseColor("#0B1118")); goc.setPadding(dp(16), dp(16), dp(16), dp(16))
        sv.addView(goc); setContentView(sv)
        goc.addView(chu("🤖 Bật cam AI — $ten", 18f, true))
        goc.addView(chu("Cảnh báo thông minh cho cam thường. Chọn cam này nhìn gì, lọc cho bớt báo rác, rồi chọn nơi nhận báo.", 12f, false, chuThuong))

        // 1) Cam này nhìn gì — radio ĐÚNG (mỗi nút một id) + dòng "sẽ báo gì"
        goc.addView(chu("1. Cam này nhìn gì?", 15f, true))
        tenView = chu("", 12f, false, "#36D399")      // phải có TRƯỚC các lựa chọn: lựa chọn đang chọn ghi mô tả vào đây ngay lúc dựng
        val oView = LinearLayout(this); oView.orientation = LinearLayout.VERTICAL
        try {
            val views = JSONArray(core().callAttr("ai_view_json").toString())
            for (i in 0 until views.length()) {
                val v = views.getJSONObject(i)
                moTaView[v.optString("ma")] = v.optString("mo_ta")
                oView.addView(radio(v.optString("ten"), v.optString("ma"), v.optString("ma") == viewChon) { ma2 -> viewChon = ma2; capNhatMoTa() })
            }
        } catch (_: Exception) {}
        goc.addView(oView)
        goc.addView(tenView); capNhatMoTa()

        // 2) Báo khi thấy gì (đối tượng) — thứ khách chỉnh nhiều nhất để bớt báo rác
        goc.addView(chu("2. Báo khi thấy gì?", 15f, true))
        goc.addView(hangChonNhieu(listOf("nguoi" to "Người", "xe" to "Xe", "dong_vat" to "Động vật"), doiTuong))
        goc.addView(chu("Bỏ tick thứ không cần (vd xe đi ngang) để đỡ báo rác.", 11f, false, chuThuong))

        // 3) Khi nào báo (khung giờ)
        goc.addView(chu("3. Khi nào báo?", 15f, true))
        goc.addView(hangChonMot(listOf("" to "Giữ mặc định", "dem" to "Chỉ ban đêm", "ngay" to "Chỉ ban ngày"), gioChon) { gioChon = it })

        // 4) Độ nhạy
        goc.addView(chu("4. Độ nhạy", 15f, true))
        goc.addView(hangChonMot(listOf("cao" to "Cao", "vua" to "Vừa", "thap" to "Thấp"), doNhay) { doNhay = it })
        goc.addView(chu("Thấp = phải đứng/đỗ lâu hơn mới báo, ít báo nhầm người-xe đi lướt.", 11f, false, chuThuong))

        // 5) Vẽ vùng / vạch trên ảnh cam
        goc.addView(chu("5. Vẽ vùng cần canh (chạm để thêm đỉnh). Không vẽ = cả khung hình.", 15f, true))
        val khungAnh = FrameLayout(this)
        val khungLive = FrameLayout(this)      // nằm DƯỚI lớp vẽ: chỉ phát khi chưa có ảnh từ màn xem cam
        khungAnh.addView(khungLive, FrameLayout.LayoutParams(-1, dp(210)))
        vung = VungView(this)
        khungAnh.addView(vung, FrameLayout.LayoutParams(-1, dp(210)))
        goc.addView(khungAnh, LinearLayout.LayoutParams(-1, dp(210)))
        val hangVe = LinearLayout(this)
        lateinit var nutVung: Button; lateinit var nutVach: Button; lateinit var nutHuong: Button
        fun toMode() {
            viMode(nutVung, vung.cheDo == "vung"); viMode(nutVach, vung.cheDo == "vach")
            nutHuong.visibility = if (vung.cheDo == "vach") View.VISIBLE else View.GONE
        }
        nutVung = nutNho("▰ Vẽ vùng") { vung.cheDo = "vung"; vung.xoa(); toMode() }
        nutVach = nutNho("／ Vẽ vạch") { vung.cheDo = "vach"; vung.xoa(); toMode() }
        nutHuong = nutNho("↔ Đổi hướng") {
            huong = if (huong == "ab") "ba" else if (huong == "ba") "hai" else "ab"
            Toast.makeText(this, "Hướng vạch: " + (if (huong == "ab") "một chiều →" else if (huong == "ba") "một chiều ←" else "hai chiều"), Toast.LENGTH_SHORT).show()
        }
        hangVe.addView(nutVung); hangVe.addView(nutVach); hangVe.addView(nutHuong); hangVe.addView(nutNho("✕ Xoá") { vung.xoa() })
        goc.addView(hangVe)
        val ttAnh = chu("Đang lấy ảnh từ cam…", 11f, false, chuThuong); goc.addView(ttAnh)

        // 6) Kênh nhận cảnh báo
        goc.addView(chu("6. Nhận cảnh báo ở đâu?", 15f, true))
        val oDt = EditText(this).apply { hint = "Số điện thoại Zalo / SMS (hoặc @tên Telegram)"; setSingleLine(); setTextColor(Color.WHITE); visibility = View.GONE }
        val cbs = LinkedHashMap<String, CheckBox>()
        try {
            val kenhTv = JSONArray(core().callAttr("ai_kenh_thu_vien_json").toString())
            for (i in 0 until kenhTv.length()) {
                val k = kenhTv.getJSONObject(i)
                val cb = CheckBox(this).apply {
                    text = k.optString("ten") + (if (k.optBoolean("mien_phi")) " · miễn phí" else " · trả phí") + (if (k.optBoolean("can_cai")) " (cài app Telegram)" else "")
                    setTextColor(Color.parseColor("#E7EDF2"))
                    if (k.optString("ma") == "app") { isChecked = true; isEnabled = false }
                }
                cbs[k.optString("ma")] = cb; goc.addView(cb)
            }
        } catch (_: Exception) {}
        goc.addView(oDt)
        goc.addView(chu("App & Telegram miễn phí. Zalo/SMS trả phí theo gói (liên hệ VINA LITE). Không chọn gì ngoài app = chỉ báo trong app, không đẩy đi đâu.", 11f, false, chuThuong))
        val capNhatDt = { oDt.visibility = if (cbs.filterKeys { it != "app" }.any { it.value.isChecked }) View.VISIBLE else View.GONE }
        cbs.forEach { (_, cb) -> cb.setOnCheckedChangeListener { _, _ -> capNhatDt() } }

        // Nạp lại cấu hình đã lưu (nếu cam này đã bật AI)
        napCuaHienCo(cbs, oDt)
        toMode()

        // Ảnh để vẽ: lấy từ video đang xem ở Giám sát; không có thì tự phát cam rồi lấy khung đầu tiên
        val co = intent.getStringExtra("anh")?.let { try { BitmapFactory.decodeFile(it) } catch (_: Exception) { null } }
        if (co != null) { vung.anh = co; ttAnh.text = "Chạm lên ảnh để vẽ." }
        else if (url.isNotEmpty()) chupAnhCam(khungLive, ttAnh)
        else { vung.cho = "Cam chưa có hình"; ttAnh.text = "Cam chưa có luồng hình — để trống = cả khung, hoặc mở hình cam rồi quay lại." }

        val luu = Button(this).apply {
            text = "Lưu & bật cam AI"; isAllCaps = false; textSize = 15f; minHeight = dp(52); setTextColor(Color.WHITE)
            background = GradientDrawable().apply { setColor(xanh); cornerRadius = dp(10).toFloat() }
            setOnClickListener { luuLai(ten, oDt.text.toString().trim(), cbs) }
        }
        goc.addView(luu, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(16) })

        if (dangBat) {
            goc.addView(chu("Cam này đang BẬT AI. Sửa ở trên rồi Lưu, hoặc Tắt hẳn:", 12f, false, "#FFD27A").apply { setPadding(0, dp(14), 0, 0) })
            goc.addView(Button(this).apply {
                text = "Tắt cam AI cho cam này"; isAllCaps = false; textSize = 14f; setTextColor(Color.parseColor("#FF8A80"))
                background = GradientDrawable().apply { setStroke(dp(1), Color.parseColor("#FF8A80")); cornerRadius = dp(10).toFloat() }
                setOnClickListener {
                    android.app.AlertDialog.Builder(this@CamAiActivity)
                        .setMessage("Tắt cam AI cho ${ten}? Cấu hình vẽ vùng/kênh sẽ bị xoá, bật lại phải khai báo lại.")
                        .setNegativeButton("Không", null)
                        .setPositiveButton("Tắt") { _, _ ->
                            try { core().callAttr("ai_luu_json", ma, stt, cam, ""); Toast.makeText(this@CamAiActivity, "Đã tắt cam AI cho $ten", Toast.LENGTH_LONG).show(); finish() }
                            catch (e: Exception) { Toast.makeText(this@CamAiActivity, "Lỗi khi tắt: ${e.message}", Toast.LENGTH_LONG).show() }
                        }.show()
                }
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        }
    }

    private var daLuu: JSONObject? = null      // lựa chọn đã lưu của cam này ("chon" trong luật)

    private fun docDaLuu() {
        try {
            val cu = core().callAttr("ai_doc_json", ma, stt, cam).toString()
            if (cu.isEmpty() || cu == "null") return
            dangBat = true
            val chon = JSONObject(cu).optJSONObject("chon") ?: return
            daLuu = chon
            viewChon = chon.optString("view", viewChon)
            chon.optJSONArray("doi_tuong")?.let { a -> doiTuong.clear(); for (i in 0 until a.length()) doiTuong.add(a.getString(i)) }
            gioChon = chon.optString("gio", ""); doNhay = chon.optString("do_nhay", "vua")
            chon.optJSONObject("vach")?.let { huong = it.optString("huong", "ab") }
        } catch (_: Exception) {}
    }

    private val ui = android.os.Handler(android.os.Looper.getMainLooper())

    /** Phát cam dưới lớp vẽ, có khung hình đầu tiên thì lấy làm ảnh rồi tắt ngay. Chờ tối đa 20 giây. */
    private fun chupAnhCam(khung: FrameLayout, ttAnh: TextView) {
        boPhat.choAI(khung)
        boPhat.phat(khung, url, TextView(this), 210, tuGoCua = false)
        val het = System.currentTimeMillis() + 20_000
        ui.postDelayed(object : Runnable { override fun run() {
            if (isFinishing) return
            val b = boPhat.khungHinh(khung, 960)
            if (b != null) { vung.anh = b; ttAnh.text = "Chạm lên ảnh để vẽ."; boPhat.tat(khung); return }
            if (System.currentTimeMillis() > het) {
                boPhat.tat(khung); vung.cho = "Chưa có ảnh cam"
                ttAnh.text = "Chưa lấy được ảnh cam — vẫn vẽ vùng tương đối được, hoặc để trống = cả khung."
                return
            }
            ui.postDelayed(this, 500)
        } }, 500)
    }

    private fun capNhatMoTa() { tenView.text = "→ " + (moTaView[viewChon] ?: "") }

    // ---- Radio tự vẽ (một nút một id thật, chỉ chọn được 1) ----
    private fun radio(nhan: String, ma2: String, chon: Boolean, onChon: (String) -> Unit): TextView {
        val tv = TextView(this).apply {
            text = (if (chon) "◉  " else "◯  ") + nhan; textSize = 15f; tag = ma2
            setTextColor(Color.parseColor("#E7EDF2")); setPadding(0, dp(10), 0, dp(10))
        }
        if (chon) onChon(ma2)
        tv.setOnClickListener {
            val cha = tv.parent as LinearLayout
            for (i in 0 until cha.childCount) {
                val c = cha.getChildAt(i) as TextView
                c.text = "◯  " + c.text.toString().substring(3)
            }
            tv.text = "◉  " + nhan; onChon(ma2)
        }
        return tv
    }

    // ---- Hàng chọn MỘT (segmented) ----
    private fun hangChonMot(lua: List<Pair<String, String>>, macDinh: String, onChon: (String) -> Unit): LinearLayout {
        val hang = LinearLayout(this); val nut = HashMap<String, Button>()
        fun to(ma2: String) { nut.forEach { (k, b) -> viMode(b, k == ma2) } }
        for ((ma2, nhan) in lua) {
            val b = Button(this).apply { text = nhan; isAllCaps = false; textSize = 12f; setOnClickListener { onChon(ma2); to(ma2) } }
            nut[ma2] = b; hang.addView(b, LinearLayout.LayoutParams(0, -2, 1f))
        }
        to(macDinh)
        return hang
    }

    // ---- Hàng chọn NHIỀU (toggle) gắn với một set ----
    private fun hangChonNhieu(lua: List<Pair<String, String>>, tap: MutableSet<String>): LinearLayout {
        val hang = LinearLayout(this)
        for ((ma2, nhan) in lua) {
            val b = Button(this).apply { text = nhan; isAllCaps = false; textSize = 12f }
            viMode(b, tap.contains(ma2))
            b.setOnClickListener { if (tap.contains(ma2)) tap.remove(ma2) else tap.add(ma2); viMode(b, tap.contains(ma2)) }
            hang.addView(b, LinearLayout.LayoutParams(0, -2, 1f))
        }
        return hang
    }

    private fun viMode(b: Button, chon: Boolean) {
        b.setTextColor(if (chon) Color.WHITE else Color.parseColor(chuThuong))
        b.background = GradientDrawable().apply { setColor(if (chon) xanh else Color.parseColor("#1A2531")); cornerRadius = dp(8).toFloat() }
    }

    private fun nutNho(t: String, bam: () -> Unit) = Button(this).apply { text = t; isAllCaps = false; textSize = 12f; setOnClickListener { bam() } }

    private fun napCuaHienCo(cbs: Map<String, CheckBox>, oDt: EditText) {
        try {
            daLuu?.optJSONArray("vung")?.let { vung.napVung(it) }
            daLuu?.optJSONObject("vach")?.let { vung.napVach(it) }
            val ks = core().callAttr("ai_kenh_doc_json", ma).toString()
            if (ks.isNotEmpty() && ks != "null") {
                val a = JSONArray(ks); var dc = ""
                for (i in 0 until a.length()) { val k = a.getJSONObject(i); val lo = k.optString("loai")
                    cbs[lo]?.let { if (lo != "app") it.isChecked = true }
                    if (lo != "app" && k.optString("dia_chi").isNotEmpty()) dc = k.optString("dia_chi") }
                if (dc.isNotEmpty()) { oDt.setText(dc); oDt.visibility = View.VISIBLE }
            }
        } catch (_: Exception) {}
    }

    private fun luuLai(ten: String, dt: String, cbs: Map<String, CheckBox>) {
        try {
            val tc = JSONObject()
                .put("doi_tuong", JSONArray(doiTuong.toList()))
                .put("gio", gioChon).put("do_nhay", doNhay)
            val vungJson = vung.vungJson(); val vachJson = if (vung.cheDo == "vach") vung.vachJson(huong) else ""
            val luat = core().callAttr("ai_tao_luat", viewChon, vungJson, vachJson, tc.toString()).toString()
            core().callAttr("ai_luu_json", ma, stt, cam, luat)
            val kenh = JSONArray()
            for ((maK, cb) in cbs) {
                if (!cb.isChecked) continue
                val o = JSONObject().put("loai", maK).put("bat", true)
                if (maK != "app" && dt.isNotEmpty()) o.put("dia_chi", dt)
                kenh.put(o)
            }
            core().callAttr("ai_kenh_luu_json", ma, kenh.toString())
            Toast.makeText(this, "Đã bật cam AI cho $ten", Toast.LENGTH_LONG).show()
            finish()
        } catch (e: Exception) {
            Toast.makeText(this, "Lỗi khi lưu: ${e.message}", Toast.LENGTH_LONG).show()
        }
    }

    override fun onDestroy() { ui.removeCallbacksAndMessages(null); try { boPhat.dungHet() } catch (_: Exception) {}; super.onDestroy() }
}
