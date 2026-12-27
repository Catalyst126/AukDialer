package auk.dialer.vroot

import android.os.Build
import android.provider.Settings
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.core.app.ActivityScenario
import auk.dialer.vroot.controller.util.VCardWriter
import auk.dialer.vroot.controller.util.VCardReader
import auk.dialer.vroot.modal.data.Contact
import org.junit.Test
import org.junit.Assert.*
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NavigationRegression {
    private val args = InstrumentationRegistry.getArguments()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test fun threeButtonLaunch() {
        assertEquals(args.getString("api")!!.toInt(), Build.VERSION.SDK_INT)
        val scale = args.getString("scale")!!.toFloat()
        assertEquals(scale, Settings.System.getFloat(context.contentResolver, "font_scale"), 0f)
        assertEquals(0, Settings.Secure.getInt(context.contentResolver, "navigation_mode"))
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            InstrumentationRegistry.getInstrumentation().waitForIdleSync()
            scenario.onActivity {
                assertEquals(scale, it.resources.configuration.fontScale, 0f)
                assertTrue(it.window.decorView.isShown)
                assertFalse(it.isFinishing)
            }
        }
    }

    @Test fun restoreSyntheticVCardFile() {
        val contacts = listOf("Example, Alpha", "Sample; Beta").mapIndexed { i, name ->
            Contact(id = "fixture$i", name = name, emails = listOf("fixture$i@example.invalid"),
                company = "Synthetic; Lab")
        }
        val file = java.io.File.createTempFile("synthetic", ".vcf", context.cacheDir)
        try {
            file.writeText(VCardWriter.cards(contacts))
            val restored = VCardReader.parse(file.readText())
            assertEquals(contacts.map { it.name }, restored.map { it.name })
            assertEquals(contacts.map { it.company }, restored.map { it.company })
            assertEquals(contacts.map { it.emails }, restored.map { it.emails })
        } finally {
            file.delete()
        }
    }
}
