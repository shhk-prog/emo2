import sys
sys.path.insert(0,'.')
from measure_round8 import lines_by_page
ls=lines_by_page(sys.argv[1])[4]
body=sorted((l for l in ls if 60<l['ymin']<745), key=lambda l:l['ymin'])
for l in body:
    t="".join(l['text'].split())
    if t.startswith('V2') or t.startswith('表1') or t.startswith('Table1') :
        print(t[:20], round(l['ymin'],1))
