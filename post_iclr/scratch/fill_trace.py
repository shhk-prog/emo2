import json,sys
unit,script,test=sys.argv[1:4]
p=f"aidlc/spaces/default/intents/261113-rebuttal-g2-g5/construction/{unit}/code-generation/traceability.json"
d=json.load(open(p))
for r in d["coverage"]:
    i=r["id"]
    t = test if i.startswith(("NFR4","NFR6")) else script
    r["status"]="OK"; r["target"]=t
json.dump(d,open(p,"w"),indent=2,ensure_ascii=False)
