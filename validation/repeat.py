"""Keep each isolated result separate from the full-suite XML already archived."""
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

tests = ('CallServiceTest.aTagSetOrRemovedDuringTheCallIsFollowed',
         'journal.PhoneWatchTest.itTellsHowThePhoneStandsAndOnlyWhenThatChanges')
failed = []
for attempt in range(1, 4):
    folder = Path('report/isolated') / str(attempt)
    folder.mkdir(parents=True)
    for test in tests:
        name = 'auk.dialer.vroot.controller.' + test
        cls, method = name.rsplit('.', 1)
        xml = Path('src/app/build/test-results/testDebugUnitTest') / ('TEST-' + cls + '.xml')
        previous = xml.stat().st_mtime_ns if xml.exists() else None
        run = subprocess.run(['./gradlew', ':app:testDebugUnitTest', '--rerun', '--tests', name], cwd='src')
        if not xml.exists() or xml.stat().st_mtime_ns == previous:
            failed.append((attempt, test, 'no fresh XML', run.returncode))
            continue
        data = xml.read_bytes()
        (folder / xml.name).write_bytes(data)
        suite = ET.fromstring(data)
        cases = [(t.get('classname'), t.get('name')) for t in suite.iter('testcase')]
        if run.returncode or cases != [(cls, method)] or any(int(suite.get(k, 0)) for k in ('failures','errors','skipped')):
            failed.append((attempt, test, 'repeat failed', run.returncode))
if failed:
    raise SystemExit(str(failed))
