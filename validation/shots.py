import sys, re, subprocess as sp, time, xml.etree.ElementTree as ET, traceback
from pathlib import Path
pkg = 'auk.dialer.vroot'
out = Path('shots')
def adb(*args, data=None):
    return sp.check_output(['adb', *map(str,args)],input=data,timeout=45)
def sh(cmd):
    return adb('shell',cmd).decode().strip()
def nodes():
    for attempt in range(3):
        if 'dumped' in sh('uiautomator dump /sdcard/view.xml 2>&1'):
            return ET.fromstring(adb('exec-out','cat','/sdcard/view.xml'))
        time.sleep(1)
    raise ValueError("No UI dump")

import csv, json, os

batch = sys.argv[1]
control = batch == 'control'
root = Path('app/src/main/res')
cases = list(csv.DictReader(open('validation/matrix.csv')))
assert len(cases)==62 and all(r['source']==os.environ['CANDIDATE'] for r in cases)
def chosen(r):
    if control:
        return r['case'].startswith('Z') or (r['case'][0]=='M' and r['header']==r['bottom']=='attached')
    return r['theme']==batch

def check(condition, reason):
    if not condition:
        raise AssertionError(reason)

def bounds(node):
    return list(map(int,re.findall(r'-?\d+',node.get('bounds'))))

def read_tree(name):
    tree = nodes()
    ET.ElementTree(tree).write(out/(name+'.xml'),encoding='utf-8')
    return [n for n in tree.iter('node') if n.get('package')==pkg]

def has(n,key):
    return any(labels[key] in (n.get(attr) or '').split('\n') for attr in ('text','content-desc'))

def find(tree,key):
    return next((bounds(n) for n in tree if has(n,key)),None)

def centre(b):
    return (b[0]+b[2])//2,(b[1]+b[3])//2

def click(b):
    check(b is not None,'missing button')
    x,y=centre(b)
    sh(f'input tap {x} {y}')
    time.sleep(.8)

def tap(key,scroll=0):
    for attempt in range(scroll+1):
        b=find(nodes().iter('node'), key)
        if b and b[3]-b[1]>10 and b[3]<1680:
            click(b)
            return
        if attempt<scroll:
            sh(f'input swipe {W//2} 1350 {W//2} 555 460')
            time.sleep(.55)
    raise AssertionError('not visible: '+key)

def shot(name,tree=True):
    time.sleep(.6)
    focus=sh('dumpsys window | grep mCurrentFocus | head -1')
    check(pkg in focus and 'Not Responding' not in focus,focus)
    png=adb('exec-out','screencap','-p')
    check(png.startswith(b'\x89PNG'), 'invalid capture')
    (out/(name+'.png')).write_bytes(png)
    log['captured'].append(name)
    return read_tree(name) if tree else []

def seed():
    for i in range(28):
        stamp=int(time.time()-120*(i+1))*1000
        msg=sh('content insert --uri content://call_log/calls '
               f'--bind number:s:20255501{i:02d} --bind type:i:{1+i%3} '
               f'--bind date:l:{stamp} --bind duration:l:31 --bind new:i:0 --bind is_read:i:1')
        if msg: print(msg[:150])
    return sh('content query --uri content://call_log/calls --projection _id').count('Row:')

def start(r,**extra):
    global labels,W
    W=2*int(r['width_dp'])
    lang=r['locale'].split()[0]
    rtl='RTL' in r['locale']
    dark=r['theme']=='dark'
    scale=int(r['font_pct'])/100
    sh('am force-stop '+pkg)
    if f'{W}x1720' not in sh('wm size'): sh(f'wm size {W}x1720')
    sh('settings put system font_scale '+str(scale))
    sh('cmd uimode night '+('yes' if dark else 'no'))
    sh('settings put global debug.force_rtl '+str(int(rtl)))
    sh('setprop debug.force_rtl '+str(rtl).lower())
    sh(f'cmd locale set-app-locales {pkg} --user 0 --locales {lang}')
    labels={e.get('name'):e.text for e in ET.parse(root/'values/strings.xml').findall('string')}
    if lang!='en-US':
        loc='values-b+zh+Hant' if lang=='zh-Hant' else 'values-'+lang.replace('-','-r')
        labels.update({e.get('name'):e.text for e in ET.parse(root/loc/'strings.xml').findall('string')})
    case=r['case']
    hidden='0' if case=='X08' else '1' if r['tabs']=='4' else ''
    order='2,1,0,3,4' if case=='X08' else '0,4,2,1,3' if case in ('X01','X04') else '0,2,1,3,4'
    prefs=dict(onboarding_shown=True,screenshot_mode=True,glass_effect=r['glass']=='1',
               edge_to_edge=r['edge_to_edge']=='1',bar_accent=7,show_header_filters=r['filters']=='1',
               bottom_nav_order=order,bottom_nav_hidden=hidden,default_bottom_nav=2 if hidden=='0' else 0,
               icon_only_nav=case in ('X05','X06','X07'),side_menu=case=='X11')
    if not control:
        prefs.update(top_bar_style=['attached','floating','minimal'].index(r['header']),
                     floating_bottom_nav=r['bottom']=='split')
    prefs.update(extra)
    xml=ET.Element('map')
    for k,v in prefs.items():
        if isinstance(v,str): ET.SubElement(xml,'string',name=k).text=v
        else: ET.SubElement(xml,'boolean' if type(v)==bool else 'int',name=k,value=str(v).lower())
    base='/data/user_de/0/'+pkg
    d=base+'/shared_prefs'
    f=d+'/auk_prefs.xml'
    sh('am force-stop '+pkg)
    uid=sh('stat -c %u '+base)
    check(uid.isdigit() and int(uid)>=10000,uid)
    adb('shell',f'mkdir -p {d} && cat > {f} && chown {uid}:{uid} {d} {f} && chmod 600 {f} && restorecon -RF {d}',data=ET.tostring(xml))
    sh(f'am start -W -n {pkg}/auk.dialer.vroot.MainActivity -a android.intent.action.MAIN -c android.intent.category.LAUNCHER')
    time.sleep(2.8)
    settings=ET.fromstring(sh('cat '+f))
    actual={e.get('name'):e.get('value',e.text or '') for e in settings}
    mismatch={k:actual.get(k) for k,v in prefs.items() if actual.get(k)!=str(v).lower()}
    observed=dict(size=sh('wm size'),density=sh('wm density'),night=sh('cmd uimode night'),
                  scale=sh('settings get system font_scale'),locale=sh('cmd locale get-app-locales '+pkg),
                  rtl=sh('getprop debug.force_rtl'),navigation=sh('settings get secure navigation_mode'))
    observed.update({k:actual.get(k) for k in prefs})
    log['settings'].append(observed)
    print(case,observed)
    # Record every mismatch without aborting the rest of the evidence.
    if mismatch: log['issues'].append('preferences changed '+str(mismatch))
    if f'{W}x1720' not in observed['size'] or '320' not in observed['density'].splitlines()[-1]:
        log['issues'].append('display override')
    if ('yes' if dark else 'no') not in observed['night'].lower() or abs(float(observed['scale'])-scale)>.01:
        log['issues'].append('theme or font scale')
    if lang not in observed['locale'].replace('_','-') or observed['rtl']!=str(rtl).lower():
        log['issues'].append('locale or direction')

def step(fn,*args):
    try:
        return fn(*args)
    except Exception as exc:
        log['issues'].append(fn.__name__+': '+str(exc)[:350])
        traceback.print_exc()
        return None

def mark(name,condition):
    if not condition:
        log['issues'].append(name)

def clip(name,gesture):
    # Short frame sequence for reviewing motion, with no microphone or external recorder.
    task=sp.Popen(['adb','shell',gesture])
    for frame in range(4):
        time.sleep(.18)
        (out/f'{name}-frame{frame}.png').write_bytes(adb('exec-out','screencap','-p'))
    check(task.wait(timeout=10)==0,'gesture failed')
    time.sleep(.7)

def select(name,tree,split,multi=False):
    # Pick a long-clickable call tile well away from its call button and from the bars.
    def rows(t):
        return sorted((bounds(n) for n in t if n.get('long-clickable')=='true'
                       and bounds(n)[2]-bounds(n)[0]>W*.4 and 530<centre(bounds(n))[1]<1190),
                      key=lambda b:b[1])
    options=rows(tree)
    ys=[centre(bounds(n))[1] for n in tree if has(n,'action_call') and 545<centre(bounds(n))[1]<1190]
    y=centre(options[0])[1] if options else (ys[0] if ys else 833)
    x=W//2
    sh(f'input swipe {x} {y} {x} {y} 850')
    active=shot(name+'-selected')
    clear=find(active,'action_clear_selection')
    if not clear:
        # A divider might have been held. Try once on the next row.
        y+=102
        sh(f'input swipe {x} {y} {x} {y} 900')
        active=shot(name+'-selected-retry')
        clear=find(active,'action_clear_selection')
    check(clear,'selection not established')
    old=find(tree,'content_desc_dialpad')
    if split:
        check(old,'dialpad missing before selection')
        log['button']=[old,clear]
        mark('Clear moved',max(abs(a-b) for a,b in zip(centre(old),centre(clear)))<=4)
        mark('inactive dialpad still exposed',not find(active,'content_desc_dialpad'))
    if name in ('X02','X03'):
        # Selecting another row removes actions, so check overflow first.
        cy=centre(clear)[1]
        sh(f'input swipe {W-230} {cy} 95 {cy} 450')
        revealed=shot(name+'-single-actions')
        delete=find(revealed,'content_desc_delete_selected')
        mark('Delete unavailable after scrolling',delete and delete[2]-delete[0]>=48 and delete[2]<clear[0])
        mark('Clear moved during action scroll',find(revealed,'action_clear_selection')==clear)
        sh(f'input swipe 115 {cy} {W-215} {cy} 450')
        time.sleep(.6)
    if multi:
        extra=next((b for b in rows(active) if abs(centre(b)[1]-y)>105),None)
        if extra:
            sh(f'input tap {W//2} {centre(extra)[1]}')
            more=shot(name+'-multiple')
            check(find(more,'action_clear_selection'),'selection lost after adding row')
        else:
            log['inconclusive'].append('second selectable row')
        if split:
            cy=centre(clear)[1]
            sh(f'input swipe {W-191} {cy} 105 {cy} 500')
            shot(name+'-actions')
    click(clear)
    restored=shot(name+'-cleared',True)
    check(not find(restored,'action_clear_selection'),'selection survived Clear')
    if split:
        mark('dialpad not restored',find(restored,'content_desc_dialpad')==old)
    check(find(restored,'settings_title'),'Clear left the list')
    return active

def call_rows(tree):
    return sorted((bounds(n) for n in tree if n.get('long-clickable')=='true'
                   and bounds(n)[2]-bounds(n)[0]>W*.4),key=lambda b:b[1])

def fixture_row(tree,suffix):
    # Screenshot mode preserves the two-digit suffix of each synthetic number.
    number=next((bounds(n) for n in tree if n.get('text','').endswith(suffix)
                 and '\u2022' in n.get('text','')),None)
    if number:
        return next((b for b in call_rows(tree) if b[1]<=centre(number)[1]<=b[3]),None)

def attached_shift(r):
    start(r,show_header_filters=False)
    name=r['case']+'-no-filters'
    top=shot(name+'-top')
    check(find(top,'content_desc_show_filters'),'filters still enabled')
    active=select(name,top,False)
    log['attached_shift_px']=fixture_row(active,'00')[1]-fixture_row(top,'00')[1]
    print(name,'first row shift',log['attached_shift_px'])

def scroll_list(name,top):
    first=fixture_row(top,'00')
    filters=find(top,'filter_all')
    check(first and filters and first[1]>filters[3],'first call missing or behind filters')
    log['first_row']=first
    sh(f'input swipe {W//2} 1300 {W//2} 675 680')
    mid=shot(name+'-mid')
    previous=None
    for _ in range(8):
        sh(f'input swipe {W//2} 1320 {W//2} 410 300')
        time.sleep(.8)
        last=fixture_row(read_tree(name+'-end-check'),'27')
        if last and last==previous:
            break
        previous=last
    else:
        log['issues'].append('last call did not settle within eight swipes')
    end=shot(name+'-end')
    row=fixture_row(end,'27')
    check(row and row==last,'last call missing or still moving')
    log['last_row']=row
    mark('no list movement detected',call_rows(mid)!=call_rows(end))
    button=find(end,'content_desc_dialpad')
    check(button and row[3]<=button[1]-32,'last call behind dock')
    mark('clipped last call',row[3]-row[1]>=first[3]-first[1])
    call=find([n for n in end if row[1]<=centre(bounds(n))[1]<=row[3]],'action_call')
    up=find(end,'content_desc_scroll_to_top')
    mark('last call action obscured',call and (not up or call[3]<=up[1]-24))

def preview(r,enabled):
    start(r,show_header_filters=enabled)
    name=r['case']+'-preview-'+str(int(enabled))
    tap('settings_title',1)
    tap('settings_interface_headline',6)
    tap('settings_navigation_styles',24)
    tree=shot(name)
    check(find(tree,'settings_navigation_styles'),'wrong settings page')
    mark('preview not visible',find(tree,'settings_bottom_nav_preview'))
    mark('sample controls exposed',not find(tree,'call_sort_newest'))

def compare_heading(r):
    # Both revisions have the same Preview card title on Bottom navigation.
    start(dict(r,header='attached',bottom='attached'))
    tap('settings_title',1)
    tap('settings_interface_headline',6)
    tap('settings_bottom_nav_title',24)
    # Shorten both shared pages equally so the shorter list can scroll far enough.
    sh(f'wm size {W}x1200')
    try:
        time.sleep(2)
        check(f'{W}x1200' in sh('wm size'),'comparison viewport')
        record_heading(r['case']+'-shared')
    finally:
        sh(f'wm size {W}x1720')

def record_heading(name):
    key='settings_bottom_nav_preview'
    top=shot(name+'-top')
    check(find(top,'settings_bottom_nav_description'),'wrong comparison page')
    heading=find(top,key)
    check(heading,'missing comparison heading')
    # Aim for the archived Styles heading at y=18, allowing for touch slop.
    # Drag in the list margin, away from the reorder controls.
    distance=heading[1]-18+16
    check(0<distance<850,'unexpected comparison heading position')
    sh(f'input swipe 24 1000 24 {1000-distance} {distance*14}')
    after=find(shot(name+'-scrolled'),key)
    log['shared_heading_px']=[heading,after]
    if not after or abs(after[1]-18)>16:
        log['inconclusive'].append('shared heading did not settle near the clock')

def tabs(r,tree):
    name=r['case']
    rtl=name=='X04'
    old=find(tree,'content_desc_dialpad')
    if name=='X08':
        check(not old,'dialpad despite hidden Recents')
    else:
        check(old,'missing fixed dialpad')
    y=centre(old)[1] if old else 1590
    def strip(t):
        return [bounds(n) for n in t if abs(centre(bounds(n))[1]-y)<90 and
                any(has(n,'nav_'+k) for k in ('contacts','favorites','recordings','voicemail','recents'))]
    if rtl:
        positions=strip(tree)
        mark('RTL order inconclusive',len(positions)>1 and centre(positions[0])[0]>centre(positions[1])[0])
        mark('RTL dialpad left',centre(old)[0]>W*.65)
    left,right=64,W-(188 if old else 62)
    x1,x2=(left,right) if rtl else (right,left)
    for i in range(3):
        gesture=f'input swipe {x1} {y} {x2} {y} 550'
        if i==0 and name in ('X01','X04','X06'):
            clip(name+'-scroll',gesture)
        else:
            sh(gesture)
        time.sleep(.4)
    after=shot(name+'-dragged')
    mark('dialpad moved while browsing',old==find(after,'content_desc_dialpad'))
    if name in ('X05','X06','X07'):
        log['strip']=[strip(tree),strip(after)]
        mark('unexpected exact-fit scroll behaviour',(strip(tree)!=strip(after))==(name=='X06'))
    heading='nav_contacts' if name=='X08' else 'nav_recents'
    mark('tab drag changed page',any(has(n,heading) and centre(bounds(n))[1]<600 for n in after))
    key='nav_voicemail' if name in ('X01','X04') else 'nav_recordings'
    b=next((bounds(n) for n in after if has(n,key) and abs(centre(bounds(n))[1]-y)<100),None)
    check(b,'last tab unavailable: '+key)
    click(b)
    chosen_tab=shot(name+'-last')
    mark('last tab did not open',any(has(n,key) and centre(bounds(n))[1]<600 for n in chosen_tab))
    mark('fixed button shifted',find(chosen_tab,'content_desc_dialpad')==old)
    if name=='X02':
        first=next(bounds(n) for n in tree if has(n,'nav_recents') and bounds(n)[1]>1200)
        label=next(bounds(n) for n in chosen_tab if has(n,key) and bounds(n)[1]>1200)
        mark('French label wrapped',label[3]-label[1]<=first[3]-first[1]+1)
        mark('French label outside tab strip',label[0]>=40 and label[2]<=old[0]-72)
    if name in ('X01','X04','X08'):
        sh(f'wm size {W+74}x1720')
        time.sleep(2)
        rebuilt=shot(name+'-resized')
        mark('selected tab lost on resize',any(has(n,key) and centre(bounds(n))[1]<630 for n in rebuilt))
        sh(f'wm size {W}x1720')
        time.sleep(2)
        shot(name+'-restored')
    if name=='X01':
        sh(f'input swipe 135 890 {W-98} 890 350')
        shot(name+'-pager')
        tap('content_desc_dialpad')
        shot(name+'-dialpad')
        clip(name+'-back','input swipe 1 800 605 800 920')
        shot(name+'-return')

def favorite_fixture():
    for i in range(2):
        sh('content insert --uri content://com.android.contacts/raw_contacts --bind starred:i:1')
        ids=re.findall(r'_id=(\d+)',sh('content query --uri content://com.android.contacts/raw_contacts --projection _id'))
        check(ids,'no synthetic contact id')
        ident=max(map(int,ids))
        for typ,value in [('name',f'Sample{i}'),('phone_v2',f'202555018{i}')]:
            sh('content insert --uri content://com.android.contacts/data '
               f'--bind raw_contact_id:i:{ident} --bind mimetype:s:vnd.android.cursor.item/{typ} '
               f'--bind data1:s:{value}')
        sh(f'content update --uri content://com.android.contacts/raw_contacts/{ident} --bind starred:i:1')

def drawer(r):
    name=r['case']
    tap('content_desc_open_menu')
    shot(name+'-drawer')
    tap('nav_favorites')
    shot(name+'-favorites')
    tap('action_edit')
    shot(name+'-editing')
    tap('action_done')

def banner(r):
    # Android emulator console only. No outgoing calls.
    number='2025550199'
    try:
        check(b'OK' in adb('emu','gsm','call',number),'incoming emulator fixture failed')
        time.sleep(2)
        check(b'OK' in adb('emu','gsm','accept',number),'emulator call unavailable')
        time.sleep(2)
        sh('am start -W -n '+pkg+'/auk.dialer.vroot.MainActivity')
        shot(r['case']+'-banner')
    finally:
        adb('emu','gsm','cancel',number)

def landscape(r):
    sh('cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.threebutton')
    time.sleep(2)
    mark('three buttons unavailable',sh('settings get secure navigation_mode')=='0')
    choices=re.findall(r'com\.android\.internal\.display\.cutout\.emulation\.[a-zA-Z_]+',sh('cmd overlay list'))
    if choices:
        cutout=next((x for x in choices if x.endswith('.tall')),choices[0])
        sh('cmd overlay enable-exclusive --category '+cutout)
        log['cutout']=cutout
    else:
        log['inconclusive'].append('cutout overlay unavailable')
    sh('wm user-rotation lock 1')
    time.sleep(3)
    shot('X12-landscape')
    sh('wm user-rotation lock 0')
    time.sleep(3)
    shot('X12-recreated')

def empty(r):
    if r['case']=='X09':
        try:
            sh('pm revoke '+pkg+' android.permission.READ_CALL_LOG')
            start(r)
            shot('X09-denied')
        finally:
            sh('pm grant '+pkg+' android.permission.READ_CALL_LOG')
    else:
        tap('top_bar_search_placeholder')
        sh('input text Sample')
        shot('X10-search')
        sh('input keyevent 4')
        shot('X10-back')
        sh('input keyevent 4')
        shot('X10-closed')

def welcome(r):
    start(r,onboarding_shown=False)
    shot(r['case']+'-welcome')
    tap('onboarding_get_started')
    time.sleep(2)
    tap('onboarding_next')
    time.sleep(3)
    shot(r['case']+'-welcome-colors')
    tap('onboarding_next')
    time.sleep(3)
    navigation=shot(r['case']+'-welcome-navigation')
    mark('navigation preview not reached',find(navigation,'onboarding_navigation_title'))

def run(r):
    case=r['case']
    if case=='X11':
        step(favorite_fixture)
    if case in ('X01','X04','X06'):
        for setting in ('animator_duration_scale','transition_animation_scale','window_animation_scale'):
            sh('settings put global '+setting+' 1')
    start(r)
    tree=shot(case+'-top')
    check(tree,'empty app hierarchy')
    if case.startswith('Z'):
        mark('missing localized Recents',find(tree,'nav_recents'))
        if not control:
            step(preview,r,True)
            sh(f'input swipe {W//2} 1350 {W//2} 420 600')
            options=shot(case+'-options')
            log['styles_heading_px']=find(options,'settings_bottom_nav_preview')
            mark('missing localized Glass explanation',find(options,'settings_navigation_styles_glass'))
        step(compare_heading,r)
    elif case.startswith('M'):
        mark('missing Recents',find(tree,'nav_recents'))
        mark('filters not reflected',find(tree,'content_desc_hide_filters'))
        split=r['bottom']=='split'
        step(select,case,tree,split,case in ('M02','M18','M28','M42'))
        if log['issues'] and not (out/(case+'-cleared.png')).exists(): start(r)
        step(scroll_list,case,tree)
        if case in ('M01','M07','M25','M31'):
            step(attached_shift,r)
        if not control and (1<=int(case[1:])<=6 or 37<=int(case[1:])<=42):
            step(preview,r,batch=='light')
        if not control and case in ('M06','M25'):
            step(welcome,r)
    elif case in ('X09','X10'):
        step(empty,r)
    elif case=='X11':
        step(drawer,r)
        step(banner,r)
    elif case=='X12':
        step(landscape,r)
    else:
        if case in ('X02','X03'):
            step(select,case,tree,True,True)
            start(r)
            tree=read_tree(case+'-reset')
        step(tabs,r,tree)
        if case=='X03':
            for on in (False,True):
                step(preview,r,on)

check(sh('getprop ro.boot.qemu')=='1' or sh('getprop ro.kernel.qemu')=='1','not an emulator')
check(sh('getprop ro.build.version.sdk')=='35','wrong API')
print(batch,sh('getprop ro.build.fingerprint'))
subset=[r for r in cases if chosen(r)]
# Empty cases must precede seeding. Change system navigation only at the end.
subset.sort(key=lambda r:(r['data']!='empty',r['case']=='X12',r['case']=='X11',r['case']))
seeded=False
reports=[]
for r in subset:
    case=r['case']
    log=dict(case=case,revision=Path('binary/revision').read_text().strip(),captured=[],settings=[],issues=[],inconclusive=[])
    if r['data']!='empty' and not seeded:
        count=step(seed)
        seeded=True
    if seeded:
        log['fixture_count']=count
        mark('missing synthetic calls',count==28)
    else:
        mark('unexpected call history',not sh('content query --uri content://call_log/calls --projection _id').count('Row:'))
    step(run,r)
    if log['issues']:
        print('FAILED',case,log['issues'])
        try:
            (out/(case+'-diagnostic.png')).write_bytes(adb('exec-out','screencap','-p'))
        except Exception:
            traceback.print_exc()
    (out/(case+'.json')).write_text(json.dumps(log,indent=2))
    reports.append(log)
print('attempted',len(reports),'failed',[r['case'] for r in reports if r['issues']])
check(not any(r['issues'] for r in reports),'review case reports')
