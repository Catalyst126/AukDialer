from pathlib import Path
import sys, shutil
base = Path('app/src/main/java/auk/dialer/vroot')
util = base/'controller/util'
shutil.copy(Path(__file__).with_name("Probe.kt"),util)
def change(file,old,new):
    src=file.read_text()
    assert src.count(old)==1, old
    file.write_text(src.replace(old,new))

p=util/'MainThreadSampler.kt'
change(base/'MainActivity.kt','        MainThreadSampler.start()', '''        auk.dialer.vroot.controller.util.Probe.create(intent.getBooleanExtra("single", false))
        MainThreadSampler.start()''')
if sys.argv[1]=='pair':
    change(p,'val mainLooper =','if (Probe.single && Probe.creates > 1) return\n        val mainLooper =')
change(p,'while (true) {','while (!Probe.stop) {')
if sys.argv[1]=='pair':
    change(p,'val stack = mainLooper.thread.stackTrace','val stack = mainLooper.thread.stackTrace\n                    Probe.capture(stack.size)')
    change(p,'startedAt = SystemClock.elapsedRealtime()', 'startedAt = SystemClock.elapsedRealtime()\n                    Probe.dispatchStart = startedAt')
else:
    change(p, 'val stack = capture()', 'val stack = capture()\n        Probe.capture(stack.size)')
    change(p, 'startedAt = now', 'startedAt = now\n        Probe.dispatchStart = now')
    f=util/'PerfLog.kt'
    change(f, 'val listener = Window.', '''val observerId = Probe.attached.incrementAndGet()
        Probe.active = observerId
        Probe.callbacks.set(0)
        val listener = Window.''')
    change(f, 'fun ms(id: Int)', '''if (observerId != Probe.active) Probe.stale.incrementAndGet()
            Probe.callbacks.incrementAndGet()
            fun ms(id: Int)''')
    change(f, 'window.removeOnFrameMetricsAvailableListener(listener)', '''window.removeOnFrameMetricsAvailableListener(listener)
                Probe.active = 0
                Probe.removed.incrementAndGet()''')
    change(f, 'stopped = true', '''handler.postDelayed({ Probe.stale.incrementAndGet() }, this, 1000L)
            stopped = true''')
    change(f,'handler.post { handler.removeCallbacksAndMessages(this) }','''handler.post {
                handler.removeCallbacksAndMessages(this)
                if (handler.hasMessages(0, this)) Probe.stale.incrementAndGet()
                Probe.cancelled.incrementAndGet()
            }''')
    change(f,'if (worst >= SEEN_MS)', '''Probe.reports.incrementAndGet()
            if (worst >= SEEN_MS)''')
change(p,'if (took < SLOW_MS)', 'Probe.dispatchStart = 0L\n        Probe.finish(took, taken)\n        if (took < SLOW_MS)')
