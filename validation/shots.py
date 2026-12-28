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

print(sh('getprop ro.build.fingerprint'))
failed = []
assert sh('getprop ro.boot.qemu') == '1' or sh('getprop ro.kernel.qemu') == '1'
labels = {
    'en-US': ('Settings','Interface','Styles','Preview','Newest first','All'),
    'fr-FR': ('Paramètres','Interface','Styles','Aperçu','Plus récents d’abord','Tous'),
    'de-DE': ('Einstellungen','Benutzeroberfläche','Stile','Vorschau','Neueste zuerst','Alle'),
    'ru-RU': ('Настройки','Интерфейс','Стили','Предпросмотр','Сначала новые','Все'),
}

def check_preview(lang):
    tree=nodes()
    names={n.get(k) for n in tree.iter('node') if n.get('package')==pkg for k in ('text','content-desc')}
    _,_,title,preview,sort,all_label=labels[lang]
    assert title in names and preview in names, (title,preview,names)
    assert not names.intersection({sort,all_label,'Contact 1'}), names
    print('Preview present, sample controls absent from UIAutomator',lang)

def check_prefs(on,style,split):
    xml=ET.fromstring(sh('cat /data/user_de/0/'+pkg+'/shared_prefs/auk_prefs.xml'))
    saved={n.get('name'):n.get('value') for n in xml}
    for key,value in [('show_header_filters',on),('top_bar_style',style),('floating_bottom_nav',split)]:
        assert saved.get(key)==str(value).lower(), (key,saved.get(key),value)
    print('Saved filter and style values unchanged',on,style,split)

def capture(name,style,split,night,w,scale,lang,glass,on):
    start(w,lang,scale,night,glass,style,extra=dict(show_header_filters=on,floating_bottom_nav=split))
    print(name,sh('wm size'),sh('settings get system font_scale'),sh('cmd uimode night'))
    settings,interface,title,*_=labels[lang]
    assert tap(settings,1) and tap(interface,5) and tap(title,26), name
    shot(name)
    check_preview(lang)
    if name=='floating-split-on':
        # Inside the miniature's sort chip and filter button, then drag the page from the sample.
        for x,y in [(305,488),(513,440)]:
            sh(f'input tap {x} {y}')
            time.sleep(.5)
        shot('after-taps')
        check_preview(lang)
        sh('input swipe 410 850 410 430 450')
        time.sleep(.6)
        shot('after-drag')
    check_prefs(on,style,split)

cases=[
    ('floating-split',1,True,False,412,1.0,'en-US',False),
    ('attached-bar',0,False,False,412,1.0,'en-US',False),
    ('minimal-split',2,True,True,412,1.0,'en-US',False),
    ('floating-bar',1,False,True,380,1.3,'de-DE',False),
    ('attached-split',0,True,True,360,2.0,'ru-RU',False),
    ('minimal-bar',2,False,False,320,1.5,'fr-FR',False),
    ('glass',1,True,True,412,1.0,'en-US',True),
]
for case,*args in cases:
    if case != 'attached-split': continue
    for on in (True,False):
        name=case+('-on' if on else '-off')
        try:
            capture(name,*args,on)
        except Exception:
            failed.append(name)
            traceback.print_exc()
            (out/('failure-'+name+'.png')).write_bytes(adb('exec-out','screencap','-p'))
print('crash log',sh('logcat -b crash -d -t 12 || true')[-800:])
assert not failed, failed
print('All Styles checks passed')
