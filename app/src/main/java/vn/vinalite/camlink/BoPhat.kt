package vn.vinalite.camlink

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.RectF
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.TextureView
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.FrameLayout
import android.widget.TextView
import org.videolan.libvlc.LibVLC
import org.videolan.libvlc.Media
import org.videolan.libvlc.MediaPlayer
import org.videolan.libvlc.util.VLCVideoLayout

/** Bộ phát trực tiếp dùng chung (libVLC — cùng lõi với VLC/IOC). Mỗi ô hình một MediaPlayer. */
class BoPhat(private val act: Activity) {
    private val ui = Handler(Looper.getMainLooper())
    private val lib: LibVLC by lazy {
        LibVLC(act, arrayListOf("--rtsp-tcp", "--network-caching=600", "--no-drop-late-frames", "--no-skip-frames", "--no-audio"))
    }
    // 25/12 (anh Huan — điểm 42/43: hình cam 42 nhảy sang khung 43 khi hai khung chung URL): player + watchdog khoá theo KHUNG,
    // không theo URL — hai khung cùng một URL vẫn có player riêng, khung này không cướp luồng của khung kia.
    private val dang = HashMap<FrameLayout, MediaPlayer>()
    val coHinhLuc = HashMap<String, Long>()              // url → lần cuối thấy hình (video là sự thật)
    private val ngatLuc = HashMap<String, Long>()
    private val baoXemLuc = HashMap<String, Long>()        // url → lúc luồng bắt đầu rớt (giữ tới khi có hình lại)
    private val canh = HashMap<FrameLayout, Runnable>()  // khung → vòng gõ cửa / canh hình đứng
    private val oKhung = HashMap<FrameLayout, String>()
    private val ghiChuUrl = HashMap<String, String>()  // khung đang gắn url nào (đổi luồng phụ ↔ HD thì huỷ vòng của url cũ)
    @Volatile private var dungHan = false
    @Volatile private var tamNghi = 0L                   // >0 = app đang tạm nghỉ (hộp xin quyền, chuyển app) — không được coi là cam rớt
    private val gio = java.text.SimpleDateFormat("HH:mm:ss")
    private fun dp(v: Int) = (v * act.resources.displayMetrics.density).toInt()

    /** Phát url vào khung; trangThai nhận dòng trạng thái. Lỗi → hiện lý do + nút mở VLC ngoài. */
    private val khongGoCua = HashSet<String>()        // url ở màn lưới: rớt thì dừng hẳn, để bộ đo trạng thái chung quyết khi nào phát lại
    private val khiLoiUrl = HashMap<String, () -> Unit>()

    fun phat(khung: FrameLayout, url: String, trangThai: TextView, chieuCao: Int = 200, khiLoi: (() -> Unit)? = null, ghiChu: String = "", tuGoCua: Boolean = true) {
        if (tuGoCua) khongGoCua.remove(url) else khongGoCua.add(url)
        if (khiLoi != null) khiLoiUrl[url] = khiLoi else khiLoiUrl.remove(url)
        dungHan = false
        oKhung[khung] = url
        if (ghiChu.isNotEmpty()) ghiChuUrl[url] = ghiChu
        val ghiChu = ghiChuUrl[url] ?: ""
        canh.remove(khung)?.let { ui.removeCallbacks(it) }   // dừng player + watchdog CỦA KHUNG NÀY (không đụng khung khác dù chung URL)
        dungKhung(khung)
        khung.removeAllViews()
        if (url.isEmpty()) { trangThai.text = "Không có luồng video"; return }
        val layout = VLCVideoLayout(act)
        khung.addView(layout, FrameLayout.LayoutParams(-1, if (khung === oKin) -1 else dp(chieuCao)))
        layout.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> canTi(khung) }
        android.util.Log.i("CamAI", "PHAT moi")
        val mp = MediaPlayer(lib)
        mp.attachViews(layout, null, false, khung in khungAI)
        val media = Media(lib, Uri.parse(url))
        media.setHWDecoderEnabled(true, false)
        media.addOption(":rtsp-tcp")
        media.addOption(":network-caching=600")
        mp.media = media
        media.release()
        goNgheHinh(khung)
        var chuTruocTai = ""
        val t0 = System.currentTimeMillis()
        trangThai.setTextColor(Color.parseColor("#5B6776"))
        trangThai.text = "⏳ Đang kết nối…"
        mp.setEventListener { ev ->
            when (ev.type) {
                MediaPlayer.Event.Buffering -> {
                    val cu = trangThai.text.toString()
                    if (ev.buffering < 100f) { if (!cu.startsWith("⏳ Đang tải")) chuTruocTai = cu; trangThai.text = "⏳ Đang tải ${ev.buffering.toInt()}%" }
                    else if (cu.startsWith("⏳ Đang tải") && chuTruocTai.startsWith("🔴")) trangThai.text = chuTruocTai      // tải xong mà không trả chữ lại thì nó đứng mãi ở 98%
                }
                MediaPlayer.Event.Vout -> if (ev.voutCount > 0) {
                    coHinhLuc[url] = System.currentTimeMillis()
                    val nl = ngatLuc.remove(url)
                    val them = if (nl != null) " · lên lại sau rớt ${(System.currentTimeMillis() - nl) / 1000}s" else ""
                    trangThai.text = "🔴 TRỰC TIẾP · ${gio.format(java.util.Date())}$them$ghiChu"
                    trangThai.setTextColor(Color.parseColor("#1D7A46"))
                    khung.setBackgroundColor(Color.TRANSPARENT)
                    if (nl != null) ghiLoi(url, nl, System.currentTimeMillis())
                    canhHinhDung(khung, url, trangThai, chieuCao, mp, khiLoi)
                    ui.postDelayed({ if (dang[khung] === mp) doCoHinh(khung) }, 500)
                }
                MediaPlayer.Event.EncounteredError -> ui.post { loi(khung, url, trangThai, "libVLC báo lỗi luồng (sau ${(System.currentTimeMillis() - t0) / 1000}s)", chieuCao); khiLoi?.invoke() }
                MediaPlayer.Event.EndReached -> ui.post { loi(khung, url, trangThai, "Luồng kết thúc sớm — cam ngắt kết nối", chieuCao); khiLoi?.invoke() }
            }
        }
        ui.postDelayed({
            if (dang[khung] === mp && !mp.isPlaying && mp.vlcVout?.areViewsAttached() == true && trangThai.text.startsWith("⏳")) {
                loi(khung, url, trangThai, "Không nhận được hình sau 20 giây", chieuCao); khiLoi?.invoke()
            }
        }, 20000)
        mp.play()
        dang[khung] = mp
    }

    /** Đang có hình mà khung hình đứng im > 15 s (cam ngắt luồng nhưng không báo lỗi) → coi là rớt, đúng như mắt thấy. */
    private fun canhHinhDung(khung: FrameLayout, url: String, trangThai: TextView, chieuCao: Int, mp: MediaPlayer, khiLoi: (() -> Unit)?) {
        canh.remove(khung)?.let { ui.removeCallbacks(it) }
        var tCu = -1L; var hinhCu = -1; var dungTu = System.currentTimeMillis()
        val r = object : Runnable { override fun run() {
            if (dungHan || dang[khung] !== mp || !khung.isAttachedToWindow) return
            val t = try { mp.time } catch (_: Exception) { -1L }
            // Số khung hình ĐÃ CHIẾU: có cam phát bình thường mà mp.time đứng ở 0 → chỉ tin mp.time là báo rớt giả ở giây 15 (2.29.1)
            val hinh = try { mp.media?.let { m -> try { m.stats?.displayedPictures ?: -1 } finally { m.release() } } ?: -1 } catch (_: Throwable) { -1 }
            val now = System.currentTimeMillis()
            doCoHinh(khung)
            android.util.Log.i("CamAI", "CANH t=$t hinh=$hinh dung=${now - dungTu}")
            if (tamNghi > 0L || now - tiepLuc < 8000) { tCu = t; hinhCu = hinh; dungTu = now; ui.postDelayed(this, 5000); return }
            if (t != tCu || hinh != hinhCu || !mp.isPlaying && t < 0) { val chay = t > 0 || hinh > 0; tCu = t; hinhCu = hinh; dungTu = now; if (chay) coHinhLuc[url] = now }
            if (now - (baoXemLuc[url] ?: 0L) > 25_000) { baoXemLuc[url] = now; baoXem(url, "len") }
            else if (now - dungTu > 15000) { loi(khung, url, trangThai, "Hình đứng im — cam ngắt luồng video", chieuCao); khiLoi?.invoke(); return }
            ui.postDelayed(this, 5000)
        } }
        canh[khung] = r
        ui.postDelayed(r, 5000)
    }

    /** Rớt → báo GIỜ RỚT, rồi gõ cửa cam 10 giây/lần (1 kết nối TCP, không kéo video). Cam trả lời là tự phát lại — không cần bấm. */
    private fun loi(khung: FrameLayout, url: String, trangThai: TextView, ly: String, chieuCao: Int = 200) {
        android.util.Log.i("CamAI", "ROT $ly")
        dungKhung(khung)
        if (url in khongGoCua) { canh.remove(khung)?.let { ui.removeCallbacks(it) }; khung.removeAllViews(); trangThai.text = ly; return }
        khung.removeAllViews()
        val dau = ngatLuc[url] == null
        if (dau) { ngatLuc[url] = System.currentTimeMillis(); ghiLoi(url, ngatLuc[url]!!, 0L) }
        val luc = gio.format(java.util.Date(ngatLuc[url]!!))
        trangThai.text = "✖ Cam rớt lúc $luc — đang chờ cam lên (kiểm 10 giây/lần)\n$ly"
        trangThai.setTextColor(Color.parseColor("#B42318"))
        khung.setBackgroundColor(Color.parseColor("#FDECEA"))
        val b2 = Button(act)
        b2.text = "Mở VLC"
        b2.isAllCaps = false
        b2.setOnClickListener {
            try { act.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(Uri.parse(url), "video/*")) } catch (_: Exception) {}
        }
        khung.addView(b2, FrameLayout.LayoutParams(-2, -2, Gravity.CENTER))
        val u = try { Uri.parse(url) } catch (_: Exception) { null }
        val host = u?.host ?: return
        val port = if ((u.port) > 0) u.port else 554
        var lan = 0
        val r = object : Runnable { override fun run() {
            if (dungHan || !khung.isAttachedToWindow) return
            lan++
            baoXem(url, "ngat")
            Thread {
                // Hỏi "RTSP OPTIONS" (không đăng nhập, ~200 byte): cam phải TRẢ LỜI mới tính là lên — cam treo (nhận kết nối mà câm) không bị phát lại vô ích
                val mo = try {
                    java.net.Socket().use { sk ->
                        sk.connect(java.net.InetSocketAddress(host, port), 4000); sk.soTimeout = 8000
                        sk.getOutputStream().write("OPTIONS rtsp://$host:$port/ RTSP/1.0\r\nCSeq: 1\r\n\r\n".toByteArray())
                        val b = ByteArray(8); val n = sk.getInputStream().read(b)
                        n > 4 && String(b, 0, n).startsWith("RTSP")
                    }
                } catch (_: Exception) { false }
                ui.post {
                    if (dungHan || !khung.isAttachedToWindow || canh[khung] !== this) return@post
                    if (mo) { trangThai.text = "⏳ Cam đã trả lời (rớt từ $luc) — đang lấy hình…"; phat(khung, url, trangThai, chieuCao) }
                    else {
                        trangThai.text = "✖ Cam rớt lúc $luc — vẫn chưa lên (đã kiểm $lan lần, lần cuối ${gio.format(java.util.Date())})\n$ly"
                        ui.postDelayed(this, 10000)
                    }
                }
            }.start()
        } }
        canh[khung] = r
        ui.postDelayed(r, 10000)
    }

    /** Báo lõi: đang xem cam này (có hình / đang rớt) → Theo dõi lấy màn xem làm số đo, không hỏi cam thêm. */
    private fun baoXem(url: String, tt: String) {
        val u = try { Uri.parse(url) } catch (_: Exception) { return }
        val host = u.host ?: return
        val port = if (u.port > 0) u.port else 554
        Thread { try { com.chaquo.python.Python.getInstance().getModule("camlink_core").callAttr("theodoi_dang_xem", host, port, tt) } catch (_: Exception) {} }.start()
    }

    /** Ghi lần ngắt/lên lại sang lõi — nếu cam này đang được Theo dõi thì báo cáo có luôn (hai màn khớp nhau). */
    private fun ghiLoi(url: String, ngat: Long, len: Long) {
        val u = try { Uri.parse(url) } catch (_: Exception) { return }
        val host = u.host ?: return
        val port = if (u.port > 0) u.port else 554
        Thread {
            try {
                com.chaquo.python.Python.getInstance().getModule("camlink_core")
                    .callAttr("theodoi_ghi_live", host, port, ngat / 1000.0, len / 1000.0)
            } catch (_: Exception) {}
        }.start()
    }

    /** Dừng player của RIÊNG khung này (không đụng khung khác dù chung URL). */
    fun dungKhung(khung: FrameLayout) {
        dang.remove(khung)?.let { try { it.stop(); it.detachViews(); it.release() } catch (_: Exception) {} }
    }

    /** Tắt hẳn khung này (ô cuộn khuất màn hình): dừng phát + huỷ vòng gõ cửa. */
    fun tat(khung: FrameLayout) {
        oKhung.remove(khung) ?: return
        canh.remove(khung)?.let { ui.removeCallbacks(it) }
        dungKhung(khung)
        khung.removeAllViews()
    }

    /** Có đang phát (có hình) ở khung này không. */
    fun dangPhat(khung: FrameLayout) = dang.containsKey(khung) && (oKhung[khung]?.let { vuaCoHinh(it) } ?: false)

    fun dungHet() { dungHan = true; canh.values.forEach { ui.removeCallbacks(it) }; canh.clear(); ArrayList(dang.keys).forEach { dungKhung(it) } }
    /** Cam này vừa có hình trong 90 giây qua (hoặc đang phát)? */
    /** Giờ luồng này bắt đầu rớt (ms), 0 = đang không rớt — màn Giám sát dùng để hiện nút Sửa từ xa khi rớt đủ lâu. */
    fun rotLuc(url: String): Long = ngatLuc[url] ?: 0L
    fun vuaCoHinh(url: String) = System.currentTimeMillis() - (coHinhLuc[url] ?: 0L) < 90_000
    @Volatile private var tiepLuc = 0L
    // ---- 2.29.0 — hình cho cam AI lấy THẲNG từ video đang phát, không mở thêm kết nối tới cam ----
    private val khungAI = HashSet<FrameLayout>()
    /** Gọi TRƯỚC phat(): khung này phát bằng TextureView để đọc được điểm ảnh và vẽ đè lên trên. */
    fun choAI(khung: FrameLayout) { khungAI.add(khung) }

    private fun timHinh(v: View): TextureView? {
        if (v is TextureView) return v
        if (v is ViewGroup) for (i in 0 until v.childCount) timHinh(v.getChildAt(i))?.let { return it }
        return null
    }

    private val ngheHinh = HashMap<FrameLayout, () -> Unit>()
    /** 2.32.0: gọi [cb] mỗi khi có một khung hình video MỚI hiện ra ở ô này (trên luồng giao diện). Gọi trước phat(). */
    fun khiCoHinhMoi(khung: FrameLayout, cb: () -> Unit) { ngheHinh[khung] = cb }

    /** Nghe ké bộ nghe của libVLC: chuyển nguyên mọi lời gọi cho nó, chỉ thêm một tiếng báo "có hình mới". */
    private fun goNgheHinh(khung: FrameLayout) {
        if (khung !in ngheHinh) return
        val t = timHinh(khung); val goc = t?.surfaceTextureListener
        if (t == null || goc == null) { android.util.Log.w("CamAI", "NGHE khong gan duoc"); return }
        t.surfaceTextureListener = object : TextureView.SurfaceTextureListener by goc {
            override fun onSurfaceTextureUpdated(st: android.graphics.SurfaceTexture) { goc.onSurfaceTextureUpdated(st); ngheHinh[khung]?.invoke() }
        }
    }

    /** Ảnh của khung hình đang hiện, còn nguyên dải đen; [o] = ô hình thật trong ảnh. */
    class Anh(val bmp: Bitmap, val o: android.graphics.Rect)

    /** Chụp khung hình đang hiện (gọi trên luồng giao diện). rong = bề ngang phần hình thật muốn có; xinAnh = kho ảnh dùng lại. null = chưa có hình. */
    fun anhHinh(khung: FrameLayout, rong: Int, xinAnh: ((Int, Int) -> Bitmap?)? = null): Anh? {
        val t = timHinh(khung) ?: return null
        if (!t.isAvailable || t.width <= 0 || t.height <= 0 || !dangPhat(khung)) return null
        // 2.30.0: khung phát thừa dải đen hai bên → chỉ lấy đúng ô hình, để model không phí chỗ nhìn dải đen và vùng vẽ không lấn ra ngoài hình
        doCoHinh(khung)
        val o = oAnh(khung, t.width.toFloat(), t.height.toFloat())
        val ti = rong / (o[2] - o[0]).coerceAtLeast(1f)
        val w = (t.width * ti).toInt().coerceAtLeast(2); val h = (t.height * ti).toInt().coerceAtLeast(2)
        val ca = try { xinAnh?.invoke(w, h)?.let { t.getBitmap(it) } ?: t.getBitmap(w, h) } catch (_: Throwable) { null } ?: return null
        val url = oKhung[khung]
        if (url != null && coVideo[url] == null) {      // bộ phát không cho biết cỡ video (có luồng như vậy): tự dò mép hình, lần sau dùng
            val px = IntArray(ca.width * ca.height); ca.getPixels(px, 0, ca.width, 0, 0, ca.width, ca.height)
            OAnh.doMep(px, ca.width, ca.height)?.let { coVideo[url] = intArrayOf(it[0], it[1], 1, 1); android.util.Log.i("CamAI", "MEP ${it[0]}:${it[1]}"); canTi(khung); return null }
        }
        val l = (o[0] * ti).toInt().coerceIn(0, w - 2); val tr = (o[1] * ti).toInt().coerceIn(0, h - 2)
        return Anh(ca, android.graphics.Rect(l, tr, l + rong.coerceAtMost(w - l), tr + ((o[3] - o[1]) * ti).toInt().coerceIn(2, h - tr)))
    }

    /** Bề ngang thật của video (điểm ảnh); 0 = chưa biết. */
    fun rongVideo(khung: FrameLayout) = oKhung[khung]?.let { coVideo[it] }?.get(0)?.takeIf { it > 100 } ?: 0

    /** Như trên nhưng trả ảnh đã cắt sạch dải đen. null = chưa có hình thật (chưa phát / còn đen). */
    fun khungHinh(khung: FrameLayout, rong: Int = 640): Bitmap? = anhHinh(khung, rong)?.let { catHinh(it) }?.takeIf { !den(it) }

    fun catHinh(a: Anh): Bitmap = Bitmap.createBitmap(a.bmp, a.o.left, a.o.top, a.o.width(), a.o.height())

    fun den(b: Bitmap): Boolean {
        for (i in 1..8) for (j in 1..8) {
            val p = b.getPixel(b.width * i / 9, b.height * j / 9)
            if (Color.red(p) + Color.green(p) + Color.blue(p) > 24) return false
        }
        return true
    }

    /** Ô hình thật của video tính theo khung (trừ dải đen hai bên) — lớp vẽ bám theo ô này. */
    fun oHinh(khung: FrameLayout): RectF? {
        val t = timHinh(khung) ?: return null
        if (!t.isAvailable || t.width <= 0 || t.height <= 0) return null
        val c = oKhung[khung]?.let { coVideo[it] }
        if (c != null && OAnh.bop(c[0], c[1], c[2], c[3])) {      // hình đã được kéo về 16:9 (canTi)
            val v = (0 until khung.childCount).map { khung.getChildAt(it) }.firstOrNull { it is VLCVideoLayout } ?: return null
            val b = OAnh.tinh(16, 9, 1, 1, v.width.toFloat(), v.height.toFloat())
            return RectF(v.left + b[0], v.top + b[1], v.left + b[2], v.top + b[3])
        }
        val a = IntArray(2); val b = IntArray(2)
        t.getLocationInWindow(a); khung.getLocationInWindow(b)
        val l = (a[0] - b[0]).toFloat(); val tr = (a[1] - b[1]).toFloat()
        val o = oAnh(khung, t.width.toFloat(), t.height.toFloat())
        return RectF(l + o[0], tr + o[1], l + o[2], tr + o[3])
    }

    private var oKin: FrameLayout? = null      // ô đang phóng kín màn hình

    /** Cho video của ô này lấp hết ô (phóng to) hoặc trả về chiều cao cũ. Không tắt video, không kết nối lại. */
    fun kin(khung: FrameLayout, bat: Boolean, caoDp: Int) {
        oKin = if (bat) khung else null
        for (i in 0 until khung.childCount) (khung.getChildAt(i) as? VLCVideoLayout)?.let { v -> v.layoutParams = v.layoutParams.apply { height = if (bat) -1 else dp(caoDp) } }
    }

    private val coVideo = HashMap<String, IntArray>()      // url → [rộng, cao, sar tử, sar mẫu]
    private val doCoLuc = HashMap<String, Long>()

    /** Hỏi libVLC cỡ video thật, 2 giây một lần (đổi luồng phụ ↔ HD thì cỡ đổi theo). */
    private fun doCoHinh(khung: FrameLayout) {
        val url = oKhung[khung] ?: return
        val now = System.currentTimeMillis()
        if (now - (doCoLuc[url] ?: 0L) < 2000) return
        doCoLuc[url] = now
        try { val mp = dang[khung]; mp?.currentVideoTrack?.let {
            if (it.width > 0 && it.height > 0) coVideo[url] = intArrayOf(it.width, OAnh.caoThat(it.width, it.height), it.sarNum, it.sarDen) } }
        catch (e: Throwable) { android.util.Log.w("CamAI", "chưa đọc được cỡ video: ${e.message}") }
        canTi(khung)
    }

    /** Luồng phụ bị bóp ngang (704×576): kéo ô hiển thị cho hình về đúng 16:9. Chỉ kéo lúc hiện, ảnh đưa vào model giữ nguyên. */
    private fun canTi(khung: FrameLayout) {
        val v = (0 until khung.childCount).map { khung.getChildAt(it) }.firstOrNull { it is VLCVideoLayout } ?: return
        val c = oKhung[khung]?.let { coVideo[it] } ?: return
        if (v.width <= 0 || v.height <= 0) return
        var sx = 1f; var sy = 1f
        if (OAnh.bop(c[0], c[1], c[2], c[3])) {
            val a = OAnh.tinh(c[0], c[1], c[2], c[3], v.width.toFloat(), v.height.toFloat()); val b = OAnh.tinh(16, 9, 1, 1, v.width.toFloat(), v.height.toFloat())
            sx = (b[2] - b[0]) / (a[2] - a[0]); sy = (b[3] - b[1]) / (a[3] - a[1])
        }
        if (v.scaleX != sx) v.scaleX = sx
        if (v.scaleY != sy) v.scaleY = sy
    }

    private fun oAnh(khung: FrameLayout, kr: Float, kc: Float): FloatArray {
        val v = oKhung[khung]?.let { coVideo[it] } ?: intArrayOf(0, 0, 1, 1)
        return OAnh.tinh(v[0], v[1], v[2], v[3], kr, kc)
    }

    fun tamDung() { tamNghi = System.currentTimeMillis(); dang.values.forEach { try { it.pause() } catch (_: Exception) {} } }
    fun tiepTuc() { tamNghi = 0L; tiepLuc = System.currentTimeMillis(); dang.values.forEach { try { it.play() } catch (_: Exception) {} } }
}
