plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

android {
    namespace = "vn.vinalite.camlink"
    compileSdk = 34
    defaultConfig {
        applicationId = "vn.vinalite.camlink"
        minSdk = 24
        targetSdk = 34
        versionCode = 123
        versionName = "2.17.8"
        ndk { abiFilters += listOf("arm64-v8a") }   // chỉ arm64 (điện thoại Android hiện nay) → APK nhỏ hơn nhiều
        // 2.16.0 — kênh phát hành: "noibo" (APK link tải, mặc định) hoặc "cho" (CH Play / App Store: build với -Pkenh=cho).
        // Bản "cho" KHÔNG tải / nạp lõi code qua mạng (luật Google Play + Apple 2.5.2); hồ sơ thiết bị (dữ liệu) vẫn tải được.
        buildConfigField("String", "KENH", "\"" + (project.findProperty("kenh")?.toString() ?: "noibo") + "\"")
    }
    buildFeatures { buildConfig = true }
    // Khoá ký KHÔNG còn nằm trong kho (09/12/2026): gradle ký tạm bằng khoá debug của máy build,
    // CI ký lại bằng khoá thật (secret KS_MOI_*) kèm xoay khoá từ khoá cũ → máy đã cài bản cũ vẫn cài đè được.
    buildTypes {
        getByName("release") { isMinifyEnabled = false }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        pip {
            install("requests")
            install("openpyxl")
            install("rsa")
            install("pillow")
            install("reportlab==4.2.5")
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.media3:media3-exoplayer:1.3.1")
    implementation("androidx.media3:media3-exoplayer-rtsp:1.3.1")
    implementation("androidx.media3:media3-ui:1.3.1")
    implementation("org.videolan.android:libvlc-all:3.6.5")
}
