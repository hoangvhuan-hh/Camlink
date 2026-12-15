package vn.vinalite.camlink

import android.content.Context
import android.graphics.Bitmap
import org.json.JSONArray
import org.json.JSONObject
import org.tensorflow.lite.support.image.TensorImage
import org.tensorflow.lite.task.core.BaseOptions
import org.tensorflow.lite.task.vision.detector.ObjectDetector

/**
 * Con mắt cam AI: model nhận người/xe/động vật chạy NGAY trên điện thoại (TFLite + NNAPI).
 * Model (efficientdet-lite1 từ 2.30.0 — cắt 2 mảnh bắt 11 đối tượng trên ảnh TT24, lite0 bắt 6 — COCO, có metadata) tải vào assets lúc build CI: camlink_nhandang.tflite.
 * Trả bbox (lớp + độ tin + toạ độ pixel) → camlink_core.ai_tu_model lo phần còn lại.
 * CHƯA thử trên thiết bị thật — cần điện thoại anh Huan đo FPS + độ chính xác.
 */
object NhanDang {
    private const val MODEL = "camlink_nhandang.tflite"
    @Volatile private var detector: ObjectDetector? = null
    @Volatile private var phu: ObjectDetector? = null      // bản thứ hai để quét hai mảnh cùng lúc; null = máy ít nhân
    private val hai = java.util.concurrent.Executors.newFixedThreadPool(2)
    private val doLan = ArrayList<Long>(); private val doSong = ArrayList<Long>()      // mili giây đo thử từng cách
    @Volatile private var songSong: Boolean? = null      // null = đang đo

    /** Còn đang đo thử, chưa chọn được cách quét nhanh nhất. */
    fun dangDo() = phu != null && songSong == null

    /** Quét lần lượt hay song song: đo 6 lượt mỗi cách trên chính máy này rồi lấy cách nhanh hơn (nhiều luồng hơn chưa chắc nhanh hơn). */
    private fun chonCach(): Boolean {
        if (phu == null) return false
        songSong?.let { return it }
        if (doLan.size < 6) return false
        if (doSong.size < 6) return true
        val a = doLan.sorted()[3]; val b = doSong.sorted()[3]
        songSong = b < a * 0.9
        android.util.Log.i("CamAI", "QUET lan luot ${a}ms, song song ${b}ms -> ${if (songSong == true) "song song" else "lan luot"}")
        return songSong!!
    }
    @Volatile private var daThu = false
    /** Vì sao không nhận dạng được ("" = đang chạy tốt). Màn hình phải nói ra, không giả thành "không thấy ai". */
    @Volatile var loi = ""
        private set

    /** Nạp model một lần (lười). false = không có model / máy không chạy được → AI tắt êm, không văng. */
    @Synchronized
    fun san(ctx: Context): Boolean {
        if (daThu) return detector != null
        daThu = true
        try {
            val opt = ObjectDetector.ObjectDetectorOptions.builder()
                // 2 luồng: thử 4 luồng trên máy ít nhân thì các luồng giành nhau, 1 lần quét vọt lên 6 giây (điện thoại ảo 15/12)
                .setBaseOptions(BaseOptions.builder().setNumThreads(2).build())
                .setScoreThreshold(0.4f).setMaxResults(25).build()
            detector = ObjectDetector.createFromFileAndOptions(ctx, MODEL, opt)
            if (Runtime.getRuntime().availableProcessors() >= 4) phu = try { ObjectDetector.createFromFileAndOptions(ctx, MODEL, opt) } catch (e: Throwable) { android.util.Log.w("CamAI", "không nạp được bản thứ hai: ${e.message}"); null }
        } catch (e: Throwable) {
            detector = null
            loi = "máy chưa nạp được bộ nhận dạng: ${e.message?.take(80)}"
        }
        return detector != null
    }

    /** Quét từng mảnh [x, y, rộng, cao] (0..1) của ảnh rồi trả toạ độ về theo cả ảnh. Hộp trùng ở chỗ chồng nhau do lõi bỏ (camlink_viec.gop). */
    fun nhanManh(ctx: Context, bmp: Bitmap, manh: JSONArray): String {
        if (manh.length() <= 1) return nhan(ctx, bmp)
        if (!san(ctx)) return "[]"
        fun mot(i: Int, d: ObjectDetector?): JSONArray {
            val m = manh.getJSONArray(i)
            val x = (m.getDouble(0) * bmp.width).toInt(); val y = (m.getDouble(1) * bmp.height).toInt()
            val c = Bitmap.createBitmap(bmp, x, y, (m.getDouble(2) * bmp.width).toInt().coerceIn(1, bmp.width - x), (m.getDouble(3) * bmp.height).toInt().coerceIn(1, bmp.height - y))
            val a = try { chay(d ?: return JSONArray(), c) } finally { if (c !== bmp) c.recycle() }
            for (j in 0 until a.length()) { val b = a.getJSONObject(j)
                b.put("x1", b.getDouble("x1") + x).put("x2", b.getDouble("x2") + x).put("y1", b.getDouble("y1") + y).put("y2", b.getDouble("y2") + y) }
            return a
        }
        return try {
            val song = manh.length() == 2 && chonCach(); val t0 = System.currentTimeMillis()
            val kq = if (song) hai.invokeAll(listOf(java.util.concurrent.Callable { mot(0, detector) }, java.util.concurrent.Callable { mot(1, phu) })).map { it.get() }
                else (0 until manh.length()).map { mot(it, detector) }
            if (manh.length() == 2 && songSong == null && phu != null) (if (song) doSong else doLan).add(System.currentTimeMillis() - t0)
            val ra = JSONArray()
            for (a in kq) for (j in 0 until a.length()) ra.put(a.getJSONObject(j))
            loi = ""
            ra.toString()
        } catch (e: Throwable) { loi = "bộ nhận dạng lỗi: ${(e.cause ?: e).message?.take(80)}"; "[]" }
    }

    /** Nhận 1 khung hình → JSON mảng bbox cho camlink_core.ai_tu_model. Lỗi/không có model → "[]". */
    fun nhan(ctx: Context, bmp: Bitmap): String {
        if (!san(ctx)) return "[]"
        val d = detector ?: return "[]"
        return try { val a = chay(d, bmp).toString(); loi = ""; a }
        catch (e: Throwable) { loi = "bộ nhận dạng lỗi: ${e.message?.take(80)}"; "[]" }
    }

    private fun chay(d: ObjectDetector, bmp: Bitmap): JSONArray {
        val arr = JSONArray()
        for (det in d.detect(TensorImage.fromBitmap(bmp))) {
            val cat = det.categories.firstOrNull() ?: continue
            val bb = det.boundingBox
            arr.put(JSONObject().put("lop", cat.label).put("do_tin", cat.score.toDouble())
                .put("x1", bb.left.toDouble()).put("y1", bb.top.toDouble())
                .put("x2", bb.right.toDouble()).put("y2", bb.bottom.toDouble()))
        }
        return arr
    }
}
