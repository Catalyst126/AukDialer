import sys, re, subprocess as sp, time, xml.etree.ElementTree as ET, traceback
from pathlib import Path
pkg = 'auk.dialer.vroot.test'
out = Path('shots')
def adb(*args, data=None):
    return sp.check_output(['adb', *map(str,args)],input=data,timeout=45)
def sh(cmd):
    return adb('shell',cmd).decode().strip()
def shot(name):
    time.sleep(1)
    for i in range(6):
        focus=sh('dumpsys window | grep mCurrentFocus | head -1')
        if pkg in focus and 'Not Responding' not in focus: break
        print('waiting',focus)
        if 'nexuslauncher' in focus and 'Not Responding' in focus:
            tap('Close app')
        elif 'System UI' in focus and 'Not Responding' in focus: tap('Wait')
        else: time.sleep(1)
    else:
        (out/('failure-'+name+'.png')).write_bytes(adb('exec-out','screencap','-p'))
        raise RuntimeError(focus)
    (out/(name+'.png')).write_bytes(adb('exec-out','screencap','-p'))
    print(name, sh('dumpsys window | grep mCurrentFocus | head -1'))
def nodes():
    for attempt in range(3):
        if 'dumped' in sh('uiautomator dump /sdcard/view.xml 2>&1'):
            return ET.fromstring(adb('exec-out','cat','/sdcard/view.xml'))
        time.sleep(1)
    raise ValueError("No UI dump")
def tap(label, scroll=0):
    for attempt in range(scroll+1):
        tree=nodes()
        for node in tree.iter('node'):
            if label not in (node.get('text'),node.get('content-desc')): continue
            l,t,r,b=map(int,re.findall(r'\d+',node.get('bounds')))
            if b-t<10 or b>1700: continue
            print('tap',label,l,t,r,b)
            sh(f'input tap {(l+r)//2} {(t+b)//2}')
            time.sleep(1)
            return True
        if attempt<scroll:
            sh('input swipe 420 1360 420 510 450')
            time.sleep(.6)
    print('Missing',label,[(n.get('text') or n.get('content-desc')) for n in tree.iter('node') if n.get('text') or n.get('content-desc')][:18])
    return False

def start(w,lang,scale,night,glass,style,order='0,2,1,3,4',hidden='',extra=None):
    sh('am force-stop '+pkg)
    if f'{w*2}x1720' not in sh('wm size'): sh(f'wm size {w*2}x1720')
    sh('settings put system font_scale '+str(scale))
    sh('cmd uimode night '+('yes' if night else 'no'))
    sh(f'cmd locale set-app-locales {pkg} --user 0 --locales {lang}')
    print(sh('cmd locale get-app-locales '+pkg))
    prefs=dict(onboarding_shown=True, screenshot_mode=True, glass_effect=glass, bottom_nav_order=order,bottom_nav_hidden=hidden)
    if glass: prefs.update(bar_accent=0,edge_to_edge=True)
    if style is not None: prefs.update(top_bar_style=style,floating_bottom_nav=True)
    if extra: prefs.update(extra)
    xml=ET.Element('map')
    for k,v in prefs.items():
        if isinstance(v,str): ET.SubElement(xml,'string',name=k).text=v
        else: ET.SubElement(xml,'boolean' if type(v)==bool else 'int',name=k,value=str(v).lower())
    base='/data/user_de/0/'+pkg
    d=base+'/shared_prefs'
    f=d+'/auk_prefs.xml'
    sh('am force-stop '+pkg)
    uid=sh('stat -c %u '+base)
    assert uid.isdigit() and int(uid)>=10000,uid
    adb('shell',f'mkdir -p {d} && cat > {f} && chown {uid}:{uid} {d} {f} && chmod 600 {f} && restorecon -RF {d}',data=ET.tostring(xml))
    print(sh(f'am start -W -n {pkg}/auk.dialer.vroot.MainActivity -a android.intent.action.MAIN -c android.intent.category.LAUNCHER')[-108:])
    time.sleep(3)

integrated = sys.argv[1] == 'integrated'
print(sys.argv[1], sh('getprop ro.build.fingerprint'))
failed = []


def expect(*labels):
    tree = nodes()
    found = {n.get(k) for n in tree.iter('node') if n.get('package') == pkg
             for k in ('text', 'content-desc')}
    missing = set(labels) - found
    assert not missing, (missing, sorted(str(s) for s in found if s)[:22])
    print('verified', labels)


def back_gesture():
    mode = sh('settings get secure navigation_mode')
    print('gesture mode', mode, 'back', sh('settings get global enable_back_animation'))
    if mode != '2':
        print('Gesture navigation unavailable')
        sh('input keyevent 4')
        return
    sh('settings put global animator_duration_scale 1')
    sh('settings put global transition_animation_scale 1')
    sh('settings put global window_animation_scale 1')
    time.sleep(1)
    swipe = sp.Popen(['adb', 'shell', 'input swipe 1 850 640 850 3600'])
    t = time.monotonic()
    for i in range(1, 5):
        time.sleep(max(0, t + 0.68*i - time.monotonic()))
        if swipe.poll() is not None:
            break
        png = adb('exec-out', 'screencap', '-p')
        print('gesture capture', i, round(time.monotonic()-t, 2), 'running', swipe.poll() is None)
        (out/f'gesture-{i}.png').write_bytes(png)
    assert swipe.wait(timeout=15) == 0
    time.sleep(2)


def scenario(name, width, lang, scale, dark, style, order, hidden, title, more):
    start(width, lang, scale, dark, False, style, order, hidden)
    print(name, sh('wm size'), sh('settings get system font_scale'), sh('cmd uimode night'))
    expect(title)
    shot(name)
    if style is not None and more:
        expect(more)
        assert tap(more), name
        shot(name+'-menu')
        if lang == 'fr-FR':
            expect('Enregistrements', 'Messagerie', 'Récents', 'Contacts')
        elif lang == 'de-DE':
            expect('Aufnahmen', 'Voicemail', 'Zuletzt')
        elif lang == 'ru-RU':
            expect('Записи', 'Голосовая почта', 'Недавние')
        if name == 'split':
            assert tap('Recordings')
            shot('recordings')
            expect('Recordings', 'Dialpad')
            assert tap('Dialpad')
            shot('recordings-dialpad')
            expect('Dialpad')
            sh('input keyevent 4')
            shot('recordings-return')
            expect('Recordings', 'Dialpad')
        else:
            sh('input keyevent 4')
            time.sleep(1)
            expect(title)


# Only the disposable emulator has a provider fixture. No call is placed.
assert sh('getprop ro.boot.qemu') == '1' or sh('getprop ro.kernel.qemu') == '1'
for i in range(5):
    stamp = int(time.time() - 3600*(i+1))*1000
    result = sh('content insert --uri content://call_log/calls '
                f'--bind number:s:202555010{i} --bind type:i:{1+i%3} '
                f'--bind date:l:{stamp} --bind duration:l:31 --bind new:i:0 --bind is_read:i:1')
    if result:
        print('fixture', result[:160])
print('fixture count', sh('content query --uri content://call_log/calls --projection _id | grep -c Row || true'))
cases = [
    ('light', 412, 'en-US', 1.0, False, '0,2,1,3,4', '', 'Recents', None),
    ('dark', 412, 'en-US', 1.0, True, '0,2,1,3,4', '', 'Recents', None),
    ('fr4', 320, 'fr-FR', 1.5, False, '4,3,0,2,1', '1', 'Récents', 'Plus'),
    ('fr5', 380, 'fr-FR', 1.0, True, '4,3,0,2,1', '', 'Récents', 'Plus'),
    ('de5', 380, 'de-DE', 1.3, False, '4,3,0,2,1', '', 'Zuletzt', 'Mehr'),
    ('ru5', 360, 'ru-RU', 2.0, True, '3,1,0,2,4', '', 'Недавние', 'Ещё'),
]
for name, width, lang, scale, dark, order, hidden, title, more in cases:
    for style in ([None, 1] if integrated else [None]):
        item = name + ('-split' if style else '-default')
        try:
            scenario(item, width, lang, scale, dark, style, order, hidden, title, more)
        except Exception:
            failed.append(item)
            traceback.print_exc()

if integrated:
    try:
        scenario('split', 360, 'en-US', 1.3, False, 2, '0,2,1,3,4', '', 'Recents', 'More')
    except Exception:
        failed.append('overflow round trip')
        traceback.print_exc()
    try:
        start(412, 'en-US', 1.0, False, False, 1, extra={'show_header_filters': True})
        shot('filters')
        assert tap('Settings') and tap('Interface', 4) and tap('Styles', 9)
        expect('Styles', 'Preview')
        shot('styles')
    except Exception:
        failed.append('styles')
        traceback.print_exc()

try:
    start(412, 'en-US', 1.0, False, False, 1 if integrated else None)
    expect('Recents', 'Dialpad')
    shot('home')
    assert tap('Dialpad')
    expect('Dialpad')
    shot('dialpad')
    back_gesture()
    shot('return')
    expect('Recents', 'Dialpad')
except Exception:
    failed.append('dialpad gesture')
    traceback.print_exc()

print('crash log', sh('logcat -b crash -d -t 12 || true')[-800:])
assert not failed, failed
print('All focused checks passed')
