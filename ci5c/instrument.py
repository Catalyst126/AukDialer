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
change(p,'val stack = mainLooper.thread.stackTrace','val stack = mainLooper.thread.stackTrace\n                    Probe.capture(stack.size)')
change(p,'startedAt = SystemClock.elapsedRealtime()', 'startedAt = SystemClock.elapsedRealtime()\n                    Probe.dispatchStart = startedAt')
change(p,'if (took < SLOW_MS)', 'Probe.dispatchStart = 0L\n        Probe.finish(took, taken)\n        if (took < SLOW_MS)')
