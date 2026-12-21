import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

// Release signing (as order-checker): keystore.properties locally, RT_* variables in CI. Neither
// is ever committed (.gitignore).
val signing = Properties().apply {
    rootProject.file("keystore.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) }
}
fun secret(key: String, env: String): String? = signing.getProperty(key) ?: System.getenv(env)

// CI has no key yet (TODO.md backlog): -Prt.unsignedRelease=true builds an unsigned release APK.
// Without the flag and without a key, a release build fails instead of producing junk.
val unsignedRelease = providers.gradleProperty("rt.unsignedRelease").orNull == "true"

// Development builds start at a local backend on the emulator's host (the console's port), never
// at production (CLAUDE.md "Environment notes"); -Prt.defaultServer=… picks another one. Release
// builds leave the address empty until the server address is fixed (Q12): the setup card asks.
val developmentServer = providers.gradleProperty("rt.defaultServer").orElse("http://10.0.2.2:8090").get()
val releaseServer = providers.gradleProperty("rt.releaseServer").orElse("").get()

android {
    namespace = "com.bakingholic.routers"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "com.bakingholic.routers"
        minSdk = 30
        targetSdk = 37
        versionCode = providers.gradleProperty("rt.versionCode").get().toInt()
        versionName = providers.gradleProperty("rt.versionName").get()
        // Prefilled on the setup card.
        buildConfigField("String", "DEFAULT_SERVER", "\"$releaseServer\"")
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        // The QR decoder is native (zxing-cpp): ship only ARM for phones; debug builds add
        // x86_64 for the emulator (as order-checker).
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }

    signingConfigs {
        create("release") {
            secret("storeFile", "RT_KEYSTORE_PATH")?.let { storeFile = file(it) }
            storePassword = secret("storePassword", "RT_KEYSTORE_PASSWORD")
            keyAlias = secret("keyAlias", "RT_KEY_ALIAS")
            keyPassword = secret("keyPassword", "RT_KEY_PASSWORD")
        }
    }

    buildTypes {
        release {
            signingConfig = if (unsignedRelease) null else signingConfigs.getByName("release")
            // R8 stays off in the PoC; turn it on with keep rules for kotlinx.serialization once a
            // release is tested on the phone (TODO.md backlog).
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
        debug {
            applicationIdSuffix = ".debug" // installs beside the release app
            versionNameSuffix = "-debug"
            ndk { abiFilters += "x86_64" }
            buildConfigField("String", "DEFAULT_SERVER", "\"$developmentServer\"")
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
        // Compose UI tests run on Robolectric with the unit tests and need the app's resources.
        unitTests.isIncludeAndroidResources = true
    }

    lint {
        warningsAsErrors = false
        abortOnError = true
        checkDependencies = false
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.okhttp)
    implementation(libs.androidx.work.runtime.ktx) // the hourly update check (plan T4.2)
    // Scanning the enrollment QR (QR_ENROLLMENT_SPEC §4.4).
    implementation(libs.androidx.camera.core)
    implementation(libs.androidx.camera.camera2)
    implementation(libs.androidx.camera.lifecycle)
    implementation(libs.androidx.camera.compose)
    implementation(libs.zxing.cpp)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test.junit4)
    // The empty activity Compose tests host their content in (debug manifest only, as order-checker).
    debugImplementation(libs.compose.ui.test.manifest)
    testImplementation(libs.robolectric)
    // The decoder is native, so its image test runs on an emulator.
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.ext.junit)
}
