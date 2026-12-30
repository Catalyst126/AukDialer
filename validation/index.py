"""Record missing cases before making contact sheets, even on partial runs."""
import csv, json, os, sys
from pathlib import Path

batch=sys.argv[1]
out=Path('shots')
out.mkdir(exist_ok=True)
rows=list(csv.DictReader(open('validation/matrix.csv')))
expected={f'M{i:02}' for i in range(1,49)} | {f'X{i:02}' for i in range(1,13)} | {'Z01','Z02'}
if len(rows)!=len(expected) or {r['case'] for r in rows}!=expected:
    raise SystemExit('Missing, duplicate or unexpected case in matrix')
if batch=='control':
    rows=[r for r in rows if r['case'].startswith('Z') or (r['case'][0]=='M' and r['header']==r['bottom']=='attached')]
else:
    rows=[r for r in rows if r['theme']==batch]
expected={r['case'] for r in rows}
actual={p.stem for p in out.glob('*.json')}
issues={}
if actual!=expected:
    issues['case IDs']=sorted(expected^actual)
revision=os.environ['CONTROL' if batch=='control' else 'CANDIDATE']
summary=[]
for r in rows:
    name=r['case']
    file=out/(name+'.json')
    item=json.loads(file.read_text()) if file.exists() else {'issues':['not executed'],'captured':[]}
    required=['top','mid','selected','end'] if name.startswith('M') else ['top']
    if name.startswith('Z'):
        required+=['shared-top','shared-scrolled']
        if batch!='control':
            required+=['preview-1','options']
    if name in ('X02','X03'):
        required+=['selected','single-actions','last']
    if name in ('M01','M07','M25','M31'):
        required+=['no-filters-top','no-filters-selected']
    if item.get('case')!=name or item.get('revision')!=revision or not item.get('settings'):
        item['issues'].append('case, revision or settings evidence missing or incorrect')
    if item.get('settings'):
        initial=item['settings'][0]
        settings={'glass_effect':r['glass']=='1','edge_to_edge':r['edge_to_edge']=='1',
                  'show_header_filters':r['filters']=='1','icon_only_nav':name in ('X05','X06','X07'),
                  'side_menu':name=='X11','rtl':'RTL' in r['locale']}
        if batch!='control':
            settings.update(floating_bottom_nav=r['bottom']=='split',
                            top_bar_style=['attached','floating','minimal'].index(r['header']))
        for key,value in settings.items():
            if initial.get(key)!=str(value).lower():
                item['issues'].append('wrong initial '+key)
    if len(set(item['captured']))!=len(item['captured']):
        item['issues'].append('duplicate capture')
    missing=[x for x in required if name+'-'+x not in item['captured'] or
             not all((out/(name+'-'+x+ext)).is_file() for ext in ('.png','.xml'))]
    if missing:
        item['issues'].append('missing '+str(missing))
    if item['issues']:
        issues[name]=item['issues']
    summary.append([name,len(item['captured']),item['issues'],item.get('inconclusive',[])])
with (out/'coverage.csv').open('w') as fp:
    w=csv.writer(fp)
    w.writerow(['case','captures','failures','inconclusive'])
    w.writerows(summary)
print('Cases',len(rows),'gaps',issues)
from PIL import Image, ImageDraw
def sheet(name,files,cols):
    for start in range(0,len(files),cols*4):
        group=files[start:start+cols*4]
        board=Image.new('RGB',(cols*250,((len(group)+cols-1)//cols)*508),'#777777')
        draw=ImageDraw.Draw(board)
        for i,path in enumerate(group):
            x,y=i%cols*250,i//cols*508
            draw.text((x+5,y+3),path.stem,fill='white')
            if path.exists():
                with Image.open(path) as image:
                    image.thumbnail((246,484))
                    board.paste(image,(x+(250-image.width)//2,y+21))
        board.save(out/f'{name}-{start//(cols*4)+1}.jpg',quality=90)
primary=[out/(r['case']+'-'+state+'.png') for r in rows if r['case'][0]=='M'
         for state in ['top','mid','selected','end']]
sheet('core',primary,4)
sheet('extras',sorted(set(out.glob('*.png'))-set(primary)),5)
if issues:
    raise SystemExit(1)
