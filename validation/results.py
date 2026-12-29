"""Collect the fork's JUnit and lint evidence without treating a report as success."""
import json
import os
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

role = os.environ['ROLE']
out = Path('report')
out.mkdir(exist_ok=True)
build = Path('src/app/build')
cases, trouble = [], []
totals, lint = Counter(), Counter()
for path in sorted((build/'test-results/testDebugUnitTest').glob('TEST-*.xml')):
    shutil.copy(path, out)
    root = ET.parse(path).getroot()
    for key in ('tests','failures','errors','skipped'):
        totals[key] += int(root.get(key,'0'))
    for test in root.iter('testcase'):
        fail = test.find('failure')
        if fail is None:
            fail = test.find('error')
        state = 'failed' if fail is not None else 'skipped' if test.find('skipped') is not None else 'passed'
        cases.append((test.get('classname').split('.')[-1], test.get('name'), state,
                      fail.get('type','') if fail is not None else ''))
totals['passed'] = totals['tests'] - totals['errors'] - totals['failures'] - totals['skipped']
required = {'TextsTest'}
if role != 'control':
    required.update(['NavigationStyleTest','NavigationBarsTest'])
if role != 'before':
    required.update(['SettingsIndexTest','BehindTheBarsTest','MainScreenTest','LooksTest','TextFitTest'])
    if role == 'candidate':
        required.add('FloatingNavTest')
    for path in (build/'reports').glob('lint-results-debug.*'):
        shutil.copy(path, out)
        if path.suffix == '.xml':
            lint.update(issue.get('severity') for issue in ET.parse(path).findall('issue'))
    if not (out/'lint-results-debug.xml').exists() or lint['Error'] or lint['Fatal']:
        trouble.append('missing lint XML or lint errors')
    if totals['failures'] or totals['errors']:
        trouble.append('test failures')
missing = required - {c for c,n,s,e in cases if s != 'skipped'}
if missing or totals['skipped'] or len(cases) != totals['tests']:
    trouble.append('missing or skipped tests: '+str(sorted(missing)))
formal = [s for c,n,s,e in cases if c=='TextsTest' and n=='theUserIsSpokenToFormally']
if formal != (['failed'] if role=='before' else ['passed']):
    trouble.append('German formality check missing or unexpected outcome')
failed = [(c,n,e) for c,n,s,e in cases if s=='failed']
if role=='candidate':
    for cls, method in [('FloatingNavTest','aLongWordKeepsItsMeasuredWidthWhenItFitsInTheViewport'),
                        ('FloatingNavTest','overflowShowsPartOfTheIconInsteadOfJustItsMargin'),
                        ('NavigationBarsTest','fullWidthTabsFadeOnlyAtTheEdgeWithMoreContent'),
                        ('NavigationBarsTest','aHiddenSelectionActionHasAnEdgeCueUntilScrolledIntoView')]:
        if not any(c==cls and n==method and s=='passed' for c,n,s,_ in cases):
            trouble.append('missing or failed regression: '+method)
if role=='before':
    expected = {'theRecentsSampleUsesTheChosenSplitBar',
                'anUnreleasedSwitchCannotChangeTheDefault','theUserIsSpokenToFormally',
                'swipingAndReopeningRevealTheSelectedTabWithoutGlassSupport',
                'browsingTabsLeavesThePageAndTheDialpadAlone',
                'aRestoredRightToLeftBarShowsTheLastPageBesideTheFixedButton',
                'callsPassBehindTheSolidBarButTheLastOneStopsAboveIt',
                'aFloatingHeaderKeepsTheListStillWithAnAttachedBottomBar',
                'solidBarsStayInPlaceWhenPickingCalls','minimalUsesThePageColourEvenWithGlassAndBands'}
    path = out/'gradle-status'
    if not path.exists() or path.read_text().strip()!='1' or totals['errors'] or totals['tests'] < 11:
        trouble.append('baseline did not complete as an expected assertion run')
    if not any(c=='NavigationBarsTest' for c,n,e in failed) or not any(c=='NavigationStyleTest' for c,n,e in failed):
        trouble.append('missing navigation or migration reproduction')
    for c,n,e in failed:
        if n.split('[')[0] not in expected or 'Assertion' not in e:
            trouble.append('unclassified baseline failure: '+n+' '+e)
summary = dict(role=role, totals=totals, lint=lint, formality=formal, failed=failed,
               checked={c:sum(a==c for a,*_ in cases) for c in sorted(required)}, problems=trouble)
(out/'summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary)[:3200])
if trouble:
    raise SystemExit(1)
