package vn.vinalite.camlink

import android.app.Activity
import android.graphics.BitmapFactory
import android.graphics.Color
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject

/**
 * Bật cam AI cho MỘT cam — mở từ ô cam trong Giám sát.
 * Chọn view → preset tự bật → vẽ vùng/vạch trên ảnh chụp từ cam → chọn kênh (free: app/Telegram; trả phí: Zalo/SMS) → Lưu = áp dụng.
 * Model on-device nối sau; màn này chỉ cấu hình luật + kênh. CHƯA thử trên cam thật.
 */
class CamAiActivity : Activity() {
    private val boPhat by lazy { BoPhat(this) }
    private lateinit var ma: String
    private lateinit var stt: String
    private var cam = 0
    private var url = ""
    private lateinit var vung: VungView
    private var viewChon = "cong"
    private var huong = "ab"

    private fun core() = com.chaquo.python.Python.getInstance().getModule("camlink_core")
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
    private fun chu(t: String, sz: Float = 14f, dam: Boolean = false, mau: String = "#E7EDF2") = TextView(this).apply {
        text = t; textSize = sz; setTextColor(Color.parseColor(mau)); if (dam) setTypeface(typeface, android.graphics.Typeface.BOLD); setPadding(0, dp(6), 0, dp(2))
    }

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        ma = intent.getStringExtra("ma") ?: ""
        stt = intent.getStringExtra("stt") ?: ""
        cam = intent.getIntExtra("cam", 0)
        url = intent.getStringExtra("url") ?: ""
        val ten = intent.getStringExtra("ten") ?: "Cam $cam"

        val sv = ScrollView(this)
        val goc = LinearLayout(this); goc.orientation = LinearLayout.VERTICAL; goc.setBackgroundColor(Color.parseColor("#0B1118")); goc.setPadding(dp(16), dp(16), dp(16), dp(16))
        sv.addView(goc); setContentView(sv)
        goc.addView(chu("🤖 Bật cam AI — $ten", 18f, true))
        goc.addView(chu("Cảnh báo thông minh cho cam thường. Chọn cam này nhìn gì, vẽ vùng cần canh, rồi chọn nơi nhận báo.", 12f, false, "#9AA8B5"))

        // 1) Cam này nhìn gì
        goc.addView(chu("1. Cam này nhìn gì?", 15f, true))
        val rg = RadioGroup(this)
        try {
            val views = JSONArray(core().callAttr("ai_view_json").toString())
            for (i in 0 until views.length()) {
                val v = views.getJSONObject(i)
                rg.addView(RadioButton(this).apply {
                    text = v.optString("ten"); setTextColor(Color.parseColor("#E7EDF2")); tag = v.optString("ma")
                    if (i == 0) { isChecked = true; viewChon = v.optString("ma") }
                })
            }
        } catch (_: Exception) {}
        rg.setOnCheckedChangeListener { _, id -> (findViewById<View>(id) as? RadioButton)?.let { viewChon = it.tag?.toString() ?: "cong" } }
        goc.addView(rg)

        // 2) Vẽ vùng / vạch
        goc.addView(chu("2. Vẽ vùng cần canh (chạm để thêm đỉnh). Không vẽ = cả khung hình.", 15f, true))
        val khungAnh = FrameLayout(this)
        vung = VungView(this)
        khungAnh.addView(vung, FrameLayout.LayoutParams(-1, dp(210)))
        goc.addView(khungAnh, LinearLayout.LayoutParams(-1, dp(210)))
        val hangVe = LinearLayout(this)
        fun nutNho(t: String, bam: () -> Unit) = Button(this).apply { text = t; isAllCaps = false; textSize = 12f; setOnClickListener { bam() } }
        hangVe.addView(nutNho("▰ Vẽ vùng") { vung.cheDo = "vung"; vung.xoa() })
        hangVe.addView(nutNho("／ Vẽ vạch") { vung.cheDo = "vach"; vung.xoa() })
        hangVe.addView(nutNho("↔ Đổi hướng") { huong = if (huong == "ab") "ba" else if (huong == "ba") "hai" else "ab"; Toast.makeText(this, "Hướng vạch: " + (if (huong == "ab") "một chiều →" else if (huong == "ba") "một chiều ←" else "hai chiều"), Toast.LENGTH_SHORT).show() })
        hangVe.addView(nutNho("✕ Xoá") { vung.xoa() })
        goc.addView(hangVe)
        val ttAnh = chu("Đang lấy ảnh từ cam…", 11f, false, "#9AA8B5"); goc.addView(ttAnh)
        if (url.isNotEmpty()) {
            val f = java.io.File(cacheDir, "camai_${System.currentTimeMillis()}.png")
            boPhat.chupAnh(url, f.absolutePath) { path ->
                if (isFinishing) return@chupAnh
                if (path.isNotEmpty()) { try { vung.anh = BitmapFactory.decodeFile(path) } catch (_: Exception) {}; ttAnh.text = "Chạm lên ảnh để vẽ vùng." }
                else ttAnh.text = "Không lấy được ảnh cam (cam chưa lên / đang bận). Vẫn vẽ vùng tương đối được, hoặc để trống = cả khung."
            }
        } else ttAnh.text = "Cam chưa có luồng hình — để trống vùng (cả khung), hoặc mở hình cam rồi quay lại."

        // 3) Kênh nhận cảnh báo
        goc.addView(chu("3. Nhận cảnh báo ở đâu?", 15f, true))
        val oDt = EditText(this).apply { hint = "Số điện thoại Zalo / SMS (hoặc @tên Telegram)"; setSingleLine(); setTextColor(Color.WHITE); visibility = View.GONE }
        val cbs = LinkedHashMap<String, CheckBox>()
        try {
            val kenhTv = JSONArray(core().callAttr("ai_kenh_thu_vien_json").toString())
            for (i in 0 until kenhTv.length()) {
                val k = kenhTv.getJSONObject(i)
                val cb = CheckBox(this).apply {
                    val nhan = k.optString("ten") + (if (k.optBoolean("mien_phi")) " · miễn phí" else " · trả phí") + (if (k.optBoolean("can_cai")) " (cài app Telegram)" else "")
                    text = nhan; setTextColor(Color.parseColor("#E7EDF2"))
                    if (k.optString("ma") == "app") { isChecked = true; isEnabled = false }   // app = mặc định, không đẩy đi đâu
                }
                cbs[k.optString("ma")] = cb; goc.addView(cb)
            }
        } catch (_: Exception) {}
        goc.addView(oDt)
        val capNhatDt = { oDt.visibility = if (cbs.filterKeys { it != "app" }.any { it.value.isChecked }) View.VISIBLE else View.GONE }
        cbs.forEach { (_, cb) -> cb.setOnCheckedChangeListener { _, _ -> capNhatDt() } }
        goc.addView(chu("Không chọn gì ngoài app = cảnh báo chỉ nằm trong app, không đẩy đi đâu.", 11f, false, "#9AA8B5"))

        // Lưu
        val luu = Button(this).apply {
            text = "Lưu & bật cam AI"; isAllCaps = false; textSize = 15f; minHeight = dp(52)
            setTextColor(Color.WHITE); background = android.graphics.drawable.GradientDrawable().apply { setColor(Color.parseColor("#1D7A46")); cornerRadius = dp(10).toFloat() }
            setOnClickListener { luuLai(ten, oDt.text.toString().trim(), cbs) }
        }
        goc.addView(luu, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(16) })
    }

    private fun luuLai(ten: String, dt: String, cbs: Map<String, CheckBox>) {
        try {
            val luat = core().callAttr("ai_tao_luat", viewChon, vung.vungJson(), vung.vachJson(huong)).toString()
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

    override fun onDestroy() { try { boPhat.dungHet() } catch (_: Exception) {}; super.onDestroy() }
}
