package auk.dialer.vroot

import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import auk.dialer.vroot.view.screen.onboarding.RecentsPreview
import auk.dialer.vroot.controller.util.PreferenceManager
import auk.dialer.vroot.view.theme.AukTheme
import auk.dialer.vroot.controller.BackupViewModel
import auk.dialer.vroot.modal.`interface`.IContactsRepository
import auk.dialer.vroot.modal.`interface`.ICallLogRepository
import auk.dialer.vroot.modal.data.CallLogEntry
import auk.dialer.vroot.modal.data.ContactSaveResult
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

    @Test fun drawNavigationPreviews() {
        val raw = context.createDeviceProtectedStorageContext()
            .getSharedPreferences("auk_prefs", android.content.Context.MODE_PRIVATE)
        val tintKey = PreferenceManager.KEY_BAR_ACCENT
        val edgeKey = PreferenceManager.KEY_EDGE_TO_EDGE
        val original = raw.all
        try {
            ActivityScenario.launch(MainActivity::class.java).use { scenario ->
                for (dark in listOf(false, true)) for (header in 0..2) for (split in listOf(false, true)) {
                    val tint = header * 5
                    val name = "header=$header split=$split dark=$dark tint=$tint"
                    val drawn = java.util.concurrent.CountDownLatch(1)
                    val overflow = java.util.concurrent.atomic.AtomicReference<Boolean>()
                    scenario.onActivity { activity ->
                        raw.edit().putInt(tintKey, tint).putBoolean(edgeKey, dark).apply()
                        activity.setContent {
                            androidx.compose.runtime.key(name) {
                                AukTheme(darkTheme = dark) {
                                    Box(Modifier.fillMaxSize().drawWithContent {
                                        drawContent()
                                        if (size.width > 0 && size.height > 0) drawn.countDown()
                                    }) {
                                        RecentsPreview(
                                            topBarStyle = header, floating = split,
                                            visibleTabs = listOf(0, 2, 1, 3, 4),
                                            onOverflowChange = { overflow.set(it) }
                                        )
                                    }
                                }
                            }
                        }
                    }
                    assertTrue(name, drawn.await(15, java.util.concurrent.TimeUnit.SECONDS))
                    if (split) assertNotNull(name, overflow.get())
                    println("Rendered $name overflow=${overflow.get()}")
                }
            }
        } finally {
            val editor = raw.edit()
            if (tintKey in original) editor.putInt(tintKey, original[tintKey] as Int) else editor.remove(tintKey)
            if (edgeKey in original) editor.putBoolean(edgeKey, original[edgeKey] as Boolean) else editor.remove(edgeKey)
            editor.apply()
        }
    }

    private inline fun <reified T> fake(crossinline op: (String, Array<out Any?>) -> Any?): T =
        java.lang.reflect.Proxy.newProxyInstance(T::class.java.classLoader, arrayOf(T::class.java)) { _, m, a ->
            op(m.name, a ?: emptyArray())
        } as T

    @Test fun syntheticBackupAndRestore() {
        val people = mutableListOf(Contact("fixture", "Sample, Person", emails = listOf("demo@example.invalid")))
        val logs = mutableListOf(CallLogEntry(1L, "", "Synthetic", 3, 123456L, 0L, null, null))
        val expected = logs.toList()
        val vm = BackupViewModel(
            fake<IContactsRepository> { name, a ->
                when (name) {
                    "getDeviceContactsWithDetails" -> people.toList()
                    "saveContact" -> { people.add(a[0] as Contact); ContactSaveResult.SAVED }
                    else -> error(name)
                }
            },
            fake<ICallLogRepository> { name, a ->
                when (name) {
                    "getCalls" -> logs.toList()
                    "saveCallLog" -> logs.add(a[0] as CallLogEntry)
                    else -> error(name)
                }
            }
        )
        fun awaitStatus(id: Int) {
            val until = android.os.SystemClock.elapsedRealtime() + 10000
            while (vm.status.value == null && android.os.SystemClock.elapsedRealtime() < until) Thread.sleep(50)
            assertEquals(context.getString(id), vm.status.value)
            vm.clearStatus()
        }
        val card = java.io.File.createTempFile("sample", ".vcf", context.cacheDir)
        val history = java.io.File.createTempFile("sample", ".json", context.cacheDir)
        try {
            vm.exportContacts(context, android.net.Uri.fromFile(card))
            awaitStatus(R.string.backup_contacts_export_success)
            vm.exportCallLogs(context, android.net.Uri.fromFile(history))
            awaitStatus(R.string.backup_call_logs_export_success)
            people.clear()
            logs.clear()
            vm.importContacts(context, android.net.Uri.fromFile(card))
            awaitStatus(R.string.backup_contacts_import_success)
            vm.importCallLogs(context, android.net.Uri.fromFile(history))
            awaitStatus(R.string.backup_call_logs_import_success)
            assertEquals(expected, logs)
            assertEquals("Sample, Person", people.single().name)
            assertEquals(listOf("demo@example.invalid"), people.single().emails)
        } finally {
            card.delete()
            history.delete()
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
