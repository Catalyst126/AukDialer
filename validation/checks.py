import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


def lint(label):
    issues = ET.parse(label + '-report/lint.xml').findall('issue')
    print(label, Counter(i.get('severity') for i in issues))
    return Counter((i.get('id'), i.get('severity'), i.get('message'),
                    tuple(loc.get('file') for loc in i.findall('location')),
                    i.get('errorLine1', '').strip()) for i in issues)


label = sys.argv[1]
if label == 'compare':
    base, candidate = lint('upstream'), lint('integrated')
    added = candidate - base
    print('Added', sum(added.values()), 'Removed', sum((base - candidate).values()))
    assert not added, added
    sys.exit()

tests = {}
for xml in Path('app/build/test-results/testDebugUnitTest').glob('TEST-*.xml'):
    suite = ET.parse(xml).getroot()
    tests[suite.get('name').split('.')[-1]] = int(suite.get('tests'))
    assert not any(int(suite.get(k, '0')) for k in ('failures', 'errors', 'skipped')), xml
print(tests, 'passed', sum(tests.values()))
assert {'SettingsIndexTest', 'DispatchSamplesTest'} <= tests.keys()
if label == 'integrated':
    assert {'FloatingNavTest', 'NavigationStyleTest'} <= tests.keys()
    keys = set("""nav_more nav_show_all_tabs settings_navigation_styles
        settings_navigation_styles_summary settings_top_bar_style settings_bar_style_attached
        settings_top_bar_style_floating settings_top_bar_style_minimal settings_bottom_nav_style_floating
        settings_bottom_nav_style_side_menu settings_navigation_styles_glass
        settings_navigation_styles_overflow settings_navigation_styles_sample""".split())
    files = sorted(Path('app/src/main/res').glob('values*/strings.xml'))
    assert len(files) == 6, files
    for path in files:
        items = ET.parse(path).findall('string')
        counts = Counter(n.get('name') for n in items if ''.join(n.itertext()).strip())
        assert all(counts[k] == 1 for k in keys), path
        print(path.parent.name, len(keys), 'navigation translations present')
