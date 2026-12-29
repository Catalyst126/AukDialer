"""Record missing cases before making contact sheets, even on partial runs."""
import csv, json, sys
from pathlib import Path

batch=sys.argv[1]
out=Path('shots')
out.mkdir(exist_ok=True)
rows=list(csv.DictReader(open('validation/matrix.csv')))
if batch=='control':
    rows=[r for r in rows if r['case'][0]=='M' and r['header']==r['bottom']=='attached']
else:
    rows=[r for r in rows if r['theme']==batch]
issues={}
summary=[]
for r in rows:
    name=r['case']
    file=out/(name+'.json')
    item=json.loads(file.read_text()) if file.exists() else {'issues':['not executed'],'captured':[]}
    required=['top','mid','selected','end'] if name.startswith('M') else ['top']
    missing=[x for x in required if not (out/(name+'-'+x+'.png')).exists()]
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
if issues or len(rows)!=(8 if batch=='control' else 30):
    raise SystemExit(1)
