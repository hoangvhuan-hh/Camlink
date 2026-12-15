package vn.vinalite.camlink

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView

/** Xem trực tiếp toàn màn hình — dùng CÙNG bộ phát libVLC với màn giám sát (ExoPlayer cũ không phát được cam Oryza). */
class XemLiveActivity : Activity() {
    private val boPhat by lazy { BoPhat(this) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        var url = intent.getStringExtra("url") ?: ""
        var tieu = intent.getStringExtra("tieu_de") ?: "Xem trực tiếp"
        // 2.14.0 — mở từ mã QR trong hồ sơ: camlink://xem?d=<base64url(JSON)>; khoá do camlink_hoso.ma_xem() ghi:
        // l = link video có sẵn tài khoản, da = tên dự án, t = tên cam. Chỉ nhận link rtsp. Không cần dự án, không cần thiết lập.
        val du = intent.data
        if (du != null && du.scheme == "camlink" && du.host == "xem") {
            url = ""
            try {
                val tho = du.getQueryParameter("d") ?: ""
                val co = android.util.Base64.URL_SAFE or android.util.Base64.NO_PADDING or android.util.Base64.NO_WRAP
                val j = org.json.JSONObject(String(android.util.Base64.decode(tho, co), Charsets.UTF_8))
                val l = j.optString("l")
                if (l.startsWith("rtsp://")) url = l
                val ten = listOf(j.optString("da"), j.optString("t")).filter { it.isNotEmpty() }.joinToString(" · ")
                if (ten.isNotEmpty()) tieu = ten
            } catch (_: Exception) { }
        }
        KinMan.bat(this)      // 2.31.0: kín màn hình như ở Giám sát
        val goc = FrameLayout(this)
        goc.setBackgroundColor(Color.BLACK)
        val tieuDe = TextView(this).apply { text = tieu; textSize = 14f; setTextColor(Color.WHITE) }
        val tt = TextView(this).apply { textSize = 12f; setTextColor(Color.parseColor("#9AA8B5")) }
        val khung = FrameLayout(this)
        goc.addView(khung, FrameLayout.LayoutParams(-1, -1))
        val m = (8 * resources.displayMetrics.density).toInt()
        goc.addView(KinMan.nut(this, "✕ Thoát") { finish() }, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.START).apply { setMargins(m, m, 0, 0) })
        goc.addView(LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(m, m / 2, m, m / 2); setBackgroundColor(Color.parseColor("#99000000")); addView(tieuDe); addView(tt) },
            FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM or Gravity.START).apply { setMargins(m, 0, m, m) })
        setContentView(goc)
        if (url.isEmpty()) { tt.text = "Mã này không có link xem trực tiếp. Hãy quét lại mã QR trong hồ sơ."; return }
        boPhat.kin(khung, true, 200)
        khung.post { boPhat.phat(khung, url, tt) }
    }

    override fun onPause() { boPhat.tamDung(); super.onPause() }
    override fun onResume() { boPhat.tiepTuc(); super.onResume() }
    override fun onDestroy() { boPhat.dungHet(); super.onDestroy() }
}
