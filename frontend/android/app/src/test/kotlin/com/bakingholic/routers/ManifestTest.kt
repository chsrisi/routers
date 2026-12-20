package com.bakingholic.routers

import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * The manifest names every component by its package (the classes moved into subpackages in
 * 0.2.0). A stale name would compile but crash or never fire on the phone.
 */
class ManifestTest {
    private val manifest = File("src/main/AndroidManifest.xml").readText()

    @Test fun componentsPointAtTheirPackages() {
        for (name in listOf(".RoutersApp", ".MainActivity", ".tracker.TrackerService", ".shift.AlarmReceiver", ".shift.BootReceiver")) {
            assertTrue("$name missing from the manifest", manifest.contains("android:name=\"$name\""))
        }
    }

    @Test fun everyComponentClassExists() {
        val names = Regex("android:name=\"\\.([\\w.]+)\"").findAll(manifest).map { it.groupValues[1] }.toList()
        assertTrue(names.isNotEmpty())
        for (name in names) {
            val path = "src/main/kotlin/com/bakingholic/routers/" + name.replace('.', '/').substringBeforeLast('/')
            val cls = name.substringAfterLast('.')
            val dir = File(if (name.contains('.')) path else "src/main/kotlin/com/bakingholic/routers")
            val found = dir.listFiles().orEmpty().filter { it.isFile && it.name.endsWith(".kt") }.any { it.readText().contains(Regex("class $cls\\b")) }
            assertTrue("no class $cls in $dir", found)
        }
    }
}
