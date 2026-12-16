# CHỈ cho bài thử trên điện thoại ảo (mayao.yml), không bao giờ vào bản phát hành: thay model bằng "mắt giả" 0,1 giây/lần — nhìn vạch hồng giữa xe buýt trong ẢNH THẬT mà app đưa cho nó.
# Vì sao: điện thoại ảo chạy model chỉ 0,8 lần/giây, không đo được khung có dính vào xe như máy thật (8–9 lần/giây) hay không. Mọi phần còn lại (video, chụp hình, bám, đồng bộ, vẽ) là của app.
import os
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../app/src/main/java/vn/vinalite/camlink/NhanDang.kt"); s = open(p, encoding="utf-8").read()
moc = "    fun nhanManh(ctx: Context, bmp: Bitmap, manh: JSONArray): String {\n"; assert s.count(moc) == 1
open(p, "w", encoding="utf-8").write(s.replace(moc, moc + '''        val t00 = System.currentTimeMillis(); loi = ""
        val px = IntArray(bmp.width); val y = (bmp.height * .74).toInt(); bmp.getPixels(px, 0, bmp.width, 0, y, bmp.width, 1)
        val hong = px.indices.filter { (px[it] shr 16 and 255) > 170 && (px[it] and 255) > 170 && (px[it] shr 8 and 255) < 110 }
        Thread.sleep((100 - (System.currentTimeMillis() - t00)).coerceAtLeast(1))
        if (hong.size < 2) return "[]"
        val g = hong.average(); val r = bmp.width * .1875; val rung = (Math.random() - .5) * .06 * r
        return JSONArray().put(JSONObject().put("lop", "bus").put("do_tin", .8).put("x1", (g - r + rung).coerceAtLeast(0.0)).put("x2", (g + r + rung).coerceAtMost(bmp.width.toDouble())).put("y1", bmp.height * .347).put("y2", bmp.height * .79)).toString()
    }
    fun nhanManhThat(ctx: Context, bmp: Bitmap, manh: JSONArray): String {
'''))
