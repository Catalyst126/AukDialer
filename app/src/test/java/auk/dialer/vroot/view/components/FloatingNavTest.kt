package auk.dialer.vroot.view.components

import auk.dialer.vroot.controller.util.PreferenceManager
import auk.dialer.vroot.view.screen.openDockDialpad
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test

class FloatingNavTest {
    @Test
    fun contactsDialpadSelectsReorderedRecentsBeforeOpening() = runBlocking {
        val tabs = listOf(PreferenceManager.TAB_CONTACTS, PreferenceManager.TAB_FAVORITES, PreferenceManager.TAB_RECENTS)
        var selected = tabs.first()
        val openedFrom = mutableListOf<Int>()
        openDockDialpad(tabs, { selected = tabs[it] }) { openedFrom.add(selected) }
        assertEquals(listOf(PreferenceManager.TAB_RECENTS), openedFrom)
    }

    @Test
    fun hiddenRecentsCannotBeSelectedByDock() = runBlocking {
        openDockDialpad(listOf(PreferenceManager.TAB_CONTACTS), { error("Selected hidden tab") }) {
            error("Opened hidden dialpad")
        }
    }

    @Test
    fun compactDockReservesAnOverflowTarget() {
        assertEquals(3, floatingNavVisibleTabCount(tabCount = 5, dockWidthDp = 224f, iconOnly = false))
    }

    @Test
    fun allTabsFitAtTheMinimumTouchWidth() {
        assertEquals(5, floatingNavVisibleTabCount(tabCount = 5, dockWidthDp = 240f, iconOnly = true))
    }

    @Test
    fun labelsHaveMoreRoomThanIcons() {
        assertEquals(3, floatingNavVisibleTabCount(tabCount = 5, dockWidthDp = 240f, iconOnly = false))
    }

    @Test
    fun narrowDockCanExposeEveryTabThroughOverflow() {
        assertEquals(0, floatingNavVisibleTabCount(tabCount = 5, dockWidthDp = 80f, iconOnly = false))
    }
}
