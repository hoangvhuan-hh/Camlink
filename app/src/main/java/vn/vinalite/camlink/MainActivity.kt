package vn.vinalite.camlink

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.net.wifi.WifiManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.text.InputType
import android.widget.Button
import android.widget.EditText
import android.widget.Toast
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.core.content.FileProvider
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import kotlin.concurrent.thread

/**
 * CamLink 1.2 — 3 chế độ, app tự nhận và báo rõ trước khi làm:
 *  TẠI CHỖ  : GPS cách điểm ≤ 400 m + đang vào WiFi modem → cài đầy đủ.
 *  TỪ XA    : cách điểm > 1 km → chỉ KIỂM TRA qua tên miền (không thay đổi gì).
 *  CHƯA RÕ  : không có GPS / 400 m–1 km → hỏi xác nhận trước khi cài.
 */
class MainActivity : Activity() {
    private lateinit var core: PyObject
    private lateinit var log: TextView
    private lateinit var cuon: ScrollView
    private lateinit var tieuDe: TextView
    private lateinit var trangThai: TextView
    // 2.4 — giao diện đồ hoạ (tuỳ chọn): dựng song song, đổi qua lại, không đụng giao diện chữ
    private lateinit var gocChu: LinearLayout
    private lateinit var gocDH: LinearLayout
    private lateinit var dhTrangThai: TextView
    private lateinit var dhThe: LinearLayout
    private lateinit var dhTrang: android.widget.FrameLayout
    private lateinit var dhChu: ScrollView
    private lateinit var dhThem: ScrollView
    private lateinit var dhDuAn: LinearLayout
    private lateinit var dhCaiDat: ScrollView
    private lateinit var dhChamGS: android.view.View
    private lateinit var dhMoTaDuAn: TextView
    private val dhTab = mutableListOf<TextView>()
    private var doHoa = false
    private val maGiamSatDH = 42
    private var maGiamSatDangMo = ""
    private val maViTriTuDong = 14
    private var daXinViTri = false
    private val cacNut = mutableListOf<Button>()
    private val ui = Handler(Looper.getMainLooper())
    private val maFile = 11
    private val maViTri = 12
    private var viTriCuoi: Location? = null
    private var dangChay = ""
    @Volatile private var buocDang = ""          // bước lõi đang làm (dòng nhật ký mới nhất) — hiện trên thanh trạng thái theo thời gian thực
    @Volatile private var buocTu = 0L
    @Volatile private var tienDo = -1            // % của lượt cài tại chỗ (−1: không trong lượt cài) → thanh trạng thái hiện MỘT dòng + thanh %
    @Volatile private var soDoVuaMo = false      // lượt cài vừa mở màn kết quả → không bật thêm hộp thoại tóm tắt
    @Volatile private var matModemTu = 0L        // > 0: đang KHÔNG thấy modem từ thời điểm này
    @Volatile private var canhModemChay = false
    @Volatile private var gwCanh = ""

    private val XANH = "#1D7A46"
    private val DO = "#B42318"
    private val VANG = "#9A5B00"
    private val LAM = "#0F5D8C"
    private val XAM = "#5B6776"

    /** Python gọi nhatKy.ghi("...") để in nhật ký; dòng bước lớn đổi luôn thanh trạng thái. */
    inner class NhatKy {
        fun ghi(s: String) {
            if (s.startsWith("TIEN_DO ") && dangChay.startsWith("CÀI TẠI CHỖ")) {      // lõi báo % của lượt cài → chỉ vẽ lại thanh, không ghi nhật ký
                val p = s.removePrefix("TIEN_DO ").substringBefore("|").trim().toIntOrNull() ?: return
                ui.post { if (p > tienDo) tienDo = p; veTrangThaiChay() }
                return
            }
            ui.post {
                log.append(s + "\n")
                tvThuMau?.let { tv -> tv.append(s + "\n"); (tv.parent as? ScrollView)?.let { c -> c.post { c.fullScroll(ScrollView.FOCUS_DOWN) } } }
                cuon.post { cuon.fullScroll(ScrollView.FOCUS_DOWN) }
                val t = s.trim()
                val buoc = when {
                    t.startsWith("Quét mạng") -> "quét mạng tìm cam"
                    t.startsWith("-- Cam") -> t.removePrefix("-- ").substringBefore(":") + ": đặt port, IP, DDNS"
                    t.startsWith("-- Modem") -> "mở port trên modem"
                    t.startsWith("-- Kiểm tra") -> "kiểm tra tên miền"
                    t.startsWith("Gặp thiết bị") -> "lưu mẫu thiết bị lạ"
                    t.startsWith("Đang lấy toạ độ") -> "lấy toạ độ các điểm"
                    else -> null
                }
                if (dangChay.isNotEmpty()) {
                    val b = buoc ?: t.takeIf {
                        it.isNotEmpty() && !it.startsWith("===") && !it.startsWith("BẢNG") && !it.startsWith("Bảng") && !it.startsWith("Cam ") &&
                            !it.startsWith("cam") && !it.startsWith("Kiểm tra port") && !it.startsWith("Đã lưu") && !it.startsWith("Dự án:")
                    }?.trimStart('·', '✔', '⚠', '✖', ' ')?.take(90)
                    if (!b.isNullOrEmpty()) datBuoc(b)
                }
            }
        }
    }

    private val nhatKy = NhatKy()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Loi.khoiDong(this)
        core = Python.getInstance().getModule("camlink_core")
        dungGiaoDien()
        capNhatTieuDe()
        Loi.baoLoiCu(this)
        TheoDoi.damBaoChay(this)
        ngheWifi()
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    /** So "1.7.2" với "1.6.3" theo từng số: >0 nếu a mới hơn b. */
    private fun soSanhPhienBan(a: String, b: String): Int {
        val x = a.split(".").map { it.filter { c -> c.isDigit() }.toIntOrNull() ?: 0 }
        val y = b.split(".").map { it.filter { c -> c.isDigit() }.toIntOrNull() ?: 0 }
        for (i in 0 until maxOf(x.size, y.size)) {
            val d = (x.getOrNull(i) ?: 0) - (y.getOrNull(i) ?: 0)
            if (d != 0) return d
        }
        return 0
    }

    private fun nut(chu: String, chinh: Boolean = false, bam: () -> Unit): Button {
        val b = Button(this)
        b.text = chu
        b.isAllCaps = false
        b.textSize = if (chinh) 20f else 16f
        if (chinh) {
            b.setBackgroundColor(Color.parseColor(LAM))
            b.setTextColor(Color.WHITE)
            b.setPadding(dp(8), dp(18), dp(8), dp(18))
        }
        b.setOnClickListener { bam() }
        cacNut.add(b)
        return b
    }

    private fun dungGiaoDien() {
        val goc = LinearLayout(this)
        goc.orientation = LinearLayout.VERTICAL
        goc.setPadding(dp(16), dp(20), dp(16), dp(12))

        val ten = TextView(this)
        ten.text = "CamLink " + packageManager.getPackageInfo(packageName, 0).versionName + " · lõi " + core.callAttr("phien_ban_loi").toString()
        ten.textSize = 26f
        ten.setTypeface(null, Typeface.BOLD)
        goc.addView(ten)

        val doi = TextView(this)      // 2.4: lối sang giao diện đồ hoạ — giao diện chữ này giữ nguyên
        doi.text = "🎨 Đổi sang giao diện đồ hoạ ›"
        doi.textSize = 14f
        doi.setTextColor(Color.parseColor(LAM))
        doi.setPadding(0, dp(4), 0, dp(4))
        doi.setOnClickListener { datGiaoDien(true) }
        goc.addView(doi)

        tieuDe = TextView(this)
        tieuDe.textSize = 14f
        tieuDe.setPadding(0, dp(2), 0, dp(8))
        goc.addView(tieuDe)

        trangThai = TextView(this)
        trangThai.textSize = 16f
        trangThai.setTypeface(null, Typeface.BOLD)
        trangThai.setTextColor(Color.WHITE)
        trangThai.setPadding(dp(12), dp(10), dp(12), dp(10))
        val lpTt = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        lpTt.bottomMargin = dp(10)
        goc.addView(trangThai, lpTt)
        datTrangThai("Chưa chạy", XAM)

        goc.addView(nut("CHẠY CÀI ĐIỂM NÀY", chinh = true) { batDauChay() })
        goc.addView(nut("📘 Hướng dẫn sử dụng") { startActivity(Intent(this, HuongDanActivity::class.java)) })
        goc.addView(nut("⬆ Cập nhật (lõi vài trăm KB; APK chỉ khi cần)") { capNhat() })
        goc.addView(nut("Kiểm tra từ xa cả dự án (xem lỗi + sửa từ xa)") { if (sanSang()) startActivity(Intent(this, TuXaActivity::class.java)) })
        goc.addView(nut("Chọn điểm bằng tay") { chonDiem(chiKiemTra = false) })
        goc.addView(nut("Xem sơ đồ + ảnh lần chạy gần nhất") { moSoDoGanNhat() })
        goc.addView(nut("Gửi kết quả (Zalo, Gmail…)") { guiKetQua() })
        goc.addView(nut("Thêm / cập nhật dự án (file Excel)") { moFile() })
        goc.addView(nut("User / pass cam và modem") { hopCaiDat() })
        goc.addView(nut("Thu mẫu thiết bị") { thuMau() })
        goc.addView(nut("🔐 Quản trị & khôi phục (mật khẩu, thợ, khách)") { startActivity(Intent(this, QuanTriActivity::class.java)) })

        cuon = ScrollView(this)
        log = TextView(this)
        log.typeface = Typeface.MONOSPACE
        log.textSize = 12f
        log.setTextColor(Color.parseColor("#CFE3F1"))
        log.setBackgroundColor(Color.parseColor("#0E1720"))
        log.setPadding(dp(10), dp(10), dp(10), dp(10))
        log.setTextIsSelectable(true)
        cuon.addView(log)
        val lp = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
        lp.topMargin = dp(10)
        goc.addView(cuon, lp)
        gocChu = goc
        dungDoHoa()
        datGiaoDien(getSharedPreferences("camlink", MODE_PRIVATE).getBoolean("do_hoa", true), luu = false)
        xuLyLink(intent)
        nhanLenhCai(intent)
    }

    private fun datTrangThai(chu: String, mau: String) {
        trangThai.text = chu
        trangThai.setBackgroundColor(Color.parseColor(mau))
        if (::dhTrangThai.isInitialized) {
            dhTrangThai.text = chu
            dhTrangThai.background = bo(mau, 14)
            dhTrangThai.visibility = if (chu == "Chưa chạy") android.view.View.GONE else android.view.View.VISIBLE
        }
    }

    private fun capNhatTieuDe() {
        val coFile = core.callAttr("co_du_lieu").toBoolean()
        val coPass = core.callAttr("co_cai_dat").toBoolean()
        tieuDe.text = when {
            !coFile -> "Bước 1: bấm \"Thêm / cập nhật dự án (file Excel)\"."
            !coPass -> "Bước 2: bấm \"User / pass cam và modem\" (nhập một lần)."
            else -> "Sẵn sàng · ${core.callAttr("so_du_an").toInt()} dự án. Tới điểm: vào WiFi modem rồi bấm CHẠY."
        }
        lamMoiTrangChu()
    }

    private fun khoaNut(khoa: Boolean) = ui.post { cacNut.forEach { it.isEnabled = !khoa } }

    /** Chạy việc nặng ở luồng nền; xong thì hiện HỘP KẾT QUẢ rõ ràng (đạt / chưa / lỗi). */
    /** Ghi bước đang làm rồi vẽ lại thanh trạng thái (gọi trên luồng giao diện). */
    private fun datBuoc(b: String) { buocDang = b; buocTu = System.currentTimeMillis(); veTrangThaiChay() }

    /** Thanh trạng thái THỜI GIAN THỰC: bước đang làm + số giây; mất modem thì đỏ ngay. */
    private fun veTrangThaiChay() {
        if (dangChay.isEmpty()) return
        val now = System.currentTimeMillis()
        if (matModemTu > 0) {
            datTrangThai("⛔ $dangChay\nKHÔNG THẤY MODEM $gwCanh (${(now - matModemTu) / 1000} giây) — modem đang khởi động lại hoặc rớt / sai WiFi. Đang chờ modem lên lại…", DO)
            return
        }
        if (tienDo >= 0) {      // lượt cài tại chỗ: MỘT dòng + thanh % (Huan chốt 25/11 — không liệt kê bước)
            val p = tienDo.coerceIn(0, 100)
            val o = p / 10
            datTrangThai("⏳ HỆ THỐNG ĐANG TỰ CÀI CAM · $p%\n" + "▰".repeat(o) + "▱".repeat(10 - o) + "\n" + dangChay.removePrefix("CÀI TẠI CHỖ · "), LAM)
            return
        }
        val giay = (now - buocTu) / 1000
        datTrangThai("⏳ $dangChay\nĐang: " + (if (buocDang.isEmpty()) "bắt đầu…" else buocDang) + (if (giay >= 3) " · $giay giây" else ""), LAM)
    }

    private val nhipTrangThai = object : Runnable {
        override fun run() { if (dangChay.isNotEmpty()) { veTrangThaiChay(); ui.postDelayed(this, 1000) } }
    }

    /** Modem còn trả lời không (nối thử cổng 80 / 443 / 53; bị từ chối cũng tính là còn sống). */
    private fun modemSong(gw: String): Boolean {
        for (p in intArrayOf(80, 443, 53)) {
            try {
                java.net.Socket().use { it.connect(java.net.InetSocketAddress(gw, p), 1500) }
                return true
            } catch (e: java.net.ConnectException) {
                if ((e.message ?: "").contains("REFUSED", ignoreCase = true)) return true
            } catch (e: Exception) { }
        }
        return false
    }

    /** Trước khi cài: modem chưa trả lời (vừa khởi động lại / sai WiFi) → báo đỏ, chờ tối đa [giay] giây, lên lại thì tự chạy tiếp. */
    private fun choModem(gw: String, giay: Int): Boolean {
        val het = System.currentTimeMillis() + giay * 1000L
        while (true) {
            if (modemSong(gw)) {
                if (matModemTu > 0) { matModemTu = 0; nhatKy.ghi("✔ Modem $gw đã trả lời — bắt đầu cài.") }
                return true
            }
            if (System.currentTimeMillis() >= het) { matModemTu = 0; return false }
            if (matModemTu == 0L) {
                matModemTu = System.currentTimeMillis()
                nhatKy.ghi("⚠ Không thấy modem $gw — modem đang khởi động lại, hoặc điện thoại chưa vào đúng WiFi modem. Chờ tối đa $giay giây…")
            }
            Thread.sleep(2000)
        }
    }

    /** Trong lúc cài: 5 giây kiểm modem một lần. Mất → thanh trạng thái đỏ; quá 2 phút → báo lõi dừng các bước chờ. */
    private fun batCanhModem(gw: String) {
        canhModemChay = true
        thread {
            var daBaoLoi = false
            while (canhModemChay) {
                try { Thread.sleep(5000) } catch (e: InterruptedException) { break }
                if (!canhModemChay) break
                val song = modemSong(gw) || modemSong(gw)
                val now = System.currentTimeMillis()
                if (!song) {
                    if (matModemTu == 0L) {
                        matModemTu = now
                        nhatKy.ghi("⚠ Mất kết nối modem $gw lúc " + java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.US).format(java.util.Date()) + " (đang: $buocDang)")
                    } else if (!daBaoLoi && now - matModemTu > 120_000) {
                        daBaoLoi = true
                        try { core.callAttr("bao_mat_modem") } catch (e: Exception) { }
                        nhatKy.ghi("✖ Mất kết nối modem quá 2 phút — dừng các bước đang chờ. Vào lại WiFi modem rồi cài lại điểm này.")
                    }
                } else if (matModemTu > 0) {
                    val mat = (now - matModemTu) / 1000
                    matModemTu = 0
                    nhatKy.ghi("✔ Modem đã lên lại sau $mat giây")
                }
            }
        }
    }

    private fun chayNen(viec: String, coTomTat: Boolean, lam: () -> List<String>?) {
        dangChay = viec
        tienDo = if (viec.startsWith("CÀI TẠI CHỖ")) 2 else -1
        soDoVuaMo = false
        buocDang = ""; buocTu = System.currentTimeMillis(); matModemTu = 0
        datTrangThai("⏳ $viec\nĐang bắt đầu…", LAM)
        ui.removeCallbacks(nhipTrangThai)
        ui.postDelayed(nhipTrangThai, 1000)
        khoaNut(true)
        thread {
            var kq: List<String>? = null
            try {
                kq = lam()
            } catch (e: Exception) {
                kq = listOf("LOI", "Lỗi: " + (e.message ?: e.toString()))
                nhatKy.ghi("✖ " + kq[1])
            } finally {
                khoaNut(false)
                val ketQua = kq
                ui.post {
                    dangChay = ""
                    tienDo = -1
                    capNhatTieuDe()
                    if (coTomTat && ketQua != null) hienKetQua(viec, ketQua)
                    else datTrangThai("✔ Xong: $viec", XANH)
                    ui.postDelayed({ Thread { xetGuiMau() }.start() }, 1200)      // 2.19.2: lượt vừa xong có mẫu chờ → hỏi (lần đầu) hoặc gửi (đã đồng ý)
                }
            }
        }
    }

    // 2.19.2 — mẫu cấu hình chỉ gửi khi người dùng ĐÃ đồng ý. Chưa từng hỏi mà có mẫu chờ → hỏi đúng một lần; đã đồng ý → gửi nền.
    private var dangHoiGuiMau = false
    private fun xetGuiMau() {      // gọi từ luồng nền
        try {
            val r = org.json.JSONObject(core.callAttr("gui_mau_cho", nhatKy).toString())
            if (r.optBoolean("can_hoi")) ui.post { hoiGuiMau() }
        } catch (_: Exception) { }
    }
    private fun hoiGuiMau() {
        if (dangHoiGuiMau || isFinishing) return
        dangHoiGuiMau = true
        val chon = { co: Boolean ->
            dangHoiGuiMau = false
            Thread { try { core.callAttr("dat_mau_dong_y", co); if (co) core.callAttr("gui_mau_cho", nhatKy) } catch (_: Exception) {} }.start()
            Toast.makeText(this, if (co) "Đã bật gửi mẫu cấu hình về CamLink" else "Không gửi mẫu — mẫu vẫn nằm trên máy", Toast.LENGTH_LONG).show()
        }
        AlertDialog.Builder(this).setTitle("Gửi mẫu cấu hình về CamLink?")
            .setMessage("Thiết bị này app chưa xử lý được. Gửi mẫu cấu hình (đã che mật khẩu) về CamLink để được hỗ trợ?")
            .setCancelable(false)
            .setPositiveButton("Đồng ý") { _, _ -> chon(true) }
            .setNegativeButton("Không gửi") { _, _ -> chon(false) }
            .setNeutralButton("Xem gửi những gì") { _, _ ->
                dangHoiGuiMau = false
                AlertDialog.Builder(this).setTitle("Gửi những gì").setMessage(try { core.callAttr("mau_gui_gi").toString() } catch (e: Exception) { "" })
                    .setCancelable(false).setPositiveButton("Quay lại") { _, _ -> hoiGuiMau() }.show()
            }.show()
    }
    private fun caiDatGuiMau() {      // công tắc trong "Dự án & cài đặt": xem đang bật hay tắt và đổi lại
        val dang = try { core.callAttr("mau_dong_y").toString() } catch (e: Exception) { "" }
        val tt = when (dang) { "co" -> "ĐANG BẬT"; "khong" -> "ĐANG TẮT"; else -> "CHƯA CHỌN (chưa gửi gì)" }
        AlertDialog.Builder(this).setTitle("Gửi mẫu cấu hình về CamLink — $tt")
            .setMessage(try { core.callAttr("mau_gui_gi").toString() } catch (e: Exception) { "" })
            .setPositiveButton("Bật gửi") { _, _ -> Thread { try { core.callAttr("dat_mau_dong_y", true); core.callAttr("gui_mau_cho", nhatKy) } catch (_: Exception) {} }.start() }
            .setNegativeButton("Tắt gửi") { _, _ -> Thread { try { core.callAttr("dat_mau_dong_y", false) } catch (_: Exception) {} }.start() }
            .setNeutralButton("Đóng", null).show()
    }
    private fun hienKetQua(viec: String, kq: List<String>) {
        val (nhan, mau) = when (kq[0]) {
            "DAT" -> Pair("✔ ĐẠT", XANH)
            "CHUA" -> Pair("⚠ CHƯA XONG HẾT", VANG)
            else -> Pair("✖ LỖI", DO)
        }
        if (viec.startsWith("CÀI TẠI CHỖ") && soDoVuaMo) {      // màn kết quả đã mở và nói đủ (xong → xem cam; chưa → đã cài / chưa cài + lý do)
            soDoVuaMo = false
            datTrangThai(if (kq[0] == "DAT") "✔ ĐÃ CÀI XONG — ${viec.removePrefix("CÀI TẠI CHỖ · ")}" else "⚠ CHƯA XONG — ${viec.removePrefix("CÀI TẠI CHỖ · ")}", if (kq[0] == "DAT") XANH else VANG)
            return
        }
        datTrangThai("$nhan — $viec", mau)
        val b = AlertDialog.Builder(this)
            .setTitle("$nhan\n$viec")
            .setMessage(kq[1])
            .setPositiveButton("Gửi kết quả") { _, _ -> guiKetQua() }
            .setNegativeButton("Đóng", null)
        val dc = diemCuoi
        if (kq[0] != "DAT" && dc != null && viec.startsWith("CÀI TẠI CHỖ"))      // điểm này user/pass thực tế khác mặc định → nhập riêng rồi cài lại
            b.setNeutralButton("User/pass riêng điểm này") { _, _ -> hopUserPass(dc.first, dc.second) { caiLai(dc.first, dc.second) } }
        b.show()
    }

    // ---------------- Nhập file khảo sát ----------------
    private fun moFile() {
        nhatKy.ghi("Chọn file khảo sát Excel của dự án (mỗi file = 1 dự án; nhập lại file cùng tên = cập nhật).")
        val i = Intent(Intent.ACTION_OPEN_DOCUMENT)
        i.addCategory(Intent.CATEGORY_OPENABLE)
        i.type = "*/*"
        startActivityForResult(i, maFile)
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == maGiamSatDH) {      // từ màn trực tiếp bấm "Kiểm tra sâu" / "Chi tiết, sửa" → sang màn Kiểm tra từ xa
            if (resultCode == RESULT_OK && data != null && !ban() && sanSang()) {
                val i = Intent(this, TuXaActivity::class.java).putExtra("ma", maGiamSatDangMo)
                data.getStringExtra("stt")?.let { i.putExtra("toi_diem", it) }      // "Chi tiết / sửa" ở một điểm → nhảy thẳng tới thẻ điểm đó
                startActivity(i)
            }
            return
        }
        val uri: Uri = data?.data ?: return
        if (requestCode == maZip && resultCode == RESULT_OK) { napZip(uri); return }
        if (requestCode == maFileDdns && resultCode == RESULT_OK) { napDdns(uri); return }
        if (requestCode != maFile || resultCode != RESULT_OK) return
        var tenFile = "khao_sat.xlsx"
        contentResolver.query(uri, null, null, null, null)?.use { c ->
            val cot = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (cot >= 0 && c.moveToFirst()) tenFile = c.getString(cot) ?: tenFile
        }
        val dich = File(cacheDir, "khao_sat.xlsx")
        contentResolver.openInputStream(uri)?.use { vao -> dich.outputStream().use { vao.copyTo(it) } }
        log.text = ""
        chayNen("Nhập dự án từ $tenFile", coTomTat = false) {
            val kq = core.callAttr("nhap_excel", dich.absolutePath, tenFile, nhatKy).toString()
            nhatKy.ghi("✔ Đã lưu dự án: $kq")
            null
        }
    }

    // ---------------- User / pass ----------------
    private fun hopCaiDat() = hopUserPass(null, null)

    /** Một hộp duy nhất cho user/pass cam, modem và WiFi modem.
     *  ma == null: MẶC ĐỊNH cả hệ thống. Có ma/stt: nhập RIÊNG cho điểm đó — được ưu tiên, mặc định giữ nguyên. */
    private fun hopUserPass(ma: String?, stt: String?, loi: String = "", nhap: List<String>? = null, xong: (() -> Unit)? = null) {
        val rieng = ma != null && stt != null
        val cu = nhap ?: try {
            (if (rieng) core.callAttr("lay_rieng", ma, stt) else core.callAttr("lay_tat_ca_mac_dinh")).asList().map { it.toString() }
        } catch (_: Exception) { core.callAttr("lay_cai_dat").asList().map { it.toString() } + listOf("", "") }
        val hop = LinearLayout(this)
        hop.orientation = LinearLayout.VERTICAL
        hop.setPadding(dp(20), dp(8), dp(20), 0)
        val nhan = listOf("User cam", "Pass cam", "User modem", "Pass modem", "Tên WiFi", "Pass WiFi")
        val o = nhan.mapIndexed { i, n ->
            val dong = LinearLayout(this)
            dong.orientation = LinearLayout.HORIZONTAL
            dong.gravity = android.view.Gravity.CENTER_VERTICAL
            val tieuDeO = TextView(this)
            tieuDeO.text = "$n:"
            tieuDeO.textSize = 15f
            tieuDeO.setTypeface(null, Typeface.BOLD)
            tieuDeO.setTextColor(Color.parseColor("#0F5D8C"))
            dong.addView(tieuDeO, LinearLayout.LayoutParams(dp(112), LinearLayout.LayoutParams.WRAP_CONTENT))
            val e = EditText(this)
            e.hint = if (i == 4) "WiFi của modem" else "Nhập $n"
            e.setText(cu.getOrElse(i) { "" })
            e.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            dong.addView(e, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            hop.addView(dong)
            e
        }
        val tenDiem = if (rieng) core.callAttr("ten_diem", ma, stt).toString() else ""
        val b = AlertDialog.Builder(this)
            .setTitle(if (rieng) "Riêng cho điểm: $tenDiem" else "Mặc định cho cả hệ thống")
            .setMessage(if (loi.isNotEmpty()) "⚠ $loi"
                else if (rieng) "Chỉ áp dụng cho điểm này và được ưu tiên khi cài. Mặc định của cả hệ thống giữ nguyên."
                else "Nhập một lần, dùng cho mọi điểm. Điểm nào thực tế khác thì tới nơi app sẽ hỏi nhập riêng cho điểm đó.")
            .setView(hop)
            .setPositiveButton(if (rieng) "Lưu cho điểm này" else "Lưu") { _, _ ->
                val v = o.map { it.text.toString() }
                val kq = try {
                    (if (rieng) core.callAttr("luu_rieng", ma, stt, v[0], v[1], v[2], v[3], v[4], v[5])
                    else core.callAttr("luu_tat_ca_mac_dinh", v[0], v[1], v[2], v[3], v[4], v[5])).toString()
                } catch (e: Exception) { e.message ?: "Không lưu được" }
                if (kq.isNotEmpty()) { hopUserPass(ma, stt, kq, v, xong); return@setPositiveButton }
                nhatKy.ghi(if (rieng) "✔ Đã lưu user/pass RIÊNG cho $tenDiem (mặc định giữ nguyên)." else "✔ Đã lưu user/pass mặc định.")
                daXinWifi.clear()
                capNhatTieuDe()
                if (xong != null) { xong() } else { if (!rieng) xetTuDong() }
            }
            .setNegativeButton("Huỷ", null)
        if (rieng && cu.getOrElse(6) { "" } == "1") b.setNeutralButton("Về mặc định") { _, _ ->
            core.callAttr("xoa_rieng", ma, stt)
            nhatKy.ghi("Điểm $tenDiem trở về dùng user/pass mặc định.")
            capNhatTieuDe()
        }
        b.show()
    }

    // ---------------- Chạy ----------------
    private fun sanSang(): Boolean {
        if (!core.callAttr("co_du_lieu").toBoolean()) { hoiFileCauHinh(); return false }
        if (!core.callAttr("co_cai_dat").toBoolean()) { hopCaiDat(); return false }
        return true
    }

    /** Chưa có dự án nào = app chưa biết điểm nào, tên miền DDNS nào → nói rõ rồi mới mở chọn file (không mở mù). */
    private fun hoiFileCauHinh() {
        AlertDialog.Builder(this)
            .setTitle("Chưa có file cấu hình dự án")
            .setMessage("App cài theo file cấu hình: danh sách điểm, số cam và TÊN MIỀN DDNS của từng điểm. Máy này chưa có dự án nào nên chưa cài được.\n\n" +
                "• Có file Excel khảo sát (cột Domain, User, PW): chọn file.\n" +
                "• Dự án tạo bên LiteMark: nhận dự án về, tên miền nạp sau hoặc nhập tại cột.")
            .setPositiveButton("Chọn file Excel") { _, _ -> moFile() }
            .setNeutralButton("Nhận từ LiteMark") { _, _ -> startActivity(Intent(this, TuXaActivity::class.java)) }
            .setNegativeButton("Đóng", null)
            .show()
    }

    // ================================================================= 2.5: TỰ CÀI khi vào WiFi modem của điểm
    // Điện thoại vừa vào một WiFi (hoặc vừa mở app khi đang ở WiFi đó) → lấy GPS → dò điểm trong file.
    // Đủ chắc (≤150 m, đúng 1 điểm, có tên miền, chưa cài) thì đếm ngược 8 giây rồi TỰ CÀI, không cần bấm "Cài điểm này".
    // Không chắc thì đứng yên, chỉ ghi một dòng lý do — nút bấm tay vẫn còn nguyên.
    private val daXetTuDong = mutableSetOf<String>()      // mỗi WiFi (theo IP modem + IP máy) chỉ xét một lần mỗi lượt mở app
    private var dangXetTuDong = false
    private var hopTuDong: AlertDialog? = null
    private var dangHien = false

    private fun batTuDong() = getSharedPreferences("camlink", MODE_PRIVATE).getBoolean("tu_dong", true)

    private fun ngheWifi() {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val yc = android.net.NetworkRequest.Builder().addTransportType(NetworkCapabilities.TRANSPORT_WIFI).build()
        runCatching {
            cm.registerNetworkCallback(yc, object : ConnectivityManager.NetworkCallback() {
                override fun onLinkPropertiesChanged(network: android.net.Network, lp: android.net.LinkProperties) {
                    ui.postDelayed({ xetTuDong() }, 1500)      // chờ DHCP cấp IP xong
                }
            })
        }
    }

    private var mangRieng: android.net.Network? = null      // WiFi modem app tự vào (chỉ app dùng, điện thoại vẫn giữ 4G)
    private var cbRieng: ConnectivityManager.NetworkCallback? = null
    private val daXinWifi = mutableSetOf<String>()
    private var choWifiTay: String? = null      // đã báo "Vui lòng kết nối WiFi": ghi IP modem lúc báo ("" nếu chưa ở WiFi nào) để nhận ra khi thợ vào WiFi khác

    private fun wifiChung(): Pair<String, String> = try {
        val w = core.callAttr("lay_wifi").asList().map { it.toString() }
        Pair(w[0], w[1])
    } catch (_: Exception) { Pair("", "") }

    @Suppress("DEPRECATION")
    private fun ssidDangVao(): String {
        val wm = applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        return runCatching { wm.connectionInfo?.ssid?.trim('"') ?: "" }.getOrDefault("")
    }

    private fun thaWifiRieng() {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        cbRieng?.let { runCatching { cm.unregisterNetworkCallback(it) } }
        cbRieng = null
        mangRieng = null
    }

    /** WiFi dùng cho điểm: phần nhập riêng của điểm được ưu tiên, không có thì lấy mặc định. */
    private fun wifiDiem(ma: String, stt: String): Pair<String, String> = try {
        val r = core.callAttr("lay_rieng", ma, stt).asList().map { it.toString() }
        Pair(r[4], r[5])
    } catch (_: Exception) { wifiChung() }

    private fun xetTuDong() {
        if (!dangHien || !batTuDong() || dangChay.isNotEmpty() || dangXetTuDong || hopTuDong != null || cbRieng != null) return
        if (!coQuyenViTri()) return
        if (!core.callAttr("co_du_lieu").toBoolean()) return
        val (may, gw) = mangWifi()
        val coWifi = may.isNotEmpty() && gw.isNotEmpty()
        if (!coWifi && wifiChung().first.isEmpty()) return      // không ở WiFi nào và chưa nhập WiFi mặc định → chờ thợ vào WiFi
        dangXetTuDong = true
        layViTri { vt ->
            dangXetTuDong = false
            if (vt == null) return@layViTri
            viTriCuoi = vt
            val r = try { org.json.JSONObject(core.callAttr("tu_dong_xet", vt.latitude, vt.longitude).toString()) } catch (_: Exception) { return@layViTri }
            val ma = r.optString("ma"); val stt = r.optString("stt")
            if (ma.isEmpty() || dangChay.isNotEmpty() || !dangHien) return@layViTri
            val diem = "$ma|$stt"
            if (r.optString("tu_chon").isNotEmpty())      // 2.15.1: điểm chưa có tên miền → app tự lấy tên miền gần nhất theo GPS (trùng chắc)
                nhatKy.ghi("✔ Tự chọn tên miền ${r.optString("tu_chon")} cho ${r.optString("ten")} — «${r.optString("tu_chon_ten")}» cách chỗ đứng ${r.optInt("tu_chon_kc")} m")
            if (!r.optBoolean("ok")) {
                val daCai = r.optString("da_cai")
                if (daCai.isNotEmpty()) {      // tới điểm đã cài: báo đã cài + tự mở hình các cam, không cài lại
                    if (!daXetTuDong.add("da-cai|$diem")) return@layViTri
                    val ten = core.callAttr("ten_diem", ma, stt).toString()
                    log.text = ""
                    nhatKy.ghi("✔ $ten — ĐÃ CÀI lúc $daCai. Đang lấy hình các cam qua tên miền…")
                    chayNen("ĐÃ CÀI $daCai · $ten — đang lấy hình", coTomTat = false) { bangChung(ma, stt, thuLai = false); null }
                    return@layViTri
                }
                if (r.optInt("m", 9999) <= 400 && daXetTuDong.add("ly-do|$diem"))
                    datTrangThai("Tới gần điểm nhưng chưa tự cài: ${r.optString("ly_do")}", XAM)
                return@layViTri
            }
            val ten = core.callAttr("ten_diem", ma, stt).toString()
            val (tenWifi, _) = wifiDiem(ma, stt)
            val vuaVaoTay = choWifiTay != null && coWifi && gw != choWifiTay      // thợ vừa tự vào WiFi sau khi app báo
            val dungWifi = coWifi && (tenWifi.isEmpty() || vuaVaoTay ||
                try { core.callAttr("wifi_khop", ssidDangVao(), tenWifi).toBoolean() } catch (_: Exception) { false })
            when {
                dungWifi -> {
                    if (vuaVaoTay) choWifiTay = null
                    if (daXetTuDong.add("$gw|$may|$diem")) demNguocCai(ma, stt, ten, r.optInt("m"), gw)
                }
                tenWifi.isNotEmpty() && android.os.Build.VERSION.SDK_INT >= 29 -> {
                    if (daXinWifi.add(diem)) vaoWifiRoiCai(ma, stt, ten, r.optInt("m"))      // mỗi điểm tự thử MỘT lần; thử lại chỉ khi người dùng nhập lại
                }
                else -> if (daXetTuDong.add("can-wifi|$diem")) datTrangThai("⚠ Vui lòng kết nối WiFi\n$ten — chưa cài", VANG)
            }
        }
    }

    /** Tự vào WiFi modem (tên + mật khẩu dùng chung đã lưu) rồi cài. Kết nối này chỉ app dùng; cài xong tự nhả. */
    private fun vaoWifiRoiCai(ma: String, stt: String, ten: String, m: Int) {
        if (android.os.Build.VERSION.SDK_INT < 29) return
        val (tenWifi, mk) = wifiDiem(ma, stt)
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val b = android.net.wifi.WifiNetworkSpecifier.Builder()
        if (tenWifi.endsWith("*")) b.setSsidPattern(android.os.PatternMatcher(tenWifi.dropLast(1), android.os.PatternMatcher.PATTERN_PREFIX))
        else b.setSsid(tenWifi)
        if (mk.isNotEmpty()) b.setWpa2Passphrase(mk)
        val yc = android.net.NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .setNetworkSpecifier(b.build()).build()
        datTrangThai("📶 Đang vào WiFi modem «$tenWifi»\n$ten", LAM)
        nhatKy.ghi("Tới $ten → tự vào WiFi modem «$tenWifi» (thử 30 giây)…")
        val cb = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: android.net.Network) {
                ui.postDelayed({
                    if (cbRieng !== this) return@postDelayed
                    mangRieng = network
                    val (_, gw) = mangWifi()
                    nhatKy.ghi("✔ Đã vào WiFi modem $gw")
                    demNguocCai(ma, stt, ten, m, gw)
                }, 1500)
            }
            override fun onUnavailable() {
                ui.post {
                    if (cbRieng !== this) return@post
                    thaWifiRieng()
                    baoWifiKhac(ma, stt, ten, m, tenWifi)
                }
            }
            override fun onLost(network: android.net.Network) {
                ui.post { if (mangRieng == network && dangChay.isEmpty()) thaWifiRieng() }
            }
        }
        cbRieng = cb
        try { cm.requestNetwork(yc, cb, 30_000) } catch (e: Exception) {
            thaWifiRieng()
            baoWifiKhac(ma, stt, ten, m, tenWifi)
        }
    }

    /** Thử WiFi 30 giây không vào được → DỪNG (không tự thử lại), cảnh báo, để người dùng nhập lại riêng cho điểm hoặc tự vào WiFi. */
    private fun baoWifiKhac(ma: String, stt: String, ten: String, m: Int, tenWifi: String) {
        choWifiTay = mangWifi().second
        datTrangThai("⚠ Vui lòng kết nối WiFi\n$ten — chưa cài", VANG)
        nhatKy.ghi("⚠ Sau 30 giây không vào được WiFi «$tenWifi» ở $ten (khác tên hoặc khác mật khẩu). Đã dừng, chờ người dùng.")
        AlertDialog.Builder(this)
            .setTitle("Vui lòng kết nối WiFi")
            .setMessage("$ten\n\nApp không vào được WiFi «$tenWifi» sau 30 giây — điểm này WiFi khác tên hoặc khác mật khẩu.\n\n• Nhập lại WiFi cho riêng điểm này: app vào WiFi đó và cài tiếp. Mặc định của cả hệ thống giữ nguyên.\n• Hoặc tự kết nối WiFi modem bằng tay rồi quay lại app, app tự cài tiếp.")
            .setPositiveButton("Nhập lại cho điểm này") { _, _ ->
                hopUserPass(ma, stt) { choWifiTay = null; vaoWifiRoiCai(ma, stt, ten, m) }
            }
            .setNeutralButton("Mở cài đặt WiFi") { _, _ -> runCatching { startActivity(Intent(android.provider.Settings.ACTION_WIFI_SETTINGS)) } }
            .setNegativeButton("Đóng", null)
            .show()
    }

    /** Cài lại điểm sau khi người dùng nhập user/pass riêng: chưa ở WiFi thì app tự vào WiFi của điểm trước. */
    private fun caiLai(ma: String, stt: String) {
        if (ban()) return      // 2.18.2: một lúc một lượt cài
        val ten = core.callAttr("ten_diem", ma, stt).toString()
        if (mangWifi().first.isEmpty() && wifiDiem(ma, stt).first.isNotEmpty() && android.os.Build.VERSION.SDK_INT >= 29 && cbRieng == null)
            vaoWifiRoiCai(ma, stt, ten, -1)
        else chayDiem(ma, stt, ten)
    }

    private fun demNguocCai(ma: String, stt: String, ten: String, m: Int, gw: String) {
        var con = 8
        val hop = AlertDialog.Builder(this)
            .setTitle("Tự cài sau $con giây")
            .setMessage("$ten\n" + (if (m >= 0) "Cách điểm $m m · " else "") + "WiFi modem $gw\n\nApp tự tìm cam, đặt port, IP, DDNS và mở port modem theo file dự án.")
            .setPositiveButton("Cài ngay", null)
            .setNegativeButton("Huỷ", null)
            .setCancelable(false)
            .create()
        hopTuDong = hop
        val chay = { if (hopTuDong === hop) { hopTuDong = null; hop.dismiss(); nhatKy.ghi("Tự cài: $ten (GPS cách $m m, WiFi $gw)"); chayDiem(ma, stt, ten, "tự cài theo GPS" + (if (m >= 0) " (cách $m m)" else "")) } }
        val dem = object : Runnable {
            override fun run() {
                if (hopTuDong !== hop) return
                con -= 1
                if (con <= 0) chay() else { hop.setTitle("Tự cài sau $con giây"); ui.postDelayed(this, 1000) }
            }
        }
        hop.setOnShowListener {
            hop.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener { chay() }
            hop.getButton(AlertDialog.BUTTON_NEGATIVE).setOnClickListener {
                hopTuDong = null; hop.dismiss(); thaWifiRieng(); datTrangThai("Đã huỷ tự cài — bấm Cài điểm này khi cần", XAM)
            }
        }
        hop.show()
        ui.postDelayed(dem, 1000)
    }

    private fun coQuyenViTri() =
        checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED

    private fun batDauChay() {
        if (!sanSang()) return
        if (!coQuyenViTri()) {
            requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION), maViTri)
            return
        }
        log.text = ""
        datTrangThai("⏳ Đang lấy vị trí GPS…", LAM)
        nhatKy.ghi("Đang lấy vị trí GPS ...")
        layViTri { vt ->
            viTriCuoi = vt
            if (vt == null) {
                datTrangThai("Không lấy được GPS — chọn điểm", VANG)
                nhatKy.ghi("Không lấy được GPS — chọn điểm bằng tay.")
                chonDiem(chiKiemTra = false)
                return@layViTri
            }
            val gan = core.callAttr("diem_gan", vt.latitude, vt.longitude)
            if (gan == null || gan.toString() == "None") {
                nhatKy.ghi("Dự án không có toạ độ — chọn điểm bằng tay.")
                chonDiem(chiKiemTra = false)
                return@layViTri
            }
            val g = gan.asList()
            val ma = g[0].toString()
            val stt = g[1].toString()
            val m = g[4].toInt()
            val sat = g[5].toBoolean()
            when {
                m > 1000 -> {
                    datTrangThai("📍 TỪ XA — cách điểm gần nhất ${m / 1000} km", VANG)
                    nhatKy.ghi("Đang cách điểm gần nhất ${m / 1000} km → không cài được, chỉ kiểm tra từ xa.")
                    AlertDialog.Builder(this)
                        .setTitle("Bạn đang ở XA điểm lắp")
                        .setMessage("Điểm gần nhất: ${core.callAttr("ten_diem", ma, stt)}\ncách ${m / 1000} km.\n\n" +
                            "Ở xa thì app KHÔNG cài được (chỉ cài được khi đứng tại điểm và vào WiFi modem của điểm).\n\n" +
                            "Có thể KIỂM TRA TỪ XA: xem tên miền và từng camera có xem được từ Internet không. Không thay đổi gì.")
                        .setPositiveButton("Kiểm tra từ xa") { _, _ -> chonDiem(chiKiemTra = true) }
                        .setNegativeButton("Đóng", null)
                        .show()
                }
                m > 400 || sat -> xacNhanCai(ma, stt, m, if (sat) "Có điểm khác ở sát bên — kiểm tra đúng điểm." else "Cách hơi xa (${m} m).")
                else -> xacNhanCai(ma, stt, m, null)
            }
        }
    }

    /** Link từ LiteMark: camlink://nhan?ct=<id>&ten=<tên> → mở màn Kiểm tra từ xa và nhận dự án. */
    private fun xuLyLink(i: Intent?) {
        val u = i?.data ?: return
        if (u.scheme != "camlink" || u.host != "nhan") return
        val ct = u.getQueryParameter("ct") ?: return
        startActivity(Intent(this, TuXaActivity::class.java).putExtra("nhan_ct", ct).putExtra("nhan_ten", u.getQueryParameter("ten") ?: ""))
    }

    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); xuLyLink(intent); nhanLenhCai(intent) }

    /** 2.33.3: màn Giám sát bấm "Cài điểm này" ở chỗ đang đứng → vào thẳng bước xác nhận cài của đúng điểm đó. */
    private fun nhanLenhCai(i: Intent?) {
        val ma = i?.getStringExtra("cai_ma") ?: return
        val stt = i.getStringExtra("cai_stt") ?: return
        i.removeExtra("cai_ma")
        ui.post {
            if (isFinishing || ban() || !sanSang()) return@post
            val m = i.getIntExtra("cai_m", -1)
            xacNhanCai(ma, stt, m, if (m > 150) "Đang cách điểm $m m. Kiểm tra đúng điểm." else null)
        }
    }

    /** Điểm (dự án nhận từ LiteMark) chưa có tên miền → chọn tên miền TẠI CỘT trước khi cài. */
    private val soatLuc = HashMap<String, Long>()
    /** 2.32.2: tra DNS xem tên miền nào trong danh sách chờ thật ra đã có điểm chạy, rồi mới hiện. Chạy nền, chờ tối đa 6 giây; 2 phút mới tra lại. */
    private fun soatTenMien(ma: String, xong: () -> Unit) {
        if (System.currentTimeMillis() - (soatLuc[ma] ?: 0L) < 120_000) { xong(); return }
        datTrangThai("⏳ Đang kiểm tên miền nào đã dùng…", LAM)
        var da = false
        val tiep = { if (!da) { da = true; if (!isFinishing) xong() } }
        thread {
            try { core.callAttr("soat_ten_mien", ma); soatLuc[ma] = System.currentTimeMillis() } catch (_: Exception) {}
            ui.post { tiep() }
        }
        ui.postDelayed({ tiep() }, 6_000)
    }

    private fun xacNhanCai(ma: String, stt: String, m: Int, canhBao: String?) {
        val coTen = try { core.callAttr("ten_mien_diem", ma, stt).toString().isNotEmpty() } catch (_: Exception) { true }
        if (coTen) xacNhanCaiBuoc(ma, stt, m, canhBao) else soatTenMien(ma) { xacNhanCaiBuoc(ma, stt, m, canhBao) }
    }

    private fun xacNhanCaiBuoc(ma: String, stt: String, m: Int, canhBao: String?) {
        val chung = try { core.callAttr("chung_cua", ma, stt).toString() } catch (_: Exception) { "" }
        if (chung.isNotEmpty()) {      // ghim dùng chung modem điểm khác: không cài riêng, không đòi tên miền
            AlertDialog.Builder(this).setTitle("Ghim dùng chung modem").setMessage(chung).setPositiveButton("Đã hiểu", null).show()
            return
        }
        val can = try { core.callAttr("can_chon_ten_mien", ma, stt).toBoolean() } catch (_: Exception) { false }
        val thieu = try { core.callAttr("ten_mien_diem", ma, stt).toString().isEmpty() } catch (_: Exception) { false }
        if (!can && !thieu) { xacNhanCaiThat(ma, stt, m, canhBao); return }
        val ten = core.callAttr("ten_diem", ma, stt).toString()
        if (!can) { hopChuaCoTenMien(ma, stt, m, canhBao, false, ten); return }
        // 2.15.1 (Huan 04/12): đi NGƯỢC — GPS chỗ đứng so với toạ độ từng tên miền; trùng chắc thì TỰ LẤY, không chắc thì chỉ ≤ 3 tên miền trong 100 m
        val vt = viTriCuoi
        val uv = try { org.json.JSONObject(core.callAttr("ung_vien_gps", ma, stt, vt?.latitude, vt?.longitude).toString()) } catch (_: Exception) { org.json.JSONObject() }
        val ds = uv.optJSONArray("ds") ?: org.json.JSONArray()
        val tuLay = uv.optInt("tu_lay", -1)
        if (tuLay >= 0) {
            val d0 = ds.getJSONObject(0)
            core.callAttr("gan_ten_mien", ma, stt, tuLay)
            nhatKy.ghi("✔ Tự chọn tên miền ${d0.optString("domain")} cho $ten — «${d0.optString("ten")}» cách chỗ đứng ${d0.optInt("kc")} m")
            xacNhanCaiThat(ma, stt, m, listOfNotNull(canhBao, "App tự chọn tên miền ${d0.optString("domain")} («${d0.optString("ten")}», cách ${d0.optInt("kc")} m). Sai thì bấm Việc khác… → Đổi tên miền.").joinToString("\n⚠ "))
            return
        }
        if (ds.length() == 0) { hopChuaCoTenMien(ma, stt, m, canhBao, true, ten, if (uv.optInt("co_toa_do") == 0) "Các tên miền còn trống chưa có toạ độ (file chỉ có tên chỗ, chưa tra được bản đồ)." else ""); return }
        diaChiGan(vt) { o ->
            val nhan = (0 until ds.length()).map { i ->
                val d = ds.getJSONObject(i)
                "${d.optString("domain")}\n   «${d.optString("ten")}» · cách ${d.optInt("kc")} m" + (if (d.optString("nguon") == "ten_cho") " (theo tên chỗ trên bản đồ)" else "")
            }
            AlertDialog.Builder(this).setTitle("Chọn tên miền cho: $ten" + (if (o.isNotEmpty()) "\nAnh đang ở gần: $o" else ""))
                .setItems(nhan.toTypedArray()) { _, i ->
                    val d = ds.getJSONObject(i)
                    core.callAttr("gan_ten_mien", ma, stt, d.optInt("i"))
                    nhatKy.ghi("Đã chốt tên miền ${d.optString("domain")} cho $ten (cách chỗ đứng ${d.optInt("kc")} m)")
                    xacNhanCaiThat(ma, stt, m, canhBao)
                }
                .setNeutralButton("Cách khác…") { _, _ -> hopChuaCoTenMien(ma, stt, m, canhBao, true, ten) }
                .setNegativeButton("Huỷ", null).show()
        }
    }

    /** Địa chỉ gần chỗ đứng (tra ngược GPS trên bản đồ của điện thoại) — chạy nền, không có mạng thì trả rỗng. */
    private fun diaChiGan(vt: Location?, xong: (String) -> Unit) {
        if (vt == null || !android.location.Geocoder.isPresent()) { xong(""); return }
        thread {
            val o = try {
                @Suppress("DEPRECATION")
                android.location.Geocoder(this, java.util.Locale("vi", "VN")).getFromLocation(vt.latitude, vt.longitude, 1)?.firstOrNull()?.getAddressLine(0) ?: ""
            } catch (_: Exception) { "" }
            ui.post { xong(o) }
        }
    }

    /** Không có tên miền nào gần (hoặc dự án chưa có kho tên miền): các cách khác để có tên miền. */
    private fun hopChuaCoTenMien(ma: String, stt: String, m: Int, canhBao: String?, can: Boolean, ten: String, lyDo: String = "") {
        val khung = LinearLayout(this)
        khung.orientation = LinearLayout.VERTICAL
        khung.setPadding(dp(20), dp(8), dp(20), dp(4))
        val loiNhan = TextView(this)
        loiNhan.textSize = 15f
        loiNhan.text = "$ten\n\n" + (if (lyDo.isNotEmpty()) lyDo else if (can) "Không có tên miền chưa dùng nào trong 150 m quanh chỗ anh đứng." else "Dự án chưa có tên miền của bên cấp.") +
            " Không có tên miền thì app không đặt được DDNS lên cam và không kiểm tra từ xa được điểm này.\n\nChọn một cách:"
        khung.addView(loiNhan)
        var hop: AlertDialog? = null
        fun lua(chu: String, bam: () -> Unit) {
            val b = Button(this)
            b.text = chu
            b.isAllCaps = false
            b.setOnClickListener { hop?.dismiss(); bam() }
            khung.addView(b, lpDoc(tren = 8))
        }
        if (can) lua("📚 Xem tất cả tên miền của dự án — chọn / chuyển cho điểm này") { tatCaTenMien(ma, stt, m, canhBao) }
        lua("📋 Dán từ tin nhắn (Zalo…) — nhanh nhất") { danTenMien(ma, stt, m, canhBao) }
        lua("📄 Nạp file tên miền (Excel)") { choDdns = arrayOf(ma, stt, m.toString(), canhBao ?: ""); moFileDdns() }
        lua("⌨ Nhập tay tên miền cho điểm này") { nhapTenMien(ma, stt, m, canhBao, ten) }
        lua("Cài không DDNS") {
            xacNhanCaiThat(ma, stt, m, listOfNotNull(canhBao, "Điểm chưa có tên miền: chỉ đặt port, IP cam và mở port modem. DDNS bỏ trống — có tên miền thì chạy lại điểm này.").joinToString("\n⚠ "))
        }
        hop = AlertDialog.Builder(this).setTitle("Điểm này chưa có tên miền DDNS").setView(khung).setNegativeButton("Huỷ", null).show()
    }

    /** Đổi tên miền của điểm: chỉ liệt kê tên miền CHƯA dùng (gần ghim nhất trước); tên miền cũ được trả về kho. */
    private fun doiTenMien(ma: String, stt: String, m: Int, canhBao: String?) = soatTenMien(ma) { doiTenMienBuoc(ma, stt, m, canhBao) }

    private fun doiTenMienBuoc(ma: String, stt: String, m: Int, canhBao: String?) {
        val ten = core.callAttr("ten_diem", ma, stt).toString()
        val ds = try { org.json.JSONArray(core.callAttr("ung_vien_ten_mien", ma, stt).toString()) } catch (e: Exception) { org.json.JSONArray() }
        val nhan = ArrayList<String>()
        for (i in 0 until ds.length()) {
            val d = ds.getJSONObject(i)
            val kc = d.optInt("kc", -1)
            nhan.add(d.optString("domain") + (if (kc >= 0) "  ·  cách ghim $kc m" else ""))
        }
        val soTm = nhan.size
        nhan.add("📋 Dán từ tin nhắn (thêm tên miền mới)")
        nhan.add("⌨ Nhập tay tên miền")
        nhan.add("📚 Xem tất cả tên miền (kể cả đang dùng ở điểm khác)")
        AlertDialog.Builder(this)
            .setTitle(if (soTm == 0) "Không có tên miền chưa dùng trong 150 m" else "Chọn tên miền: chưa dùng, trong 150 m")
            .setItems(nhan.toTypedArray()) { _, i ->
                when {
                    i < soTm -> {
                        val d = ds.getJSONObject(i)
                        try {
                            core.callAttr("gan_ten_mien", ma, stt, d.optInt("i"))
                            nhatKy.ghi("Đã đổi tên miền của $ten sang ${d.optString("domain")}")
                        } catch (e: Exception) {
                            android.widget.Toast.makeText(this, "Không đổi được: " + (e.message ?: ""), android.widget.Toast.LENGTH_LONG).show()
                        }
                        xacNhanCaiThat(ma, stt, m, canhBao)
                    }
                    i == soTm -> danTenMien(ma, stt, m, canhBao)
                    i == soTm + 1 -> nhapTenMien(ma, stt, m, canhBao, ten)
                    else -> tatCaTenMien(ma, stt, m, canhBao)
                }
            }
            .setNegativeButton("Quay lại") { _, _ -> xacNhanCaiThat(ma, stt, m, canhBao) }.show()
    }

    /** MỌI tên miền của dự án, ghi rõ đang ở điểm nào. Chọn tên miền trống → gán ngay; chọn tên miền đang ở điểm khác → hỏi rồi chuyển.
     *  Chọn xong đi thẳng tới hộp xác nhận cài (không quay vòng lại hộp "chưa có tên miền"). */
    private fun tatCaTenMien(ma: String, stt: String, m: Int, canhBao: String?) {
        val ds = try { org.json.JSONArray(core.callAttr("tat_ca_ten_mien", ma, stt).toString()) } catch (e: Exception) { org.json.JSONArray() }
        if (ds.length() == 0) {
            AlertDialog.Builder(this).setTitle("Dự án chưa có tên miền nào").setMessage("Dán tin nhắn hoặc nạp file tên miền trước.")
                .setPositiveButton("Quay lại") { _, _ -> xacNhanCai(ma, stt, m, canhBao) }.show()
            return
        }
        // 25/12 21:47: mọi chữ đưa ra dùng SỐ GHIM + tên điểm (soD), không in số nội bộ — anh Huan đang ở ghim 43 mà hộp ghi "điểm 42".
        fun soD(k: String): String = try { core.callAttr("ten_diem", ma, k).toString().substringAfter("] ").substringBefore(" (") } catch (_: Exception) { "điểm này" }
        val day = soD(stt)
        val nhan = (0 until ds.length()).map { i ->
            val d = ds.getJSONObject(i)
            val giu = d.optString("giu")
            d.optString("domain") + "\n   " + when {
                giu.isEmpty() && d.optString("chay_ip").isNotEmpty() -> "🟢 đang chạy (IP ${d.optString("chay_ip")}) · chưa gắn cho điểm nào trong app"
                giu.isEmpty() -> "✅ chưa dùng"
                giu == stt -> "● đang là tên miền của điểm này"
                else -> "⛔ đang ở ${soD(giu)}" + (if (d.optBoolean("da_cai")) " — điểm đó ĐÃ CÀI" else " — điểm đó chưa cài")
            }
        }
        val chot = { i: Int ->
            try {
                val dom = core.callAttr("chuyen_ten_mien", ma, stt, ds.getJSONObject(i).optInt("i")).toString()
                nhatKy.ghi("Đã chọn tên miền $dom cho $day")
            } catch (e: Exception) {
                android.widget.Toast.makeText(this, "Không gán được: " + (e.message ?: ""), android.widget.Toast.LENGTH_LONG).show()
            }
            capNhatTieuDe()
        }
        AlertDialog.Builder(this).setTitle("Tất cả tên miền của dự án — chọn cho $day")
            .setItems(nhan.toTypedArray()) { _, i ->
                val d = ds.getJSONObject(i)
                val giu = d.optString("giu")
                if (giu.isEmpty() && d.optString("chay_ip").isNotEmpty()) AlertDialog.Builder(this).setTitle("Tên miền đang chạy, chưa gắn điểm nào")
                    .setMessage("${d.optString("domain")} đang trỏ về IP ${d.optString("chay_ip")} và chưa gắn cho điểm nào trong app — thường là cam của chính điểm này đã cài tay.\n\nGắn cho $day?")
                    .setPositiveButton("Gắn, chỉ lấy hình") { _, _ -> chot(i); ganRoiLayHinh(ma, stt, day) }
                    .setNeutralButton("Gắn rồi cài lại") { _, _ -> chot(i); xacNhanCaiThat(ma, stt, m, canhBao) }
                    .setNegativeButton("Chọn cái khác") { _, _ -> tatCaTenMien(ma, stt, m, canhBao) }.show()
                else if (giu.isEmpty() || giu == stt) { chot(i); xacNhanCaiThat(ma, stt, m, canhBao) }
                else AlertDialog.Builder(this).setTitle("Tên miền đang ở ${soD(giu)}")
                    .setMessage("${d.optString("domain")} đang gán cho ${soD(giu)}" + (if (d.optBoolean("da_cai")) " và điểm đó ĐÃ CÀI cam với tên miền này" else "") +
                        ".\n\nChuyển sang $day thì ${soD(giu)} thành \"chưa có tên miền\" trong app (cam ở đó không bị đổi gì).\n\nChỉ chuyển khi chắc tên miền này thuộc $day.")
                    .setPositiveButton("Chuyển sang $day") { _, _ -> chot(i); xacNhanCaiThat(ma, stt, m, canhBao) }
                    .setNegativeButton("Không") { _, _ -> tatCaTenMien(ma, stt, m, canhBao) }.show()
            }
            .setNegativeButton("Quay lại") { _, _ -> xacNhanCai(ma, stt, m, canhBao) }.show()
    }

    /** Sau lượt cài: cam (cài tay / cài trước) đang dùng tên miền khác tên miền app lưu cho điểm → người dùng chọn, app không tự ghi đè. */
    private fun hoiTenMienLech(ma: String, stt: String, ten: String, lech: String) {
        val j = try { org.json.JSONObject(lech) } catch (e: Exception) { return }
        val cam = j.optString("cam")
        val app = j.optString("app")
        val hop = AlertDialog.Builder(this).setTitle("Cam đang dùng tên miền khác")
            .setMessage("$ten\n\nTrên cam:  $cam\nTrong app: " + (if (app.isEmpty()) "(chưa có)" else app) +
                "\n\nApp CHƯA đổi gì trên cam. Chọn tên miền đúng cho điểm này:")
            .setPositiveButton("Lấy theo cam") { _, _ ->
                val loi = try { core.callAttr("nhan_ten_mien_cam", ma, stt).toString() } catch (e: Exception) { e.message ?: "lỗi" }
                if (loi.isEmpty()) {
                    nhatKy.ghi("Đã lấy tên miền $cam (đang có trên cam) cho $ten")
                    android.widget.Toast.makeText(this, "Điểm này dùng $cam. Bấm Kiểm tra từ xa để xem lại.", android.widget.Toast.LENGTH_LONG).show()
                    capNhatTieuDe()
                } else AlertDialog.Builder(this).setTitle("Chưa lấy được").setMessage(loi).setPositiveButton("Đóng", null).show()
            }
            .setNeutralButton("Để sau", null)
        if (app.isNotEmpty()) hop.setNegativeButton("Ghi tên miền app lên cam") { _, _ ->
            try { core.callAttr("dat_ghi_de_ddns") } catch (e: Exception) { }
            chayDiem(ma, stt, ten, "bấm Ghi tên miền app lên cam")
        }
        hop.show()
    }

    /** Không có file: dán nguyên tin nhắn bên cấp gửi (tên miền / user / pass, bao nhiêu điểm cũng được) → vào kho tên miền của dự án. */
    private fun danTenMien(ma: String, stt: String, m: Int, canhBao: String?, loi: String = "", cu: String? = null) {
        val o = EditText(this)
        o.hint = "ten-diem.ddns.net\nuser\npass\n(dán được nhiều điểm một lần)"
        o.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
        o.minLines = 6
        o.gravity = android.view.Gravity.TOP
        val dem = try {      // có sẵn tin nhắn vừa copy thì điền luôn, khỏi bấm dán
            val cb = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
            cb.primaryClip?.getItemAt(0)?.coerceToText(this)?.toString() ?: ""
        } catch (e: Exception) { "" }
        o.setText(cu ?: (if (Regex("[a-z0-9-]+\\.[a-z]{2,}", RegexOption.IGNORE_CASE).containsMatchIn(dem)) dem else ""))
        val khung = LinearLayout(this)
        khung.orientation = LinearLayout.VERTICAL
        khung.setPadding(dp(20), dp(8), dp(20), 0)
        khung.addView(o)
        AlertDialog.Builder(this)
            .setTitle("Dán tin nhắn tên miền")
            .setMessage(if (loi.isEmpty()) "Copy nguyên tin nhắn bên cấp gửi rồi dán vào đây. Mỗi điểm: tên miền, dòng dưới là user, dòng dưới nữa là pass; có thêm dòng toạ độ / link bản đồ thì app tự ghép đúng điểm.\nChỉ có ẢNH CHỤP: mở ảnh, dùng chức năng trích chữ của máy (hoặc Google Lens) để sao chép chữ rồi dán vào đây." else "⚠ $loi")
            .setView(khung)
            .setPositiveButton("Đưa vào dự án") { _, _ ->
                val vb = o.text.toString()
                val kq = try { org.json.JSONObject(core.callAttr("dan_ten_mien", ma, vb).toString()) }
                         catch (e: Exception) { org.json.JSONObject().put("loi", "Lỗi: " + (e.message ?: e.toString())) }
                val l = kq.optString("loi")
                if (l.isNotEmpty()) { danTenMien(ma, stt, m, canhBao, l, vb); return@setPositiveButton }
                val thieu = kq.optJSONArray("thieu_pass")?.length() ?: 0
                val bao = "Đã thêm ${kq.optInt("them")} tên miền vào dự án" + (if (kq.optInt("trung") > 0) " · ${kq.optInt("trung")} tên miền đã có sẵn" else "") +
                    (if (thieu > 0) " · ⚠ $thieu tên miền thiếu user/pass" else "") +
                    (if (kq.optInt("tu_gan") > 0) " · tự ghép ${kq.optInt("tu_gan")} điểm theo toạ độ (sẽ hỏi xác nhận lúc cài)" else "")
                nhatKy.ghi(bao + " (dán từ tin nhắn)")
                android.widget.Toast.makeText(this, bao, android.widget.Toast.LENGTH_LONG).show()
                capNhatTieuDe()
                val iMoi = kq.optInt("i_moi", -1)
                val chuaCo = try { core.callAttr("ten_mien_diem", ma, stt).toString().isEmpty() } catch (_: Exception) { false }
                if (iMoi >= 0 && (chuaCo || kq.optInt("them") > 0)) {      // dán đúng một tên miền: đã lưu vào danh sách, gán luôn cho điểm này
                    try { core.callAttr("gan_ten_mien", ma, stt, iMoi) } catch (e: Exception) { nhatKy.ghi("⚠ " + (e.message ?: "")) }
                    daLuuTenMien(ma, stt, m, canhBao)
                } else if (kq.optInt("them") == 0) {      // toàn tên miền đã có sẵn → không quay vòng về hộp cũ: mở danh sách để chọn / chuyển
                    android.widget.Toast.makeText(this, "Các tên miền vừa dán đã có sẵn trong dự án. Chọn trong danh sách.", android.widget.Toast.LENGTH_LONG).show()
                    tatCaTenMien(ma, stt, m, canhBao)
                } else xacNhanCai(ma, stt, m, canhBao)      // quay lại đúng bước chọn tên miền cho điểm đang cài
            }
            .setNegativeButton("Quay lại") { _, _ -> xacNhanCai(ma, stt, m, canhBao) }
            .show()
    }

    private var choDdns: Array<String>? = null      // điểm đang chờ nạp file tên miền: mã, stt, mét, cảnh báo
    private val maFileDdns = 13

    private fun moFileDdns() {
        val i = Intent(Intent.ACTION_OPEN_DOCUMENT)
        i.addCategory(Intent.CATEGORY_OPENABLE)
        i.type = "*/*"
        startActivityForResult(i, maFileDdns)
    }

    /** Nạp file tên miền của bên cấp ngay tại cột, ghép theo toạ độ rồi quay lại đúng bước chọn tên miền cho điểm đang cài. */
    /** 2.15.1 — file tên miền chỉ có tên chỗ (không toạ độ): tra từng tên chỗ trên bản đồ của điện thoại (dữ liệu Google, miễn phí)
     *  để có toạ độ ước tính, lưu sẵn → ra hiện trường chỉ đo khoảng cách GPS, không cần mạng. Gọi trong luồng nền. */
    private fun traBanDo(ma: String) {
        if (!android.location.Geocoder.isPresent()) { nhatKy.ghi("⚠ Điện thoại không có dịch vụ bản đồ — chưa tra được toạ độ theo tên chỗ."); return }
        val can = try { org.json.JSONObject(core.callAttr("can_tra_ban_do", ma).toString()) } catch (_: Exception) { return }
        val ds = can.optJSONArray("ds") ?: return
        if (ds.length() == 0) return
        var kh = can.optJSONArray("khung")
        val vt = viTriCuoi
        if ((kh == null || kh.length() != 4) && vt != null)
            kh = org.json.JSONArray(listOf(vt.latitude - 0.1, vt.longitude - 0.1, vt.latitude + 0.1, vt.longitude + 0.1))
        val gc = android.location.Geocoder(this, java.util.Locale("vi", "VN"))
        val kq = org.json.JSONArray()
        ui.post { datTrangThai("⏳ Đang tra bản đồ ${ds.length()} tên chỗ…", LAM) }
        for (i in 0 until ds.length()) {
            val x = ds.getJSONObject(i)
            try {
                @Suppress("DEPRECATION")
                val r = if (kh != null && kh.length() == 4) gc.getFromLocationName(x.optString("ten"), 1, kh.getDouble(0), kh.getDouble(1), kh.getDouble(2), kh.getDouble(3))
                        else gc.getFromLocationName(x.optString("ten"), 1)
                val a = r?.firstOrNull()
                if (a != null) kq.put(org.json.JSONObject().put("i", x.optInt("i")).put("lat", a.latitude).put("lng", a.longitude).put("dia_chi", a.getAddressLine(0) ?: ""))
            } catch (_: Exception) { }
        }
        val bc = try { org.json.JSONObject(core.callAttr("luu_toa_do_uoc", ma, kq.toString()).toString()) } catch (_: Exception) { return }
        val dg = bc.optJSONObject("danh_gia")
        nhatKy.ghi("✔ Tra bản đồ theo tên chỗ: ra toạ độ ${bc.optInt("tra_duoc")}/${bc.optInt("tong")} tên miền" +
            (if (dg != null && dg.optInt("mau") > 0) " · so với ghim: ${dg.optInt("duoi_100m")}/${dg.optInt("mau")} lệch dưới 100 m" +
                (if (dg.has("tin_cay") && !dg.isNull("tin_cay") && !dg.optBoolean("tin_cay")) " → độ lệch lớn, app chỉ đề xuất, không tự chọn theo tên chỗ" else "") else ""))
    }

    private fun napDdns(uri: Uri) {
        val cho = choDdns ?: return
        choDdns = null
        val dich = File(cacheDir, "ddns.xlsx")
        contentResolver.openInputStream(uri)?.use { vao -> dich.outputStream().use { vao.copyTo(it) } }
        datTrangThai("⏳ Đang ghép tên miền vào các điểm…", LAM)
        thread {
            try {
                val bc = org.json.JSONObject(core.callAttr("lm_nap_ddns", cho[0], dich.absolutePath, nhatKy).toString())
                traBanDo(cho[0])
                ui.post {
                    datTrangThai("✔ Đã nạp ${bc.optInt("tong_dong")} tên miền · tự ghép ${bc.optInt("tu_gan")} điểm", XANH)
                    if (cho[1].isEmpty()) {      // nạp từ trang Dự án (không gắn với điểm nào): báo kết quả ghép rồi vẽ lại danh sách
                        val th = bc.optJSONArray("diem_thieu")
                        AlertDialog.Builder(this).setTitle("Đã nạp file tên miền")
                            .setMessage("File có ${bc.optInt("tong_dong")} tên miền · dự án ${bc.optInt("tong_diem")} điểm\n✔ Tự ghép chắc theo toạ độ: ${bc.optInt("tu_gan")} điểm" +
                                (if (th != null && th.length() > 0) "\n→ ${th.length()} điểm còn lại chọn tên miền tại cột lúc cài" else ""))
                            .setPositiveButton("OK", null).show()
                        capNhatTieuDe()
                    } else xacNhanCai(cho[0], cho[1], cho[2].toInt(), cho[3].ifEmpty { null })
                }
            } catch (e: Exception) {
                val loi = e.message?.substringAfterLast("Error: ")?.take(200) ?: e.toString()
                ui.post {
                    datTrangThai("✖ File tên miền không đọc được", DO)
                    nhatKy.ghi("✖ File tên miền: $loi")
                    AlertDialog.Builder(this).setTitle("File tên miền không đọc được").setMessage(loi)
                        .setPositiveButton("Chọn lại") { _, _ -> if (cho[1].isEmpty()) { choDdns = cho; moFileDdns() } else xacNhanCai(cho[0], cho[1], cho[2].toInt(), cho[3].ifEmpty { null }) }
                        .setNegativeButton("Đóng", null).show()
                }
            }
        }
    }

    /** Nhập tay tên miền (và tài khoản DDNS nếu có) cho điểm đang đứng. */
    private fun nhapTenMien(ma: String, stt: String, m: Int, canhBao: String?, ten: String, loi: String = "", cu: List<String> = listOf("", "", "")) {
        val hop = LinearLayout(this)
        hop.orientation = LinearLayout.VERTICAL
        hop.setPadding(dp(20), dp(8), dp(20), 0)
        val goiY = listOf("Tên miền, vd: congtrinh-01.ddns.net", "User DDNS (bỏ trống nếu không có)", "Pass DDNS (bỏ trống nếu không có)")
        val o = goiY.mapIndexed { i, g ->
            val e = EditText(this)
            e.hint = g
            e.setText(cu[i])
            e.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            hop.addView(e)
            e
        }
        AlertDialog.Builder(this)
            .setTitle("Tên miền cho: $ten")
            .setMessage(if (loi.isEmpty()) "Nhập đúng tên miền bên cấp giao cho điểm này." else "⚠ $loi")
            .setView(hop)
            .setPositiveButton("Lưu vào danh sách") { _, _ ->
                val v = o.map { it.text.toString().trim() }
                val kq = core.callAttr("dat_ten_mien_tay", ma, stt, v[0], v[1], v[2]).toString()
                if (kq.isNotEmpty()) { nhapTenMien(ma, stt, m, canhBao, ten, kq, v); return@setPositiveButton }
                nhatKy.ghi("Đã lưu tên miền ${v[0].lowercase()} vào danh sách, gán cho $ten (nhập tay)")
                daLuuTenMien(ma, stt, m, canhBao)
            }
            .setNegativeButton("Quay lại") { _, _ -> xacNhanCai(ma, stt, m, canhBao) }
            .show()
    }

    /** 2.32.2 (anh Huan 16/12): LƯU trước, cài sau. Tên miền + user/pass đã nằm trong danh sách dự án; cài hỏng thì lần sau khỏi nhập lại. */
    private fun daLuuTenMien(ma: String, stt: String, m: Int, canhBao: String?) {
        val dom = try { core.callAttr("ten_mien_diem", ma, stt).toString() } catch (_: Exception) { "" }
        capNhatTieuDe()
        AlertDialog.Builder(this).setTitle("✔ Đã lưu vào danh sách")
            .setMessage("$dom\ncho ${core.callAttr("ten_diem", ma, stt)}\n\nCài bây giờ hay để sau đều được, lần sau không phải nhập lại.")
            .setPositiveButton("Cài điểm này") { _, _ -> xacNhanCaiThat(ma, stt, m, canhBao) }
            .setNegativeButton("Để sau", null).show()
    }

    /** Bảng kiểm tra trước khi cài: chế độ, điểm, mạng WiFi, việc sẽ làm. */
    private fun xacNhanCaiThat(ma: String, stt: String, m: Int, canhBao: String?) {
        val (may, gw) = mangWifi()
        val ten = core.callAttr("ten_diem", ma, stt).toString()
        val viTri = when {
            m >= 0 -> "Cách điểm: $m m"
            else -> "Vị trí: không rõ (không có GPS)"
        }
        val mang = if (may.isEmpty()) "WiFi: CHƯA VÀO WiFi nào" else "WiFi: máy $may · modem $gw"
        val tenMien = try { core.callAttr("ten_mien_diem", ma, stt).toString() } catch (_: Exception) { "?" }
        val noiDung = StringBuilder()
            .append("CHẾ ĐỘ: CÀI TẠI CHỖ\n").append(ten).append("\n").append(viTri).append("\n").append(mang).append("\n")
            .append(if (tenMien.isEmpty()) "Tên miền: CHƯA CÓ — cài không DDNS" else if (tenMien == "?") "" else "TÊN MIỀN SẼ DÙNG: $tenMien").append("\n")
            .append(try {
                val tm = org.json.JSONObject(core.callAttr("thong_tin_ten_mien", ma, stt).toString())
                (if (tm.optString("nguon").isEmpty() || tenMien.isEmpty()) "" else "   ↳ " + tm.optString("nguon") + "\n") +
                    (if (tm.optInt("con_trong") > 0) "   ↳ kho còn ${tm.optInt("con_trong")} tên miền chưa dùng — sai điểm thì bấm \"Việc khác…\" → Đổi tên miền\n" else "")
            } catch (e: Exception) { "" })
            .append(try {
                val tt = org.json.JSONObject(core.callAttr("thong_tin_cai", ma, stt).toString())
                (if (tenMien.isEmpty() || tenMien == "?") "" else "Tài khoản DDNS: " + (if (tt.optString("u_ddns").isEmpty()) "file KHÔNG có user/pass cho tên miền này" else tt.optString("u_ddns") + " (theo file)") + "\n") +
                    "Cam: ${tt.optString("cam_user")} · Modem: ${tt.optString("modem_user")}" + (if (tt.optBoolean("modem_mac_dinh")) " (mặc định)" else "") + "\n"
            } catch (_: Exception) { "" }).append("\n")
            .append(if (tenMien.isEmpty()) "App sẽ: tìm cam trong mạng này → đặt port, IP (cam nào đã đúng thì giữ nguyên) → mở port trên modem. DDNS bỏ trống.\n"
                    else "App sẽ: tìm cam trong mạng này → đặt port, IP, DDNS (cam nào đã đúng thì giữ nguyên) → mở port trên modem → kiểm tra tên miền.\n")
        if (canhBao != null) noiDung.append("\n⚠ ").append(canhBao).append("\n")
        noiDung.append("\nChỉ bấm BẮT ĐẦU khi đang đứng tại điểm này và điện thoại đã vào WiFi modem của điểm.")
        datTrangThai("📍 TẠI CHỖ — $ten", LAM)
        AlertDialog.Builder(this)
            .setTitle("Xác nhận trước khi cài")
            .setMessage(noiDung.toString())
            .setPositiveButton("ĐÚNG, BẮT ĐẦU CÀI") { _, _ -> hoiSoCam(ma, stt, ten) }
            .setNeutralButton("Việc khác…") { _, _ ->
                AlertDialog.Builder(this).setTitle(ten)
                    .setItems(arrayOf("🔁 Đổi tên miền cho điểm này", "🔍 Chỉ kiểm tra từ xa (không cài)")) { _, i ->
                        if (i == 0) doiTenMien(ma, stt, m, canhBao) else kiemTraTuXa(ma, stt, ten)
                    }
                    .setNegativeButton("Quay lại") { _, _ -> xacNhanCaiThat(ma, stt, m, canhBao) }.show()
            }
            .setNegativeButton("Huỷ") { _, _ -> datTrangThai("Đã huỷ", XAM) }
            .show()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == maViTriTuDong) { xetTuDong(); return }
        if (requestCode == maViTri) {
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) batDauChay()
            else chonDiem(chiKiemTra = false)
        }
    }

    @Suppress("MissingPermission", "DEPRECATION")
    private fun layViTri(xong: (Location?) -> Unit) {
        val lm = getSystemService(Context.LOCATION_SERVICE) as LocationManager
        val moi = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .mapNotNull { runCatching { lm.getLastKnownLocation(it) }.getOrNull() }
            .filter { System.currentTimeMillis() - it.time < 120_000 }
            .maxByOrNull { it.time }
        if (moi != null) { xong(moi); return }
        var daTra = false
        val nghe = object : LocationListener {
            override fun onLocationChanged(l: Location) {
                if (!daTra) { daTra = true; lm.removeUpdates(this); xong(l) }
            }
            @Deprecated("") override fun onStatusChanged(p: String?, s: Int, b: Bundle?) {}
            override fun onProviderEnabled(p: String) {}
            override fun onProviderDisabled(p: String) {}
        }
        for (p in listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)) {
            runCatching { lm.requestLocationUpdates(p, 0L, 0f, nghe, Looper.getMainLooper()) }
        }
        ui.postDelayed({ if (!daTra) { daTra = true; lm.removeUpdates(nghe); xong(null) } }, 25_000)
    }

    private fun chonDiem(chiKiemTra: Boolean) {
        if (!sanSang()) return
        val ds = core.callAttr("danh_sach").asList().map { it.toString() }.toTypedArray()
        AlertDialog.Builder(this)
            .setTitle(if (chiKiemTra) "Kiểm tra từ xa điểm nào?" else "Đang đứng ở điểm nào?")
            .setItems(ds) { _, i ->
                val k = core.callAttr("khoa_theo_so_thu_tu", i).asList()
                val ma = k[0].toString()
                val stt = k[1].toString()
                val ten = core.callAttr("ten_diem", ma, stt).toString()
                if (chiKiemTra) { kiemTraTuXa(ma, stt, ten); return@setItems }
                val vt = viTriCuoi
                val m = if (vt != null) core.callAttr("khoang_cach_den", ma, stt, vt.latitude, vt.longitude).toInt() else -1
                if (m > 1000) {
                    AlertDialog.Builder(this)
                        .setTitle("Không cài được từ xa")
                        .setMessage("$ten\nĐang cách ${m / 1000} km.\n\nChỉ cài được khi đứng tại điểm và vào WiFi modem của điểm. Muốn kiểm tra từ xa điểm này?")
                        .setPositiveButton("Kiểm tra từ xa") { _, _ -> kiemTraTuXa(ma, stt, ten) }
                        .setNegativeButton("Đóng", null)
                        .show()
                } else {
                    xacNhanCai(ma, stt, m, if (m < 0) "Không có GPS: app không tự xác nhận được bạn đang ở điểm này." else null)
                }
            }
            .show()
    }

    @Suppress("DEPRECATION")
    private fun mangWifi(): Pair<String, String> {
        mangRieng?.let { n ->      // WiFi modem app tự vào: lấy IP máy + IP modem từ chính kết nối đó
            val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
            val lp = cm.getLinkProperties(n)
            val may = lp?.linkAddresses?.firstOrNull { it.address is java.net.Inet4Address }?.address?.hostAddress ?: ""
            val gw = lp?.routes?.firstOrNull { it.isDefaultRoute && it.gateway is java.net.Inet4Address }?.gateway?.hostAddress
                ?: (if (may.isNotEmpty()) may.substringBeforeLast(".") + ".1" else "")
            if (may.isNotEmpty()) return Pair(may, gw)
        }
        val wm = applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        val d = wm.dhcpInfo
        fun ip(v: Int) = if (v == 0) "" else "${v and 255}.${v shr 8 and 255}.${v shr 16 and 255}.${v shr 24 and 255}"
        return Pair(ip(d.ipAddress), ip(d.gateway))
    }

    /** Ép mọi kết nối của app đi qua WiFi modem (kể cả khi modem chưa có Internet). */
    private fun ganWifi(bat: Boolean) {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        if (!bat) { cm.bindProcessToNetwork(null); return }
        val wifi = mangRieng ?: cm.allNetworks.firstOrNull { n ->
            cm.getNetworkCapabilities(n)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
        }
        cm.bindProcessToNetwork(wifi)
    }

    /** 18/12 (anh Huan): cài THỦ CÔNG — người cài nhập số cam của điểm, app đổi IP đúng bấy nhiêu cam, không quét để đếm. Cài tự động không qua đây. */
    private fun hoiSoCam(ma: String, stt: String, ten: String) {
        val gy = try { core.callAttr("so_cam_goi_y", ma, stt).toString().split("|") } catch (e: Exception) { listOf("0", "6") }
        val dang = gy.getOrNull(0)?.toIntOrNull() ?: 0
        val toiDa = gy.getOrNull(1)?.toIntOrNull() ?: 6
        val nhan = (1..toiDa).map { "$it cam" + (if (it == dang) "   ← đang ghi" else "") }
        AlertDialog.Builder(this)
            .setTitle("Điểm này mấy cam?")
            .setItems(nhan.toTypedArray()) { _, i ->
                val loi = try { core.callAttr("dat_so_cam_nhap", ma, stt, i + 1).toString() } catch (e: Exception) { e.message ?: "lỗi" }
                if (loi.isNotEmpty()) Toast.makeText(this, loi, Toast.LENGTH_LONG).show()
                else chayDiem(ma, stt, ten, "bấm Cài điểm này (nhập ${i + 1} cam)")
            }
            .setNegativeButton("Chưa cài", null)
            .show()
    }

    private var diemCuoi: Pair<String, String>? = null      // điểm vừa cài — để nhập user/pass riêng rồi cài lại khi chưa đạt

    private fun chayDiem(ma: String, stt: String, ten: String, nguon: String = "cài lại / quét lại") {
        if (ban()) return      // 2.18.2: đang cài một điểm thì không khởi động lượt cài khác (TT06 10/12: hai lượt chồng nhau ghi lẫn)
        diemCuoi = Pair(ma, stt)
        // 2.15.0 — BƯỚC 1 · WiFi (Huan chốt 04/12): cả nút "Cài điểm này" cũng vào WiFi đã lưu của điểm trước, sai thì hỏi nhập WiFi riêng điểm
        val (tenWifiDiem, _) = wifiDiem(ma, stt)
        if (tenWifiDiem.isNotEmpty() && mangRieng == null && cbRieng == null && android.os.Build.VERSION.SDK_INT >= 29) {
            val khop = try { core.callAttr("wifi_khop", ssidDangVao(), tenWifiDiem).toBoolean() } catch (_: Exception) { false }
            if (!khop) { vaoWifiRoiCai(ma, stt, ten, -1); return }
        }
        val (may, gw) = mangWifi()
        if (may.isEmpty()) {
            datTrangThai("✖ Chưa vào WiFi modem", DO)
            nhatKy.ghi("✖ Điện thoại chưa vào WiFi của modem. Vào WiFi modem ở điểm này rồi bấm lại.")
            return
        }
        log.text = ""
        val wm = applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        val khoa = wm.createMulticastLock("camlink")
        chayNen("CÀI TẠI CHỖ · $ten", coTomTat = true) {
            khoa.acquire()
            ganWifi(true)
            gwCanh = gw
            val kq: List<String>
            dungO = ""
            try {
                if (!choModem(gw, 120)) return@chayNen listOf("LOI", "Không thấy modem $gw sau 2 phút.\n• Modem đang khởi động lại: chờ đèn Internet sáng ổn định rồi cài lại.\n• Hoặc điện thoại chưa vào đúng WiFi modem của điểm này.")
                batCanhModem(gw)
                val tra = core.callAttr("chay", ma, stt, may, gw, nhatKy, nguon)?.toString() ?: ""
                if (tra.startsWith("BAN|")) return@chayNen listOf("LOI", tra.removePrefix("BAN|"))      // lõi đang cài điểm khác → không đọc kết quả của lượt kia
                kq = core.callAttr("tom_tat").asList().map { it.toString() }
                dungO = try { core.callAttr("buoc_dung").toString() } catch (_: Exception) { "" }
            } finally {
                canhModemChay = false
                matModemTu = 0
                ganWifi(false)
                khoa.release()
            }
            if (dungO.isNotEmpty()) {      // lượt dừng ở một bước: tổng kết + cho cài lại (chỉ làm việc còn tồn), không đi chứng minh 4G
                val tt = try { core.callAttr("tom_tat_dung").toString() } catch (_: Exception) { "" }
                val dz = dungO
                soDoVuaMo = true      // hienKetQua chỉ ghi trạng thái, không mở thêm hộp thứ hai
                ui.post { thaWifiRieng(); hoiKhiDung(ma, stt, ten, dz, tt) }
                return@chayNen kq
            }
            ui.post { tienDo = 95; datBuoc("chứng minh qua tên miền (4G)") }
            ui.post { thaWifiRieng() }      // cài xong: nhả WiFi modem app tự vào, điện thoại về mạng thường
            bangChung(ma, stt)
            try {      // cam đang dùng tên miền khác tên miền của điểm trong app → hỏi người dùng, không tự ghi đè
                val lech = core.callAttr("ten_mien_lech", ma, stt).toString()
                if (lech.isNotEmpty()) ui.post { hoiTenMienLech(ma, stt, ten, lech) }
            } catch (e: Exception) { }
            kq
        }
    }

    @Volatile private var dungO = ""

    /** 2.15.0 — lượt cài dừng ở một bước: hộp tổng kết (✔ đã xong / ✖ còn tồn) + nhập lại (sai mật khẩu) hoặc cài lại. Cài lại chỉ làm việc còn tồn. */
    private fun hoiKhiDung(ma: String, stt: String, ten: String, dungJson: String, tongKet: String) {
        val j = try { org.json.JSONObject(dungJson) } catch (_: Exception) { org.json.JSONObject() }
        val loai = j.optString("loai")
        val cau = j.optString("cau")
        val buoc = mapOf("modem" to "đăng nhập modem", "cam" to "đăng nhập cam", "cau_hinh" to "cấu hình cam", "mo_port" to "mở port modem")[j.optString("buoc")] ?: j.optString("buoc")
        datTrangThai("⚠ CHƯA XONG — $ten · còn: $buoc", VANG)
        val b = AlertDialog.Builder(this)
            .setTitle("⚠ CHƯA XONG — còn: $buoc")
            .setMessage("$ten\n\n" + tongKet.ifEmpty { "✖ $cau" } + "\n\nCài lại: app chỉ làm việc còn tồn, việc đã xong giữ nguyên.")
            .setNegativeButton("Đóng", null)
        if (loai == "sai_pass" || loai == "khoa")
            b.setPositiveButton("Nhập lại user / mật khẩu") { _, _ -> hopUserPass(ma, stt, cau) { caiLai(ma, stt) } }
        else if (loai == "sai_diem") {      // 2.18.2: cam tại chỗ mang tên miền của điểm khác → chuyển sang đúng điểm, không mời ghi đè
            val dung = j.optString("dung_diem")
            if (dung.isNotEmpty()) b.setPositiveButton("Chuyển sang " + j.optString("dung_ten").ifEmpty { "điểm của cam" }) { _, _ -> caiLai(ma, dung) }
        }
        else if (loai == "thieu_cam") {      // 2.17.4: thấy ít cam hơn file → quét lại khi cam lên, hoặc cài trước số cam đang có
            b.setPositiveButton("Quét lại") { _, _ -> caiLai(ma, stt) }
            if (j.optInt("thay") > 0) b.setNeutralButton("Cài ${j.optInt("thay")} cam trước") { _, _ -> core.callAttr("dat_cai_thieu"); caiLai(ma, stt) }
            if (j.optInt("thay") > 0) b.setNegativeButton("Điểm chỉ có ${j.optInt("thay")} cam") { _, _ -> core.callAttr("chot_so_cam", ma, stt, j.optInt("thay")); caiLai(ma, stt) }
        }
        else b.setPositiveButton("Cài lại") { _, _ -> caiLai(ma, stt) }
        b.show()
    }

    /** Gọi tên miền qua 4G như IOC: chụp ảnh từng cam + lấy luồng live, rồi mở màn hình sơ đồ. */
    private fun bangChung(ma: String, stt: String, thuLai: Boolean = true) {
        val di_dong = ganDiDong(true)
        if (!di_dong) nhatKy.ghi("⚠ Không bật được 4G — thử qua WiFi (một số modem không cho gọi tên miền của chính nó từ bên trong).")
        try {
            var j = ""
            for (lan in 1..(if (thuLai) 3 else 1)) {   // vừa cài xong: DDNS có thể chậm 1–2 phút
                j = core.callAttr("bang_chung", ma, stt, nhatKy).toString()
                if (j.contains("\"ngoai\": true")) break
                if (thuLai && lan < 3) { nhatKy.ghi("   chờ 40 giây cho tên miền cập nhật rồi thử lại…"); Thread.sleep(40_000) }
            }
            val du = j
            soDoVuaMo = true
            ui.post { if (tienDo >= 0) { tienDo = 100; veTrangThaiChay() }; startActivity(Intent(this, SoDoActivity::class.java).putExtra("du_lieu", du)) }
        } finally {
            ganDiDong(false)
        }
    }

    /** Ép app đi đường 4G (để kiểm tra từ ngoài thật). Trả false nếu máy không có / không bật dữ liệu di động. */
    private fun ganDiDong(bat: Boolean): Boolean {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        if (!bat) { cm.bindProcessToNetwork(null); return true }
        val dd = cm.allNetworks.firstOrNull { n ->
            val nc = cm.getNetworkCapabilities(n)
            nc?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) == true &&
                nc.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
        } ?: return false
        return cm.bindProcessToNetwork(dd)
    }

    private fun moSoDoGanNhat() {
        thread {      // 2.21.1: hỏi lõi ở luồng nền — lõi đang bận (lập hồ sơ, quét) thì màn hình vẫn bấm được
            val j = try { core.callAttr("so_do_gan_nhat").toString() } catch (_: Exception) { "" }
            ui.post {
                if (isFinishing) return@post
                if (j.isEmpty()) nhatKy.ghi("Chưa có lần chạy nào có sơ đồ.")
                else startActivity(Intent(this, SoDoActivity::class.java).putExtra("du_lieu", j))
            }
        }
    }

    /** 25/12: tên miền đang sống vừa gắn cho điểm → vào cam qua Internet lấy hình và ghi vào lịch sử để Giám sát hiện. Chỉ đọc: không vào modem, không đổi gì trên cam. */
    private fun ganRoiLayHinh(ma: String, stt: String, ten: String) {
        log.text = ""
        chayNen("LẤY HÌNH QUA TÊN MIỀN · $ten", coTomTat = false) {
            if (!ganDiDong(true)) nhatKy.ghi("⚠ Không bật được 4G — đang lấy hình qua WiFi.")
            try {
                nhatKy.ghi("Chỉ đọc qua Internet — không vào modem, không đổi gì trên cam.")
                val p = org.json.JSONObject(core.callAttr("tuxa_kiem_diem", ma, stt, nhatKy).toString())
                val cs = p.optJSONArray("cam"); var len = 0
                if (cs != null) for (i in 0 until cs.length()) if (cs.getJSONObject(i).optString("muc") == "xanh") len++
                nhatKy.ghi(if (len > 0) "✔ $ten: $len cam có hình — mở Giám sát để xem." else "✖ $ten: chưa lấy được hình qua tên miền này (${p.optString("tong")}).")
            } catch (e: Exception) { nhatKy.ghi("✖ Lấy hình lỗi: ${e.message?.take(120)}") } finally { ganDiDong(false) }
            null
        }
    }

    private fun kiemTraTuXa(ma: String, stt: String, ten: String) {
        log.text = ""
        chayNen("KIỂM TRA TỪ XA · $ten", coTomTat = true) {
            // đi đường 4G như IOC; đứng trong WiFi của chính điểm đó thì modem có thể chặn gọi tên miền của nó
            if (!ganDiDong(true)) nhatKy.ghi("⚠ Không bật được 4G — đang kiểm tra qua WiFi. Nếu đang vào WiFi của chính điểm này, kết quả có thể báo ĐÓNG sai.")
            val kq = try {
                core.callAttr("kiem_tra_tu_xa", ma, stt, nhatKy).asList().map { it.toString() }
            } finally { ganDiDong(false) }
            if (kq[0] != "LOI") bangChung(ma, stt, thuLai = false)
            kq
        }
    }

    private var tvThuMau: TextView? = null      // hộp tiến độ của "Thu mẫu thiết bị" — hiện ngay tại chỗ bấm (cả giao diện đồ hoạ lẫn chữ)

    private fun thuMau() {
        val (may, gw) = mangWifi()
        if (may.isEmpty()) {
            datTrangThai("✖ Chưa vào WiFi modem", DO)
            nhatKy.ghi("✖ Điện thoại chưa vào WiFi của modem.")
            AlertDialog.Builder(this).setTitle("Chưa vào WiFi modem")
                .setMessage("Thu mẫu cần điện thoại ở cùng mạng với cam.\n\nVào WiFi của modem đang cắm cam, rồi bấm lại \"Thu mẫu thiết bị\".")
                .setPositiveButton("Mở cài đặt WiFi") { _, _ -> try { startActivity(Intent(android.provider.Settings.ACTION_WIFI_SETTINGS)) } catch (e: Exception) {} }
                .setNegativeButton("Đóng", null).show()
            return
        }
        log.text = ""
        val tv = TextView(this)
        tv.typeface = Typeface.MONOSPACE
        tv.textSize = 12f
        tv.setPadding(dp(16), dp(12), dp(16), dp(12))
        tv.text = "Đang quét mạng $gw …\n"
        val sv = ScrollView(this)
        sv.addView(tv)
        val hop = AlertDialog.Builder(this).setTitle("⏳ Đang thu mẫu thiết bị (chỉ đọc)").setView(sv)
            .setPositiveButton("Ẩn (vẫn chạy)", null).setCancelable(false).show()
        tvThuMau = tv
        chayNen("Thu mẫu thiết bị trong WiFi $gw (chỉ đọc)", coTomTat = true) {
            ganWifi(true)
            val zp = try {
                core.callAttr("thu_mau", may, gw, nhatKy)?.toString() ?: ""
            } finally {
                ganWifi(false)
                ui.post { tvThuMau = null; try { hop.dismiss() } catch (e: Exception) {} }
            }
            if (zp.isNotEmpty() && File(zp).exists()) {
                ui.post { guiFile(File(zp), "Gửi file mẫu thiết bị cho Claude") }
                listOf("DAT", "Đã thu xong file mẫu.\nBảng chia sẻ vừa mở → chọn Zalo/Gmail gửi cho Claude.\n(Lỡ đóng bảng chia sẻ thì bấm \"Gửi kết quả\".)")
            } else
                listOf("LOI", "Không thu được mẫu: không thấy thiết bị nào trong mạng $gw.\nKiểm tra cam đã cấp nguồn, đã cắm dây vào modem, và điện thoại đang ở đúng WiFi modem đó.")
        }
    }

    // 2.18.1 — thu mẫu đầu ghi Hik qua tên miền (chỉ đọc), tài khoản người dùng tự nhập trong app
    // 2.20.0 — cài phần CAM của một điểm từ xa khi modem của điểm đã mở cổng tới cam (có IP WAN). App dò cửa trước, không có cửa thì nói thật.
    // 2.23.0 — ĐI TỪ ĐỊA CHỈ (anh Huan chốt 12/12/2026): người hỗ trợ chỉ có địa chỉ + user + mật khẩu cam khách gửi, không có dự án của khách.
    //   nhập/dán địa chỉ → dò (chỉ đọc) → xác nhận đúng thiết bị → mới nhập tài khoản → chạy → hỏi lưu (mặc định KHÔNG lưu). Đường cũ (chọn điểm trong dự án) vẫn còn.
    private fun caiTuXa() {
        if (ban()) return
        val o = EditText(this); o.hint = "vd: 113.161.20.5 · abc.ddns.net · http://113.161.20.5:8081"; o.setSingleLine()
        val khung = LinearLayout(this); khung.setPadding(dp(20), dp(8), dp(20), 0); khung.addView(o, LinearLayout.LayoutParams(-1, -2))
        val b = AlertDialog.Builder(this).setTitle("Cài từ xa — nhập địa chỉ")
            .setMessage("Nhập IP WAN, tên miền, hoặc dán nguyên link khách gửi. App dò trước (chỉ đọc) — chưa cần mật khẩu, chưa cần dự án.")
            .setView(khung).setNegativeButton("Huỷ", null)
            .setPositiveButton("Dò") { _, _ ->
                val dc = o.text.toString().trim()
                if (dc.isEmpty()) { Toast.makeText(this, "Nhập địa chỉ của điểm", Toast.LENGTH_SHORT).show(); return@setPositiveButton }
                doTuXa(dc)
            }
        val coDuAn = try { core.callAttr("co_du_lieu").toBoolean() } catch (e: Exception) { false }
        if (coDuAn) b.setNeutralButton("Chọn điểm trong dự án") { _, _ -> caiTuXaTheoDiem() }
        b.show()
    }

    private fun doTuXa(diaChi: String) {
        if (ban()) return
        log.text = ""
        val cho = AlertDialog.Builder(this).setTitle("⏳ Đang dò $diaChi").setMessage("Chỉ đọc — chưa gửi mật khẩu nào. Khoảng 10–20 giây.").setCancelable(false).show()
        thread {
            val j = try { org.json.JSONObject(core.callAttr("tx_do", diaChi, nhatKy).toString()) }
                    catch (e: Exception) { org.json.JSONObject().put("co_cua", false).put("cau", "Lỗi khi dò: " + (e.message ?: e.toString()).take(160)) }
            ui.post {
                try { cho.dismiss() } catch (e: Exception) {}
                if (isFinishing) return@post
                val biet = j.optJSONObject("biet")
                if (j.optBoolean("co_modem")) {      // 2.24.0: chỉ thấy trang modem → vào bằng tài khoản modem, app tự mở cổng tới cam
                    AlertDialog.Builder(this).setTitle("Thấy modem, chưa thấy cam\n${j.optString("host")}").setMessage(j.optString("cau")).setCancelable(false)
                        .setPositiveButton("Nhập tài khoản modem") { _, _ -> nhapModemTuXa(j.optString("phien"), j.optString("host")) }
                        .setNegativeButton("Huỷ") { _, _ -> core.callAttr("tx_bo") }.show()
                } else if (!j.optBoolean("co_cua")) {
                    AlertDialog.Builder(this).setTitle(if (j.optString("dung") == "noi_bo") "Đây là địa chỉ nội bộ" else "Chưa có cửa vào").setMessage(j.optString("cau"))
                        .setPositiveButton("Nhập địa chỉ khác") { _, _ -> caiTuXa() }.setNegativeButton("Đóng", null).show()
                } else if (biet != null) {
                    AlertDialog.Builder(this).setTitle("Địa chỉ này là điểm đã có trên máy")
                        .setMessage("${biet.optString("du_an")}\n${biet.optString("ten")}\n\nCài theo điểm này thì app dùng tên miền và tài khoản đã lưu của điểm.")
                        .setPositiveButton("Cài theo điểm này") { _, _ ->
                            core.callAttr("tx_bo")
                            chayCaiTuXaDiem(biet.optString("ma"), biet.optString("stt"), biet.optString("ten"), j.optString("host"))
                        }
                        .setNeutralButton("Làm lượt hỗ trợ riêng") { _, _ -> chonCamTuXa(j) }
                        .setNegativeButton("Huỷ") { _, _ -> core.callAttr("tx_bo") }.setCancelable(false).show()
                } else chonCamTuXa(j)
            }
        }
    }

    // 2.24.0 — CÀI TỪ XA QUA CỬA MODEM: tài khoản modem → app đăng nhập đúng một lần, đọc máy đang nối, mở cổng tới cam, dò lại rồi đi tiếp bước cam.
    private fun nhapModemTuXa(phien: String, host: String, ghiChu: String = "") {
        val khung = LinearLayout(this); khung.orientation = LinearLayout.VERTICAL; khung.setPadding(dp(20), dp(8), dp(20), 0)
        val oU = EditText(this); oU.hint = "User quản trị modem"; oU.setText("admin"); oU.setSingleLine(); khung.addView(oU)
        val oP = EditText(this); oP.hint = "Mật khẩu quản trị modem (không phải mật khẩu WiFi)"; oP.setSingleLine()
        oP.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD; khung.addView(oP)
        AlertDialog.Builder(this).setTitle("Tài khoản modem — $host")
            .setMessage((if (ghiChu.isNotEmpty()) "$ghiChu\n\n" else "") + "App đăng nhập đúng một lần, chỉ đọc luật mở cổng và máy đang nối. Chưa thêm gì cho tới khi bạn chọn cam.")
            .setView(khung).setCancelable(false).setNegativeButton("Huỷ") { _, _ -> core.callAttr("tx_bo") }
            .setPositiveButton("Vào modem") { _, _ ->
                val u = oU.text.toString().trim(); val p = oP.text.toString()
                if (p.isEmpty()) { Toast.makeText(this, "Nhập mật khẩu quản trị modem", Toast.LENGTH_SHORT).show(); nhapModemTuXa(phien, host, ghiChu); return@setPositiveButton }
                val cho = AlertDialog.Builder(this).setTitle("⏳ Đang vào modem $host").setMessage("Đăng nhập một lần, đọc luật mở cổng và máy đang nối…").setCancelable(false).show()
                thread {
                    val r = try { org.json.JSONObject(core.callAttr("tx_modem_vao", phien, u, p, nhatKy).toString()) }
                            catch (e: Exception) { org.json.JSONObject().put("ok", false).put("cau", "Lỗi: " + (e.message ?: e.toString()).take(160)) }
                    ui.post {
                        try { cho.dismiss() } catch (e: Exception) {}
                        if (isFinishing) return@post
                        if (!r.optBoolean("ok")) {
                            val b = AlertDialog.Builder(this).setTitle("Chưa vào được modem").setMessage(r.optString("cau")).setCancelable(false)
                                .setNegativeButton("Dừng") { _, _ -> core.callAttr("tx_bo") }
                            val vi = r.optString("dung")      // đang khoá / không đủ quyền / đang bận: không mời thử lại ngay
                            if (vi == "sai_pass_modem" || vi == "thieu" || vi == "noi_khac" || vi == "khong_vao") b.setPositiveButton(if (vi == "noi_khac" || vi == "khong_vao") "Thử lại" else "Nhập lại tài khoản modem") { _, _ -> nhapModemTuXa(phien, host) }
                            b.show()
                        } else chonMayTuXa(phien, host, r)
                    }
                }
            }.show()
    }

    /** Chọn cam trong danh sách máy modem đọc được (hoặc IP gợi ý), có ô nhập IP cam bằng tay. Chỉ thêm luật sau khi bấm "Mở cổng". */
    private fun chonMayTuXa(phien: String, host: String, r: org.json.JSONObject) {
        val may = r.optJSONArray("may") ?: org.json.JSONArray()
        val nhan = Array(may.length()) { may.getJSONObject(it).optString("nhan") }
        val tick = BooleanArray(may.length()) { may.getJSONObject(it).optBoolean("tick") }
        val oIp = EditText(this); oIp.hint = "Hoặc nhập IP cam, vd 192.168.1.13 · cổng web khác 80 thì 192.168.1.13:8088"; oIp.setSingleLine()
        val khung = LinearLayout(this); khung.orientation = LinearLayout.VERTICAL; khung.setPadding(dp(20), dp(4), dp(20), 0); khung.addView(oIp)
        AlertDialog.Builder(this).setTitle(if (r.optBoolean("doc_duoc_may")) "Máy đang nối modem — tick cam cần mở cổng" else "Modem không cho xem máy đang nối — chọn / nhập IP cam")
            .setMultiChoiceItems(nhan, tick) { _, i, c -> tick[i] = c }
            .setView(khung).setCancelable(false)
            .setNegativeButton("Huỷ") { _, _ -> core.callAttr("tx_bo") }
            .setPositiveButton("Mở cổng") { _, _ ->
                val ds = org.json.JSONArray()
                for (i in 0 until may.length()) if (tick[i]) ds.put(may.getJSONObject(i).optString("ip"))
                oIp.text.toString().split(",", " ", ";").map { it.trim() }.filter { it.isNotEmpty() }.forEach { ds.put(it) }
                if (ds.length() == 0) { Toast.makeText(this, "Tick ít nhất một cam hoặc nhập IP cam", Toast.LENGTH_SHORT).show(); chonMayTuXa(phien, host, r); return@setPositiveButton }
                val cho = AlertDialog.Builder(this).setTitle("⏳ Đang mở cổng trên modem").setMessage("Thêm luật, đọc lại từ modem, rồi dò lại từ ngoài. Khoảng 20–40 giây.").setCancelable(false).show()
                thread {
                    val j2 = try { org.json.JSONObject(core.callAttr("tx_modem_mo", phien, ds.toString(), nhatKy).toString()) }
                             catch (e: Exception) { org.json.JSONObject().put("co_cua", false).put("cau", "Lỗi: " + (e.message ?: e.toString()).take(160)) }
                    ui.post {
                        try { cho.dismiss() } catch (e: Exception) {}
                        if (isFinishing) return@post
                        if (j2.optBoolean("co_cua")) {
                            Toast.makeText(this, j2.optString("cau"), Toast.LENGTH_LONG).show()
                            chonCamTuXa(j2)
                        } else {
                            val b = AlertDialog.Builder(this).setTitle("Chưa thấy cam sau khi mở cổng").setMessage(j2.optString("cau")).setCancelable(false)
                                .setNegativeButton("Dừng") { _, _ -> core.callAttr("tx_bo") }
                            if (j2.optString("dung") != "ban") b.setPositiveButton("Chọn / nhập IP khác") { _, _ -> chonMayTuXa(phien, host, r) }
                            b.show()
                        }
                    }
                }
            }.show()
    }

    /** Xác nhận ĐÚNG thiết bị rồi mới tới bước nhập tài khoản — gõ nhầm địa chỉ thì dừng ở đây, chưa có mật khẩu nào rời máy. */
    private fun chonCamTuXa(j: org.json.JSONObject) {
        val cam = j.optJSONArray("cam") ?: org.json.JSONArray()
        val nhan = Array(cam.length()) { cam.getJSONObject(it).optString("nhan") }
        val tick = BooleanArray(cam.length()) { true }
        val hop = AlertDialog.Builder(this).setTitle("Đúng thiết bị của khách chưa?\n${j.optString("host")}")
        if (j.optBoolean("mo_them")) hop.setNeutralButton("Mở thêm cam qua modem") { _, _ -> nhapModemTuXa(j.optString("phien"), j.optString("host")) }      // 2.24.0: điểm còn cam chưa mở cổng
        hop.setMultiChoiceItems(nhan, tick) { _, i, c -> tick[i] = c }
            .setPositiveButton("Đúng — nhập tài khoản") { _, _ ->
                val cong = org.json.JSONArray()
                for (i in 0 until cam.length()) if (tick[i]) cong.put(cam.getJSONObject(i).optInt("port"))
                if (cong.length() == 0) { core.callAttr("tx_bo"); Toast.makeText(this, "Chưa tick cam nào — đã dừng", Toast.LENGTH_SHORT).show(); return@setPositiveButton }
                nhapTaiKhoanTuXa(j.optString("phien"), j.optString("host"), cong.toString())
            }
            .setNegativeButton("Không phải") { _, _ -> core.callAttr("tx_bo") }.setCancelable(false).show()
    }

    private fun nhapTaiKhoanTuXa(phien: String, host: String, cong: String, ghiChu: String = "") {
        val khung = LinearLayout(this); khung.orientation = LinearLayout.VERTICAL; khung.setPadding(dp(20), dp(8), dp(20), 0)
        fun o(goiY: String, gt: String = "", mk: Boolean = false): EditText {
            val e = EditText(this); e.hint = goiY; e.setText(gt); e.setSingleLine()
            if (mk) e.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            khung.addView(e); return e
        }
        val oU = o("User cam", "admin"); val oP = o("Mật khẩu cam", mk = true)
        val oD = o("Tên miền DDNS (bỏ trống nếu không có)"); val oDu = o("User DDNS (nếu có tên miền)"); val oDp = o("Mật khẩu DDNS (nếu có tên miền)", mk = true)
        AlertDialog.Builder(this).setTitle("Tài khoản cam — $host")
            .setMessage((if (ghiChu.isNotEmpty()) "$ghiChu\n\n" else "") + "Không có tên miền thì app chỉ vào cam và kiểm hình, không ghi gì lên cam. App không đổi IP hay cổng của cam.")
            .setView(khung).setNegativeButton("Huỷ") { _, _ -> core.callAttr("tx_bo") }.setCancelable(false)
            .setPositiveButton("Chạy") { _, _ ->
                val u = oU.text.toString().trim(); val p = oP.text.toString()
                val d = oD.text.toString().trim(); val du = oDu.text.toString().trim(); val dpw = oDp.text.toString()
                if (p.isEmpty()) { Toast.makeText(this, "Nhập mật khẩu cam", Toast.LENGTH_SHORT).show(); nhapTaiKhoanTuXa(phien, host, cong, ghiChu); return@setPositiveButton }
                if (ban()) { core.callAttr("tx_bo"); return@setPositiveButton }
                log.text = ""
                chayNen("Hỗ trợ từ xa $host", coTomTat = false) {
                    val tra = core.callAttr("tx_ho_tro", phien, cong, u, p, d, du, dpw, nhatKy)?.toString() ?: "{}"
                    val j = try { org.json.JSONObject(tra) } catch (e: Exception) { org.json.JSONObject().put("cau", "Không có kết quả — xem Nhật ký lần chạy.") }
                    ui.postDelayed({ ketQuaTuXa(j, phien, host, cong) }, 400)      // sau dòng trạng thái chung của chayNen
                    null
                }
            }.show()
    }

    private fun ketQuaTuXa(j: org.json.JSONObject, phien: String, host: String, cong: String) {
        if (isFinishing) return
        val dat = j.optBoolean("dat")
        val dung = j.optString("dung")
        datTrangThai(if (dat) "✔ ĐẠT — Hỗ trợ từ xa $host" else "⚠ CHƯA XONG — Hỗ trợ từ xa $host", if (dat) XANH else VANG)
        val vaoDuoc = (j.optJSONArray("cam")?.length() ?: 0) > 0
        val b = AlertDialog.Builder(this).setTitle(if (dat) "✔ ĐẠT\n$host" else "⚠ CHƯA XONG\n$host").setCancelable(false)
        if (dung == "sai_pass_cam") {
            b.setMessage(j.optString("cau") + "\n\nLưu ý: nhập sai nhiều lần cam sẽ tự khoá — hỏi lại khách cho chắc rồi mới thử.")
                .setPositiveButton("Nhập lại tài khoản") { _, _ -> nhapTaiKhoanTuXa(phien, host, cong) }
                .setNegativeButton("Dừng") { _, _ -> core.callAttr("tx_bo") }.show()
            return
        }
        if (!vaoDuoc) {
            core.callAttr("tx_bo")
            b.setMessage(j.optString("cau")).setPositiveButton("Đóng", null).show()
            return
        }
        b.setMessage(j.optString("cau") + "\n\nLưu điểm này lên máy để theo dõi tiếp (Kiểm tra từ xa, Giám sát)?\nKhông lưu thì tài khoản cam của khách không nằm lại trên máy.")
            .setNegativeButton("Không lưu") { _, _ -> core.callAttr("tx_bo"); Toast.makeText(this, "Đã xong — không lưu tài khoản của khách", Toast.LENGTH_SHORT).show() }
            .setPositiveButton("Lưu…") { _, _ -> luuTuXa(host) }.show()
    }

    private fun hoiTenRoiLuu(tieuDe: String, ma: String, canTenDuAn: Boolean, host: String) {
        val khung = LinearLayout(this); khung.orientation = LinearLayout.VERTICAL; khung.setPadding(dp(20), dp(8), dp(20), 0)
        val oDa = EditText(this); oDa.hint = "Tên dự án / tên khách"; oDa.setSingleLine()
        val oDiem = EditText(this); oDiem.hint = "Tên điểm, vd: Cổng chính"; oDiem.setSingleLine()
        if (canTenDuAn) khung.addView(oDa)
        khung.addView(oDiem)
        AlertDialog.Builder(this).setTitle(tieuDe).setView(khung).setCancelable(false)
            .setNegativeButton("Quay lại") { _, _ -> luuTuXa(host) }
            .setPositiveButton("Lưu") { _, _ -> xongLuuTuXa(core.callAttr("tx_luu", ma, oDa.text.toString().trim(), "", oDiem.text.toString().trim()).toString(), host) }.show()
    }

    private fun xongLuuTuXa(tra: String, host: String) {
        val r = try { org.json.JSONObject(tra) } catch (e: Exception) { org.json.JSONObject().put("loi", "Không lưu được") }
        if (r.has("loi")) {
            AlertDialog.Builder(this).setTitle("Chưa lưu được").setMessage(r.optString("loi")).setCancelable(false)
                .setPositiveButton("Chọn chỗ khác") { _, _ -> luuTuXa(host) }
                .setNegativeButton("Không lưu") { _, _ -> core.callAttr("tx_bo") }.show()
        } else {
            capNhatTieuDe()
            AlertDialog.Builder(this).setTitle("Đã lưu").setMessage("${r.optString("ten")}\n\nĐiểm này đã có trong Kiểm tra từ xa và Giám sát.").setPositiveButton("Đóng", null).show()
        }
    }

    private fun luuTuXa(host: String) {
        val ds = try { org.json.JSONArray(core.callAttr("tx_ds_luu").toString()) } catch (e: Exception) { org.json.JSONArray() }
        val nhan = mutableListOf("➕ Dự án mới")
        for (i in 0 until ds.length()) nhan.add("📁 " + ds.getJSONObject(i).optString("ten"))
        AlertDialog.Builder(this).setTitle("Lưu vào đâu?").setCancelable(false)
            .setItems(nhan.toTypedArray()) { _, i ->
                if (i == 0) { hoiTenRoiLuu("Dự án mới", "", true, host); return@setItems }
                val da = ds.getJSONObject(i - 1)
                val diem = da.optJSONArray("diem") ?: org.json.JSONArray()
                val nd = mutableListOf("➕ Điểm mới")
                for (k in 0 until diem.length()) nd.add(diem.getJSONObject(k).optString("nhan"))
                AlertDialog.Builder(this).setTitle(da.optString("ten")).setCancelable(false)
                    .setItems(nd.toTypedArray()) { _, k ->
                        if (k == 0) hoiTenRoiLuu("Điểm mới — " + da.optString("ten"), da.optString("ma"), false, host)
                        else xongLuuTuXa(core.callAttr("tx_luu", da.optString("ma"), "", diem.getJSONObject(k - 1).optString("stt"), "").toString(), host)
                    }.setNegativeButton("Quay lại") { _, _ -> luuTuXa(host) }.show()
            }
            .setNegativeButton("Không lưu") { _, _ -> core.callAttr("tx_bo") }.show()
    }

    /** Đường cũ (2.20.0): chọn điểm trong dự án có sẵn rồi nhập IP WAN — giữ nguyên cho thợ đã có dự án. */
    private fun caiTuXaTheoDiem() {
        if (!sanSang() || ban()) return
        val ds = core.callAttr("danh_sach").asList().map { it.toString() }.toTypedArray()
        AlertDialog.Builder(this).setTitle("Cài từ xa điểm nào?").setItems(ds) { _, i ->
            val k = core.callAttr("khoa_theo_so_thu_tu", i).asList()
            val ma = k[0].toString(); val stt = k[1].toString()
            val ten = core.callAttr("ten_diem", ma, stt).toString()
            val o = EditText(this); o.hint = "IP WAN hoặc tên miền của điểm, vd: 113.161.20.5"; o.setSingleLine()
            val khung = LinearLayout(this); khung.setPadding(dp(20), dp(8), dp(20), 0); khung.addView(o, LinearLayout.LayoutParams(-1, -2))
            AlertDialog.Builder(this).setTitle("Cài từ xa — $ten")
                .setMessage("Chỉ cài được khi modem của điểm đã mở cổng tới cam. App dò trước (chỉ đọc), có cổng tới cam thì khai báo + nhập tên miền, KHÔNG đổi IP hay cổng của cam.")
                .setView(khung).setNegativeButton("Huỷ", null)
                .setPositiveButton("Dò và cài") { _, _ ->
                    val host = o.text.toString().trim()
                    if (host.isEmpty()) { Toast.makeText(this, "Nhập IP WAN của điểm", Toast.LENGTH_SHORT).show(); return@setPositiveButton }
                    chayCaiTuXaDiem(ma, stt, ten, host)
                }.show()
        }.setNegativeButton("Đóng", null).show()
    }

    private fun chayCaiTuXaDiem(ma: String, stt: String, ten: String, host: String) {
        if (ban()) return
        log.text = ""
        chayNen("Cài từ xa $ten", coTomTat = true) {
            val tra = core.callAttr("cai_tu_xa", ma, stt, host, nhatKy)?.toString() ?: ""
            if (tra.startsWith("BAN|")) return@chayNen listOf("LOI", tra.removePrefix("BAN|"))
            val j = try { org.json.JSONObject(tra) } catch (e: Exception) { org.json.JSONObject() }
            listOf(if (j.optBoolean("dat")) "DAT" else "CHUA", "$ten\n\n" + j.optString("cau").ifEmpty { "Không có kết quả — xem Nhật ký lần chạy." })
        }
    }
    private fun thuMauTuXa() {
        val khung = LinearLayout(this); khung.orientation = LinearLayout.VERTICAL; khung.setPadding(dp(20), dp(8), dp(20), 0)
        fun o(goiY: String, gt: String = ""): EditText { val e = EditText(this); e.hint = goiY; e.setText(gt); e.setSingleLine(); khung.addView(e); return e }
        val oHost = o("Tên miền, vd: abc.cameraddns.net"); val oCong = o("Cổng web, vd: 8080", "8080")
        val oUser = o("User đầu ghi", "admin"); val oPw = o("Mật khẩu đầu ghi")
        AlertDialog.Builder(this).setTitle("Thu mẫu đầu ghi từ xa").setMessage("App chỉ ĐỌC thông tin (kênh, mạng, cổng, tên miền), không đổi gì trên đầu ghi. Mật khẩu được che trong file mẫu.")
            .setView(khung).setNegativeButton("Huỷ", null)
            .setPositiveButton("Thu mẫu") { _, _ ->
                val host = oHost.text.toString().trim(); val cong = oCong.text.toString().trim()
                val user = oUser.text.toString().trim(); val pw = oPw.text.toString()
                if (host.isEmpty() || pw.isEmpty()) { Toast.makeText(this, "Nhập tên miền và mật khẩu đầu ghi", Toast.LENGTH_SHORT).show(); return@setPositiveButton }
                log.text = ""
                chayNen("Thu mẫu đầu ghi $host (chỉ đọc)", coTomTat = true) {
                    val zp = core.callAttr("thu_mau_tu_xa", host, cong, user, pw, nhatKy)?.toString() ?: ""
                    if (zp.isNotEmpty() && File(zp).exists()) {
                        ui.post { guiFile(File(zp), "Gửi file mẫu đầu ghi cho Claude") }
                        listOf("DAT", "Đã thu xong file mẫu đầu ghi.\nBảng chia sẻ vừa mở → chọn Zalo/Gmail gửi cho Claude.")
                    } else
                        listOf("LOI", "Không thu được mẫu — xem dòng ✖ trong nhật ký (sai mật khẩu, sai cổng hoặc không kết nối được).")
                }
            }.show()
    }

    // ---------------- Gửi kết quả ----------------
    // ---------------- cập nhật đè ----------------
    private val maZip = 31
    private val kenhCapNhat = "https://raw.githubusercontent.com/hoangvhuan-hh/Camlink/apk/loi"

    private fun capNhat() {
        if (BuildConfig.KENH == "cho") {      // 2.16.0: bản trên chợ chỉ cập nhật qua CH Play / App Store
            AlertDialog.Builder(this).setTitle("Cập nhật CamLink").setMessage("Bản này cập nhật qua cửa hàng ứng dụng (CH Play / App Store).")
                .setPositiveButton("Đóng", null).show()
            return
        }
        AlertDialog.Builder(this).setTitle("Cập nhật CamLink")
            .setMessage((try { core.callAttr("trang_thai_loi").toString() + "\n\n" } catch (_: Exception) { "" }) +
                "• Tự động: tải phần logic mới (khoảng 1 MB); chỉ phải tải APK khi bản mới có đổi màn hình.\n• Từ file: nạp tệp CamLink-loi-….camlink đã nhận.")
            .setPositiveButton("Tự động") { _, _ ->
                thread {
                    try {
                        val pc = packageManager.getPackageInfo(packageName, 0).longVersionCode
                        val j = org.json.JSONObject(core.callAttr("kiem_cap_nhat", kenhCapNhat, pc).toString())
                        ui.post {
                            val loi = j.optString("loi_moi", "")
                            val apk = j.optJSONObject("apk_moi")
                            val sb = StringBuilder()
                            if (loi.isNotEmpty() && loi != "null") sb.append("✔ Đã tải lõi $loi — mở lại app để dùng.\n")
                            if (apk != null) sb.append("Có APK mới ${apk.optString("ten")} (${apk.optString("mb")} MB): ${apk.optString("ly_do")}\n")
                            val gc = j.optString("ghi_chu", "")
                            if (sb.isEmpty()) sb.append(if (gc.isNotEmpty() && gc != "null") gc else "Đang là bản mới nhất.")
                            val d = AlertDialog.Builder(this).setTitle("Cập nhật").setMessage(sb.toString())
                            if (apk != null) d.setPositiveButton("Tải APK") { _, _ -> startActivity(Intent(Intent.ACTION_VIEW, android.net.Uri.parse(apk.optString("url")))) }
                            if (loi.isNotEmpty() && loi != "null") d.setNeutralButton("Mở lại app") { _, _ -> khoiDongLai() }
                            d.setNegativeButton("Đóng", null).show()
                        }
                    } catch (e: Exception) {
                        ui.post { AlertDialog.Builder(this).setTitle("Cập nhật").setMessage("Không nối được kênh cập nhật: ${e.message}\nDùng 'Từ file' nếu Claude đã gửi gói .zip.").setPositiveButton("Đóng", null).show() }
                    }
                }
            }
            .setNeutralButton("Từ file") { _, _ ->
                val i = Intent(Intent.ACTION_OPEN_DOCUMENT); i.addCategory(Intent.CATEGORY_OPENABLE); i.type = "*/*"
                startActivityForResult(i, maZip)
            }
            .setNegativeButton("Đóng", null).show()
    }

    private fun napZip(uri: android.net.Uri) {
        val dich = File(cacheDir, "capnhat.zip")
        contentResolver.openInputStream(uri)?.use { vao -> dich.outputStream().use { vao.copyTo(it) } }
        // 2.33.0: chọn nhầm file APK (có classes.dex bên trong) → chỉ đúng chỗ cài, không báo lỗi khó hiểu
        val laApk = try { java.util.zip.ZipFile(dich).use { it.getEntry("AndroidManifest.xml") != null && it.getEntry("classes.dex") != null } } catch (_: Exception) { false }
        if (laApk) {
            AlertDialog.Builder(this).setTitle("Đây là file cài app (APK)")
                .setMessage("File này không nạp ở đây. Mở app «File của bạn» → Tải về → bấm vào file CamLink….apk → Cập nhật.\n\nDữ liệu dự án giữ nguyên, không cần gỡ app cũ.")
                .setPositiveButton("Mở mục Tải về") { _, _ -> runCatching { startActivity(Intent(android.app.DownloadManager.ACTION_VIEW_DOWNLOADS)) } }
                .setNegativeButton("Đóng", null).show()
            return
        }
        try {
            val tb = core.callAttr("nap_cap_nhat_zip", dich.absolutePath).toString()
            AlertDialog.Builder(this).setTitle("Cập nhật").setMessage(tb).setPositiveButton("Mở lại app") { _, _ -> khoiDongLai() }.setNegativeButton("Để sau", null).show()
        } catch (e: Exception) {
            AlertDialog.Builder(this).setTitle("Cập nhật").setMessage("Không nạp được: ${e.message}").setPositiveButton("Đóng", null).show()
        }
    }

    private fun khoiDongLai() {
        val i = packageManager.getLaunchIntentForPackage(packageName)!!
        i.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_NEW_TASK)
        startActivity(i)
        finishAffinity()
        android.os.Process.killProcess(android.os.Process.myPid())
    }

    private fun guiFile(f: File, tieuDe: String) {
        val i = Intent(Intent.ACTION_SEND)
        i.type = "application/zip"
        i.putExtra(Intent.EXTRA_STREAM, FileProvider.getUriForFile(this, BuildConfig.APPLICATION_ID + ".files", f))
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        startActivity(Intent.createChooser(i, tieuDe))
    }

    private fun guiKetQua() {
        thread {      // 2.21.1: hỏi lõi ở luồng nền
            val fs = try { core.callAttr("file_ket_qua_moi_nhat").asList().map { File(it.toString()) } } catch (_: Exception) { emptyList<File>() }
            ui.post {
                if (isFinishing) return@post
                if (fs.isEmpty()) {
                    nhatKy.ghi("Chưa có kết quả nào để gửi.")
                    return@post
                }
                val uris = ArrayList<Uri>(fs.map { FileProvider.getUriForFile(this, BuildConfig.APPLICATION_ID + ".files", it) })
                val i = Intent(Intent.ACTION_SEND_MULTIPLE)
                i.type = "*/*"
                i.putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris)
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                startActivity(Intent.createChooser(i, "Gửi kết quả CamLink"))
            }
        }
    }

    // ================================================================= 2.4: GIAO DIỆN ĐỒ HOẠ (tuỳ chọn)
    // Trang chủ = thẻ trạng thái + 1 nút chính + 2 lối tắt; thanh tab dưới; việc ít dùng nằm ở tab "Thêm".
    // Mọi nút gọi lại ĐÚNG các hàm của giao diện chữ nên logic cài điểm / kiểm tra / LiteMark không đổi.
    private val M_NEN = "#F4F6F9"; private val M_THE = "#FFFFFF"; private val M_VIEN = "#E7ECF1"
    private val M_CHU = "#121C26"; private val M_MO = "#6A7885"; private val M_MO2 = "#9AA7B3"
    private val M_XANH = "#0D8F6F"; private val M_XANH_NEN = "#E5F4EF"; private val M_LAM = "#1667B8"; private val M_DO = "#D14343"

    private fun bo(mau: String, r: Int, vien: String? = null): android.graphics.drawable.GradientDrawable {
        val g = android.graphics.drawable.GradientDrawable()
        g.setColor(Color.parseColor(mau))
        g.cornerRadius = dp(r).toFloat()
        if (vien != null) g.setStroke(dp(1), Color.parseColor(vien))
        return g
    }

    private fun chu(s: CharSequence, co: Float, mau: String, dam: Boolean = false): TextView {
        val t = TextView(this)
        t.text = s
        t.textSize = co
        t.setTextColor(Color.parseColor(mau))
        if (dam) t.setTypeface(null, Typeface.BOLD)
        return t
    }

    private fun lpDoc(tren: Int = 0, duoi: Int = 0): LinearLayout.LayoutParams {
        val lp = LinearLayout.LayoutParams(-1, -2)
        lp.topMargin = dp(tren); lp.bottomMargin = dp(duoi)
        return lp
    }

    /** Đang chạy cài điểm / nhập file thì không cho bấm việc khác (giao diện chữ khoá nút, ở đây báo nhẹ). */
    private fun ban(): Boolean {
        if (dangChay.isEmpty()) return false
        android.widget.Toast.makeText(this, "Đang chạy: $dangChay — chờ xong đã", android.widget.Toast.LENGTH_SHORT).show()
        return true
    }

    /** Một hàng lớn: ô biểu tượng + tên + mô tả + mũi tên. Trả về (hàng, chấm đỏ). */
    private fun hang(bieu: String, ten: String, moTa: String, bam: () -> Unit): Pair<LinearLayout, android.view.View> {
        val h = LinearLayout(this)
        h.orientation = LinearLayout.HORIZONTAL
        h.gravity = android.view.Gravity.CENTER_VERTICAL
        h.background = bo(M_THE, 15, M_VIEN)
        h.setPadding(dp(14), dp(13), dp(14), dp(13))
        val ic = chu(bieu, 20f, M_CHU)
        ic.gravity = android.view.Gravity.CENTER
        ic.background = bo(M_XANH_NEN, 12)
        h.addView(ic, LinearLayout.LayoutParams(dp(42), dp(42)))
        val tx = LinearLayout(this)
        tx.orientation = LinearLayout.VERTICAL
        tx.addView(chu(ten, 15.5f, M_CHU, dam = true))
        if (moTa.isNotEmpty()) tx.addView(chu(moTa, 12.5f, M_MO))
        val lpTx = LinearLayout.LayoutParams(0, -2, 1f)
        lpTx.leftMargin = dp(13)
        h.addView(tx, lpTx)
        val cham = android.view.View(this)
        cham.background = bo(M_DO, 5)
        cham.visibility = android.view.View.GONE
        val lpC = LinearLayout.LayoutParams(dp(9), dp(9))
        lpC.rightMargin = dp(8)
        h.addView(cham, lpC)
        h.addView(chu("›", 22f, M_MO2))
        h.isClickable = true
        h.setOnClickListener { bam() }
        return Pair(h, cham)
    }

    private fun nhan(s: String): TextView {
        val t = chu(s.uppercase(), 11.5f, M_MO2, dam = true)
        t.letterSpacing = 0.06f
        t.setPadding(dp(2), dp(20), 0, dp(9))
        return t
    }

    private fun dauTrang(tieu: String, phu: String): LinearLayout {
        val hd = LinearLayout(this)
        hd.orientation = LinearLayout.HORIZONTAL
        hd.gravity = android.view.Gravity.CENTER_VERTICAL
        val mk = chu("📹", 19f, "#FFFFFF")
        mk.gravity = android.view.Gravity.CENTER
        val g = android.graphics.drawable.GradientDrawable(android.graphics.drawable.GradientDrawable.Orientation.TL_BR,
            intArrayOf(Color.parseColor(M_LAM), Color.parseColor(M_XANH)))
        g.cornerRadius = dp(11).toFloat()
        mk.background = g
        hd.addView(mk, LinearLayout.LayoutParams(dp(40), dp(40)))
        val c = LinearLayout(this)
        c.orientation = LinearLayout.VERTICAL
        c.addView(chu(tieu, 17f, M_CHU, dam = true))
        c.addView(chu(phu, 11.5f, M_MO2))
        val lp = LinearLayout.LayoutParams(0, -2, 1f)
        lp.leftMargin = dp(11)
        hd.addView(c, lp)
        return hd
    }

    private fun dungDoHoa() {
        val pb = packageManager.getPackageInfo(packageName, 0).versionName + " · lõi " + core.callAttr("phien_ban_loi").toString()
        gocDH = LinearLayout(this)
        gocDH.orientation = LinearLayout.VERTICAL
        gocDH.setBackgroundColor(Color.parseColor(M_NEN))
        dhTrang = android.widget.FrameLayout(this)
        gocDH.addView(dhTrang, LinearLayout.LayoutParams(-1, 0, 1f))

        // ---------- Trang chủ
        val c = LinearLayout(this)
        c.orientation = LinearLayout.VERTICAL
        c.setPadding(dp(18), dp(22), dp(18), dp(18))
        c.addView(dauTrang("CamLink", pb), lpDoc(duoi = 18))
        dhThe = LinearLayout(this)
        dhThe.orientation = LinearLayout.VERTICAL
        dhThe.background = bo(M_XANH_NEN, 18, M_VIEN)
        dhThe.setPadding(dp(18), dp(16), dp(18), dp(16))
        c.addView(dhThe, lpDoc(duoi = 14))
        dhTrangThai = chu("", 14.5f, "#FFFFFF", dam = true)
        dhTrangThai.setPadding(dp(14), dp(11), dp(14), dp(11))
        dhTrangThai.visibility = android.view.View.GONE
        dhTrangThai.setOnClickListener { xemNhatKy() }
        c.addView(dhTrangThai, lpDoc(duoi = 14))
        val chinh = chu("▶  Cài điểm này", 18f, "#FFFFFF", dam = true)
        chinh.gravity = android.view.Gravity.CENTER
        chinh.background = bo(M_LAM, 16)
        chinh.setPadding(dp(12), dp(17), dp(12), dp(17))
        chinh.elevation = dp(4).toFloat()
        chinh.setOnClickListener { if (!ban()) batDauChay() }
        c.addView(chinh, lpDoc())
        c.addView(nhan("Chuẩn bị trước khi cài"))
        val da = hang("📁", "Dự án & cấu hình", "") { chonTrang(5) }
        dhMoTaDuAn = (da.first.getChildAt(1) as LinearLayout).let { tx -> val m = chu("", 12.5f, M_MO); tx.addView(m); m }
        c.addView(da.first, lpDoc())
        c.addView(nhan("Việc thường dùng"))
        c.addView(hang("🔍", "Kiểm tra từ xa", "Soát cả dự án · sửa từ xa") { moKiemTra() }.first, lpDoc(duoi = 10))
        val gs = hang("🖥️", "Giám sát trực tiếp", "Xem hình mọi cam") { moGiamSatDH() }
        dhChamGS = gs.second
        c.addView(gs.first, lpDoc(duoi = 10))
        dhChu = ScrollView(this)
        dhChu.addView(c)
        dhTrang.addView(dhChu)

        // ---------- Trang "Thêm"
        val t = LinearLayout(this)
        t.orientation = LinearLayout.VERTICAL
        t.setPadding(dp(18), dp(22), dp(18), dp(18))
        t.addView(dauTrang("Thêm", "Việc ít dùng hơn"), lpDoc())
        fun them(bieu: String, ten: String, moTa: String, khoaKhiChay: Boolean = true, bam: () -> Unit) =
            t.addView(hang(bieu, ten, moTa) { if (!khoaKhiChay || !ban()) bam() }.first, lpDoc(duoi = 10))
        t.addView(nhan("Theo dõi & kết quả"))
        them("📑", "Hồ sơ hệ thống camera hiện tại", "Tự chụp, tự xuất khi cam lên", khoaKhiChay = false) { hoSoNghiemThu() }
        them("📈", "Theo dõi ổn định", "Cam rớt lúc nào, bao lâu", khoaKhiChay = false) { TheoDoi.danhSach(this) }
        them("🧩", "Sơ đồ + ảnh lần gần nhất", "Kết quả lần cài điểm vừa rồi", khoaKhiChay = false) { moSoDoGanNhat() }
        them("📤", "Gửi kết quả", "Zalo, Gmail…", khoaKhiChay = false) { guiKetQua() }
        them("📜", "Nhật ký lần chạy", "Từng bước app đã làm", khoaKhiChay = false) { xemNhatKy() }
        t.addView(nhan("Cài điểm"))
        them("📍", "Chọn điểm bằng tay", "Khi GPS không nhận đúng điểm") { chonDiem(chiKiemTra = false) }
        them("🛰", "Cài từ xa (có IP WAN)", "Nhập địa chỉ khách gửi — không cần có dự án") { caiTuXa() }
        them("🏠", "Nhà / xưởng (một địa điểm)", "Có đầu ghi hoặc cam lẻ · app tự cài", khoaKhiChay = false) { startActivity(Intent(this, DiaDiemActivity::class.java)) }
        them("📡", "Thu mẫu thiết bị", "Gặp modem / cam lạ") { thuMau() }
        them("🌐", "Thu mẫu đầu ghi từ xa", "Qua tên miền · chỉ đọc") { thuMauTuXa() }
        t.addView(nhan("Dự án & cài đặt"))
        them("📁", "Dự án", "File cấu hình từng dự án", khoaKhiChay = false) { chonTrang(5) }
        them("⚙️", "Cài đặt chung", "User/pass mặc định · tự cài", khoaKhiChay = false) { chonTrang(6) }
        them("📨", "Gửi mẫu cấu hình về CamLink", "Bật / tắt · xem gửi những gì", khoaKhiChay = false) { caiDatGuiMau() }
        them("📊", "Tỉ lệ cài trọn", "Bao nhiêu điểm app cài xong ngay lần đầu, mất mấy phút", khoaKhiChay = false) {
            thread {      // 2.22.1: số do app tự đếm từ mọi lượt cài
                val chu = try { core.callAttr("thong_ke_cai_chu").toString() } catch (e: Exception) { "Chưa đọc được số liệu." }
                ui.post { if (!isFinishing) AlertDialog.Builder(this).setTitle("Tỉ lệ cài trọn").setMessage(chu).setPositiveButton("Đóng", null).show() }
            }
        }
        them("🔒", "Chính sách quyền riêng tư", "CamLink thu gì, không thu gì", khoaKhiChay = false) {
            AlertDialog.Builder(this).setTitle("Chính sách quyền riêng tư").setMessage(try { core.callAttr("chinh_sach").toString() } catch (e: Exception) { "" }).setPositiveButton("Đóng", null).show()
        }
        them("⬆️", "Cập nhật", "Lõi vài trăm KB; APK chỉ khi cần") { capNhat() }
        them("📘", "Hướng dẫn sử dụng", "", khoaKhiChay = false) { startActivity(Intent(this, HuongDanActivity::class.java)) }
        them("☰", "Đổi sang giao diện chữ", "Giao diện cũ, đủ mọi nút", khoaKhiChay = false) { datGiaoDien(false) }
        dhThem = ScrollView(this)
        dhThem.addView(t)
        dhThem.visibility = android.view.View.GONE
        dhTrang.addView(dhThem)
        dhDuAn = LinearLayout(this)
        dhDuAn.orientation = LinearLayout.VERTICAL
        dhDuAn.visibility = android.view.View.GONE
        dhTrang.addView(dhDuAn)
        dhCaiDat = ScrollView(this)
        dhCaiDat.visibility = android.view.View.GONE
        dhTrang.addView(dhCaiDat)

        // ---------- Thanh tab dưới
        val vach = android.view.View(this)
        vach.setBackgroundColor(Color.parseColor(M_VIEN))
        gocDH.addView(vach, LinearLayout.LayoutParams(-1, dp(1)))
        val nav = LinearLayout(this)
        nav.orientation = LinearLayout.HORIZONTAL
        nav.setBackgroundColor(Color.parseColor(M_THE))
        fun tab(bieu: String, ten: String, bam: () -> Unit) {
            val b = chu("$bieu\n$ten", 11.5f, M_MO2, dam = true)
            b.gravity = android.view.Gravity.CENTER
            b.setLineSpacing(dp(3).toFloat(), 1f)
            b.setPadding(dp(2), dp(9), dp(2), dp(11))
            b.setOnClickListener { bam() }
            dhTab.add(b)
            nav.addView(b, LinearLayout.LayoutParams(0, -2, 1f))
        }
        tab("🏠", "Trang chủ") { chonTrang(0) }
        tab("🔍", "Kiểm tra") { moKiemTra() }
        tab("🖥️", "Giám sát") { moGiamSatDH() }
        tab("🔐", "Quản trị") { startActivity(Intent(this, QuanTriActivity::class.java)) }
        tab("⋯", "Thêm") { chonTrang(4) }
        gocDH.addView(nav, LinearLayout.LayoutParams(-1, -2))
        chonTrang(0)
    }

    private fun chonTrang(i: Int) {
        dhChu.visibility = if (i == 0) android.view.View.VISIBLE else android.view.View.GONE
        dhThem.visibility = if (i == 4) android.view.View.VISIBLE else android.view.View.GONE
        dhDuAn.visibility = if (i == 5) android.view.View.VISIBLE else android.view.View.GONE
        dhCaiDat.visibility = if (i == 6) android.view.View.VISIBLE else android.view.View.GONE
        if (i == 5) dungTrangDuAn()
        if (i == 6) dungTrangCaiDat()
        dhTab.forEachIndexed { k, b -> b.setTextColor(Color.parseColor(if (k == i) M_XANH else M_MO2)) }
        if (i == 0) lamMoiTrangChu()
    }

    private fun datGiaoDien(dh: Boolean, luu: Boolean = true) {
        doHoa = dh
        if (luu) getSharedPreferences("camlink", MODE_PRIVATE).edit().putBoolean("do_hoa", dh).apply()
        if (dh) { chonTrang(0); setContentView(gocDH) } else setContentView(gocChu)
    }

    private fun moKiemTra() {
        if (ban()) return
        if (sanSang()) startActivity(Intent(this, TuXaActivity::class.java))
    }

    /** MỘT chỗ duy nhất cho hồ sơ hệ thống camera hiện tại (Huan chốt 26/11: nằm trong phần hồ sơ, không làm rối màn hình). File do lõi TỰ xuất sau mỗi lượt
     *  kiểm tra từ xa / sau khi cài xong điểm — ở đây chỉ mở hoặc gửi. Chỉ liệt kê dự án đã cài cam. */
    private fun hoSoNghiemThu() {
        thread {      // 2.21.1: chỉ ĐỌC danh sách (không vẽ gì) nên hiện ngay; bấm dự án nào mới lập hồ sơ dự án đó
            val ds = try { org.json.JSONArray(core.callAttr("ho_so_ds").toString()) } catch (_: Exception) { org.json.JSONArray() }
            ui.post {
                if (isFinishing) return@post
                if (ds.length() == 0) {
                    AlertDialog.Builder(this).setTitle("Hồ sơ hệ thống camera hiện tại").setMessage("Chưa có dự án nào đã cài cam.\nCài xong điểm đầu tiên là hồ sơ tự có ở đây.")
                        .setPositiveButton("Đóng", null).show()
                    return@post
                }
                val nhan = Array(ds.length()) { i -> ds.getJSONObject(i).let { d ->
                    d.optString("ten") + "\n" + (if (d.optInt("chua") == 0 && d.optInt("cam") > 0) "✔" else "⚠") +
                        " Đạt ${d.optInt("dat")}/${d.optInt("cam")} cam · " +
                        (if (d.optString("tep").isEmpty()) "chưa lập — bấm để lập"
                         else if (d.optBoolean("can_ve")) "bản cũ — bấm để cập nhật"
                         else "cập nhật ${d.optString("luc")}") } }
                AlertDialog.Builder(this).setTitle("Hồ sơ hệ thống camera hiện tại")
                    .setItems(nhan) { _, i ->
                        val d = ds.getJSONObject(i)
                        if (!d.optBoolean("can_ve") && d.optString("tep").isNotEmpty()) TheoDoi.moPdf(this, d.optString("tep"), "Hồ sơ hệ thống camera hiện tại")
                        else lapHoSo(d.optString("ma"), d.optString("ten"))
                    }
                    .setNegativeButton("Đóng", null).show()
            }
        }
    }

    /** 2.21.1 — lập / cập nhật hồ sơ MỘT dự án ở luồng nền. Hộp tiến độ hiện % liên tục và không bấm ra ngoài được (chặn bấm trùng);
     *  lõi cũng chỉ cho một lượt vẽ một lúc: đang có lượt khác thì hộp này chờ rồi lấy file. */
    private fun lapHoSo(ma: String, ten: String) {
        val tv = TextView(this)
        tv.text = "Đang chuẩn bị…"
        tv.textSize = 15f
        tv.setPadding(dp(22), dp(14), dp(22), dp(8))
        val pb = android.widget.ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal)
        pb.max = 100
        val khung = LinearLayout(this)
        khung.orientation = LinearLayout.VERTICAL
        khung.addView(tv)
        val lpPb = LinearLayout.LayoutParams(-1, -2)
        lpPb.setMargins(dp(22), 0, dp(22), dp(16))
        khung.addView(pb, lpPb)
        val hop = AlertDialog.Builder(this).setTitle("Đang lập hồ sơ · $ten").setView(khung).setCancelable(false).show()
        val xong = java.util.concurrent.atomic.AtomicBoolean(false)
        thread {      // hỏi tiến độ ở luồng nền, chỉ đưa con số lên màn hình
            while (!xong.get()) {
                val t = try { org.json.JSONObject(core.callAttr("ho_so_tien_do").toString()) } catch (_: Exception) { org.json.JSONObject() }
                ui.post {
                    if (!xong.get() && t.optBoolean("chay")) {
                        pb.progress = t.optInt("phan_tram")
                        tv.text = "Đang ${t.optString("buoc")} · ${t.optInt("phan_tram")}%"
                    }
                }
                try { Thread.sleep(300) } catch (_: Exception) {}
            }
        }
        thread {
            var r = org.json.JSONObject()
            for (lan in 0 until 600) {      // lõi đang lập hồ sơ khác (tự cập nhật sau lượt kiểm) → chờ tới lượt, tối đa 5 phút
                r = try { org.json.JSONObject(core.callAttr("ho_so_mo", ma).toString()) } catch (e: Exception) { org.json.JSONObject().put("loi", e.message ?: "lỗi") }
                if (!r.optBoolean("ban")) break
                try { Thread.sleep(500) } catch (_: Exception) {}
            }
            xong.set(true)
            ui.post {
                try { hop.dismiss() } catch (_: Exception) {}
                if (isFinishing) return@post
                val f = r.optString("tep")
                if (f.isEmpty()) android.widget.Toast.makeText(this, "Chưa lập được hồ sơ: " + r.optString("loi").ifEmpty { "app đang bận, thử lại sau ít phút" }, android.widget.Toast.LENGTH_LONG).show()
                else TheoDoi.moPdf(this, f, "Hồ sơ hệ thống camera hiện tại")
            }
        }
    }

    /** Bấm thẻ "x/y cam · n điểm lỗi": app ĐÃ biết điểm nào lỗi nên vào thẳng điểm đó và tự sửa từ xa — không hỏi lại dự án (Huan chốt 26/11). */
    private fun moDiemLoi(chiMa: String) {
        if (ban() || !sanSang()) return
        val het = try { org.json.JSONArray(core.callAttr("diem_loi_tat_ca").toString()) } catch (_: Exception) { org.json.JSONArray() }
        val dl = org.json.JSONArray()
        for (i in 0 until het.length()) if (het.getJSONObject(i).optString("ma") == chiMa) dl.put(het.getJSONObject(i))
        fun vao(d: org.json.JSONObject) = startActivity(Intent(this, TuXaActivity::class.java)
            .putExtra("ma", d.optString("ma")).putExtra("toi_diem", d.optString("stt")).putExtra("tu_sua", true))
        when {
            dl.length() == 1 -> vao(dl.getJSONObject(0))
            dl.length() > 1 -> {
                val nhan = Array(dl.length()) { i -> dl.getJSONObject(i).let { d ->
                    (if (d.optString("muc") == "do") "🔴 " else "🟡 ") + "${d.optString("du_an")} — điểm ${d.optString("stt")}. ${d.optString("ten")}\n${d.optString("tong")}" } }
                AlertDialog.Builder(this).setTitle("${dl.length()} điểm đang lỗi — chọn điểm để sửa")
                    .setItems(nhan) { _, i -> vao(dl.getJSONObject(i)) }
                    .setNegativeButton("Đóng", null).show()
            }
            else -> {      // không có điểm lỗi: mở thẳng dự án vừa kiểm gần nhất
                val i = Intent(this, TuXaActivity::class.java)
                if (chiMa.isNotEmpty()) i.putExtra("ma", chiMa)
                startActivity(i)
            }
        }
    }

    /** Thẻ trạng thái: đọc kết quả kiểm gần nhất đã lưu (không chạm mạng). Chưa có dữ liệu thì chỉ đúng bước cần làm. */
    private fun lamMoiTrangChu() {
        if (!::dhThe.isInitialized) return
        if (dhDuAn.visibility == android.view.View.VISIBLE) dungTrangDuAn()
        if (dhCaiDat.visibility == android.view.View.VISIBLE) dungTrangCaiDat()
        dhMoTaDuAn.text = try {
            val q = org.json.JSONObject(core.callAttr("tom_tat_du_an").toString())
            val n = q.getJSONArray("du_an").length()
            if (n == 0) "Chưa có file cấu hình — bấm để nạp" else "$n dự án · " + (if (q.optBoolean("co_cam_pw")) "user/pass đã lưu" else "chưa nhập pass cam")
        } catch (_: Exception) { "File cấu hình · user/pass mặc định" }
        dhThe.removeAllViews()
        dhThe.setOnClickListener(null)
        dhThe.isClickable = false
        dhChamGS.visibility = android.view.View.GONE
        val coFile = core.callAttr("co_du_lieu").toBoolean()
        val coPass = core.callAttr("co_cai_dat").toBoolean()
        fun buoc(so: String, ten: String, moTa: String, nhanNut: String, bam: () -> Unit) {
            dhThe.addView(chu(so, 12f, M_XANH, dam = true))
            dhThe.addView(chu(ten, 21f, M_CHU, dam = true))
            dhThe.addView(chu(moTa, 13f, M_MO), lpDoc(tren = 2, duoi = 12))
            val n = chu(nhanNut, 14.5f, "#FFFFFF", dam = true)
            n.gravity = android.view.Gravity.CENTER
            n.background = bo(M_XANH, 12)
            n.setPadding(dp(12), dp(11), dp(12), dp(11))
            n.setOnClickListener { if (!ban()) bam() }
            dhThe.addView(n, lpDoc())
        }
        if (!coFile) { buoc("BƯỚC 1 / 2", "Thêm dự án", "Chọn file khảo sát Excel của dự án.", "📁  Chọn file Excel") { moFile() }; return }
        if (!coPass) { buoc("BƯỚC 2 / 2", "Nhập user / pass", "Của cam và modem — nhập một lần, app nhớ.", "🔑  Nhập user / pass") { hopCaiDat() }; return }
        // 2.33.1 (anh Huan 16/12): tiến độ của ĐÚNG MỘT dự án — cam đã cài / tổng cam dự án · %; không cộng dự án khác
        val j = try { org.json.JSONObject(core.callAttr("trang_chu").toString()) } catch (e: Exception) { org.json.JSONObject() }
        val ma = j.optString("ma"); val nhieu = j.optInt("so_du_an") > 1
        val tong = j.optInt("tong"); val xong = j.optInt("da_cai"); val loi = j.optInt("diem_loi"); val pt = j.optInt("pt")
        val ten = chu(j.optString("ten") + (if (nhieu) "  ▾" else ""), 15f, M_CHU, dam = true)
        if (nhieu) { ten.setPadding(0, dp(2), 0, dp(6)); ten.setOnClickListener { doiDuAnTrangChu(j) } }
        dhThe.addView(ten)
        if (tong == 0) {
            dhThe.addView(chu("Sẵn sàng", 30f, M_XANH, dam = true))
            dhThe.addView(chu("${j.optInt("diem")} điểm · chưa ghi số cam", 13f, M_MO), lpDoc(tren = 2))
            dhThe.addView(chu("Tới điểm: vào WiFi modem rồi bấm Cài điểm này.", 13f, M_MO), lpDoc(tren = 8))
            return
        }
        val lon = android.text.SpannableString("$xong/$tong cam đã cài · $pt% ›")
        lon.setSpan(android.text.style.ForegroundColorSpan(Color.parseColor(M_XANH)), 0, xong.toString().length, 0)
        lon.setSpan(android.text.style.RelativeSizeSpan(0.55f), "$xong/$tong".length, lon.length, 0)
        val soTo = chu(lon, 34f, M_CHU, dam = true)
        soTo.setOnClickListener { chiTietTienDo(ma) }
        dhThe.addView(soTo)
        val thanh = android.widget.ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal)
        thanh.max = tong; thanh.progress = xong
        thanh.progressTintList = android.content.res.ColorStateList.valueOf(Color.parseColor(M_XANH))
        dhThe.addView(thanh, LinearLayout.LayoutParams(-1, dp(10)).apply { topMargin = dp(4) })
        val h = LinearLayout(this)
        h.orientation = LinearLayout.HORIZONTAL
        fun o(so: String, nhan: String, mau: String, nang: Float) {
            val v = LinearLayout(this)
            v.orientation = LinearLayout.VERTICAL
            val s = chu(so, 17f, mau, dam = true)
            s.maxLines = 1; s.ellipsize = android.text.TextUtils.TruncateAt.END
            v.addView(s)
            v.addView(chu(nhan, 12f, M_MO))
            h.addView(v, LinearLayout.LayoutParams(0, -2, nang))
        }
        o((tong - xong).toString(), "cam chưa cài", M_CHU, 1f)
        o(j.optInt("dang_len").toString(), "cam đang lên", M_XANH, 1f)
        o(loi.toString(), "điểm lỗi", if (loi > 0) M_DO else M_CHU, 1f)
        dhThe.addView(h, lpDoc(tren = 12))
        dhThe.addView(chu(if (dangDo) "⏳ Đang dò tên miền các điểm…" else if (j.optString("luc").isEmpty()) "Chưa dò lần nào" else (if (j.optBoolean("vua_do")) "Dò tên miền lúc " else "Kiểm từ xa lúc ") + j.optString("luc"), 12f, M_MO), lpDoc(tren = 8))
        if (j.optInt("chua_ghi_so") > 0) dhThe.addView(chu("${j.optInt("chua_ghi_so")} điểm chưa ghi số cam nên chưa tính vào tổng", 12f, M_MO), lpDoc(tren = 8))
        j.optJSONObject("vua_cai")?.let { v ->      // 2.33.3: cài xong thoát ra vẫn tìm lại được hình ngay
            val n = chu("🆕 Vừa cài: ${v.optString("so")} · ${v.optString("ten")} (${v.optString("luc")})  ▶ Xem hình", 14f, M_LAM, dam = true)
            n.background = bo("#FFFFFF", 12); n.setPadding(dp(12), dp(10), dp(12), dp(10))
            n.setOnClickListener {
                if (ban() || !sanSang()) return@setOnClickListener
                maGiamSatDangMo = ma
                val f = File(cacheDir, "giamsat.json")
                f.writeText(try { core.callAttr("giam_sat_ds", ma).toString().ifEmpty { "{\"diem\":[]}" } } catch (_: Exception) { "{\"diem\":[]}" })
                startActivityForResult(Intent(this, GiamSatActivity::class.java).putExtra("file", f.absolutePath).putExtra("ma", ma).putExtra("mo_diem", v.optString("stt")), maGiamSatDH)
            }
            dhThe.addView(n, lpDoc(tren = 10))
        }
        dhThe.setOnClickListener { moDiemLoi(ma) }
        if (loi > 0) dhChamGS.visibility = android.view.View.VISIBLE
    }

    /** 2.33.3: a/b gồm những điểm nào, dựa vào đâu. Bấm một điểm để sửa số cam đã cài. */
    private fun chiTietTienDo(ma: String) {
        val ds = try { org.json.JSONArray(core.callAttr("chi_tiet_tien_do", ma).toString()) } catch (e: Exception) { nhatKy.ghi("⚠ " + (e.message ?: "")); return }
        val dong = Array<CharSequence>(ds.length()) {
            val r = ds.getJSONObject(it); val cai = r.optInt("cai"); val tong = r.optInt("tong"); val cc = r.optString("can_cu")
            if (r.optBoolean("mat")) "⚪ ${r.optString("ten")}: không còn trên LiteMark, không tính" + (if (cai > 0) " (từng cài $cai cam)" else "")
            else (if (r.optBoolean("chua_ghi")) "⚠" else if (cai >= tong) "✅" else if (cai > 0) "🟡" else "⬜") + " ${r.optString("so_hien")} · ${r.optString("ten")}: " +
                (if (r.optBoolean("chua_ghi")) "LiteMark chưa ghi số cam" else "$cai/$tong") + (if (cc.isNotEmpty()) "\n$cc" else "")
        }
        AlertDialog.Builder(this).setTitle("Cam đã cài từng điểm (bấm để sửa)")
            .setItems(dong) { _, i ->
                val r = ds.getJSONObject(i); val tong = r.optInt("tong")
                if (r.optBoolean("mat")) { chiTietTienDo(ma); return@setItems }
                // 19/12 (anh Huan: "điểm 15 chỉ có 2 cam, app ghi 3"): số cam CỦA ĐIỂM cũng sửa được ngay tại đây
                val suaSo = {
                    AlertDialog.Builder(this).setTitle("${r.optString("so_hien")} · ${r.optString("ten")}: thực tế có mấy cam?")
                        .setItems(arrayOf<CharSequence>("1 cam", "2 cam", "3 cam", "4 cam")) { _, n ->
                            try { nhatKy.ghi("✎ " + core.callAttr("sua_so_cam", ma, r.optString("stt"), n + 1).toString()) } catch (e: Exception) { nhatKy.ghi("⚠ " + (e.message ?: "")) }
                            lamMoiTrangChu(); chiTietTienDo(ma)
                        }.setNegativeButton("Đóng") { _, _ -> chiTietTienDo(ma) }.show()
                }
                if (tong == 0) { suaSo(); return@setItems }
                AlertDialog.Builder(this).setTitle("${r.optString("so_hien")} · ${r.optString("ten")}: đã cài mấy cam?")
                    .setItems(Array<CharSequence>(tong + 1) { "$it/$tong cam" }) { _, n ->
                        try { core.callAttr("dat_da_cai", ma, r.optString("stt"), n) } catch (e: Exception) { nhatKy.ghi("⚠ " + (e.message ?: "")) }
                        lamMoiTrangChu(); chiTietTienDo(ma)
                    }.setNeutralButton("Điểm không phải $tong cam") { _, _ -> suaSo() }
                    .setNegativeButton("Đóng", null).show()
            }.setNegativeButton("Đóng", null).show()
    }

    @Volatile private var dangDo = false
    /** 2.33.3 (anh Huan 16/12 18:07): mở app là dò DDNS của dự án đang xem, cập nhật số cam và tự lấy hình cam mới lên. Đang cài điểm thì không chen vào. */
    private fun doDdns() {
        if (dangDo || dangChay.isNotEmpty() || !dangHien || !::dhThe.isInitialized || !doHoa) return
        val ma = try { org.json.JSONObject(core.callAttr("trang_chu").toString()).optString("ma") } catch (_: Exception) { "" }
        if (ma.isEmpty()) return
        dangDo = true; lamMoiTrangChu()
        Thread {
            val r = try { core.callAttr("do_ddns", ma).toString() } catch (e: Exception) { e.message ?: "" }
            android.util.Log.i("CamAI", "DODDNS $r")
            ui.post { dangDo = false; if (!isFinishing) lamMoiTrangChu() }
        }.start()
    }

    private fun doiDuAnTrangChu(j: org.json.JSONObject) {
        val ds = j.optJSONArray("ds") ?: return
        val ten = Array(ds.length()) { ds.getJSONObject(it).optString("ten") }
        AlertDialog.Builder(this).setTitle("Xem tiến độ dự án nào?")
            .setItems(ten) { _, i -> try { core.callAttr("chon_du_an", ds.getJSONObject(i).optString("ma")) } catch (_: Exception) {}; lamMoiTrangChu(); doDdns() }
            .setNegativeButton("Đóng", null).show()
    }

    // ---------------- 2.12: trang Dự án — đầu trang cố định (nút thêm, cài đặt chung, lọc, tìm), danh sách từng dòng gọn
    private var dhLoc = "dang"                          // dang = đang thi công · xong = hoàn thành · tat = tất cả
    private var dhTim = ""
    private val dhMo = mutableSetOf<String>()           // dự án đang bung chi tiết
    private var dhDs: LinearLayout? = null
    private var dhDuLieu = org.json.JSONObject()

    private fun theTrang(): LinearLayout {
        val v = LinearLayout(this)
        v.orientation = LinearLayout.VERTICAL
        v.background = bo(M_THE, 15, M_VIEN)
        v.setPadding(dp(15), dp(13), dp(15), dp(13))
        return v
    }

    private fun dongTrang(v: LinearLayout, ten: String, gia: String, mau: String = M_CHU) {
        val h = LinearLayout(this)
        h.orientation = LinearLayout.HORIZONTAL
        h.addView(chu(ten, 13f, M_MO), LinearLayout.LayoutParams(0, -2, 1f))
        h.addView(chu(gia, 13f, mau, dam = true))
        v.addView(h, lpDoc(tren = 5))
    }

    private fun nutTrang(s: String, mau: String = M_LAM, bam: () -> Unit): TextView {
        val n = chu(s, 14.5f, "#FFFFFF", dam = true)
        n.gravity = android.view.Gravity.CENTER
        n.background = bo(mau, 12)
        n.setPadding(dp(12), dp(12), dp(12), dp(12))
        n.setOnClickListener { if (!ban()) bam() }
        return n
    }

    /** Trang Dự án: phần trên CỐ ĐỊNH không cuộn (＋ Dự án mới · Cài đặt chung · nhãn lọc · ô tìm); bên dưới là danh sách cuộn. */
    private fun dungTrangDuAn() {
        thread {      // 2.21.1: đọc dự án ở luồng nền rồi mới dựng trang — lõi đang bận thì màn hình không đứng
            val j = try { org.json.JSONObject(core.callAttr("tom_tat_du_an").toString()) } catch (_: Exception) { org.json.JSONObject() }
            ui.post { if (!isFinishing) { dhDuLieu = j; dungTrangDuAnVoi() } }
        }
    }

    private fun dungTrangDuAnVoi() {
        dhDuAn.removeAllViews()
        val ds = dhDuLieu.optJSONArray("du_an") ?: org.json.JSONArray()
        var soDang = 0; var soXong = 0
        for (i in 0 until ds.length()) if (ds.getJSONObject(i).optBoolean("hoan_thanh")) soXong++ else soDang++
        val nhieu = ds.length() > 8      // ít dự án: một danh sách hai nhóm, không cần nhãn lọc / ô tìm
        if (!nhieu || (dhLoc == "dang" && soDang == 0 && soXong > 0)) dhLoc = "tat"

        val dau = LinearLayout(this)
        dau.orientation = LinearLayout.VERTICAL
        dau.setPadding(dp(18), dp(22), dp(18), dp(6))
        // tiêu đề + nút thêm dự án (luôn thấy, không bị danh sách đẩy đi)
        val h = LinearLayout(this)
        h.orientation = LinearLayout.HORIZONTAL
        h.gravity = android.view.Gravity.CENTER_VERTICAL
        val tieu = LinearLayout(this); tieu.orientation = LinearLayout.VERTICAL
        tieu.addView(chu("Dự án", 20f, M_CHU, dam = true))
        tieu.addView(chu("${ds.length()} dự án · $soDang đang làm · $soXong hoàn thành", 12f, M_MO2))
        h.addView(tieu, LinearLayout.LayoutParams(0, -2, 1f))
        val them = chu("＋ Thêm dự án", 14f, "#FFFFFF", dam = true)
        them.background = bo(M_LAM, 20)
        them.setPadding(dp(14), dp(10), dp(14), dp(10))
        them.setOnClickListener {
            if (!ban()) AlertDialog.Builder(this).setTitle("Thêm dự án từ đâu?")
                .setItems(arrayOf("📁  Từ file Excel khảo sát", "🔗  Nhận từ LiteMark")) { _, i ->
                    if (i == 0) moFile() else startActivity(Intent(this, TuXaActivity::class.java))
                }.setNegativeButton("Đóng", null).show()
        }
        h.addView(them)
        dau.addView(h, lpDoc(duoi = 10))
        // cài đặt chung: user/pass mặc định + tự cài (tách khỏi danh sách)
        val cd = hang("⚙️", "Cài đặt chung",
            "Cam ${dhDuLieu.optString("cam_user", "admin")}" + (if (dhDuLieu.optBoolean("co_cam_pw")) "" else " (CHƯA có pass)") +
            " · WiFi ${dhDuLieu.optString("wifi_ten").ifEmpty { "chưa nhập" }} · Tự cài ${if (batTuDong()) "bật" else "tắt"}") { chonTrang(6) }
        if (!dhDuLieu.optBoolean("co_cam_pw")) cd.second.visibility = android.view.View.VISIBLE
        dau.addView(cd.first, lpDoc(duoi = 10))
        if (nhieu) {      // nhiều dự án mới cần nhãn lọc + ô tìm
            val loc = LinearLayout(this)
            loc.orientation = LinearLayout.HORIZONTAL
            fun nhanLoc(ma: String, ten: String) {
                val chon = dhLoc == ma
                val t = chu(ten, 13f, if (chon) "#FFFFFF" else M_MO, dam = true)
                t.gravity = android.view.Gravity.CENTER
                t.background = bo(if (chon) M_XANH else M_THE, 18, if (chon) null else M_VIEN)
                t.setPadding(dp(10), dp(8), dp(10), dp(8))
                t.setOnClickListener { dhLoc = ma; dungTrangDuAnVoi() }
                val lp = LinearLayout.LayoutParams(0, -2, 1f); lp.rightMargin = dp(6)
                loc.addView(t, lp)
            }
            nhanLoc("tat", "Tất cả · ${ds.length()}")
            nhanLoc("dang", "Đang làm · $soDang")
            nhanLoc("xong", "Hoàn thành · $soXong")
            dau.addView(loc, lpDoc(duoi = 8))
            val o = EditText(this)
            o.hint = "🔎 Tìm theo tên dự án"
            o.setText(dhTim)
            o.textSize = 14f
            o.setSingleLine(true)
            o.background = bo(M_THE, 12, M_VIEN)
            o.setPadding(dp(12), dp(9), dp(12), dp(9))
            o.addTextChangedListener(object : android.text.TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                override fun afterTextChanged(s: android.text.Editable?) { dhTim = s?.toString() ?: ""; veDsDuAn() }      // chỉ vẽ lại danh sách, giữ con trỏ ô tìm
            })
            dau.addView(o, lpDoc(duoi = 6))
        } else dhTim = ""
        dhDuAn.addView(dau)

        val cuon = ScrollView(this)
        val l = LinearLayout(this)
        l.orientation = LinearLayout.VERTICAL
        l.setPadding(dp(18), dp(2), dp(18), dp(18))
        cuon.addView(l)
        dhDs = l
        dhDuAn.addView(cuon, LinearLayout.LayoutParams(-1, 0, 1f))
        veDsDuAn()
    }

    private fun khongDau(x: String) = java.text.Normalizer.normalize(x.lowercase(), java.text.Normalizer.Form.NFD).replace(Regex("\\p{M}+"), "").replace('đ', 'd')

    // ---- 2.12.19: GHIM · MODEM · CAM — cam nằm ở ghim khác ghim đặt modem (một modem gánh 2 cam ở 2 vị trí). App KHÔNG tự đoán: hỏi rồi mới ghi.
    private var dangHoiChung = false

    private fun napLaiDuAn() {
        dhDuLieu = try { org.json.JSONObject(core.callAttr("tom_tat_du_an").toString()) } catch (_: Exception) { org.json.JSONObject() }
        veDsDuAn()
    }

    /** Điểm A quét được nhiều cam hơn kế hoạch và có ghim B chưa có tên miền: hỏi MỘT lần cho mỗi cặp. */
    private fun hoiChung() {
        if (dangHoiChung) return
        val ds = dhDuLieu.optJSONArray("du_an") ?: return
        for (i in 0 until ds.length()) {
            val ma = ds.getJSONObject(i).optString("ma")
            val gy = try { org.json.JSONArray(core.callAttr("goi_y_chung", ma).toString()) } catch (_: Exception) { continue }
            if (gy.length() == 0) continue
            val g = gy.getJSONObject(0)
            val a = g.optString("a"); val b = g.optString("b"); val cam = g.optInt("cam"); val m = g.optInt("m")
            dangHoiChung = true
            AlertDialog.Builder(this)
                .setTitle("Ghim dùng chung modem?")
                .setMessage("${ds.getJSONObject(i).optString("ten")}\n\nĐiểm $a. ${g.optString("ten_a")} quét được nhiều cam hơn số ghi trên ghim.\n" +
                    "Ghim $b. ${g.optString("ten_b")} chưa có tên miền" + (if (m >= 0) ", cách điểm $a khoảng $m m" else "") + ".\n\n" +
                    "Ghim $b dùng chung modem với điểm $a (cam số $cam)?")
                .setPositiveButton("Đúng") { _, _ ->
                    val loi = try { core.callAttr("dat_chung", ma, b, a, cam).toString() } catch (e: Exception) { e.message ?: "lỗi" }
                    if (loi.isNotEmpty()) android.widget.Toast.makeText(this, loi, android.widget.Toast.LENGTH_LONG).show()
                    dangHoiChung = false; napLaiDuAn()
                }
                .setNegativeButton("Không phải") { _, _ ->
                    try { core.callAttr("tu_choi_chung", ma, b) } catch (_: Exception) {}
                    dangHoiChung = false; napLaiDuAn()
                }
                .setOnCancelListener { dangHoiChung = false }
                .show()
            return
        }
    }

    /** Chọn tay: ghim nào dùng chung modem với điểm nào (hoặc gỡ khi bấm nhầm). */
    private fun chonChung(ma: String) {
        val j = try { org.json.JSONObject(core.callAttr("ds_chon_chung", ma).toString()) } catch (_: Exception) { return }
        val b = j.optJSONArray("b") ?: org.json.JSONArray(); val a = j.optJSONArray("a") ?: org.json.JSONArray(); val go = j.optJSONArray("go") ?: org.json.JSONArray()
        val nhan = ArrayList<String>()
        for (i in 0 until b.length()) nhan.add("Ghim ${b.getJSONObject(i).optString("stt")}. ${b.getJSONObject(i).optString("ten")} — chưa có modem riêng")
        for (i in 0 until go.length()) nhan.add("↩ Gỡ: ghim ${go.getJSONObject(i).optString("stt")}. ${go.getJSONObject(i).optString("ten")} đang dùng chung modem điểm ${go.getJSONObject(i).optString("a")}")
        if (nhan.isEmpty()) { android.widget.Toast.makeText(this, "Không có ghim nào thiếu tên miền.", android.widget.Toast.LENGTH_SHORT).show(); return }
        AlertDialog.Builder(this).setTitle("Ghim nào dùng chung modem điểm khác?")
            .setItems(nhan.toTypedArray()) { _, k ->
                if (k >= b.length()) {
                    try { core.callAttr("bo_chung", ma, go.getJSONObject(k - b.length()).optString("stt")) } catch (_: Exception) {}
                    napLaiDuAn()
                    return@setItems
                }
                val sttB = b.getJSONObject(k).optString("stt")
                val nhanA = Array(a.length()) { i -> "Điểm ${a.getJSONObject(i).optString("stt")}. ${a.getJSONObject(i).optString("ten")} → cam số ${a.getJSONObject(i).optInt("cam")}" }
                AlertDialog.Builder(this).setTitle("Ghim $sttB dùng modem của điểm nào?")
                    .setItems(nhanA) { _, i ->
                        val loi = try { core.callAttr("dat_chung", ma, sttB, a.getJSONObject(i).optString("stt"), a.getJSONObject(i).optInt("cam")).toString() } catch (e: Exception) { e.message ?: "lỗi" }
                        if (loi.isNotEmpty()) android.widget.Toast.makeText(this, loi, android.widget.Toast.LENGTH_LONG).show()
                        napLaiDuAn()
                    }
                    .setNegativeButton("Đóng", null).show()
            }
            .setNegativeButton("Đóng", null).show()
    }

    /** Danh sách dự án: hai nhóm (Đang làm · Hoàn thành); mỗi dự án MỘT DÒNG ghi trạng thái theo VIỆC CẦN LÀM; bấm dòng bung chi tiết + nút việc tiếp theo. */
    private fun veDsDuAn() {
        val l = dhDs ?: return
        l.removeAllViews()
        val ds = dhDuLieu.optJSONArray("du_an") ?: org.json.JSONArray()
        ui.post { hoiChung() }
        if (ds.length() == 0) {
            val v = theTrang()
            v.addView(chu("Chưa có dự án nào", 15.5f, M_CHU, dam = true))
            v.addView(chu("Bấm ＋ Thêm dự án: nạp file Excel khảo sát (mỗi dòng một điểm, gồm các cột No · Tên điểm · link bản đồ · Camera · Domain · USER · PW), hoặc nhận dự án từ LiteMark.", 13f, M_MO), lpDoc(tren = 4))
            l.addView(v)
            return
        }
        val tim = khongDau(dhTim.trim())
        val dang = ArrayList<org.json.JSONObject>(); val xongDs = ArrayList<org.json.JSONObject>()
        for (i in 0 until ds.length()) {
            val d = ds.getJSONObject(i)
            if (tim.isNotEmpty() && !khongDau(d.optString("ten")).contains(tim)) continue
            if (d.optBoolean("hoan_thanh")) xongDs.add(d) else dang.add(d)
        }
        var dem = 0
        if (dhLoc != "xong" && dang.isNotEmpty()) { l.addView(nhan("Đang làm · ${dang.size}")); dang.forEach { l.addView(dongDuAn(it), lpDoc(duoi = 8)); dem++ } }
        if (dhLoc != "dang" && xongDs.isNotEmpty()) { l.addView(nhan("Hoàn thành · ${xongDs.size}")); xongDs.forEach { l.addView(dongDuAn(it), lpDoc(duoi = 8)); dem++ } }
        if (dem == 0) l.addView(chu(when {
            tim.isNotEmpty() -> "Không có dự án nào khớp «${dhTim.trim()}»."
            dhLoc == "dang" -> "Không có dự án nào đang làm."
            else -> "Chưa có dự án nào hoàn thành."
        }, 13.5f, M_MO), lpDoc(tren = 10))
    }

    private fun dongDuAn(d: org.json.JSONObject): LinearLayout {
        val ma = d.optString("ma"); val n = d.optInt("diem")
        val xong = d.optBoolean("hoan_thanh")
        val daCai = d.optInt("da_xong")
        val modem = if (d.has("modem")) d.optInt("modem") else n      // ghim có modem riêng; ghim dùng chung modem điểm khác không tính
        val thieuTM = modem - d.optInt("ten_mien")
        val dvTM = if (modem != n) "modem" else "điểm"
        val camKiem = d.optInt("cam_kiem"); val camLen = d.optInt("cam_len")
        val luc = d.optString("luc_kiem").substringAfter(" ", "").ifEmpty { d.optString("luc_kiem") }      // chỉ lấy giờ
        // trạng thái = việc cần làm
        val (tt, mauTt) = when {
            xong && camKiem > 0 && camLen == camKiem -> Pair("✔ Hoàn thành · $camLen/$camKiem cam đang lên (kiểm $luc)", M_XANH)
            xong && camKiem > 0 -> Pair("Hoàn thành · ${camKiem - camLen} cam lỗi (kiểm $luc)", M_DO)
            xong -> Pair("✔ Hoàn thành · chưa kiểm tra từ xa", M_XANH)
            thieuTM > 0 -> Pair("Thiếu tên miền $thieuTM/$modem $dvTM" + (if (daCai > 0) " · đã cài $daCai/$n" else ""), M_DO)
            daCai == 0 -> Pair("Sẵn sàng cài · 0/$n điểm", M_LAM)
            else -> Pair("Đang cài · $daCai/$n điểm", M_LAM)
        }
        val soCam = if (d.optInt("cam") > 0) "${d.optInt("cam")} cam" else "chưa có số cam"
        val mo = ma in dhMo
        val v = LinearLayout(this)
        v.orientation = LinearLayout.VERTICAL
        v.background = bo(M_THE, 13, M_VIEN)
        v.setPadding(dp(14), dp(11), dp(12), dp(11))
        val h = LinearLayout(this)
        h.orientation = LinearLayout.HORIZONTAL
        h.gravity = android.view.Gravity.CENTER_VERTICAL
        val tx = LinearLayout(this); tx.orientation = LinearLayout.VERTICAL
        val ten = chu(d.optString("ten"), 15f, M_CHU, dam = true)
        ten.maxLines = 1; ten.ellipsize = android.text.TextUtils.TruncateAt.END
        tx.addView(ten)
        tx.addView(chu(tt, 13f, mauTt, dam = true))
        tx.addView(chu(if (modem != n) "$n định vị · $soCam · $modem modem" else "$n điểm · $soCam", 12f, M_MO2))
        h.addView(tx, LinearLayout.LayoutParams(0, -2, 1f))
        h.addView(chu(if (mo) "▾" else "›", 20f, M_MO2))
        v.addView(h)
        if (mo) {
            fun du(k: String) = "${d.optInt(k)}/$n"
            fun mau(k: String) = if (d.optInt(k) == n) M_XANH else M_DO
            dongTrang(v, "Đã cài", "$daCai/$n", if (daCai == n) M_XANH else M_CHU)
            dongTrang(v, "Toạ độ (GPS tự dò điểm)", du("toa_do"), mau("toa_do"))
            fun duM(k: String) = "${d.optInt(k)}/$modem"      // tên miền tính theo MODEM (một modem một tên miền), không theo ghim
            fun mauM(k: String) = if (d.optInt(k) == modem) M_XANH else M_DO
            dongTrang(v, "Tên miền DDNS", duM("ten_mien"), mauM("ten_mien"))
            dongTrang(v, "User/pass DDNS kèm tên miền", duM("tk_ddns"), mauM("tk_ddns"))
            if (d.optInt("toa_do") < n) v.addView(chu("Điểm thiếu toạ độ: tới nơi app sẽ hỏi chọn điểm bằng tay.", 12f, M_MO), lpDoc(tren = 6))
            if (d.optInt("rieng") > 0) v.addView(chu("${d.optInt("rieng")} điểm đang dùng user/pass riêng (khác mặc định).", 12f, M_MO), lpDoc(tren = 4))
            // nút đúng việc tiếp theo
            fun viec(s: String, mau: String, bam: () -> Unit) {
                val b = chu(s, 14f, "#FFFFFF", dam = true)
                b.gravity = android.view.Gravity.CENTER
                b.background = bo(mau, 11)
                b.setPadding(dp(10), dp(10), dp(10), dp(10))
                b.setOnClickListener { if (!ban()) bam() }
                v.addView(b, lpDoc(tren = 8))
            }
            val tuLm = d.optBoolean("tu_litemark")
            if (thieuTM > 0 && tuLm) viec("📄  Nạp file tên miền của bên cấp", M_LAM) { choDdns = arrayOf(ma, "", "-1", ""); moFileDdns() }
            if (!tuLm) viec("📁  Cập nhật file Excel của dự án", if (xong) M_MO else M_LAM) { moFile() }
            if (daCai > 0) viec("🔍  Mở kiểm tra từ xa dự án này", M_XANH) { startActivity(Intent(this, TuXaActivity::class.java).putExtra("ma", ma)) }
            if (d.optBoolean("chon_chung")) viec("📍  Ghim dùng chung modem điểm khác…", M_MO) { chonChung(ma) }      // chỉ khi đủ điều kiện (lõi quyết định)
            if (thieuTM > 0 && !tuLm) v.addView(chu("Điểm thiếu tên miền: bổ sung cột Domain trong file Excel rồi cập nhật.", 12f, M_MO), lpDoc(tren = 6))
        }
        v.isClickable = true
        v.setOnClickListener { if (mo) dhMo.remove(ma) else dhMo.add(ma); veDsDuAn() }
        return v
    }


    /** Trang Cài đặt chung: user/pass mặc định + tự cài (tách khỏi danh sách dự án). */
    private fun dungTrangCaiDat() {
        dhCaiDat.removeAllViews()
        val q = try { org.json.JSONObject(core.callAttr("tom_tat_du_an").toString()) } catch (_: Exception) { org.json.JSONObject() }
        val t = LinearLayout(this)
        t.orientation = LinearLayout.VERTICAL
        t.setPadding(dp(18), dp(22), dp(18), dp(18))
        val ve = chu("‹ Dự án", 14f, M_LAM, dam = true)
        ve.setPadding(0, 0, 0, dp(10))
        ve.setOnClickListener { chonTrang(5) }
        t.addView(ve)
        t.addView(dauTrang("Cài đặt chung", "Dùng cho mọi dự án, nhập một lần"), lpDoc())
        t.addView(nhan("User / pass mặc định"))
        val v = theTrang()
        dongTrang(v, "Cam", q.optString("cam_user", "admin") + " / " + (if (q.optBoolean("co_cam_pw")) "••••••" else "CHƯA NHẬP"), if (q.optBoolean("co_cam_pw")) M_CHU else M_DO)
        dongTrang(v, "Modem", q.optString("modem_user", "admin") + " / " + (if (q.optBoolean("modem_mac_dinh", true)) "admin (mặc định)" else "••••••"))
        dongTrang(v, "DDNS", "theo từng dòng trong file")
        dongTrang(v, "WiFi modem", q.optString("wifi_ten").ifEmpty { "chưa nhập — vào WiFi bằng tay" }, if (q.optString("wifi_ten").isEmpty()) M_MO else M_CHU)
        v.addView(chu("Điểm nào thực tế khác thì nhập riêng tại điểm — app ưu tiên phần nhập riêng, mặc định giữ nguyên.", 12f, M_MO), lpDoc(tren = 6))
        v.isClickable = true
        v.setOnClickListener { if (!ban()) hopCaiDat() }
        t.addView(v, lpDoc(duoi = 10))
        t.addView(nutTrang("🔑  Sửa user / pass cam · modem · WiFi") { hopCaiDat() }, lpDoc())
        t.addView(nhan("Tới điểm"))
        val c = theTrang()
        val bat = batTuDong()
        c.addView(chu(if (bat) "Tự cài khi vào WiFi modem: ĐANG BẬT" else "Tự cài khi vào WiFi modem: ĐANG TẮT", 14f, if (bat) M_XANH else M_MO, dam = true))
        c.addView(chu(if (bat) (if (q.optString("wifi_ten").isEmpty()) "" else "Đã nhập WiFi dùng chung: tới điểm chỉ cần mở app, app tự vào WiFi modem. ") +
                "App lấy GPS, dò điểm trong file, đếm ngược 8 giây rồi tự cài cam và mở port modem. Điểm đã cài hoặc đang chạy thì KHÔNG cài lại, chỉ báo đã cài và mở hình. Không khớp chắc một điểm (xa quá 150 m, hai điểm sát nhau, thiếu tên miền) thì app đứng yên, bấm Cài điểm này."
            else "Vào WiFi modem của điểm → về Trang chủ bấm Cài điểm này. App lấy GPS, dò điểm trong file rồi cài.", 13f, M_MO), lpDoc(tren = 4))
        t.addView(c, lpDoc(duoi = 10))
        t.addView(nutTrang(if (bat) "Tắt tự cài" else "Bật tự cài", if (bat) M_MO else M_XANH) {
            getSharedPreferences("camlink", MODE_PRIVATE).edit().putBoolean("tu_dong", !bat).apply()
            dungTrangCaiDat()
        }, lpDoc())
        dhCaiDat.addView(t)
    }

    /** Giám sát trực tiếp dùng kết quả kiểm gần nhất của dự án (đúng như nút trong màn Kiểm tra từ xa). */
    private fun moGiamSatDH() {
        if (ban() || !sanSang()) return
        val ds = core.callAttr("ds_du_an").asList().map { r -> r.asList().map { it.toString() } }
        val co = ds.map { Pair(it, core.callAttr("giam_sat_ds", it[0]).toString()) }.filter { it.second.isNotEmpty() }
        fun mo(ma: String, kq: String) {
            maGiamSatDangMo = ma
            val f = File(cacheDir, "giamsat.json")
            f.writeText(kq)
            startActivityForResult(Intent(this, GiamSatActivity::class.java).putExtra("file", f.absolutePath).putExtra("ma", ma), maGiamSatDH)
        }
        when {
            co.isEmpty() -> AlertDialog.Builder(this)
                .setTitle("Chưa có kết quả kiểm")
                .setMessage("Giám sát trực tiếp cần danh sách cam từ một lần Kiểm tra từ xa. Kiểm một lần rồi vào lại.")
                .setPositiveButton("Kiểm tra từ xa") { _, _ -> moKiemTra() }
                .setNegativeButton("Đóng", null).show()
            co.size == 1 -> mo(co[0].first[0], co[0].second)
            else -> {
                fun hoi() = AlertDialog.Builder(this)
                    .setTitle("Giám sát dự án nào?")
                    .setItems(co.map { it.first[1] }.toTypedArray()) { _, i -> mo(co[i].first[0], co[i].second) }
                    .show()
                if (!ViTri.coQuyen(this)) { hoi(); return }
                Toast.makeText(this, "Đang xem bạn đứng ở điểm nào…", Toast.LENGTH_SHORT).show()
                ViTri.lay(this, 4_000) { v ->      // 2.32.1: đứng ở điểm của dự án nào thì vào thẳng dự án đó, khỏi hỏi
                    val dung = if (v == null) "" else try { org.json.JSONObject(core.callAttr("dang_dung", org.json.JSONArray(co.map { it.first[0] }).toString(), v.latitude, v.longitude).toString()).optString("ma") } catch (_: Exception) { "" }
                    val i = co.indexOfFirst { it.first[0] == dung }
                    if (!dangHien) return@lay
                    if (i >= 0) mo(co[i].first[0], co[i].second) else hoi()
                }
            }
        }
    }

    private fun xemNhatKy() {
        val tv = TextView(this)
        tv.text = if (log.text.isEmpty()) "Chưa có gì — nhật ký hiện khi chạy cài điểm, nhập dự án, cập nhật…" else log.text
        tv.typeface = Typeface.MONOSPACE
        tv.textSize = 12f
        tv.setTextIsSelectable(true)
        tv.setPadding(dp(16), dp(12), dp(16), dp(12))
        val sv = ScrollView(this)
        sv.addView(tv)
        AlertDialog.Builder(this).setTitle("Nhật ký").setView(sv).setPositiveButton("Đóng", null).show()
        sv.post { sv.fullScroll(ScrollView.FOCUS_DOWN) }
    }

    override fun onPause() {
        super.onPause()
        dangHien = false
    }

    override fun onResume() {
        super.onResume()
        dangHien = true
        if (!coQuyenViTri() && batTuDong() && core.callAttr("co_du_lieu").toBoolean() && !daXinViTri) {
            daXinViTri = true      // xin quyền vị trí một lần để tự dò điểm; từ chối thì vẫn bấm tay được
            requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION), maViTriTuDong)
        }
        ui.postDelayed({ xetTuDong() }, 800)
        Thread { try { core.callAttr("lam_moi_so_ghim_tat_ca") } catch (_: Exception) {}; ui.post { doDdns() }; xetGuiMau() }.start()      // 2.17.8: số điểm theo LiteMark hiện tại (10 phút/lần)
        if (::dhThe.isInitialized && doHoa) lamMoiTrangChu()
    }

    @Deprecated("")
    override fun onBackPressed() {
        if (doHoa && ::dhCaiDat.isInitialized && dhCaiDat.visibility == android.view.View.VISIBLE) { chonTrang(5); return }
        if (doHoa && ::dhThem.isInitialized && (dhThem.visibility == android.view.View.VISIBLE || dhDuAn.visibility == android.view.View.VISIBLE)) { chonTrang(0); return }
        @Suppress("DEPRECATION") super.onBackPressed()
    }
}
