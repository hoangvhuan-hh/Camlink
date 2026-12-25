package vn.vinalite.camlink

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.GridLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * MÀN HÌNH GIÁM SÁT TRỰC TIẾP (2.0 — Huan 10/11): MỘT màn cho mọi cam.
 *  - Mọi ô có TRẠNG THÁI ĐO TRỰC TIẾP: hỏi nhẹ trang web từng cam mỗi 30 giây (~0,5 KB) → xanh / vàng (chập chờn) / đỏ + "đo Xs trước".
 *  - Video LUỒNG PHỤ tự phát ở các ô đang hiện trên màn (tối đa 4 khi Wi-Fi, 2 khi 4G); cuộn khuất là tắt → nhẹ app, nhẹ cam.
 *  - Rớt ≥ 5 phút → ghi vào kết quả + đẩy ghim LiteMark; lên lại → gỡ. Chạm ô → phóng to. Kiểm tra sâu là bước sau.
 */
class GiamSatActivity : Activity() {
    private lateinit var kq: JSONObject
    private var ma = ""
    private lateinit var goc: LinearLayout
    private lateinit var duoi: LinearLayout          // thanh nút cố định dưới đáy (chỉ khi mở một điểm)
    private val boPhat by lazy { BoPhat(this) }
    private var dangMo: String? = null
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
    private val mauVien = mapOf("xanh" to "#1D7A46", "vang" to "#C88A00", "do" to "#B42318")
    private val mauNen = mapOf("xanh" to "#EAF6EF", "vang" to "#FFF7E0", "do" to "#FDECEA")

    private fun chu(s: String, co: Float = 13f, dam: Boolean = false, mau: String = "#17202B") = TextView(this).apply {
        text = s; textSize = co; setTextColor(Color.parseColor(mau)); if (dam) setTypeface(null, Typeface.BOLD)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val f = intent.getStringExtra("file") ?: return finish()
        ma = intent.getStringExtra("ma") ?: ""
        kq = try { JSONObject(File(f).readText()) } catch (_: Exception) {     // 2.17.3: kết quả hỏng thì báo, không văng app
            Toast.makeText(this, "Kết quả kiểm lần trước bị hỏng — vào Kiểm tra từ xa bấm Kiểm lại để quét mới", Toast.LENGTH_LONG).show()
            finish(); return
        }
        goc = LinearLayout(this)
        goc.orientation = LinearLayout.VERTICAL
        goc.setBackgroundColor(Color.parseColor("#0F161C"))
        goc.setPadding(dp(8), dp(12), dp(8), dp(16))
        duoi = LinearLayout(this)
        duoi.orientation = LinearLayout.VERTICAL
        duoi.setBackgroundColor(Color.parseColor("#172029"))
        duoi.setPadding(dp(6), dp(6), dp(6), dp(6))
        val nen = LinearLayout(this)
        nen.orientation = LinearLayout.VERTICAL
        nen.setBackgroundColor(Color.parseColor("#0F161C"))
        cuon = ScrollView(this).apply { isFillViewport = true; setBackgroundColor(Color.parseColor("#0F161C")); addView(goc) }
        cuon.viewTreeObserver.addOnScrollChangedListener { ui.removeCallbacks(chonVideoR); ui.postDelayed(chonVideoR, 400) }
        nen.addView(cuon, LinearLayout.LayoutParams(-1, 0, 1f))
        nen.addView(duoi, LinearLayout.LayoutParams(-1, -2))
        man = FrameLayout(this)
        man.addView(nen, FrameLayout.LayoutParams(-1, -1))
        man.addOnLayoutChangeListener { _, _, tr, _, d, _, _, _, _ -> full?.let { x -> if (x.boc.layoutParams.height != d - tr) ui.post { if (full === x) x.boc.layoutParams = x.boc.layoutParams.apply { height = man.height } } } }      // xoay xong thì hình lấp theo cỡ màn mới
        setContentView(man)
        veLuoi()
        val moDiemS = intent.getStringExtra("mo_diem") ?: ""      // Trang chủ bấm "Vừa cài …" → vào thẳng hình điểm đó
        if (moDiemS.isNotEmpty()) {
            val p = diemList().firstOrNull { it.optString("stt") == moDiemS }
            if (p != null && coCamLen(p)) moDiem(p) else try { layHinhDiem(JSONObject(core().callAttr("the_diem", ma, moDiemS).toString())) } catch (_: Exception) {}
        } else if (ViTri.coQuyen(this)) toiChoDung(false)
        tuThemCam()
    }

    /** 2.33.3: mở Giám sát là dò DDNS; điểm nào vừa lên hình thì tự thêm vào lưới, không phải quét lại cả dự án. Đang xem một cam thì không vẽ lại. */
    private fun tuThemCam() {
        if (ma.isEmpty()) return
        Thread {
            val moi = try { core().callAttr("do_ddns", ma); JSONObject(core().callAttr("giam_sat_ds", ma).toString()) } catch (_: Exception) { return@Thread }
            runOnUiThread {
                if (isFinishing) return@runOnUiThread
                val ds = kq.optJSONArray("diem") ?: JSONArray().also { kq.put("diem", it) }
                val ten = ArrayList<String>()
                val dm = moi.optJSONArray("diem") ?: return@runOnUiThread
                for (i in 0 until dm.length()) {
                    val p = dm.getJSONObject(i); if (!coCamLen(p)) continue
                    val k = (0 until ds.length()).firstOrNull { ds.getJSONObject(it).optString("stt") == p.optString("stt") }
                    if (k == null) ds.put(p) else if (!coCamLen(ds.getJSONObject(k))) ds.put(k, p) else continue
                    ten.add(p.optString("ten"))
                }
                if (ten.isEmpty()) return@runOnUiThread
                try { File(intent.getStringExtra("file")!!).writeText(kq.toString()) } catch (_: Exception) {}
                if (dangMo == null && full == null) veLuoi()
                Toast.makeText(this, "Vừa lên hình, đã thêm: ${ten.take(4).joinToString(", ")}${if (ten.size > 4) "…" else ""}", Toast.LENGTH_LONG).show()
            }
        }.start()
    }

    // ---------------- 2.32.1 (anh Huan 16/12): vào xem cam thì về đúng điểm đang đứng ----------------
    private var daCham = false      // người dùng đã tự chạm chọn thì thôi, không kéo màn hình đi chỗ khác
    override fun dispatchTouchEvent(e: android.view.MotionEvent): Boolean { if (e.actionMasked == android.view.MotionEvent.ACTION_DOWN) daCham = true; return super.dispatchTouchEvent(e) }

    /** [bam] = người dùng bấm nút: luôn báo kết quả. Tự chạy lúc mở màn: không ở gần điểm nào thì im lặng, giữ lưới. */
    private fun toiChoDung(bam: Boolean) {
        if (ma.isEmpty()) return
        if (!ViTri.coQuyen(this)) { requestPermissions(arrayOf(android.Manifest.permission.ACCESS_FINE_LOCATION, android.Manifest.permission.ACCESS_COARSE_LOCATION), 78); return }
        if (bam) Toast.makeText(this, "Đang lấy vị trí…", Toast.LENGTH_SHORT).show()
        ViTri.lay(this, 15_000) { v ->
            if (!bam && (daCham || dangMo != null)) return@lay
            if (v == null) { if (bam) Toast.makeText(this, "Chưa lấy được vị trí. Bật GPS rồi bấm lại.", Toast.LENGTH_LONG).show(); return@lay }
            val g = try { JSONObject(core().callAttr("dang_dung", JSONArray().put(ma).toString(), v.latitude, v.longitude).toString()) } catch (_: Exception) { JSONObject() }
            val stt = g.optString("stt")
            android.util.Log.i("CamAI", "DUNG diem=$stt cach=${g.optInt("m", -1)}m bam=$bam")
            val p = if (stt.isEmpty()) null else diemList().firstOrNull { it.optString("stt") == stt }
            when {
                p != null && coCamLen(p) -> { moDiem(p); Toast.makeText(this, "📍 Đang đứng tại điểm ${soHien(p)} · cách ${g.optInt("m")} m", Toast.LENGTH_LONG).show() }
                p != null && !bam -> moDiem(p)
                stt.isNotEmpty() && (bam || g.optInt("m") <= 150) -> layHinhDiem(g)
                bam -> Toast.makeText(this, "Quanh đây 300 m không có điểm nào của dự án này.", Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun coCamLen(p: JSONObject): Boolean { val cs = p.optJSONArray("cam") ?: return false; return (0 until cs.length()).any { cs.getJSONObject(it).let { c -> c.optString("muc") == "xanh" && c.optString("live").isNotEmpty() } } }

    /** 2.33.3 (anh Huan 16/12 17:51): đứng ở điểm chưa có hình trong lưới → tự vào cam qua tên miền lấy hình rồi mở điểm. Không có hình thì cho cài luôn. */
    private fun layHinhDiem(g: JSONObject) {
        if (isFinishing) return
        val stt = g.optString("stt")
        if (g.optString("domain").isEmpty()) { hoiCai(g); return }
        var bo = false
        val cho = AlertDialog.Builder(this).setTitle("📍 Điểm ${g.optString("so")} · ${g.optString("ten")}").setMessage("Đang vào cam lấy hình…")
            .setNegativeButton("Bỏ qua") { _, _ -> bo = true }.setOnCancelListener { bo = true }.show()
        Thread {
            val moi = try { JSONObject(core().callAttr("tuxa_kiem_diem", ma, stt, null).toString()) } catch (e: Exception) { android.util.Log.w("CamAI", "lay hinh loi", e); null }
            runOnUiThread {
                if (isFinishing || bo) return@runOnUiThread
                runCatching { cho.dismiss() }
                android.util.Log.i("CamAI", "LAYHINH diem=$stt len=${moi != null && coCamLen(moi)}")
                if (moi == null || !coCamLen(moi)) { hoiCai(g); return@runOnUiThread }
                val ds = kq.optJSONArray("diem") ?: JSONArray().also { kq.put("diem", it) }
                val i = (0 until ds.length()).firstOrNull { ds.getJSONObject(it).optString("stt") == stt }
                moi.put("so_hien", g.optString("so"))
                if (i == null) ds.put(moi) else ds.put(i, moi)
                try { File(intent.getStringExtra("file")!!).writeText(kq.toString()) } catch (_: Exception) {}
                veLuoi(); moDiem(moi)
            }
        }.start()
    }

    private fun hoiCai(g: JSONObject) {
        val cai = g.optInt("cai"); val tong = g.optInt("tong"); val gan = g.optJSONArray("gan") ?: JSONArray()
        android.util.Log.i("CamAI", "HOICAI diem=${g.optString("stt")}")
        val b = AlertDialog.Builder(this).setTitle("📍 Điểm ${g.optString("so")} · ${g.optString("ten")}")
            .setMessage((if (cai > 0) "Đã cài $cai/$tong cam nhưng hiện chưa lấy được hình." else "Chưa cài, chưa có hình" + (if (tong > 0) " ($tong cam)." else "."))
                + (if (g.optInt("m") >= 0) "\nCách chỗ đứng ${g.optInt("m")} m." else ""))
            .setPositiveButton("Cài điểm này") { _, _ ->
                startActivity(android.content.Intent(this, MainActivity::class.java).addFlags(android.content.Intent.FLAG_ACTIVITY_CLEAR_TOP or android.content.Intent.FLAG_ACTIVITY_SINGLE_TOP)
                    .putExtra("cai_ma", ma).putExtra("cai_stt", g.optString("stt")).putExtra("cai_m", g.optInt("m", -1)))
            }.setNegativeButton("Đóng", null)
        if (gan.length() > 0) b.setNeutralButton("Điểm sát bên") { _, _ ->
            AlertDialog.Builder(this).setTitle("Đang đứng ở điểm nào?")
                .setItems(Array<CharSequence>(gan.length()) { gan.getJSONObject(it).let { x -> "${x.optString("so")} · ${x.optString("ten")} · ${x.optInt("m")} m" } }) { _, i ->
                    val x = gan.getJSONObject(i); val p = diemList().firstOrNull { it.optString("stt") == x.optString("stt") }
                    if (p != null && coCamLen(p)) moDiem(p) else try { layHinhDiem(JSONObject(core().callAttr("the_diem", ma, x.optString("stt")).toString()).put("m", x.optInt("m"))) } catch (_: Exception) {}
                }.setNegativeButton("Đóng", null).show()
        }
        b.show()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 78 && ViTri.coQuyen(this)) toiChoDung(true)
    }

    private lateinit var cuon: ScrollView

    // ---------------- PHÓNG KÍN MÀN HÌNH (2.31.0): phóng ngay tại chỗ — nhấc ô video sang chỗ khác là video tắt, phải tải lại ----------------
    private class OMo(val khung: FrameLayout, val boc: View, val c: JSONObject, val tt: TextView, val cao: Int, val stt: String, val ten: String)
    private lateinit var man: FrameLayout
    private val oMo = LinkedHashMap<String, OMo>()      // các ô phát được của điểm đang mở
    private var full: OMo? = null
    private var thoatLuc = 0L
    private val traLai = ArrayList<() -> Unit>()          // việc phải làm để trả màn về như cũ
    private val chepChu = object : Runnable { override fun run() {
        val x = full ?: return
        chuFull?.text = listOf(aiTT["${x.stt}:${x.c.optInt("so")}"]?.text?.toString() ?: "", x.tt.text.toString()).filter { it.isNotBlank() }.joinToString("\n")
        ui.postDelayed(this, 500)
    } }
    private var chuFull: TextView? = null

    private fun phongTo(x: OMo) {
        if (full != null) return
        full = x
        for (q in oMo.values) if (q !== x) boPhat.tat(q.khung)      // cam khác nghỉ: đỡ băng thông, AI dồn cho cam đang xem
        val cuonCu = cuon.scrollY
        var v: View = x.boc
        while (v !== man) {
            val con = v; val cha = con.parent as? android.view.ViewGroup ?: break
            if (cha !== man) {
                for (i in 0 until cha.childCount) { val e = cha.getChildAt(i); if (e !== con && e.visibility != View.GONE) { val cu = e.visibility; e.visibility = View.GONE; traLai.add { e.visibility = cu } } }
                val l = cha.paddingLeft; val t = cha.paddingTop; val r = cha.paddingRight; val b = cha.paddingBottom
                cha.setPadding(0, 0, 0, 0); traLai.add { cha.setPadding(l, t, r, b) }
            }
            (con.layoutParams as? android.view.ViewGroup.MarginLayoutParams)?.let { m ->
                val l = m.leftMargin; val t = m.topMargin; val r = m.rightMargin; val b = m.bottomMargin
                m.setMargins(0, 0, 0, 0); con.layoutParams = m; traLai.add { m.setMargins(l, t, r, b); con.layoutParams = m }
            }
            v = cha
        }
        val caoCu = x.boc.layoutParams.height
        x.boc.layoutParams = x.boc.layoutParams.apply { height = if (man.height > 0) man.height else -1 }
        traLai.add { x.boc.layoutParams = x.boc.layoutParams.apply { height = caoCu } }
        boPhat.kin(x.khung, true, x.cao)
        val noi = FrameLayout(this)
        noi.addView(KinMan.nut(this, "✕ Thoát") { thoatFull() }, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.START).apply { setMargins(dp(8), dp(10), 0, 0) })
        if (x.c.optString("live_phu").isNotEmpty()) {      // có luồng phụ thì mới có gì để đổi
            lateinit var b: Button
            fun ten() = if (x.c.optString("live") in xemHd) "Xem nhẹ" else "Nét HD"
            b = KinMan.nut(this, ten()) { val k = x.c.optString("live"); if (!xemHd.add(k)) xemHd.remove(k); b.text = ten(); phatO(x.khung, x.c, x.tt, x.cao) }
            noi.addView(b, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.END).apply { setMargins(0, dp(10), dp(8), 0) })
        }
        val duoiHinh = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(10), dp(4), dp(10), dp(6)); background = GradientDrawable().apply { setColor(Color.parseColor("#99000000")); cornerRadius = dp(8).toFloat() } }
        duoiHinh.addView(chu("Cam ${x.c.optInt("so")} · ${x.ten}", 13f, true, "#FFFFFF"))
        chuFull = chu("", 12f, false, "#7ED6A0").apply { maxLines = 3 }; duoiHinh.addView(chuFull)
        noi.addView(duoiHinh, FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM or Gravity.START).apply { setMargins(dp(8), 0, dp(8), dp(8)) })
        man.addView(noi, FrameLayout.LayoutParams(-1, -1)); traLai.add { man.removeView(noi); chuFull = null }
        traLai.add { cuon.post { cuon.scrollTo(0, cuonCu) } }
        cuon.scrollTo(0, 0)
        KinMan.bat(this)
        android.util.Log.i("CamAI", "PHONGTO bat")
        ui.removeCallbacks(chepChu); ui.post(chepChu)
    }

    /** Trả màn về như trước khi phóng to. [phatLai] = cho các cam khác của điểm phát lại (không cần khi sắp vẽ lại cả màn). */
    private fun thoatFull(phatLai: Boolean = true) {
        val x = full ?: return
        full = null; thoatLuc = System.currentTimeMillis()
        ui.removeCallbacks(chepChu)
        boPhat.kin(x.khung, false, x.cao)
        traLai.asReversed().forEach { it() }; traLai.clear()
        KinMan.tat(this)
        android.util.Log.i("CamAI", "PHONGTO tat")
        if (phatLai) { var n = 0; for (q in oMo.values) if (q !== x) ui.postDelayed({ if (full == null && oMo.containsValue(q)) phatO(q.khung, q.c, q.tt, q.cao) }, 1000L + 2000L * n++) }
    }

    /** Cỡ màn hình để chia ô. Vừa thoát phóng to thì máy còn đang nằm ngang, phải tính theo chiều đứng. */
    private fun coMan(): Pair<Int, Int> {
        val d = resources.displayMetrics
        return if (System.currentTimeMillis() - thoatLuc < 2000) minOf(d.widthPixels, d.heightPixels) to maxOf(d.widthPixels, d.heightPixels) else d.widthPixels to d.heightPixels
    }

    private val ui = android.os.Handler(android.os.Looper.getMainLooper())

    private fun diemList(): List<JSONObject> {
        val ds = kq.optJSONArray("diem") ?: JSONArray()
        return (0 until ds.length()).map { ds.getJSONObject(it) }.sortedBy { (it.optString("so_hien").ifEmpty { it.optString("stt") }).toIntOrNull() ?: 9999 }
            .let { l -> if (moiTruoc()) l.sortedByDescending { it.optDouble("cai_luc", 0.0) } else l }
    }

    /** 2.33.3 (anh Huan 16/12 18:09): điểm cài sau lên đầu; người dùng đổi sang theo số điểm thì nhớ. */
    private fun moiTruoc() = getSharedPreferences("camlink", MODE_PRIVATE).getString("gs_sap", "moi") == "moi"
    private fun chonSapXep() {
        AlertDialog.Builder(this).setTitle("Sắp xếp điểm")
            .setSingleChoiceItems(arrayOf("Mới cài trước", "Theo số điểm"), if (moiTruoc()) 0 else 1) { d, i ->
                getSharedPreferences("camlink", MODE_PRIVATE).edit().putString("gs_sap", if (i == 0) "moi" else "so").apply()
                d.dismiss(); veLuoi(); cuon.scrollTo(0, 0)
            }.setNegativeButton("Đóng", null).show()
    }
    /** 2.33.3 (anh Huan 18:10): gõ vài chữ là ra điểm, chạm là lên hình; chưa có hình thì hỏi cài. */
    private fun timDiem() {
        val o = android.widget.EditText(this).apply { hint = "Ví dụ: 24, TT07, xang26"; isSingleLine = true }
        val ds = android.widget.ListView(this)
        val hop = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(8), dp(16), 0); addView(o); addView(ds, LinearLayout.LayoutParams(-1, dp(320))) }
        val d = AlertDialog.Builder(this).setTitle("Tìm điểm").setView(hop).setNegativeButton("Đóng", null).create()
        var kqTim = JSONArray()
        fun tim() {
            kqTim = try { JSONArray(core().callAttr("tim_diem", ma, o.text.toString()).toString()) } catch (_: Exception) { JSONArray() }
            ds.adapter = android.widget.ArrayAdapter(this, android.R.layout.simple_list_item_1, (0 until kqTim.length()).map { kqTim.getJSONObject(it).let { x ->
                (if (x.optInt("cai") > 0) "🎥 " else "⬜ ") + "${x.optString("so")} · ${x.optString("ten")} · " + (if (x.optInt("cai") > 0) "${x.optInt("cai")}/${x.optInt("tong")} cam" else "chưa cài") +
                    x.optString("domain").let { m -> if (m.isEmpty()) "" else "\n" + m.substringBefore(".") } } })
        }
        o.addTextChangedListener(object : android.text.TextWatcher {
            override fun afterTextChanged(s: android.text.Editable?) = tim()
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
        })
        ds.setOnItemClickListener { _, _, i, _ ->
            val x = kqTim.getJSONObject(i); d.dismiss()
            val p = diemList().firstOrNull { it.optString("stt") == x.optString("stt") }
            if (p != null && coCamLen(p)) moDiem(p) else layHinhDiem(x)
        }
        tim(); d.show()
    }
    private fun nhanMoi(p: JSONObject): String {
        val t = (p.optDouble("cai_luc", 0.0) * 1000).toLong()
        return if (t > System.currentTimeMillis() - 86_400_000L) "🆕 cài " + java.text.SimpleDateFormat("HH:mm dd/MM", java.util.Locale.US).format(java.util.Date(t)) + " · " else ""
    }

    private fun camLen(p: JSONObject) = (p.optJSONArray("cam") ?: JSONArray()).let { cs ->
        (0 until cs.length()).count { cs.getJSONObject(it).optString("muc") == "xanh" } to cs.length()
    }

    // ---------------- TRẠNG THÁI TRỰC TIẾP (nguồn sự thật của màn này) ----------------
    private class TT { var tt = ""; var luc = 0L; var hong = 0; var rotTu = 0L; var daBao = false; var ly = ""; var videoHong = 0; var thuVideoSau = 0L; var kq = "" }
    private class O(val khung: FrameLayout, val nhan: TextView, val bm: android.graphics.Bitmap?, val p: JSONObject, val c: JSONObject)
    private val ttCam = HashMap<String, TT>()                 // "stt:http"
    private val oLuoi = LinkedHashMap<String, O>()
    private val theDiem = HashMap<String, Pair<LinearLayout, TextView>>()
    private val dangPhatO = HashSet<String>()
    private val dangHoiPhu = HashSet<String>()
    private var tieuDe: TextView? = null
    @Volatile private var dangDo = false
    private var pMo: JSONObject? = null       // điểm đang mở, để vẽ lại khi quay về (vd sau khi bật/tắt cam AI)
    // 2.36.0 (anh Huan chốt 20/12): sửa từ xa ngay trên khung cam rớt — vùng sửa của từng khung (port web → vùng), phiếu chẩn đoán của điểm đang mở
    private val vungSua = HashMap<Int, LinearLayout>()
    private var pdMo: JSONObject? = null
    private var kySua = ""
    private val nhipSua = object : Runnable {
        override fun run() {
            ui.removeCallbacks(this)
            val p = pMo
            if (p == null || dangMo == null || !dangMoMan) return
            veSua(p)
            ui.removeCallbacks(this); ui.postDelayed(this, 1000)
        }
    }
    private var daRoiMan = false
    /** Một cam đã bật AI ở điểm đang mở. */
    private class AiO(val stt: String, val so: Int, val khung: FrameLayout, val lop: LopVeAI, val nut: Button) {
        var luc = 0L                              // lần cuối một khung hình ĐI QUA model xong
        val nhip = java.util.ArrayDeque<Long>()      // mốc các khung gần đây, để đo số lần quét/giây thật
        var oQuet = floatArrayOf(0f, 0f, 1f, 1f); var oJson = ""      // ô quét = vùng cần canh + lề; không vẽ vùng = cả khung hình
        var manh: JSONArray? = null; var manhCo = 0; var cham = 0      // các mảnh đưa vào model, tính lại khi cỡ hình đổi
        var nhin = false
        var chuLuc = 0L                           // lần cuối đổi dòng chữ (2 lần/giây là đủ đọc)
    }
    private val aiCam = ArrayList<AiO>()
    private val tenViec by lazy { try { JSONObject(core().callAttr("ai_viec_json").toString()).getJSONArray("viec").let { a -> (0 until a.length()).associate { a.getJSONObject(it).let { o -> o.getString("loai") to o.getString("ten") } } } } catch (_: Exception) { emptyMap() } }
    private val aiTT = HashMap<String, TextView>()                  // dòng trạng thái AI theo "stt:so"
    private var aiIdx = 0
    @Volatile private var aiBan = false                              // đang xử lý một khung — không dồn việc
    private val NHIP_QUET = 100L              // 2.29.1: tối đa 10 lần quét/giây; máy chậm hơn thì quét xong là quét tiếp ngay
    private val NHIP_VANG = 250L              // khung hình không có ai: quét thưa cho đỡ nóng máy
    private val aiLuong = java.util.concurrent.Executors.newSingleThreadExecutor()
    private val aiNhanh = Runnable { aiMotCam() }
    /** Nhịp canh: nút nói đúng sự thật + khởi động lại vòng quét khi nó đang nghỉ (chưa có hình…). */
    private val aiTick = object : Runnable { override fun run() { aiCanh(); aiMotCam(); ui.postDelayed(this, 500) } }

    private val u by lazy { UiToi(this) }

    /** Nút kiểu cam: đang dùng thì nền sáng chữ đậm, không thì nền tối. */
    private fun nutKieu(b: Button, dangDung: Boolean) {
        b.setTextColor(Color.parseColor(if (dangDung) "#10202C" else "#E7EDF2")); b.stateListAnimator = null
        b.background = GradientDrawable().apply { setColor(Color.parseColor(if (dangDung) "#D6DEE5" else "#2A3642")); cornerRadius = dp(8).toFloat() }
    }

    private fun nutAi(b: Button, nhin: Boolean) {
        b.text = if (nhin) "🤖 AI đang nhìn · sửa" else "🤖 AI chưa có hình · sửa"
        b.setTextColor(Color.parseColor(if (nhin) "#FFFFFF" else "#2A1C00"))
        b.background = GradientDrawable().apply { setColor(Color.parseColor(if (nhin) "#1D7A46" else "#F5B942")); cornerRadius = dp(8).toFloat() }
    }

    private fun lyDoChuaCoHinh(a: AiO) = when {
        NhanDang.loi.isNotEmpty() -> NhanDang.loi
        !boPhat.dangPhat(a.khung) -> "cam chưa lên hình"
        else -> "đang chờ khung hình đầu tiên"
    }

    /** Nghỉ bao lâu trước lần quét kế: máy khoẻ thì giữ đúng nhịp; máy yếu thì nghỉ bằng nửa thời gian vừa quét, chừa sức cho video. */
    private fun nghi(nhip: Long, mat: Long) = if (mat <= 250) (nhip - mat).coerceAtLeast(5) else maxOf(nhip - mat, mat / 2)

    private fun aiCanh() {
        val now = System.currentTimeMillis()
        for (a in aiCam) if (now - a.luc > 5000) {      // quá 5 giây không có khung nào qua model
            nutAi(a.nut, false); a.nhin = false; a.nhip.clear(); a.lop.invalidate()
            aiTT["${a.stt}:${a.so}"]?.text = "AI chưa nhìn được: ${lyDoChuaCoHinh(a)}"
        }
    }

    /** Quét 1 khung của 1 cam: lấy từ video ĐANG PHÁT → model nhận người/xe → lõi bám + luật → vẽ lên video, báo → quét tiếp ngay. */
    private fun aiMotCam() {
        if (!dangMoMan || aiCam.isEmpty() || aiBan) return
        ui.removeCallbacks(aiNhanh)
        val ds = if (full == null) aiCam else aiCam.filter { it.khung === full?.khung }      // đang phóng to: chỉ quét cam đang xem
        if (ds.isEmpty()) return
        val a = ds[aiIdx % ds.size]; aiIdx++
        if (dangMo != a.stt) return
        val chup = System.currentTimeMillis()
        val (soHinh, anhTho, phim) = a.lop.canQuet() ?: run { ui.postDelayed(aiNhanh, 20); return }      // chưa có khung hình mới thì chờ, không quét lại hình cũ
        aiBan = true
        aiLuong.execute {
            var cho = NHIP_VANG
            try {
                val bmp = try { boPhat.catHinh(anhTho) } finally { runOnUiThread { a.lop.layAnhXong() } }
                if (boPhat.den(bmp)) return@execute      // còn đen: chưa có hình thật
                val cat = a.oJson.isNotEmpty()
                val cx = (a.oQuet[0] * bmp.width).toInt(); val cy = (a.oQuet[1] * bmp.height).toInt()
                val anhQuet = if (cat) android.graphics.Bitmap.createBitmap(bmp, cx, cy, ((a.oQuet[2] - a.oQuet[0]) * bmp.width).toInt().coerceIn(1, bmp.width - cx), ((a.oQuet[3] - a.oQuet[1]) * bmp.height).toInt().coerceIn(1, bmp.height - cy)) else bmp
                if (a.manh == null || a.manhCo != bmp.width * 10000 + bmp.height) {
                    a.manh = JSONArray(core().callAttr("ai_manh_json", bmp.width, bmp.height, a.oJson).toString()); a.manhCo = bmp.width * 10000 + bmp.height }
                val bbox = NhanDang.nhanManh(this, anhQuet, a.manh!!)
                val quet = System.currentTimeMillis() - chup
                if (a.manh!!.length() > 1 && !NhanDang.dangDo()) { a.cham = if (quet > 350) a.cham + 1 else 0      // máy không kham nổi 2 mảnh: thà quét dày mà gọn còn hơn khung chạy sau xe
                    if (a.cham >= 5) a.manh = JSONArray("[[0,0,1,1]]") }
                if (NhanDang.loi.isEmpty()) {
                    val luc = phim / 1000.0      // giờ phim: hình khựng hay dồn thì vận tốc xe vẫn đúng
                    val k = JSONObject(core().callAttr("ai_khung_ve_json", ma, a.stt, a.so, bbox, anhQuet.width, anhQuet.height, luc, a.oJson).toString())
                    android.util.Log.i("CamAI", "anh ${if (cat) "cat" else "ca khung"} model ${quet}ms, ca vong ${System.currentTimeMillis() - chup}ms $bbox")
                    if ((k.optJSONArray("ds")?.length() ?: 0) > 0) cho = NHIP_QUET
                    if (cat) anhQuet.recycle()
                    val cbs = k.optJSONArray("canh_bao") ?: JSONArray()
                    if (cbs.length() > 0) {
                        luuAnhCanhBao(a, bmp, k, luc)
                        for (i in 0 until cbs.length())
                            ThongBaoAI.bao(this, ma, "Cảnh báo cam AI", "⚠ ${cbs.getJSONObject(i).let { it.optString("ten") + it.optString("noi_dung").let { n -> if (n.isEmpty()) "" else " ($n)" } }} · Cam ${a.so} · ${pMo?.optString("ten") ?: a.stt}", (a.stt + a.so).hashCode())
                    }
                    bmp.recycle()
                    runOnUiThread {
                        val t = System.currentTimeMillis(); a.luc = t
                        a.lop.dat(k, soHinh)
                        if (!a.nhin) { a.nhin = true; nutAi(a.nut, true) }
                        a.nhip.addLast(t); while (a.nhip.size > 20) a.nhip.removeFirst()
                        if (t - a.chuLuc >= 500) {
                            a.chuLuc = t
                            val giay = (t - a.nhip.peekFirst()!!) / 1000.0
                            val toc = if (a.nhip.size >= 3 && giay > 0) " · quét ${String.format(java.util.Locale.GERMANY, "%.1f", (a.nhip.size - 1) / giay)} lần/giây" + (if (a.lop.hinhGiay > 0) " · hình ${a.lop.hinhGiay}/giây" else "") else ""
                            aiTT["${a.stt}:${a.so}"]?.text = k.optString("cau") + toc + (if (a.cham >= 5) " · máy yếu nên quét gọn, dễ sót xe nhỏ" else "")
                        }
                    }
                }
            } catch (e: Throwable) {
                runOnUiThread { aiTT["${a.stt}:${a.so}"]?.text = "AI lỗi khi quét: ${e.message?.take(80)}" }
            } finally {
                aiBan = false
                ui.postDelayed(aiNhanh, nghi(cho, System.currentTimeMillis() - chup))
            }
        }
    }

    /** Ảnh lúc báo, có vẽ sẵn vùng + khung, gắn vào nhật ký cảnh báo. */
    private fun luuAnhCanhBao(a: AiO, bmp: android.graphics.Bitmap, k: JSONObject, luc: Double) {
        try {
            val b = bmp.copy(android.graphics.Bitmap.Config.ARGB_8888, true)
            LopVeAI.ve(android.graphics.Canvas(b), android.graphics.RectF(0f, 0f, b.width.toFloat(), b.height.toFloat()), k, b.width / 480f, true)
            val d = File(filesDir, "canhbao_ai"); d.mkdirs()
            val f = File(d, "${ma}_${a.stt}_${a.so}_${(luc * 1000).toLong()}.jpg")
            f.outputStream().use { b.compress(android.graphics.Bitmap.CompressFormat.JPEG, 80, it) }
            b.recycle()
            core().callAttr("ai_gan_anh", ma, a.stt, a.so, luc, f.absolutePath)
        } catch (_: Throwable) {}
    }

    private fun xinQuyenThongBao() {
        if (android.os.Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED)
            try { requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 77) } catch (_: Exception) {}
    }
    private var dangMoMan = false
    private fun khoa(p: JSONObject, c: JSONObject) = "${p.optString("stt")}:${c.optInt("http")}"
    private val nhipDo = object : Runnable { override fun run() { doTatCa(); ui.postDelayed(this, 30_000) } }
    private val chonVideoR = Runnable { chonVideo() }
    private val dongHo = object : Runnable { override fun run() { if (dangMo == null) capNhatLuoi(); ui.postDelayed(this, 5_000) } }

    /** Hỏi 1 trang web của cam (không đăng nhập): trả lời = lên; nhận kết nối mà câm 10 giây = treo. */
    private fun hoiWeb(host: String, port: Int): String = try {
        java.net.Socket().use { sk ->
            try { sk.connect(java.net.InetSocketAddress(host, port), 4000) }
            catch (e: java.net.ConnectException) { return "tu_choi" }
            sk.soTimeout = 10_000
            sk.getOutputStream().write("GET / HTTP/1.0\r\nHost: $host:$port\r\nConnection: close\r\n\r\n".toByteArray())
            if (sk.getInputStream().read(ByteArray(16)) > 0) "mo" else "treo"
        }
    } catch (_: java.net.SocketTimeoutException) { "treo_hoac_im" } catch (_: Exception) { "im_lang" }

    private fun moTa(k: String) = when (k) {
        "treo", "treo_hoac_im" -> "cam treo / không trả lời"
        "tu_choi" -> "port bị từ chối (thiếu NAT / sai IP)"
        else -> "không trả lời (mất mạng / mất nguồn)"
    }

    private fun mangWifi(): Boolean = try {
        val cm = getSystemService(android.net.ConnectivityManager::class.java)
        cm.getNetworkCapabilities(cm.activeNetwork)?.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI) == true
    } catch (_: Exception) { false }

    private fun doTatCa() {
        if (dangDo || !dangMoMan) return
        dangDo = true
        val viec = oLuoi.map { (k, o) -> Triple(k, o.p.optString("domain"), o.c.optInt("http")) }
        val coHinh = oLuoi.filter { (_, o) -> boPhat.dangPhat(o.khung) }.keys
        Thread {
            val kqDo = java.util.concurrent.ConcurrentHashMap<String, String>()
            val pool = java.util.concurrent.Executors.newFixedThreadPool(6)
            for ((k, host, port) in viec) {
                if (k in coHinh) { kqDo[k] = "xem"; continue }     // đang có hình = sự thật, không hỏi cam thêm
                pool.execute { kqDo[k] = hoiWeb(host, port) }
            }
            pool.shutdown(); pool.awaitTermination(40, java.util.concurrent.TimeUnit.SECONDS)
            ui.post { apDung(kqDo); dangDo = false }
        }.start()
    }

    private fun apDung(kqDo: Map<String, String>) {
        val now = System.currentTimeMillis()
        for ((k, r) in kqDo) {
            val o = oLuoi[k] ?: continue
            val t = ttCam.getOrPut(k) { TT() }
            t.luc = now
            t.kq = r
            if (r == "mo" || r == "xem") {
                if (t.daBao) baoLm(o, "len", t)
                t.hong = 0; t.rotTu = 0; t.daBao = false
                if (t.videoHong == 0) { t.tt = "xanh"; t.ly = "" }
            } else {
                t.hong++
                if (t.hong == 1) { t.rotTu = now; t.tt = "vang"; t.ly = "chập chờn — ${moTa(r)}" }
                else { t.tt = "do"; t.ly = moTa(r) }
                if (t.tt == "do" && !t.daBao && now - t.rotTu >= 5 * 60_000) { t.daBao = true; baoLm(o, "rot", t) }
                if (dangPhatO.remove(k)) tatO(o)
            }
        }
        if (dangMo == null) { capNhatLuoi(); chonVideo() }
    }

    /** Rớt ≥ 5 phút / lên lại → ghi kết quả + đẩy ghim LiteMark (chung đường với Theo dõi). */
    private fun baoLm(o: O, kieu: String, t: TT) {
        val b = JSONObject().put("kieu", kieu).put("stt", o.p.optString("stt")).put("so", o.c.optInt("so")).put("http", o.c.optInt("http"))
            .put("bd", t.rotTu / 1000.0).put("nguyen_nhan", t.ly).put("dur", (System.currentTimeMillis() - t.rotTu) / 1000.0)
        Thread { try { com.chaquo.python.Python.getInstance().getModule("camlink_core").callAttr("truc_tiep_bao", ma, b.toString()) } catch (_: Exception) {} }.start()
    }

    private fun capNhatLuoi() {
        val now = System.currentTimeMillis()
        var len = 0; var tong = 0; var cuNhat = 0L
        val mauDiem = HashMap<String, String>()
        for ((k, o) in oLuoi) {
            tong++
            val t = ttCam[k]
            val stt = o.p.optString("stt")
            val tt = t?.tt ?: ""
            if (tt == "xanh") len++
            if (t != null) cuNhat = if (cuNhat == 0L) t.luc else minOf(cuNhat, t.luc)
            val tuoi = t?.let { ((now - it.luc) / 1000).toInt() }
            val dangHinh = k in dangPhatO && boPhat.dangPhat(o.khung)
            o.nhan.text = "C${o.c.optInt("so")}" + o.c.optString("ten_ghim").let { g -> if (g.isNotEmpty()) " · $g " else " " } + when (tt) {
                "xanh" -> if (dangHinh) "🔴 trực tiếp" else "● ${tuoi}s"
                "vang" -> "◐ ${t?.ly}"
                "do" -> "🔧 ✖ ${t?.ly} · từ ${java.text.SimpleDateFormat("HH:mm").format(java.util.Date(t!!.rotTu))}"
                else -> "· đang đo…"
            }
            o.nhan.setBackgroundColor(Color.parseColor(when (tt) { "xanh" -> "#B01D7A46"; "vang" -> "#B0A86F00"; "do" -> "#C0B42318"; else -> "#80000000" }))
            val m = mauDiem[stt]
            mauDiem[stt] = when { tt == "do" || m == "do" -> "do"; tt == "vang" || m == "vang" -> "vang"; tt == "" || m == "" -> ""; else -> "xanh" }
        }
        for ((stt, the) in theDiem) {
            val muc = mauDiem[stt] ?: ""
            the.first.background = GradientDrawable().apply { setColor(Color.parseColor("#172029")); cornerRadius = dp(8).toFloat(); setStroke(dp(2), Color.parseColor(mauVien[muc] ?: "#5B6776")) }
            val cs = oLuoi.filter { it.value.p.optString("stt") == stt }
            val l = cs.keys.count { ttCam[it]?.tt == "xanh" }
            the.second.text = "Điểm ${cs.values.first().p.optString("so_hien").ifEmpty { stt }} · $l/${cs.size} lên · ${cs.values.first().p.optString("ten")}" + khaNangGon(cs.values.first().p, muc)
            the.second.setTextColor(Color.parseColor(when (muc) { "xanh" -> "#7ED6A0"; "vang" -> "#FFD166"; "do" -> "#FF8A80"; else -> "#E7EDF2" }))
        }
        val tm = kq.optInt("so_diem_tm", 0)      // 2.17.7: ghi rõ phạm vi — đang hiện bao nhiêu điểm trên tổng số điểm có tên miền
        tieuDe?.text = "${kq.optString("du_an")} · $len/$tong cam lên · ${theDiem.size}" + (if (tm > 0) "/$tm" else "") + " điểm · TRỰC TIẾP" +
            (if (cuNhat > 0) " (đo ${((now - cuNhat) / 1000)}s trước)" else " (đang đo…)")
    }

    private val dmCache = HashMap<String, Pair<String, String>>()   // stt → (bằng chứng, dòng khả năng)
    private fun khaNangGon(p: JSONObject, muc: String): String {
        if (muc != "do") return ""
        val bc = bangChung(p).toString()
        val stt = p.optString("stt")
        dmCache[stt]?.let { if (it.first == bc) return it.second }
        val dong = try {
            val pd = JSONObject(core().callAttr("chandoan_tinh", ma, bc, "dang_mat").toString())
            val kn = pd.optJSONArray("kha_nang") ?: JSONArray()
            "\n🩺 " + (0 until minOf(2, kn.length())).joinToString(" · ") { kn.getJSONObject(it).let { k -> k.optString("ten").split("(")[0].trim().replace("Modem hoặc đường truyền VNPT bị đứt", "Modem/VNPT").replace("Mất điện lưới tại điểm", "Mất điện") + " ${k.optInt("pt")}%" } }
        } catch (_: Exception) { "" }
        dmCache[stt] = bc to dong
        return dong
    }

    /** Video luồng phụ cho các ô ĐANG HIỆN trên màn, tối đa 4 (Wi-Fi) / 2 (4G). Ô khuất tắt ngay. */
    private fun chonVideo() {
        if (!dangMoMan || dangMo != null) return
        val toiDa = if (mangWifi()) 4 else 2
        val r = android.graphics.Rect()
        val hien = oLuoi.filter { (_, o) -> o.khung.getLocalVisibleRect(r) && r.height() >= o.khung.height / 2 }.keys
        for (k in dangPhatO.toList()) if (k !in hien) { dangPhatO.remove(k); oLuoi[k]?.let { tatO(it) } }
        val now = System.currentTimeMillis()
        for (k in hien) {
            if (dangPhatO.size >= toiDa) break
            if (k in dangPhatO) continue
            val o = oLuoi[k] ?: continue
            val t = ttCam[k] ?: continue
            if (t.tt == "do" || t.hong > 0 || now < t.thuVideoSau) continue
            val phu = o.c.optString("live_phu")
            if (phu.isEmpty()) {
                if (o.c.optBoolean("live_phu_da_hoi")) continue          // cam không có luồng phụ → chỉ ảnh, chạm để xem
                if (dangHoiPhu.add(k)) Thread {
                    val u = try { com.chaquo.python.Python.getInstance().getModule("camlink_core").callAttr("tuxa_luong_phu", ma, o.p.optString("stt"), o.c.optInt("http")).toString() } catch (_: Exception) { "" }
                    ui.post { if (u.isNotEmpty()) o.c.put("live_phu", u) else o.c.put("live_phu_da_hoi", true); dangHoiPhu.remove(k); chonVideo() }
                }.start()
                continue
            }
            dangPhatO.add(k)
            val caoDp = (o.khung.height / resources.displayMetrics.density).toInt().coerceAtLeast(60)
            boPhat.phat(o.khung, phu, TextView(this), caoDp, khiLoi = {
                // cam còn trả lời trang web mà không đẩy được video → nghẽn luồng/băng thông: thử thưa dần 30 s → 60 s → 120 s
                dangPhatO.remove(k); tatO(o)
                t.videoHong++
                t.thuVideoSau = System.currentTimeMillis() + 30_000L * (1 shl minOf(2, t.videoHong - 1))
                if (t.tt == "xanh") { t.tt = "vang"; t.ly = "còn sống nhưng không đẩy được video (nghẽn luồng/băng thông?)" }
                capNhatLuoi()
            }, tuGoCua = false)
            ui.postDelayed({ if (boPhat.dangPhat(o.khung)) { t.videoHong = 0; if (t.tt == "vang" && t.hong == 0) { t.tt = "xanh"; t.ly = "" }; capNhatLuoi() } }, 8000)
        }
        capNhatLuoi()
    }

    private fun tatO(o: O) {
        boPhat.tat(o.khung)
        o.khung.removeAllViews()
        if (o.bm != null) o.khung.addView(ImageView(this).apply { setImageBitmap(o.bm); scaleType = ImageView.ScaleType.CENTER_CROP }, FrameLayout.LayoutParams(-1, -1))
        o.khung.addView(o.nhan.also { (it.parent as? android.view.ViewGroup)?.removeView(it) }, FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM or Gravity.START))
    }

    // ---------------- LƯỚI TỔNG (trực tiếp) ----------------
    private fun veLuoi() {
        thoatFull(false); oMo.clear()
        ui.removeCallbacks(aiTick); ui.removeCallbacks(aiNhanh); aiCam.clear()
        boPhat.dungHet(); dangMo = null
        dangPhatO.clear(); oLuoi.clear(); theDiem.clear()
        goc.removeAllViews()
        duoi.removeAllViews(); duoi.visibility = View.VISIBLE
        tieuDe = chu("", 15f, true, "#E7EDF2").apply { setPadding(dp(4), 0, dp(4), dp(2)) }
        goc.addView(tieuDe)
        val hangAi = LinearLayout(this)      // 2.30.0
        for ((ten, bam) in listOf<Pair<String, () -> Unit>>("🤖 Cam AI cả dự án" to { startActivity(Intent(this, CamAiDuAnActivity::class.java).putExtra("ma", ma).putExtra("file", intent.getStringExtra("file"))) },
            "🖥 Server canh cam" to { startActivity(Intent(this, ServerAiActivity::class.java)) }))
            hangAi.addView(Button(this).apply { text = ten; isAllCaps = false; textSize = 13f; setOnClickListener { bam() } }, LinearLayout.LayoutParams(0, -2, 1f))
        goc.addView(hangAi)
        goc.addView(Button(this).apply {     // 2.27.0 — nhật ký cảnh báo cam AI (kênh app miễn phí)
            text = "🔔 Cảnh báo cam AI"; isAllCaps = false; textSize = 13f
            setOnClickListener { startActivity(Intent(this@GiamSatActivity, CanhBaoActivity::class.java).putExtra("ma", ma)) }
        })
        goc.addView(chu("Xanh = trả lời trong lần đo gần nhất (30 giây/lần) · video luồng phụ ở ô đang hiện · chạm hình cam để xem kín màn hình, chạm tên điểm để mở điểm", 10f, false, "#9AA8B5").apply { setPadding(dp(4), 0, dp(4), dp(6)) })
        goc.addView(LinearLayout(this).apply {      // một hàng: tìm điểm + sắp xếp
            fun nut(t: String, lam: () -> Unit) = addView(Button(this@GiamSatActivity).apply { text = t; isAllCaps = false; textSize = 13f; setOnClickListener { lam() } }, LinearLayout.LayoutParams(0, -2, 1f))
            if (ma.isNotEmpty()) nut("🔎 Tìm điểm") { timDiem() }
            nut("⇅ " + (if (moiTruoc()) "Mới cài trước" else "Theo số điểm")) { chonSapXep() }
        })
        val rong = (coMan().first / resources.displayMetrics.density).toInt() - 16
        for (p in diemList()) {
            val k = LinearLayout(this)
            k.orientation = LinearLayout.VERTICAL
            k.setPadding(dp(6), dp(6), dp(6), dp(6))
            val dau = chu("${nhanMoi(p)}Điểm ${soHien(p)} · ${p.optString("ten")}", 13f, true, "#E7EDF2").apply { maxLines = 2; ellipsize = android.text.TextUtils.TruncateAt.END }
            k.addView(dau)
            theDiem[p.optString("stt")] = k to dau
            val cs = p.optJSONArray("cam") ?: JSONArray()
            val g = GridLayout(this)
            val cot = if (cs.length() <= 1) 1 else 2
            g.columnCount = cot
            val caoO = (rong - 12) / cot * 9 / 16
            for (i in 0 until cs.length()) {
                val c = cs.getJSONObject(i)
                val fr = FrameLayout(this)
                fr.setBackgroundColor(Color.BLACK)
                val anh = c.optString("anh")
                val bm = if (anh.isNotEmpty() && File(anh).exists()) try { BitmapFactory.decodeFile(anh, BitmapFactory.Options().apply { inSampleSize = 4 }) } catch (_: Exception) { null } else null
                val nhan = chu("C${c.optInt("so")}" + c.optString("ten_ghim").let { g -> if (g.isNotEmpty()) " · $g" else "" } + " · đang đo…", 10f, true, "#FFFFFF").apply { setPadding(dp(4), dp(1), dp(4), dp(1)); maxLines = 2 }
                val o = O(fr, nhan, bm, p, c)
                oLuoi[khoa(p, c)] = o
                tatO(o)
                fr.setOnClickListener { if (c.optString("live").isNotEmpty() && c.optString("muc") == "xanh") moDiem(p, khoa(p, c)) else moDiem(p) }      // cam có hình: phóng kín màn hình luôn
                g.addView(fr, GridLayout.LayoutParams(GridLayout.spec(GridLayout.UNDEFINED, 1f), GridLayout.spec(GridLayout.UNDEFINED, 1f)).apply { width = 0; height = dp(caoO); setMargins(dp(2), dp(2), dp(2), dp(2)) })
            }
            k.addView(g)
            k.setOnClickListener { moDiem(p) }
            goc.addView(k, LinearLayout.LayoutParams(-1, -2).apply { setMargins(0, dp(4), 0, dp(4)) })
        }
        // thanh dưới: kiểm tra sâu là BƯỚC SAU
        fun nut(t: String, bam: () -> Unit) = Button(this).apply {
            text = t; isAllCaps = false; textSize = 14f; minHeight = dp(46); setTextColor(Color.WHITE)
            background = GradientDrawable().apply { setColor(Color.parseColor("#2A3642")); cornerRadius = dp(8).toFloat() }
            setOnClickListener { bam() }
        }
        val h = LinearLayout(this); h.orientation = LinearLayout.HORIZONTAL
        val lp = { LinearLayout.LayoutParams(0, -2, 1f).apply { setMargins(dp(3), dp(3), dp(3), dp(3)) } }
        if (ma.isNotEmpty()) duoi.addView(nut("📍 Chỗ tôi đứng") { toiChoDung(true) }, LinearLayout.LayoutParams(-1, -2).apply { setMargins(dp(3), dp(3), dp(3), dp(3)) })
        h.addView(nut("🔍 Kiểm tra sâu cả dự án") { setResult(RESULT_OK, Intent().putExtra("kiem_sau", true)); finish() }, lp())
        h.addView(nut("📈 Theo dõi") { TheoDoi.danhSach(this) }, lp())
        duoi.addView(h)
        capNhatLuoi()
        ui.removeCallbacks(nhipDo); ui.post(nhipDo)
        ui.postDelayed(chonVideoR, 600)
    }

    // ---------------- MỘT ĐIỂM: bấy nhiêu cam, bấy nhiêu ô phát trực tiếp ----------------
    private fun moDiem(p: JSONObject, phong: String? = null) {
        thoatFull(false); oMo.clear()
        pMo = p
        vungSua.clear(); kySua = ""; ui.removeCallbacks(nhipSua)
        pdMo = try { JSONObject(core().callAttr("chandoan_tinh", ma, bangChung(p).toString(), "dang_mat").toString()) } catch (_: Exception) { null }
        ui.removeCallbacks(aiTick); ui.removeCallbacks(aiNhanh); aiCam.clear(); aiTT.clear(); aiIdx = 0
        boPhat.dungHet(); dangMo = p.optString("stt"); dangPhatO.clear()
        goc.removeAllViews()
        val muc = p.optString("muc")
        val (len, tong) = camLen(p)
        val dau = LinearLayout(this)
        dau.orientation = LinearLayout.HORIZONTAL
        dau.gravity = Gravity.CENTER_VERTICAL
        dau.addView(Button(this).apply { text = "‹ Lưới"; isAllCaps = false; setOnClickListener { veLuoi() } })
        dau.addView(chu("Điểm ${soHien(p)}. ${p.optString("ten")} · lên $len/$tong", 15f, true, "#E7EDF2").apply { setPadding(dp(8), 0, 0, 0) }, LinearLayout.LayoutParams(0, -2, 1f))
        goc.addView(dau)
        goc.addView(chu("${p.optString("domain")} → ${p.optString("ip")} · ${p.optString("tong")}", 12f, false, "#9AA8B5").apply { setPadding(dp(4), 0, dp(4), dp(6)) })
        val diemThat = p.optString("diem_that")
        if (diemThat.isNotEmpty()) goc.addView(chu("🔁 " + (p.optJSONArray("canh_bao")?.optString(0) ?: "Tên miền này hiện trỏ về thiết bị của điểm $diemThat"), 12f, true, "#FFD27A").apply { setPadding(dp(4), 0, dp(4), dp(6)) })
        val lmStt = p.optString("lm_stt")
        if (lmStt.isNotEmpty()) {
            val chac = p.optBoolean("lm_chac", true)
            val hangLm = LinearLayout(this)
            hangLm.orientation = LinearLayout.HORIZONTAL
            hangLm.gravity = Gravity.CENTER_VERTICAL
            hangLm.addView(chu((if (chac) "📍 Ghim LiteMark $lmStt" else "⚠ Ghim LiteMark $lmStt — CHƯA CHẮC (cách toạ độ Excel ${p.optInt("lm_kc")} m)") +
                "\nSo hình live với ảnh khảo sát LiteMark: đúng chỗ thì thôi, sai thì chọn lại ghim.", 11f, false, if (chac) "#9AA8B5" else "#FFD27A").apply { setPadding(dp(4), 0, dp(4), dp(4)) }, LinearLayout.LayoutParams(0, -2, 1f))
            hangLm.addView(Button(this).apply { text = "🧭 Xác minh"; isAllCaps = false; textSize = 12f; setOnClickListener { startActivity(Intent(this@GiamSatActivity, XacMinhActivity::class.java).putExtra("ma", ma)) } })
            goc.addView(hangLm)
            val anhLm = p.optString("lm_anh")
            if (anhLm.isNotEmpty()) {
                val iv = android.widget.ImageView(this)
                iv.scaleType = android.widget.ImageView.ScaleType.CENTER_CROP
                goc.addView(iv, LinearLayout.LayoutParams(-1, dp(110)).apply { setMargins(dp(4), 0, dp(4), dp(4)) })
                Thread { try { val bm = android.graphics.BitmapFactory.decodeStream(java.net.URL(anhLm).openStream()); runOnUiThread { iv.setImageBitmap(bm) } } catch (_: Exception) {} }.start()
                goc.addView(chu("↑ ảnh khảo sát LiteMark tại ghim $lmStt", 10f, false, "#9AA8B5").apply { setPadding(dp(4), 0, dp(4), dp(6)) })
            }
        }
        theChanDoan(p)
        val cs = p.optJSONArray("cam") ?: JSONArray()
        val o = GridLayout(this)
        // 1–2 cam: mỗi cam một hàng, khung rộng hết màn (16:9); 3 cam trở lên: 2 cột. Chiều cao chia theo phần màn còn trống.
        val cot = if (cs.length() <= 2) 1 else 2
        val hangSo = (cs.length() + cot - 1) / cot
        o.columnCount = cot
        val dm = resources.displayMetrics
        val (manR, manC) = coMan()
        val rongDp = (manR / dm.density).toInt() - 16 - cot * 14
        val caoTrong = (manC / dm.density).toInt() - 300 - (if (lmStt.isNotEmpty()) 60 else 0)
        val cao = minOf(rongDp / cot * 9 / 16, maxOf(120, caoTrong / maxOf(1, hangSo) - 48)).coerceAtLeast(110)
        var soPhat = 0
        for (i in 0 until cs.length()) {
            val c = cs.getJSONObject(i)
            val oCam = LinearLayout(this)
            oCam.orientation = LinearLayout.VERTICAL
            oCam.background = GradientDrawable().apply { setColor(Color.parseColor("#172029")); cornerRadius = dp(6).toFloat(); setStroke(dp(1), Color.parseColor(mauVien[c.optString("muc")] ?: "#5B6776")) }
            oCam.setPadding(dp(4), dp(4), dp(4), dp(4))
            val aiLuat = try {     // cam này đã bật AI chưa (để hiện đúng trạng thái)
                val s = com.chaquo.python.Python.getInstance().getModule("camlink_core")
                    .callAttr("ai_doc_json", ma, p.optString("stt"), c.optInt("so")).toString()
                if (s.isNotEmpty() && s != "null") JSONObject(s) else null
            } catch (_: Exception) { null }
            val aiBat = aiLuat != null
            oCam.addView(chu("Cam ${c.optInt("so")} · port ${c.optInt("http")} · ${c.optString("nhan")}" + (if (aiBat) " · 🤖 AI" else ""), 12f, true, if (aiBat) "#36D399" else "#E7EDF2").apply { maxLines = 2 })
            val khung = FrameLayout(this)
            khung.setBackgroundColor(Color.BLACK)
            var lopAi: LopVeAI? = null
            var bocHinh: View = khung
            if (aiBat) {      // video + lớp vẽ AI chồng lên nhau trong một ô
                boPhat.choAI(khung)
                val lop = LopVeAI(this) { boPhat.oHinh(khung) }
                aiLuat?.optJSONObject("chon")?.let { lop.datVung(it.optJSONArray("vung"), it.optJSONObject("vach"), aiLuat.optJSONArray("lan")) }
                boPhat.khiCoHinhMoi(khung) {      // mỗi khung hình video mới: giữ lại để chiếu cùng khung bám của chính nó
                    if (dangMoMan && (full == null || full?.khung === khung)) lop.hinhMoi { xin ->
                        val oq = aiCam.firstOrNull { it.khung === khung }?.oQuet
                        val can = maxOf((700 / ((oq?.get(2) ?: 1f) - (oq?.get(0) ?: 0f))).toInt(), khung.width.coerceAtMost(1280))      // đủ nét cho model (2 mảnh × 384) và cho mắt
                        val that = boPhat.rongVideo(khung)      // video chỉ có chừng ấy điểm thì lấy hơn cũng vô ích
                        boPhat.anhHinh(khung, (if (that > 0) minOf(can, that) else can).coerceIn(640, 1280), xin)
                    }
                }
                val boc = FrameLayout(this)
                boc.addView(khung, FrameLayout.LayoutParams(-1, -1)); boc.addView(lop, FrameLayout.LayoutParams(-1, -1))
                oCam.addView(boc, LinearLayout.LayoutParams(-1, dp(cao)))
                lopAi = lop; bocHinh = boc
            } else oCam.addView(khung, LinearLayout.LayoutParams(-1, dp(cao)))
            val tt = chu("", 11f, false, "#9AA8B5")
            oCam.addView(tt)
            val viecAi = aiLuat?.optJSONArray("viec")
            val trenSv = aiBat && try { com.chaquo.python.Python.getInstance().getModule("camlink_aiserver").callAttr("tren_server", ma, p.optString("stt"), c.optInt("so")).toBoolean() } catch (_: Exception) { false }
            if (viecAi != null) {      // 2.30.0: màn ngoài ghi đúng những việc đã tick bên trong
                val tenViec = (0 until viecAi.length()).mapNotNull { tenViec[viecAi.getJSONObject(it).optString("loai")] }
                oCam.addView(chu((if (trenSv) "🖥 Server canh 24/7: " else "📱 Chỉ canh khi mở xem: ") + tenViec.joinToString(" · "), 12f, false, if (trenSv) "#7ED6A0" else "#FFD27A"))
            }
            if (aiBat) oCam.addView(chu("AI chưa nhìn được: cam chưa lên hình", 12f, false, "#36D399").apply { aiTT["${p.optString("stt")}:${c.optInt("so")}"] = this })
            // 2.31.1 (anh Huan): hai nút ngang hàng, đang ở kiểu nào thì nút đó sáng; chuyển qua lại một chạm ngay tại đây
            val stt1 = p.optString("stt"); val so1 = c.optInt("so")
            fun moCaiAi() {
                val anh = try {      // đưa luôn khung hình đang chiếu sang màn vẽ làn
                    boPhat.khungHinh(khung, 960)?.let { b -> File(cacheDir, "camai_ve.jpg").also { f -> f.outputStream().use { o2 -> b.compress(android.graphics.Bitmap.CompressFormat.JPEG, 88, o2) } }.absolutePath }
                } catch (_: Exception) { null }
                startActivity(Intent(this@GiamSatActivity, CamAiActivity::class.java)
                    .putExtra("ma", ma).putExtra("stt", stt1).putExtra("cam", so1)
                    .putExtra("ten", "Cam $so1 · ${p.optString("ten")}").putExtra("diem", p.optString("ten").ifEmpty { "Điểm ${soHien(p)}" }).putExtra("ban_do", p.optString("map")).putExtra("url", c.optString("live")).putExtra("anh", anh))
            }
            val nutCamAi = Button(this).apply { text = "🤖 Chuyển cam sang AI"; isAllCaps = false; textSize = 12f }
            val nutThuong = Button(this).apply { text = "📷 Cam thường"; isAllCaps = false; textSize = 12f }
            nutKieu(nutCamAi, false); nutKieu(nutThuong, !aiBat)
            if (aiBat) nutAi(nutCamAi, false)
            fun khoaNut(k: Boolean) { nutCamAi.isEnabled = !k; nutThuong.isEnabled = !k }      // đang chuyển thì không cho bấm chồng
            nutCamAi.setOnClickListener {
                if (aiBat) { moCaiAi(); return@setOnClickListener }
                khoaNut(true)
                u.goi("camlink_aiserver", "ve_ai_json", ma, stt1, so1) { r ->
                    khoaNut(false)
                    if (!r.optBoolean("ok")) u.bao("Chưa chuyển sang AI được", r.optString("loi"))
                    else if (r.optBoolean("co")) {
                        Toast.makeText(this, "Đã chuyển sang AI, dùng lại việc và làn đã cài." + if (r.optBoolean("server")) " Muốn server canh 24/7: bấm nút AI, rồi Lưu." else "", Toast.LENGTH_LONG).show()
                        if (dangMo == stt1) moDiem(p)
                    } else moCaiAi()
                }
            }
            nutThuong.setOnClickListener {
                if (!aiBat) return@setOnClickListener
                fun ve() {
                    khoaNut(true)
                    u.goi("camlink_aiserver", "tat_du_an_json", ma, JSONArray().put(JSONObject().put("stt", stt1).put("cam", so1)).toString()) { r ->
                        khoaNut(false)
                        if (!r.optBoolean("ok")) u.bao("Chưa về cam thường được", r.optString("loi"))
                        else { Toast.makeText(this, "Đã về cam thường. Việc và làn đã cài vẫn giữ.", Toast.LENGTH_LONG).show(); if (dangMo == stt1) moDiem(p) }
                    }
                }
                if (!trenSv) ve() else android.app.AlertDialog.Builder(this).setMessage("Server sẽ thôi canh cam này 24/7. Về cam thường?").setNegativeButton("Không", null).setPositiveButton("Về cam thường") { _, _ -> ve() }.show()
            }
            if (aiBat && viecAi == null) oCam.addView(chu("Bật AI từ bản trước: bấm nút AI bên dưới để chọn việc cần canh", 12f, true, "#FFD27A"))
            val hangNut = LinearLayout(this)
            hangNut.addView(nutCamAi, LinearLayout.LayoutParams(0, dp(52), 1f).apply { setMargins(0, dp(4), dp(3), 0) })
            hangNut.addView(nutThuong, LinearLayout.LayoutParams(0, dp(52), 1f).apply { setMargins(dp(3), dp(4), 0, 0) })
            oCam.addView(hangNut)
            if (aiBat && c.optString("live").isNotEmpty()) aiCam.add(AiO(p.optString("stt"), c.optInt("so"), khung, lopAi!!, nutCamAi).apply {
                try {      // chỉ dồn sức quét vùng cần canh
                    val oj = core().callAttr("ai_o_quet_json", ma, stt, so).toString(); val q = JSONArray(oj)
                    val f = FloatArray(4) { n -> q.getDouble(n).toFloat() }
                    if (f[2] - f[0] < 0.999f || f[3] - f[1] < 0.999f) { oQuet = f; oJson = oj }
                } catch (_: Exception) {}
            })
            if (c.optString("muc") == "xanh" && c.optString("live").isNotEmpty() && (soPhat < 4 || khoa(p, c) == phong)) {
                soPhat++
                val x = OMo(khung, bocHinh, c, tt, cao, p.optString("stt"), p.optString("ten").ifEmpty { "Điểm ${soHien(p)}" })
                oMo[khoa(p, c)] = x
                khung.setOnClickListener { phongTo(x) }
                val lichSu = c.optString("tu_lich_su")
                if (lichSu.isNotEmpty()) oCam.addView(chu("↺ lấy từ lần kiểm $lichSu — live lên = còn tốt; không lên thì bấm Chi tiết / sửa → kiểm lại", 10f, false, "#9AA8B5"), 1)
                // Không tự quét lại cả điểm khi hình rớt (dồn việc lên cam đúng lúc cam yếu) — bộ phát tự gõ cửa nhẹ tới khi cam lên
                val stt0 = p.optString("stt")
                if (phong == null) ui.postDelayed({ if (dangMo == stt0 && oMo.containsValue(x) && full == null) phatO(khung, c, tt, cao) }, 3000L * (soPhat - 1))   // mở lần lượt, không dồn luồng vào điểm
            } else {
                khung.setBackgroundColor(Color.parseColor("#5A1F1A"))
                val ly = c.optString("nguyen_nhan").take(140)
                khung.addView(chu("✖ ${c.optString("nhan")}\n$ly", 12f, true, "#FFFFFF").apply { gravity = Gravity.CENTER; setPadding(dp(8), dp(8), dp(8), dp(8)) }, FrameLayout.LayoutParams(-1, -1))
                val v = c.optJSONArray("viec")
                tt.text = if (v != null && v.length() > 0) "→ ${v.getString(0)}" else ""
                tt.setTextColor(Color.parseColor("#FFB4A8"))
                val hd = c.optJSONArray("hanh_dong")
                if (hd != null) for (j in 0 until hd.length()) {
                    val h = hd.getJSONObject(j)
                    oCam.addView(Button(this).apply {
                        text = h.optString("ten"); isAllCaps = false; textSize = 12f
                        setOnClickListener { hanhDong(p, c, h.optString("id")) }
                    })
                }
            }
            val vs = LinearLayout(this); vs.orientation = LinearLayout.VERTICAL      // nút Sửa từ xa / thanh trạng thái / câu kết của CHÍNH khung này
            oCam.addView(vs); vungSua[c.optInt("http")] = vs
            // 25/12 (anh Huan): cho xóa khung cam BẤT KỲ (kể cả cam đang lên — vd cam điểm bên cạnh nhảy vào). Xóa nhầm thì cam còn trả lời sẽ hiện nút Thêm lại.
            oCam.addView(chu("🗑 Xóa khung cam này", 12f, false, "#9AA8B5").apply {
                setPadding(dp(4), dp(6), dp(4), dp(6))
                setOnClickListener { hanhDong(p, c, "xoa_khung") }
            })
            o.addView(oCam, GridLayout.LayoutParams(GridLayout.spec(GridLayout.UNDEFINED, 1f), GridLayout.spec(GridLayout.UNDEFINED, 1f)).apply { width = 0; setMargins(dp(3), dp(3), dp(3), dp(3)) })
        }
        goc.addView(o)
        // ---- thanh nút dưới đáy: luôn trong tầm ngón tay, không trôi theo nội dung
        duoi.removeAllViews(); duoi.visibility = View.VISIBLE
        fun nutDuoi(t: String, chinh: Boolean = false, bam: () -> Unit) = Button(this).apply {
            text = t; isAllCaps = false; textSize = 14f; minHeight = dp(48); setPadding(dp(4), 0, dp(4), 0)
            background = GradientDrawable().apply { setColor(Color.parseColor(if (chinh) "#1D7A46" else "#2A3642")); cornerRadius = dp(8).toFloat() }
            setTextColor(Color.WHITE)
            setOnClickListener { bam() }
        }
        fun lp() = LinearLayout.LayoutParams(0, -2, 1f).apply { setMargins(dp(3), dp(3), dp(3), dp(3)) }
        val h1 = LinearLayout(this); h1.orientation = LinearLayout.HORIZONTAL
        val h2 = LinearLayout(this); h2.orientation = LinearLayout.HORIZONTAL
        h1.addView(nutDuoi("📈 Theo dõi", true) { chonCamTheoDoi(p) }, lp())
        val mapUrl = p.optString("map")
        val lmLink = p.optString("lm_link")
        if (mapUrl.isNotEmpty()) h1.addView(nutDuoi("📍 Dẫn đường") { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(mapUrl))) }, lp())
        if (lmLink.isNotEmpty()) h1.addView(nutDuoi("🔗 LiteMark") { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(lmLink))) }, lp())
        h2.addView(nutDuoi("🔍 Kiểm tra sâu") { xacMinhDiem(p, true) }, lp())
        h2.addView(nutDuoi("📋 Chi tiết / sửa") { setResult(RESULT_OK, Intent().putExtra("stt", p.optString("stt"))); finish() }, lp())
        h2.addView(nutDuoi("✕ Đóng") { veLuoi() }, lp())
        duoi.addView(h1); duoi.addView(h2)
        ui.removeCallbacks(aiTick); ui.removeCallbacks(aiNhanh)
        oMo[phong]?.let { x -> phatO(x.khung, x.c, x.tt, x.cao); phongTo(x) }      // các cam còn lại phát khi thoát phóng to
        if (aiCam.isNotEmpty()) { xinQuyenThongBao(); ui.postDelayed(aiTick, 1000) }   // chạy AI cho cam đã bật ở điểm đang mở
        veSua(p); ui.removeCallbacks(nhipSua); ui.postDelayed(nhipSua, 1000)      // khung rớt: nút sửa ngay trên khung; đang sửa dở (thoát ra quay lại) thì hiện tiếp thanh trạng thái
    }

    // ---------------- CHẨN ĐOÁN THEO % KHẢ NĂNG LỖI (không khẳng định) ----------------
    private val traLoi = HashMap<String, HashSet<String>>()     // stt → câu trả lời của người tại điểm (mã bằng chứng)

    /** Bằng chứng của điểm từ trạng thái đo trực tiếp + kết quả quét + câu trả lời hiện trường. */
    private fun bangChung(p: JSONObject): JSONArray {
        val cs = p.optJSONArray("cam") ?: JSONArray()
        val stt = p.optString("stt")
        val b = LinkedHashSet<String>()
        var hong = 0; var len = 0
        for (i in 0 until cs.length()) {
            val c = cs.getJSONObject(i)
            val t = ttCam[khoa(p, c)]
            val loi = if (t != null && t.tt.isNotEmpty()) t.tt != "xanh" else c.optString("muc") != "xanh"
            if (loi) hong++ else len++
            when (t?.kq ?: "") { "treo", "treo_hoac_im" -> b.add("treo"); "tu_choi" -> b.add("tu_choi") }
            if (t != null && t.videoHong > 0 && t.hong == 0) b.add("video_ngat_web_con")
            if (t == null || t.tt.isEmpty()) {
                if (c.optString("t_http") == "tu_choi") b.add("tu_choi")
                if (c.optString("nhan").contains("user/pass")) b.add("sai_mat_khau")
                if (c.optString("nhan").contains("treo", true)) b.add("treo")
            }
        }
        if (hong > 0 && len == 0 && !b.contains("tu_choi") && !b.contains("sai_mat_khau")) b.add("ca_diem_mat") else if (hong > 0 && len > 0) b.add("mot_cam_mat")
        // điểm khác của dự án đang mất cả điểm cùng lúc → khả năng điện/VNPT khu vực
        val khac = diemList().count { q -> q.optString("stt") != stt && (q.optJSONArray("cam") ?: JSONArray()).let { a ->
            a.length() > 0 && (0 until a.length()).all { ttCam[khoa(q, a.getJSONObject(it))]?.tt == "do" } } }
        if (khac >= 2 && b.contains("ca_diem_mat")) b.add("nhieu_diem_cung_luc")
        traLoi[stt]?.let { b.addAll(it) }
        return JSONArray(b.toList())
    }

    private fun core() = com.chaquo.python.Python.getInstance().getModule("camlink_core")

    private fun theChanDoan(p: JSONObject) {
        val bc = bangChung(p)
        val coLoi = (0 until bc.length()).any { bc.getString(it) in setOf("ca_diem_mat", "mot_cam_mat", "treo", "tu_choi", "sai_mat_khau", "video_ngat_web_con") }
        if (!coLoi) return
        val pd = try { JSONObject(core().callAttr("chandoan_tinh", ma, bc.toString(), "dang_mat").toString()) } catch (_: Exception) { return }
        val stt = p.optString("stt")
        val the = LinearLayout(this); the.orientation = LinearLayout.VERTICAL
        the.setPadding(dp(8), dp(6), dp(8), dp(8))
        the.background = GradientDrawable().apply { setColor(Color.parseColor("#1E2731")); cornerRadius = dp(8).toFloat(); setStroke(dp(1), Color.parseColor("#3A4756")) }
        the.addView(chu("🩺 Khả năng lỗi (không khẳng định)", 13f, true, "#E7EDF2"))
        val kn = pd.optJSONArray("kha_nang") ?: JSONArray()
        for (i in 0 until kn.length()) {
            val k = kn.getJSONObject(i)
            val hang = LinearLayout(this); hang.orientation = LinearLayout.HORIZONTAL; hang.gravity = Gravity.CENTER_VERTICAL
            hang.addView(chu("${k.optInt("pt")}%", 13f, true, if (k.optBoolean("tu_xa")) "#7ED6A0" else "#FF8A80").apply { minWidth = dp(44) })
            val thanh = View(this).apply { setBackgroundColor(Color.parseColor(if (k.optBoolean("tu_xa")) "#1D7A46" else "#B42318")) }
            hang.addView(thanh, LinearLayout.LayoutParams(dp((k.optInt("pt") * 1.2).toInt().coerceAtLeast(4)), dp(8)).apply { setMargins(0, 0, dp(6), 0) })
            hang.addView(chu(k.optString("ten") + if (k.optBoolean("tu_xa")) " · sửa từ xa được" else " · tại hiện trường", 11f, false, "#C6D0DA"), LinearLayout.LayoutParams(0, -2, 1f))
            the.addView(hang)
        }
        val bcs = pd.optJSONArray("bang_chung") ?: JSONArray()
        if (bcs.length() > 0) the.addView(chu("Dựa trên: " + (0 until bcs.length()).joinToString("; ") { bcs.getJSONObject(it).optString("ten") }, 10f, false, "#9AA8B5").apply { setPadding(0, dp(4), 0, dp(4)) })
        // câu hỏi cho người tại điểm (khi cả điểm đang mất)
        val hoi = pd.optJSONArray("cau_hoi") ?: JSONArray()
        for (i in 0 until hoi.length()) {
            val q = hoi.getJSONObject(i)
            the.addView(chu("❓ Hỏi người tại điểm: ${q.optString("hoi")}", 11f, true, "#FFD27A").apply { setPadding(0, dp(4), 0, 0) })
            val hang = LinearLayout(this); hang.orientation = LinearLayout.HORIZONTAL
            val tl = q.optJSONArray("tra_loi") ?: JSONArray()
            for (j in 0 until tl.length()) {
                val t = tl.getJSONArray(j)
                if (t.getString(1).isEmpty()) continue
                hang.addView(Button(this).apply {
                    text = t.getString(0); isAllCaps = false; textSize = 11f
                    setOnClickListener { traLoi.getOrPut(stt) { HashSet() }.add(t.getString(1)); moDiem(p) }
                }, LinearLayout.LayoutParams(0, -2, 1f))
            }
            the.addView(hang)
        }
        // nút theo luật: ≥60% sửa từ xa → sáng; điện + modem ≥50% → ẩn, hướng dẫn hiện trường
        val nut = pd.optString("nut_sua")
        val dau = kn.optJSONObject(0)
        if (nut == "an") {
            the.addView(chu("⚠ ${pd.optString("loi_nut")}\nViệc cần làm: ${dau?.optString("viec")}\nAi xử lý: ${dau?.optString("ai")}", 12f, true, "#FF8A80").apply { setPadding(0, dp(6), 0, dp(4)) })
        } else {
            the.addView(chu(if (nut == "sang") "✔ Khả năng sửa được từ xa ${pd.optInt("p_tu_xa")}% — bấm 🔧 Sửa từ xa ngay trên khung cam đang rớt." else "Khả năng sửa được từ xa chỉ ${pd.optInt("p_tu_xa")}% — vẫn thử được bằng nút trên khung cam.", 12f, true, if (nut == "sang") "#7ED6A0" else "#C6D0DA").apply { setPadding(0, dp(6), 0, 0) })
            if (nut != "sang") the.addView(chu(pd.optString("loi_nut"), 10f, false, "#9AA8B5"))
        }
        the.addView(Button(this).apply {
            text = "✔ Đã xử lý — nguyên nhân thật là…"; isAllCaps = false; textSize = 12f
            setOnClickListener { xacNhanNguyenNhan(stt) }
        }, LinearLayout.LayoutParams(-1, -2).apply { setMargins(0, dp(4), 0, 0) })
        the.addView(chu(pd.optString("ghi_chu"), 9f, false, "#7F8C99"))
        goc.addView(the, LinearLayout.LayoutParams(-1, -2).apply { setMargins(dp(3), dp(2), dp(3), dp(6)) })
    }

    // ---------------- 2.36.0: SỬA TỪ XA NGAY TRÊN KHUNG CAM RỚT (một chạm, có thanh trạng thái, không im lặng) ----------------
    private fun nutSuaKhung(t: String, mau: String, bam: () -> Unit) = Button(this).apply {
        text = t; isAllCaps = false; textSize = 12f; setTextColor(Color.WHITE)
        background = GradientDrawable().apply { setColor(Color.parseColor(mau)); cornerRadius = dp(8).toFloat() }
        setOnClickListener { bam() }
    }

    /** Bấm là chạy: lõi tự sửa nhanh → kiểm lại → kiểm sâu → sửa tiếp (bài thử thu_sua_khung); màn hình chỉ hỏi trạng thái mỗi giây. */
    private fun batDauSua(p: JSONObject, http: Int) {
        val r = try { core().callAttr("sua_khung_bat_dau", ma, p.optString("stt"), http).toString() } catch (e: Exception) { "BẬN|" + (e.message ?: "lỗi").take(120) }
        if (r.isNotEmpty()) Toast.makeText(this, r.substringAfter("|"), Toast.LENGTH_LONG).show()
        kySua = ""; veSua(p)
    }

    private fun traLoiSua(stt: String, tl: String) {
        try { core().callAttr("sua_khung_tra_loi", ma, stt, tl) } catch (_: Exception) {}
        kySua = ""
    }

    /** Điểm vừa kiểm / sửa do lõi trả về thiếu vài thứ màn này tự gắn (số điểm LiteMark, bản đồ, tên ghim của cam) → lấy lại từ bản đang hiện. */
    private fun boSung(moi: JSONObject, cu: JSONObject): JSONObject {
        for (k in cu.keys()) if (!moi.has(k)) moi.put(k, cu.get(k))
        val a = moi.optJSONArray("cam") ?: return moi
        val b = cu.optJSONArray("cam") ?: return moi
        for (i in 0 until a.length()) {
            val c = a.getJSONObject(i)
            val cc = (0 until b.length()).map { b.getJSONObject(it) }.firstOrNull { it.optInt("http") == c.optInt("http") } ?: continue
            for (k in listOf("ten_ghim", "live_phu")) if (!c.has(k) && cc.has(k)) c.put(k, cc.get(k))
        }
        return moi
    }

    private fun ghiDiemMoi(moi: JSONObject) {
        val stt = moi.optString("stt")
        val ds = kq.optJSONArray("diem") ?: return
        for (i in 0 until ds.length()) if (ds.getJSONObject(i).optString("stt") == stt) ds.put(i, moi)
        try { File(intent.getStringExtra("file")!!).writeText(kq.toString()) } catch (_: Exception) {}
    }

    private fun hoiMatKhau(p: JSONObject, http: Int, can: String) {
        val loai = if (can == "mk_cam") "cam" else "modem"
        val u = android.widget.EditText(this).apply { hint = "Tên đăng nhập $loai (để trống = giữ như cũ)"; setSingleLine() }
        val m = android.widget.EditText(this).apply { hint = "Mật khẩu $loai"; setSingleLine(); inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val hop = LinearLayout(this); hop.orientation = LinearLayout.VERTICAL; hop.setPadding(dp(16), dp(8), dp(16), 0)
        hop.addView(u); hop.addView(m)
        AlertDialog.Builder(this).setTitle("Điểm ${soHien(p)}. ${p.optString("ten")} — tài khoản $loai").setView(hop)
            .setPositiveButton("Lưu và sửa tiếp") { _, _ ->
                val r = try { core().callAttr("sua_khung_luu_mk", ma, p.optString("stt"), loai, u.text.toString(), m.text.toString()).toString() } catch (e: Exception) { e.message ?: "lỗi" }
                if (r.isNotEmpty()) Toast.makeText(this, r, Toast.LENGTH_LONG).show() else batDauSua(p, http)
            }.setNegativeButton("Đóng", null).show()
    }

    /** Vẽ vùng sửa trên từng khung của điểm đang mở theo trạng thái lõi đang giữ. Gọi mỗi giây; chỉ vẽ lại khi có gì đổi. */
    private fun veSua(p: JSONObject) {
        val stt = p.optString("stt")
        val t = try { JSONObject(core().callAttr("sua_khung_tt", ma, stt).toString()) } catch (_: Exception) { JSONObject() }
        val cs = p.optJSONArray("cam") ?: JSONArray()
        val now = System.currentTimeMillis()
        val rot = java.util.TreeSet<Int>()      // khung đang rớt: theo lần quét, hoặc đang xem mà rớt quá 20 giây
        for (i in 0 until cs.length()) {
            val c = cs.getJSONObject(i)
            val live = c.optString("live")
            val rl = if (live.isEmpty()) 0L else boPhat.rotLuc(live)
            if (c.optString("muc") != "xanh" || live.isEmpty() || (rl > 0L && now - rl >= 20_000)) rot.add(c.optInt("http"))
        }
        val chay = t.optBoolean("chay")
        val kqS = t.optJSONObject("kq")
        val hoi = t.optString("hoi")
        val con = if (t.optDouble("han", 0.0) > 0.0) (t.optDouble("han") - now / 1000.0).toInt().coerceAtLeast(0) else -1
        val ky = "$stt|$rot|$chay|${t.optString("buoc")}|${t.optInt("pt")}|$hoi|${if (hoi.isEmpty()) con else -2}|${kqS?.optString("cau") ?: ""}"
        if (ky == kySua) return
        kySua = ky
        if (!chay && kqS != null) {
            val moi = kqS.optJSONObject("p")?.let { boSung(it, p) }
            if (kqS.optBoolean("len")) {      // lên rồi: dọn trạng thái, vẽ lại điểm → khung tự phát hình
                try { core().callAttr("sua_khung_xoa", ma, stt) } catch (_: Exception) {}
                Toast.makeText(this, "✔ " + kqS.optString("cau"), Toast.LENGTH_LONG).show()
                val m2 = moi ?: p
                ghiDiemMoi(m2); moDiem(m2)
                return
            }
            if (moi != null) ghiDiemMoi(moi)
        }
        val pd = pdMo
        val nutSua = pd?.optString("nut_sua") ?: ""
        val ptx = pd?.optInt("p_tu_xa") ?: 0
        val caDiem = cs.length() > 1 && rot.size == cs.length()
        val httpChay = t.optInt("http")
        for ((http, vs) in vungSua) {
            vs.removeAllViews()
            val cuaToi = httpChay == 0 || httpChay == http
            if (chay && cuaToi && (http in rot || httpChay == http)) {
                vs.addView(android.widget.ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply { max = 100; progress = t.optInt("pt") },
                    LinearLayout.LayoutParams(-1, dp(10)).apply { setMargins(0, dp(6), 0, dp(2)) })
                vs.addView(chu("🔧 ${t.optInt("pt")}% · ${t.optString("buoc")}" + (if (con >= 0 && hoi.isEmpty()) " · còn tối đa ${con}s" else ""), 12f, true, "#FFD27A"))
                if (hoi == "modem") {
                    vs.addView(chu("Các cách nhẹ đã thử chưa được. Còn một cách: khởi động lại modem — các cam đang lên của điểm sẽ rớt vài phút. Không trả lời trong 3 phút thì app bỏ qua cách này.", 12f, false, "#E7EDF2"))
                    val h = LinearLayout(this); h.orientation = LinearLayout.HORIZONTAL
                    h.addView(nutSuaKhung("Khởi động lại modem", "#B45309") { traLoiSua(stt, "co") }, LinearLayout.LayoutParams(0, -2, 1f))
                    h.addView(nutSuaKhung("Không", "#4A5563") { traLoiSua(stt, "khong") }, LinearLayout.LayoutParams(0, -2, 1f))
                    vs.addView(h)
                }
                continue
            }
            if (http !in rot) continue
            if (kqS != null && cuaToi) {      // sửa xong mà chưa lên: MỘT câu rõ + việc cần làm + ai xử lý
                vs.addView(chu("✖ " + kqS.optString("cau"), 12f, true, "#FF8A80").apply { setPadding(0, dp(6), 0, 0) })
                val vj = kqS.optJSONArray("viec") ?: JSONArray()
                if (vj.length() > 0) vs.addView(chu("Việc cần làm: " + (0 until vj.length()).joinToString(" · ") { vj.getString(it) }, 11f, false, "#E7EDF2"))
                if (kqS.optString("ai").isNotEmpty()) vs.addView(chu("Ai xử lý: " + kqS.optString("ai"), 11f, false, "#C6D0DA"))
                val can = kqS.optString("can")
                if (can == "mk_cam" || can == "mk_modem")
                    vs.addView(nutSuaKhung(if (can == "mk_cam") "Nhập tài khoản cam rồi sửa tiếp" else "Nhập tài khoản modem rồi sửa tiếp", "#1D7A46") { hoiMatKhau(p, if (caDiem) 0 else http, can) })
                vs.addView(nutSuaKhung("↻ Thử sửa lại", "#4A5563") { batDauSua(p, if (caDiem) 0 else http) })
                continue
            }
            if (nutSua == "an") {      // app tính là không sửa từ xa được (mất điện, đứt đường truyền): nói việc cần làm, không bày nút
                val dau = pd?.optJSONArray("kha_nang")?.optJSONObject(0)
                vs.addView(chu("⚠ Không sửa từ xa được: ${pd?.optString("loi_nut")}\nViệc cần làm: ${dau?.optString("viec")}\nAi xử lý: ${dau?.optString("ai")}", 11f, true, "#FF8A80").apply { setPadding(0, dp(6), 0, 0) })
                continue
            }
            vs.addView(nutSuaKhung((if (caDiem) "🔧 Sửa từ xa cả điểm" else "🔧 Sửa từ xa") + (if (pd != null) " · khả năng $ptx%" else ""), if (nutSua == "sang" || pd == null) "#1D7A46" else "#4A5563") { batDauSua(p, if (caDiem) 0 else http) })
        }
    }

    /** stt là KHÓA nội bộ; mọi chữ hiện cho người dùng phải là số ghim (so_hien) — bài học 2.17.8/2.35.1, lỗi 25/12 hộp xác nhận in "Điểm 51" thay vì "Điểm 12". */
    private fun soH(stt: String): String =
        kq.optJSONArray("diem")?.let { ds -> (0 until ds.length()).map { ds.getJSONObject(it) }.firstOrNull { it.optString("stt") == stt } }?.let { soHien(it) } ?: stt

    private fun xacNhanNguyenNhan(stt: String) {
        val ds = try { JSONArray(core().callAttr("chandoan_ds_nguyen_nhan").toString()) } catch (_: Exception) { return }
        val ten = (0 until ds.length()).map { ds.getJSONArray(it).getString(1) }.toTypedArray()
        AlertDialog.Builder(this).setTitle("Điểm ${soH(stt)} — nguyên nhân thật là?").setItems(ten) { _, i ->
            val maSuCo = "$stt:" + java.text.SimpleDateFormat("yyyyMMddHH").format(java.util.Date())
            Thread {
                val n = try { core().callAttr("chandoan_xac_nhan", ma, maSuCo, ds.getJSONArray(i).getString(0), "").toInt() } catch (_: Exception) { 0 }
                runOnUiThread { Toast.makeText(this, "Đã ghi. Dự án có $n lần xác nhận — app dùng để chẩn đoán chính xác dần.", Toast.LENGTH_LONG).show() }
            }.start()
        }.setNegativeButton("Huỷ", null).show()
    }

    /** Theo dõi CẢ ĐIỂM: mọi cam đo chung một lượt, chung một báo cáo. */
    private fun chonCamTheoDoi(p: JSONObject) = TheoDoi.diem(this, ma, p, kq.optString("du_an"))

    private val daXacMinh = HashSet<String>()
    private val xemHd = HashSet<String>()     // cam người dùng chọn xem HD (luồng chính)

    /** Mặc định xem LUỒNG PHỤ (nhẹ 6–8 lần, không tranh băng thông với IOC); đổi HD ↔ luồng phụ bằng nút trong màn phóng to. */
    private fun phatO(khung: FrameLayout, c: JSONObject, tt: TextView, cao: Int) {
        val chinh = c.optString("live"); val phu = c.optString("live_phu")
        val khoa = chinh
        fun chay() {
            val hd = phu.isEmpty() || xemHd.contains(khoa)
            boPhat.phat(khung, if (hd) chinh else phu, tt, cao,
                ghiChu = if (phu.isEmpty()) "" else if (hd) " · HD" else " · luồng phụ")
        }
        chay()
    }

    /** Đọc trạng thái bộ phát (chạy trên luồng giao diện) từ luồng nền. */
    private fun runOnUiThreadKq(f: () -> Boolean): Boolean {
        val q = java.util.concurrent.ArrayBlockingQueue<Boolean>(1)
        runOnUiThread { q.offer(try { f() } catch (_: Exception) { false }) }
        return q.poll(3, java.util.concurrent.TimeUnit.SECONDS) ?: false
    }

    /** Người dùng chốt điểm này là ghim LiteMark nào (sau khi so live với ảnh khảo sát). */
    private fun chonGhim(p: JSONObject) {
        val ds = p.optJSONArray("lm_ghim") ?: return
        val nhan = (0 until ds.length()).map { i -> val g = ds.getJSONArray(i); "Ghim ${g.getString(0)} — ${g.getString(1)}" }
        AlertDialog.Builder(this).setTitle("Điểm ${p.optString("stt")} «${p.optString("ten")}» thực tế là ghim LiteMark nào?")
            .setItems(nhan.toTypedArray()) { _, i ->
                val lm = ds.getJSONArray(i).getString(0)
                Thread {
                    try {
                        val core = com.chaquo.python.Python.getInstance().getModule("camlink_core")
                        core.callAttr("lm_dat_ghim", ma, p.optString("stt"), lm, null)
                        p.put("lm_stt", lm); p.put("lm_chac", true)
                        runOnUiThread { Toast.makeText(this, "Đã chốt: điểm ${p.optString("stt")} = ghim LiteMark $lm. Kiểm tra lại để LiteMark nhận đúng điểm.", Toast.LENGTH_LONG).show(); moDiem(p) }
                    } catch (e: Exception) { runOnUiThread { Toast.makeText(this, "Lỗi: ${e.message?.take(100)}", Toast.LENGTH_LONG).show() } }
                }.start()
            }.setNegativeButton("Huỷ", null).show()
    }

    /** Cam lấy từ lịch sử mà live không lên → kiểm đầy đủ lại điểm đó ngay (một lần), cập nhật ô. */
    private fun xacMinhDiem(p: JSONObject, chuDong: Boolean = false) {
        val stt = p.optString("stt")
        if (!daXacMinh.add(stt) && !chuDong) return
        Toast.makeText(this, "Điểm ${soH(stt)}: đang kiểm tra sâu (ONVIF, cấu hình)…", Toast.LENGTH_SHORT).show()
        Thread {
            try {
                val core = com.chaquo.python.Python.getInstance().getModule("camlink_core")
                val moi = JSONObject(core.callAttr("tuxa_kiem_diem", ma, stt, null).toString())
                // Video là sự thật: cam vừa có hình trong 90 giây thì giữ "lên", không để kết quả quét (vd báo sai user/pass lúc cam bận) đè lên
                val cu = p.optJSONArray("cam") ?: JSONArray()
                val csMoi = moi.optJSONArray("cam") ?: JSONArray()
                for (i in 0 until csMoi.length()) {
                    val c = csMoi.getJSONObject(i)
                    val ccu = (0 until cu.length()).map { cu.getJSONObject(it) }.firstOrNull { it.optInt("http") == c.optInt("http") } ?: continue
                    if (c.optString("muc") != "xanh" && ccu.optString("live").isNotEmpty() && runOnUiThreadKq { boPhat.vuaCoHinh(ccu.optString("live")) })
                        csMoi.put(i, ccu.put("ghi_chu_quet", c.optString("nhan")))
                }
                val ds = kq.optJSONArray("diem")!!
                for (i in 0 until ds.length()) if (ds.getJSONObject(i).optString("stt") == stt) ds.put(i, moi)
                File(intent.getStringExtra("file")!!).writeText(kq.toString())
                runOnUiThread { if (dangMo == stt) moDiem(moi) }
            } catch (e: Exception) { runOnUiThread { Toast.makeText(this, "Kiểm lại điểm ${soH(stt)} lỗi: ${e.message?.take(80)}", Toast.LENGTH_LONG).show() } }
        }.start()
    }

    /** Lõi gọi .ghi(dòng) trong lúc chạy → đưa ra màn hình. */
    class NkHd(val nhan: (String) -> Unit) { fun ghi(s: String) { nhan(s) } }
    @Volatile private var dangHd = false

    /** Bản sao của điểm với một cam đã bỏ — để khung biến mất ngay lúc bấm, không chờ kiểm lại qua mạng. */
    private fun boCam(p: JSONObject, c: JSONObject): JSONObject {
        val q = JSONObject(p.toString())
        val cu = q.optJSONArray("cam") ?: return q
        val moi = JSONArray()
        for (i in 0 until cu.length()) if (cu.getJSONObject(i).optInt("http") != c.optInt("http")) moi.put(cu.getJSONObject(i))
        return q.put("cam", moi)
    }

    private fun hanhDong(p: JSONObject, c: JSONObject, id: String) {
        if (dangHd) return
        val core = com.chaquo.python.Python.getInstance().getModule("camlink_core")
        val stt = p.optString("stt")
        val tenHd = (c.optJSONArray("hanh_dong")?.let { a -> (0 until a.length()).map { a.getJSONObject(it) }.firstOrNull { it.optString("id") == id }?.optString("ten") })
            ?: when (id) { "xoa_khung" -> "Xóa khung cam này (hạ số cam của điểm)"; "them_lai_cam" -> "Thêm lại cam này (khôi phục)"; "khong_co_cam" -> "Thực tế KHÔNG có cam này"; else -> id }
        AlertDialog.Builder(this).setTitle("Xác nhận").setMessage("Điểm ${soHien(p)}, cam ${c.optInt("so")} (port ${c.optInt("http")}): $tenHd?\nApp sẽ ghi vào hồ sơ và kiểm lại điểm này.")
            .setPositiveButton("Đúng") { _, _ ->
                if (dangHd) return@setPositiveButton
                dangHd = true
                // 25/12 19:31 (anh Huan: bấm OK mà khung đứng nguyên): trước đây màn hình chỉ đổi SAU khi lõi kiểm lại điểm qua mạng xong, trong lúc đó không hiện gì.
                val xoa = id == "xoa_khung" || id == "khong_co_cam"
                if (xoa) moDiem(boCam(p, c))
                val dau = if (xoa) "🗑 Đã bỏ khung cam ${c.optInt("so")} của điểm ${soHien(p)}." else "Điểm ${soHien(p)}, cam ${c.optInt("so")}."
                val hop = AlertDialog.Builder(this).setTitle("Đang cập nhật…").setMessage("$dau\n⏳ Đang ghi hồ sơ…").setCancelable(false).show()
                val mayDoc = Regex("^[A-Z0-9_]{4,} ")      // dòng dành cho máy (RADA_BD …) không đưa ra cho người đọc
                val nk = NkHd { s -> if (!mayDoc.containsMatchIn(s)) runOnUiThread { if (hop.isShowing) hop.setMessage("$dau\n${s.take(200)}") } }
                Thread {
                    try {
                        val moi = JSONObject(core.callAttr("tuxa_hanh_dong", ma, stt, c.optInt("so"), c.optInt("http"), id, kq.toString(), nk).toString())
                        val ds = kq.optJSONArray("diem")!!
                        for (i in 0 until ds.length()) if (ds.getJSONObject(i).optString("stt") == stt) ds.put(i, moi)
                        File(intent.getStringExtra("file")!!).writeText(kq.toString())
                        val soCam = moi.optJSONArray("cam")?.length() ?: 0
                        runOnUiThread {
                            dangHd = false
                            try { hop.dismiss() } catch (_: Exception) {}
                            if (isFinishing || isDestroyed) return@runOnUiThread
                            if (dangMo == stt) moDiem(moi)      // người dùng đã về lưới / sang điểm khác thì không kéo họ lại
                            Toast.makeText(this, "✔ Đã cập nhật · đã kiểm lại điểm ${soHien(moi)} — nay $soCam cam · ${moi.optString("tong")}", Toast.LENGTH_LONG).show()
                        }
                    } catch (e: Exception) {
                        runOnUiThread {
                            dangHd = false
                            try { hop.dismiss() } catch (_: Exception) {}
                            if (isFinishing || isDestroyed) return@runOnUiThread
                            if (xoa && dangMo == stt) moDiem(p)      // lõi chưa ghi được → trả khung về như cũ
                            AlertDialog.Builder(this).setMessage("Lỗi: ${e.message}").setPositiveButton("Đóng", null).show()
                        }
                    }
                }.start()
            }.setNegativeButton("Huỷ", null).show()
    }

    override fun onBackPressed() { if (full != null) thoatFull() else if (dangMo != null) veLuoi() else super.onBackPressed() }
    override fun onPause() { dangMoMan = false; daRoiMan = true; ui.removeCallbacks(nhipDo); ui.removeCallbacks(dongHo); ui.removeCallbacks(aiTick); ui.removeCallbacks(aiNhanh); ui.removeCallbacks(nhipSua); boPhat.tamDung(); super.onPause() }
    override fun onResume() {
        TheoDoi.damBaoChay(this)
        super.onResume(); dangMoMan = true; boPhat.tiepTuc()
        ui.removeCallbacks(nhipDo); ui.post(nhipDo); ui.removeCallbacks(dongHo); ui.postDelayed(dongHo, 5_000)
        if (daRoiMan) { daRoiMan = false; val p = pMo; val f = oMo.entries.firstOrNull { it.value === full }?.key; if (p != null && dangMo != null) moDiem(p, f) }   // quay về sau bật/tắt cam AI → vẽ lại nhãn
    }
    override fun onDestroy() { ui.removeCallbacksAndMessages(null); aiLuong.shutdown(); boPhat.dungHet(); super.onDestroy() }
}
