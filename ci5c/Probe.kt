package auk.dialer.vroot.controller.util

import android.os.SystemClock
import android.util.Log
import java.util.concurrent.atomic.AtomicInteger

internal object Probe {
    var creates = 0
    var single = false
    @Volatile var stop = false
    @Volatile var dispatchStart = 0L
    private val runtime = Runtime.getRuntime()
    private var peak = 0L
    private var accepted = 0L
    private var depth = 0
    private var longest = 0L
    private var mostFrames = 0
    private var samples = 0
    private var duration = 0L
    private var maxSamples = 0
    private var captures = 0L
    val attached = AtomicInteger()
    val removed = AtomicInteger()
    val callbacks = AtomicInteger()
    val stale = AtomicInteger()
    val reports = AtomicInteger()
    val cancelled = AtomicInteger()
    @Volatile var active = 0
    private var gc = 0L

    fun create(mode: Boolean) {
        creates++
        if (creates != 1) return
        single = mode
        Thread({
            var tick = 0
            while (!stop) {
                val current = heap()
                val start = dispatchStart
                if (start > 0L && SystemClock.elapsedRealtime() - start >= 4000L) stop = true
                if (++tick % 40 == 0 || stop) report(current)
                Thread.sleep(25)
            }
        }, "CIProbe").start()
    }

    @Synchronized fun heap(): Long {
        val used = (runtime.totalMemory() - runtime.freeMemory()) / 1024
        peak = maxOf(peak, used)
        if (peak >= 96 * 1024) stop = true
        return used
    }

    @Synchronized fun capture(n: Int) {
        captures++
        depth = maxOf(depth, n)
        heap()
    }

    @Synchronized fun finish(took: Long, stacks: List<Array<StackTraceElement>>) {
        accepted += stacks.size
        longest = maxOf(longest, took)
        maxSamples = maxOf(maxSamples, stacks.size)
        val frames = stacks.sumOf { it.size }
        if (frames > mostFrames) {
            mostFrames = frames
            samples = stacks.size
            duration = took
        }
    }

    @Synchronized private fun report(current: Long) {
        val count = android.os.Debug.getRuntimeStat("art.gc.gc-count")?.toLongOrNull() ?: 0L
        if (gc > 0 && count - gc >= 15) stop = true
        gc = count
        Log.i("DiagCounters", "creates=$creates single=$single captures=$captures accepted=$accepted maxSamples=$maxSamples frames=$mostFrames samples=$samples durationMs=$duration longestMs=$longest depth=$depth peakKiB=$peak usedKiB=$current gc=$gc attached=$attached removed=$removed callbacks=$callbacks reports=$reports cancelled=$cancelled stale=$stale stop=$stop")
        mostFrames = 0
        samples = 0
        duration = 0
        longest = 0
        depth = 0
        maxSamples = 0
    }
}
