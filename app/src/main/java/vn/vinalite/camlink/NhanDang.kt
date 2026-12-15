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
        } catch (e: Throwable) {
            detector = null
            loi = "máy chưa nạp được bộ nhận dạng: ${e.message?.take(80)}"
        }
        return detector != null
    }

    /** Quét từng mảnh [x, y, rộng, cao] (0..1) của ảnh rồi trả toạ độ về theo cả ảnh. Hộp trùng ở chỗ chồng nhau do lõi bỏ (camlink_viec.gop). */
    fun nhanManh(ctx: Context, bmp: Bitmap, manh: JSONArray): String {
        if (manh.length() <= 1) return nhan(ctx, bmp)
        val ra = JSONArray()
        for (i in 0 until manh.length()) {
            val m = manh.getJSONArray(i)
            val x = (m.getDouble(0) * bmp.width).toInt(); val y = (m.getDouble(1) * bmp.height).toInt()
            val c = Bitmap.createBitmap(bmp, x, y, (m.getDouble(2) * bmp.width).toInt().coerceIn(1, bmp.width - x), (m.getDouble(3) * bmp.height).toInt().coerceIn(1, bmp.height - y))
            val a = JSONArray(nhan(ctx, c)); if (c !== bmp) c.recycle()
            if (loi.isNotEmpty()) return "[]"
            for (j in 0 until a.length()) { val b = a.getJSONObject(j)
                ra.put(b.put("x1", b.getDouble("x1") + x).put("x2", b.getDouble("x2") + x).put("y1", b.getDouble("y1") + y).put("y2", b.getDouble("y2") + y)) }
        }
        return ra.toString()
    }

    /** Nhận 1 khung hình → JSON mảng bbox cho camlink_core.ai_tu_model. Lỗi/không có model → "[]". */
    fun nhan(ctx: Context, bmp: Bitmap): String {
        if (!san(ctx)) return "[]"
        val d = detector ?: return "[]"
        return try {
            val res = d.detect(TensorImage.fromBitmap(bmp))
            val arr = JSONArray()
            for (det in res) {
                val cat = det.categories.firstOrNull() ?: continue
                val bb = det.boundingBox
                arr.put(JSONObject().put("lop", cat.label).put("do_tin", cat.score.toDouble())
                    .put("x1", bb.left.toDouble()).put("y1", bb.top.toDouble())
                    .put("x2", bb.right.toDouble()).put("y2", bb.bottom.toDouble()))
            }
            loi = ""
            arr.toString()
        } catch (e: Throwable) { loi = "bộ nhận dạng lỗi: ${e.message?.take(80)}"; "[]" }
    }
}
