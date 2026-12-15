package vn.vinalite.camlink

import android.app.Activity
import android.app.AlertDialog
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
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject

/**
 * Cài cam AI cho MỘT cam (2.30.0): cam nhìn gì → tick VIỆC cần canh → vẽ làn xe có mũi tên / vùng / vạch → giờ canh → báo tới đâu.
 * Tick việc nào thì màn xem cam chỉ canh, chỉ khoanh, chỉ báo đúng việc đó. Thiếu làn / mũi tên thì không cho lưu.
 */
class CamAiActivity : Activity() {
    private val boPhat by lazy { BoPhat(this) }
    private val u by lazy { UiToi(this) }
    private lateinit var ma: String
    private lateinit var stt: String
    private var cam = 0
    private var url = ""
    private var ten = ""
    private var diem = ""
    private var banDo = ""
    private lateinit var vung: VungView

    private var viewChon = "duong"
    private var gioChon = ""
    private var dangBat = false
    private var kieuCu = false                                   // đã bật từ bản trước, chưa chọn việc
    private val chon = LinkedHashMap<String, Int>()              // việc đang tick → số giây
    private val oTick = HashMap<String, CheckBox>()
    private lateinit var danhMuc: JSONObject
    private var daLuu: JSONObject? = null

    private fun core() = com.chaquo.python.Python.getInstance().getModule("camlink_core")
    private fun viec() = danhMuc.getJSONArray("viec").let { a -> (0 until a.length()).map { a.getJSONObject(it) } }

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        ma = intent.getStringExtra("ma") ?: ""; stt = intent.getStringExtra("stt") ?: ""
        cam = intent.getIntExtra("cam", 0); url = intent.getStringExtra("url") ?: ""
        ten = intent.getStringExtra("ten") ?: "Cam $cam"; diem = intent.getStringExtra("diem") ?: "Điểm $stt"; banDo = intent.getStringExtra("ban_do") ?: ""
        val goc = u.khung("🤖 Cam AI · $ten")
        try { danhMuc = JSONObject(core().callAttr("ai_viec_json").toString()); docDaLuu() }
        catch (e: Exception) { goc.addView(u.chu("Chưa mở được danh mục việc: ${e.message}", mau = "#FF8A80")); return }
        if (kieuCu) goc.addView(u.chu("Cam này bật AI từ bản trước. Chọn lại việc cần canh rồi Lưu.", 13f, false, "#FFD27A"))

        goc.addView(u.muc("1. Cam này nhìn gì?"))
        val v = danhMuc.getJSONArray("view")
        goc.addView(u.chonMot((0 until v.length()).map { v.getJSONObject(it).let { o -> o.getString("ma") to o.getString("ten").substringBefore(" /") } }, viewChon) { m -> viewChon = m; tickMacDinh() })

        goc.addView(u.muc("2. Việc cần canh"))
        goc.addView(u.chu("Tick việc nào thì chỉ canh và chỉ báo việc đó.", 12f, false, UiToi.MO))
        for (nhom in viec().map { it.getString("nhom") }.distinct()) {
            val h = u.hop(); h.addView(u.chu(nhom, 13f, true, "#36D399"))
            for (o in viec().filter { it.getString("nhom") == nhom }) dongViec(h, o)
            u.them(goc, h)
        }

        goc.addView(u.muc("3. Vẽ lên hình cam"))
        dungPhanVe(goc)

        goc.addView(u.muc("4. Canh lúc nào?"))
        goc.addView(u.chonMot(listOf("" to "Cả ngày đêm", "dem" to "18 giờ – 6 giờ", "ngay" to "6 giờ – 18 giờ"), gioChon) { gioChon = it })

        goc.addView(u.muc("5. Ai canh, báo tới đâu?"))
        oServer = u.hop(); u.them(goc, oServer!!)
        dungServer(null)

        u.them(goc, u.nut(if (dangBat) "Lưu thay đổi" else "Lưu và bật cam AI", true) { luu() }, 20)
        if (dangBat) u.them(goc, u.nutNguy("Tắt cam AI cho cam này") {
            AlertDialog.Builder(this).setMessage("Tắt cam AI cho $ten? Làn, vùng đã vẽ sẽ mất.").setNegativeButton("Không", null).setPositiveButton("Tắt") { _, _ -> tat() }.show()
        })
    }

    private var oServer: LinearLayout? = null
    private var tt: JSONObject? = null      // trạng thái server vừa hỏi

    override fun onResume() {
        super.onResume()
        if (oServer != null) u.goi("camlink_aiserver", "trang_thai_json") { tt = it; dungServer(it) }
    }

    private fun maCam() = "$ma|$stt|$cam"
    private fun tren() = tt?.optJSONObject("cam")?.has(maCam()) == true

    private fun dungServer(t: JSONObject?) {
        val h = oServer ?: return; h.removeAllViews()
        val suc = t?.optJSONObject("suc")
        h.addView(u.chu(when {
            t == null -> "Đang hỏi server canh cam…"
            !t.optBoolean("noi") -> "Chưa nối server: AI chỉ canh khi đang mở xem cam này trên điện thoại, báo bằng thông báo trên máy."
            suc == null -> "✖ " + t.optString("loi")
            tren() -> "✔ Server đang canh cam này suốt ngày đêm."
            else -> "Server còn ${(suc.optInt("chua") - suc.optInt("dang")).coerceAtLeast(0)} chỗ. Lưu xong app sẽ hỏi đưa cam này lên."
        }, 13f, false, if (tren()) "#36D399" else UiToi.SANG))
        if (suc != null) h.addView(u.chu(if (suc.isNull("tele")) "Telegram: chưa nối" else "Telegram: gửi kèm ảnh tới “${suc.optString("tele")}”", 13f))
        u.them(h, u.nut("🖥 Server canh cam và Telegram") { startActivity(android.content.Intent(this, ServerAiActivity::class.java)) })
    }

    // ---- 2) việc ----
    private fun dongViec(h: LinearLayout, o: JSONObject) {
        val loai = o.getString("loai")
        val duoi = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(u.dp(34), 0, 0, u.dp(6)) }
        duoi.addView(u.chu(o.getString("mo_ta"), 12f, false, UiToi.MO).apply { setPadding(0, 0, 0, 0) })
        var oGiay: EditText? = null; var hangGiay: LinearLayout? = null
        if (loai in listOf("dung_lau", "lang_vang")) {
            oGiay = u.oNhap("giây", (chon[loai] ?: o.getInt("giay")).toString()).apply { inputType = InputType.TYPE_CLASS_NUMBER; minWidth = u.dp(64); filters = arrayOf(android.text.InputFilter.LengthFilter(4))
                addTextChangedListener(object : android.text.TextWatcher {
                    override fun beforeTextChanged(a: CharSequence?, b: Int, c: Int, d: Int) {}
                    override fun onTextChanged(a: CharSequence?, b: Int, c: Int, d: Int) {}
                    override fun afterTextChanged(e: android.text.Editable?) { if (loai in chon) chon[loai] = (e.toString().toIntOrNull() ?: 0).coerceAtLeast(5) }
                }) }
            hangGiay = LinearLayout(this).apply { gravity = android.view.Gravity.CENTER_VERTICAL; addView(u.chu("Báo sau ", 13f)); addView(oGiay); addView(u.chu(" giây", 13f)) }
            duoi.addView(hangGiay)
        }
        val c = u.o(o.getString("ten"), loai in chon) { bat ->
            if (bat) chon[loai] = oGiay?.text?.toString()?.toIntOrNull()?.coerceAtLeast(5) ?: o.getInt("giay") else chon.remove(loai)
            hangGiay?.visibility = if (bat) View.VISIBLE else View.GONE
        }
        hangGiay?.visibility = if (loai in chon) View.VISIBLE else View.GONE
        oTick[loai] = c; h.addView(c); h.addView(duoi)
    }

    /** Đổi kiểu cam → tick sẵn bộ việc hợp với kiểu đó. */
    private fun tickMacDinh() {
        val md = danhMuc.getJSONObject("mac_dinh").getJSONArray(viewChon); val tap = (0 until md.length()).map { md.getString(it) }
        oTick.forEach { (k, c) -> c.isChecked = k in tap }
    }

    private fun docDaLuu() {
        val cu = core().callAttr("ai_doc_json", ma, stt, cam).toString()
        val o = if (cu.isEmpty() || cu == "null") null else JSONObject(cu)
        dangBat = o != null
        val c = o?.optJSONObject("chon")
        viewChon = o?.optString("view")?.ifEmpty { null } ?: viewChon
        val vs = o?.optJSONArray("viec")
        if (vs != null) { for (i in 0 until vs.length()) vs.getJSONObject(i).let { chon[it.getString("loai")] = it.getDouble("giay").toInt() }; gioChon = c?.optString("gio") ?: ""; daLuu = o }
        else {
            kieuCu = dangBat
            val md = danhMuc.getJSONObject("mac_dinh").getJSONArray(viewChon)
            for (o2 in viec()) if ((0 until md.length()).any { md.getString(it) == o2.getString("loai") }) chon[o2.getString("loai")] = o2.getInt("giay")
        }
    }

    // ---- 3) vẽ ----
    private fun dungPhanVe(goc: LinearLayout) {
        val goiY = u.chu("", 13f, false, "#FFD27A")
        val khungAnh = FrameLayout(this); val khungLive = FrameLayout(this)      // nằm DƯỚI lớp vẽ: chỉ phát khi chưa có ảnh từ màn xem cam
        vung = VungView(this)
        khungAnh.addView(khungLive, FrameLayout.LayoutParams(-1, u.dp(230))); khungAnh.addView(vung, FrameLayout.LayoutParams(-1, u.dp(230)))
        lateinit var nutXong: Button; lateinit var nutDao: Button; lateinit var nutHuong: Button
        fun capNhat() {
            goiY.text = vung.goiY()
            nutXong.text = "Xong làn ${vung.lan.size + 1}"
            nutXong.visibility = if (vung.cheDo == "lan" && !vung.choMuiTen && vung.dangDo()) View.VISIBLE else View.GONE
            nutDao.visibility = if (vung.cheDo == "lan" && !vung.dangDo() && vung.lan.isNotEmpty()) View.VISIBLE else View.GONE
            nutHuong.visibility = if (vung.cheDo == "vach") View.VISIBLE else View.GONE
        }
        goc.addView(u.chonMot(listOf("lan" to "Làn xe", "vung" to "Vùng canh", "vach" to "Vạch"), "lan") { vung.doiCheDo(it) })
        goc.addView(goiY)
        goc.addView(khungAnh, LinearLayout.LayoutParams(-1, u.dp(230)))
        val hang = LinearLayout(this)
        nutXong = u.nut("Xong làn 1", true) { vung.xongLan() }
        nutDao = u.nut("⇄ Đảo chiều làn cuối") { vung.daoChieu() }; nutHuong = u.nut("⇄ Đổi chiều vạch") { vung.doiHuongVach() }
        for (b in listOf(nutXong, nutDao, nutHuong, u.nut("↩ Lùi một bước") { vung.lui() })) hang.addView(b, LinearLayout.LayoutParams(0, -2, 1f).apply { setMargins(u.dp(2), u.dp(6), u.dp(2), 0) })
        goc.addView(hang)
        vung.khiDoi = { capNhat() }
        try { vung.nap(daLuu?.optJSONArray("lan"), daLuu?.optJSONObject("chon")?.optJSONArray("vung"), daLuu?.optJSONObject("chon")?.optJSONObject("vach")) } catch (_: org.json.JSONException) { vung.cho = "Hình vẽ cũ hỏng, vẽ lại giúp" }
        capNhat()
        // Ảnh để vẽ: lấy từ video đang xem ở Giám sát; không có thì tự phát cam rồi lấy khung đầu tiên
        val co = intent.getStringExtra("anh")?.let { BitmapFactory.decodeFile(it) }
        if (co != null) vung.anh = co else if (url.isNotEmpty()) chupAnhCam(khungLive) else vung.cho = "Cam chưa có hình"
    }

    private val ui = android.os.Handler(android.os.Looper.getMainLooper())

    /** Phát cam dưới lớp vẽ, có khung hình đầu tiên thì lấy làm ảnh rồi tắt ngay. Chờ tối đa 20 giây. */
    private fun chupAnhCam(khung: FrameLayout) {
        boPhat.choAI(khung)
        boPhat.phat(khung, url, TextView(this), 230, tuGoCua = false)
        val het = System.currentTimeMillis() + 20_000
        ui.postDelayed(object : Runnable { override fun run() {
            if (isFinishing) return
            val b = boPhat.khungHinh(khung, 960)
            if (b != null) { vung.anh = b; boPhat.tat(khung); return }
            if (System.currentTimeMillis() > het) { boPhat.tat(khung); vung.cho = "Chưa lấy được ảnh cam, mở hình cam rồi vào lại"; return }
            ui.postDelayed(this, 500)
        } }, 500)
    }

    // ---- lưu / tắt ----
    private fun luu() {
        if (vung.dangDo()) { u.bao("Làn chưa vẽ xong", vung.goiY()); return }
        val ds = JSONArray(); chon.forEach { (k, g) -> ds.put(JSONObject().put("loai", k).put("giay", g)) }
        u.goi("camlink_core", "ai_tao_viec_json", viewChon, ds.toString(), vung.lanJson(), vung.vungJson(), vung.vachJson(), gioChon) { r ->
            val thieu = r.optJSONArray("thieu") ?: JSONArray()
            if (!r.optBoolean("ok")) { u.bao("Chưa lưu được", r.optString("loi")); return@goi }
            if (thieu.length() > 0) { u.bao("Còn thiếu", (0 until thieu.length()).joinToString("\n\n") { thieu.getString(it) }); return@goi }
            try { core().callAttr("ai_luu_json", ma, stt, cam, r.getJSONObject("ch").toString()) }
            catch (e: Exception) { u.bao("Chưa lưu được", e.message ?: ""); return@goi }
            dangBat = true
            if (tren()) u.goi("camlink_aiserver", "day_lai_json", ma, stt, cam, url, "Cam $cam", diem, banDo) { q ->
                if (q.optBoolean("ok")) { Toast.makeText(this, "Đã lưu, server canh theo việc mới", Toast.LENGTH_LONG).show(); finish() }
                else u.bao("Đã lưu trên máy, server chưa đổi theo", q.optString("loi")) { finish() }
            }
            else if (tt?.optJSONObject("suc") != null && url.isNotEmpty()) hoiServer()
            else { Toast.makeText(this, "Đã bật cam AI. AI canh khi đang mở xem cam.", Toast.LENGTH_LONG).show(); finish() }
        }
    }

    private fun hoiServer() {
        val o = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(u.dp(20), u.dp(8), u.dp(20), 0) }
        val phep = CheckBox(this).apply { text = "Chủ cam đã cho phép đưa cam này lên server" }
        o.addView(TextView(this).apply { text = "Server sẽ giữ tài khoản cam (đã mã hoá) để canh suốt ngày đêm, kể cả khi tắt điện thoại."; textSize = 14f }); o.addView(phep)
        AlertDialog.Builder(this).setTitle("Cho server canh 24/7?").setView(o).setCancelable(false)
            .setNegativeButton("Chỉ khi mở xem") { _, _ -> finish() }
            .setPositiveButton("Đưa lên server") { _, _ ->
                val x = JSONArray().put(JSONObject().put("stt", stt).put("cam", cam).put("url", url).put("ten", "Cam $cam").put("diem", diem).put("ban_do", banDo))
                u.goi("camlink_aiserver", "bat_du_an_json", ma, x.toString(), viewChon, phep.isChecked) { q ->
                    if (q.optBoolean("ok")) { Toast.makeText(this, q.optString("cau"), Toast.LENGTH_LONG).show(); finish() }
                    else u.bao("Chưa đưa lên server được", q.optString("loi")) { finish() }
                }
            }.show()
    }

    private fun tat() {
        fun xong() = try { core().callAttr("ai_luu_json", ma, stt, cam, ""); Toast.makeText(this, "Đã tắt cam AI cho $ten", Toast.LENGTH_LONG).show(); finish() } catch (e: Exception) { u.bao("Chưa tắt được", e.message ?: "") }
        u.goi("camlink_aiserver", "trang_thai_json") { t ->
            tt = t
            if (t.optBoolean("noi") && t.optJSONObject("suc") == null) { u.bao("Chưa tắt được", "Server chưa trả lời nên chưa biết nó còn canh cam này không. ${t.optString("loi")}"); return@goi }
            if (!tren()) { xong(); return@goi }
            u.goi("camlink_aiserver", "tat_json", ma, JSONArray().put(JSONObject().put("stt", stt).put("cam", cam)).toString()) { q -> if (q.optBoolean("ok")) xong() else u.bao("Chưa tắt được", q.optString("loi")) }
        }
    }

    override fun onDestroy() { ui.removeCallbacksAndMessages(null); boPhat.dungHet(); super.onDestroy() }
}
