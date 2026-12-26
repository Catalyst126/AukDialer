import re, subprocess as sp, time, xml.etree.ElementTree as ET, traceback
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
            if b-t<10 or b>1670: continue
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

cases=[
('en-default',412,'en-US',1.0,False,False,None),
('en-412',412,'en-US',1.0,False,False,1),
('fr-320',320,'fr-FR',1.0,False,False,1,'4,3,0,2,1','1'),
('fr-360',360,'fr-FR',1.3,True,True,2,'3,4,0,1,2'),
('de-379',379,'de-DE',1.0,False,True,1,'4,3,0,1,2'),
('de-380',380,'de-DE',1.0,False,True,1,'4,3,0,1,2'),
('ru-412',412,'ru-RU',1.5,True,False,2,'3,1,0,2,4','4'),
('fr-max',320,'fr-FR',2.0,True,True,1,'4,3,0,2,1'),
('ru-max',360,'ru-RU',2.0,False,False,1,'3,1,0,2,4'),
('en-dark',360,'en-US',1.0,True,True,2),
('en-icons',380,'en-US',1.0,False,False,0,'0,2,1,3,4','',{'icon_only_nav':True}),
('en-hidden',360,'en-US',1.0,True,False,1,'2,1,3,4,0','0'),
('en-invalid',412,'en-US',1.0,False,False,None,'0,2,1,3,4','',{'top_bar_style':'bad','floating_top_bar':True,'floating_bottom_nav':1}),
('en-legacy',412,'en-US',1.0,False,False,None,'0,2,1,3,4','',{'floating_top_bar':True}),
('en-search',360,'en-US',1.0,True,True,2),
('en-ime',360,'en-US',1.3,False,False,1),
('en-editor',360,'en-US',1.0,False,True,1),
('en-drawer',360,'en-US',1.0,False,False,1,'0,2,1,3,4','',{'side_menu':True}),
('fr-379',379,'fr-FR',1.0,True,False,2,'3,4,0,2,1','1'),
('fr-380',380,'fr-FR',1.0,True,False,2,'3,4,0,2,1','1'),
('fr-412',412,'fr-FR',1.0,False,True,1,'4,3,0,2,1'),
('de-max',320,'de-DE',2.0,True,False,2,'4,1,0,3,2','2'),
('en-glass-default',412,'en-US',1.0,True,True,None),
]
failed=[]
for name,*case in cases:
    try:
        start(*case)
        shot(name)
        if not sh('pidof '+pkg+' || true'): raise ValueError('app stopped')
        if name in ('fr-max','fr-320','ru-max','fr-360'):
            if tap('Ещё' if name=='ru-max' else 'Plus'): shot(name+'-more')
        if name in ('en-412','en-dark'):
            if tap('More'):
                shot(name+'-more')
                if tap('Recordings'):
                    shot(name+'-recordings')
                    if tap('Dialpad'):
                        shot(name+'-dial')
                        sh('input keyevent 4')
                        shot(name+'-back')
            if tap('Settings') and tap('Interface',4) and tap('Styles',9):
                shot(name+'-styles')
                sh('input swipe 340 1270 340 530 430')
                shot(name+'-options')
            else: shot(name+'-settings')
        if name=='en-search':
            if tap('Settings') and tap('Search settings'):
                sh('input text Minimal')
                shot(name+'-results')
                if tap('Header'): shot(name+'-target')
        if name=='en-ime':
            if tap('Show filters'): shot(name+'-chips')
            if tap('Search'):
                shot(name+'-open')
                sh('input keyevent 4')
                shot(name+'-closed')
        if name=='en-editor':
            if tap('Settings') and tap('Interface',4) and tap('Bottom navigation',10):
                shot(name+'-preview')
        if name=='en-drawer' and tap('Open menu'): shot(name+'-open')
    except Exception:
        failed.append(name)
        traceback.print_exc()
        print(sh('logcat -b crash -d -t 16 || true'))

assert not failed,failed
for suffix in ['fr-320-more','en-dark-styles','en-412-styles','en-dark-dial','en-412-back']:
    assert (out/(suffix+'.png')).exists(),suffix
