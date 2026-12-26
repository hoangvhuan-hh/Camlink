plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

// 2.22.0 — kênh phát hành: "noibo" (APK link tải, mặc định) hoặc "cho" (CH Play: -Pkenh=cho).
// Kênh chợ: nhắm Android 16 (mức 36) + Python 3.13 (đời đạt trang nhớ 16 KB) + khoá ký riêng lấy từ biến môi trường. Kênh nội bộ giữ nguyên như 2.21.1.
val kenh = project.findProperty("kenh")?.toString() ?: "noibo"
val cho = kenh == "cho"
val khoaCho = System.getenv("CAMLINK_CHO_KHOA") ?: ""

android {
    namespace = "vn.vinalite.camlink"
    compileSdk = if (cho) 36 else 34
    defaultConfig {
        // Bản chợ mang tên gói riêng: khác khoá ký với bản nội bộ nên trùng tên gói thì không cài đè được (phải gỡ bản cũ = mất dữ liệu công trình trên máy).
        applicationId = if (cho) "vn.vinalite.camlink.app" else "vn.vinalite.camlink"
        minSdk = 24
        targetSdk = if (cho) 36 else 34
        versionCode = 180
        versionName = "2.40.0"
        ndk { abiFilters += if (project.hasProperty("mayao")) listOf("x86_64") else listOf("arm64-v8a") }   // chỉ arm64 (điện thoại Android hiện nay) → APK nhỏ hơn nhiều · -Pmayao: bản chạy trên điện thoại ảo của CI (mayao.yml), không phát hành
        // 2.16.0 — kênh phát hành: "noibo" (APK link tải, mặc định) hoặc "cho" (CH Play / App Store: build với -Pkenh=cho).
        // Bản "cho" KHÔNG tải / nạp lõi code qua mạng (luật Google Play + Apple 2.5.2); hồ sơ thiết bị (dữ liệu) vẫn tải được.
        buildConfigField("String", "KENH", "\"" + kenh + "\"")
    }
    buildFeatures { buildConfig = true }
    androidResources { noCompress += "tflite" }   // model Cam AI phải để nguyên, không nén
    signingConfigs {
        create("chung") {
            // Khoá ký CỐ ĐỊNH: mọi bản build ra cùng chữ ký → cài đè được, không phải gỡ app.
            storeFile = file("camlink.jks")
            storePassword = "camlink123"
            keyAlias = "camlink"
            keyPassword = "camlink123"
        }
        if (cho && khoaCho.isNotEmpty()) create("cho") {
            // Khoá tải lên CH Play: file + mật khẩu nằm NGOÀI kho (biến môi trường), không bao giờ ghi vào đây.
            storeFile = file(khoaCho)
            storePassword = System.getenv("CAMLINK_CHO_MK") ?: ""
            keyAlias = System.getenv("CAMLINK_CHO_TEN") ?: "camlink-cho"
            keyPassword = System.getenv("CAMLINK_CHO_MK") ?: ""
        }
    }
    lint {
        checkReleaseBuilds = false      // cổng chặn là bộ test (tools/chay_test.py) + tools/kiem_goi.py, không để lint dừng bản phát hành
        abortOnError = false
    }
    buildTypes {
        getByName("debug") { signingConfig = signingConfigs.getByName("chung") }
        getByName("release") {
            isMinifyEnabled = false
            if (cho && khoaCho.isNotEmpty()) signingConfig = signingConfigs.getByName("cho")      // chưa có khoá → ra gói chưa ký, ký sau
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

chaquopy {
    defaultConfig {
        version = if (cho) "3.13" else "3.11"
        pip {
            if (cho) {
                // Kênh chợ: cài theo danh sách TƯỜNG MINH để không kéo theo thư viện vẽ chữ của Pillow (dựng từ 2018, căn lề 4 KB → không đạt chuẩn 16 KB).
                // App không dùng nó: chữ trong PDF do reportlab tự đọc phông. Thêm gói mới thì thêm cả gói phụ thuộc vào đây + GOI_PYTHON trong tools/kiem_goi.py.
                options("--no-deps")
                listOf("requests", "urllib3", "idna", "charset_normalizer", "certifi", "openpyxl", "et-xmlfile", "rsa", "pyasn1",
                       "pillow", "chaquopy-libjpeg", "reportlab==4.2.5", "chardet").forEach { install(it) }
            } else {
                install("requests")
                install("openpyxl")
                install("rsa")
                install("pillow")
                install("reportlab==4.2.5")
            }
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.media3:media3-exoplayer:1.3.1")
    implementation("androidx.media3:media3-exoplayer-rtsp:1.3.1")
    implementation("androidx.media3:media3-ui:1.3.1")
    implementation("org.videolan.android:libvlc-all:3.6.5")
    implementation("org.tensorflow:tensorflow-lite-task-vision:0.4.4")   // Cam AI: nhận người/xe on-device
}
