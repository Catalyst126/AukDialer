import re, subprocess as sp, time, sys, xml.etree.ElementTree as ET
pkg = 'auk.dialer.vroot.test'
fixed=sys.argv[1]=='fixed'
def adb(*args, data=None):
    return sp.check_output(['adb', *map(str,args)],input=data,timeout=15)
def sh(cmd):
    return adb('shell',cmd).decode().strip()
def focus():
    assert sh('pidof '+pkg)==pid, 'PID changed'
    f=sh('dumpsys window | grep mCurrentFocus | head -1')
    assert pkg in f and 'Not Responding' not in f and 'MainActivity' in f,f
def read():
    s=sh(f'logcat -d -v raw --pid={pid} -s DiagCounters:I')
    values=[dict((k,int(v) if v.isdigit() else v) for k,v in re.findall(r'(\w+)=(\w+)',l)) for l in s.splitlines() if l.startswith('creates=')]
    assert values,'No counters'
    last=values[-1]
    if last['stop']=='true' or last['creates']>3:
        print('safety stop',last)
        raise RuntimeError('Guard tripped')
    return values

def checkpoint(step,n):
    global pos, initial
    focus()
    rows=read()
    last=rows[-1]
    part=rows[pos:] or [last]
    pos=len(rows)
    high=max(part,key=lambda r:r['frames'])
    names=sh(f'cat /proc/{pid}/task/*/comm 2>/dev/null || true').splitlines()
    counts=[names.count('AukPerfSampler'),names.count('AukPerfFrames')]
    m=sh('dumpsys meminfo '+pkg)
    print(step,'pid',pid,'workers',counts,'last',last,'maxFrames',high['frames'],'samples',high['samples'],'ms',high['durationMs'],'maxDepth',max(r['depth'] for r in part),'longestMs',max(r['longestMs'] for r in part),'maxSamples',max(r['maxSamples'] for r in part))
    for line in m.splitlines():
        if re.search(r'Native Heap |Dalvik Heap |Graphics:|TOTAL PSS:|Views:|Activities:',line):
            print(' '.join(line.split()))
    assert last['creates']==n
    assert counts==[1 if fixed or last['single']=='true' else n,1 if fixed else n],counts
    if fixed:
        assert last['attached']==n and last['removed']==n-1 and last['cancelled']==n-1 and last['stale']==0 and last['callbacks']>0
        assert all(r['maxSamples']<=40 and r['frames']<=5120 for r in rows)
    if step=='start': initial=last['usedKiB']
    if step=='idle': assert last['usedKiB']-initial<32768
    focus()
def tab(label,tap):
    sh('uiautomator dump /sdcard/view.xml')
    root=ET.fromstring(adb('exec-out','cat','/sdcard/view.xml'))
    pts=[]
    for node in root.iter('node'):
        if label in (node.get('text'),node.get('content-desc')):
            l,t,r,b=map(int,re.findall(r'\d+',node.get('bounds')))
            pts.append(((l+r)//2,(t+b)//2))
    assert pts,label
    x,y=max(pts,key=lambda p:p[1])
    assert y>1700,(x,y)
    focus()
    read()
    if tap: sh(f'input tap {x} {y}')

def run(mode):
    global pid,pos
    pos=0
    print('ARM',mode)
    sh('am force-stop '+pkg)
    sh('wm user-rotation lock 0')
    sh('cmd role add-role-holder --user 0 android.app.role.DIALER '+pkg)
    assert pkg in sh("dumpsys role | grep -A5 'android.app.role.DIALER'")
    sh('am force-stop '+pkg)
    assert 'Success' in sh('cmd package compile -f -m speed '+pkg)
    base='/data/user_de/0/'+pkg
    d=base+'/shared_prefs'
    f=d+'/auk_prefs.xml'
    uid=sh('stat -c %u '+base)
    assert uid.isdigit() and int(uid)>=10000
    xml=ET.Element('map')
    for k,v in dict(onboarding_shown=True,screenshot_mode=True,glass_effect=False).items():
        ET.SubElement(xml,'boolean',name=k,value=str(v).lower())
    adb('shell',f'mkdir -p {d} && cat > {f} && chown {uid}:{uid} {d} {f} && chmod 600 {f} && restorecon -RF {d}',data=ET.tostring(xml))
    sh(f'am start -W -n {pkg}/auk.dialer.vroot.MainActivity -a android.intent.action.MAIN -c android.intent.category.LAUNCHER --ez single {mode}')
    pid=sh('pidof '+pkg)
    assert pid.isdigit()
    time.sleep(5)
    checkpoint('start',1)
    tab('Contacts',True)
    time.sleep(2)
    checkpoint('contacts',1)
    tab('Recents',True)
    time.sleep(2)
    checkpoint('recents',1)
    for n,rotation in [(2,1),(3,0)]:
        read()
        focus()
        sh(f'wm user-rotation lock {rotation}')
        time.sleep(4)
        checkpoint('landscape' if rotation else 'portrait',n)
    for _ in range(15):
        time.sleep(1)
        focus()
        read()
    checkpoint('idle',3)
    print('constant-worker regression check', 'PASS' if fixed or mode=='true' else 'FAIL as expected for baseline')

for mode in (['false'] if fixed else ['false','true']):
    try:
        run(mode)
    finally:
        sh('am force-stop '+pkg)
    if mode=='false' and not fixed:
        assert 'Success' in sh('pm clear '+pkg)
        sh('wm user-rotation lock 0')
        time.sleep(2)
        adb('install','-r','-g',sys.argv[2])
