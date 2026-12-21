import glob,soundfile as sf,json,hashlib,os,sys
from pathlib import Path
fs=sorted(glob.glob('/home/user/data/VocalSetTrain/data_by_singer/*/*/*/*.wav'))
val_singers={'female3','female7','male2','male6'}   # fixed choice, 2 women 2 men
tr=[f for f in fs if f.split('/')[6] not in val_singers]; va=[f for f in fs if f.split('/')[6] in val_singers]
open('/home/user/work/sing_train.txt','w').write('\n'.join(tr))
rows=[]
for f in va:
    sid=f.split('/')[6].replace('female','f').replace('male','m')
    rows.append(('singing','vs-'+sid,f,sf.info(f).duration))
rows.sort(key=lambda r:-r[3]); by={}
for r in rows: by.setdefault(r[1],[]).append(r)
inter=[]
while any(by.values()):
    for k in sorted(by):
        if by[k]: inter.append(by[k].pop(0))
sp=open('/home/user/work/val_speech.tsv').read().strip()
open('/home/user/work/val.tsv','w').write(sp+'\n'+'\n'.join('\t'.join(map(str,r)) for r in inter))
def name(p): return Path(p).stem+'-'+hashlib.sha1(p.encode()).hexdigest()[:8]+'.npy'
split={'speech':[f'/home/user/work/codes/speech/{name(p)}' for p in open('/home/user/work/speech_train.txt').read().split()],
       'singing':[f'/home/user/work/codes/singing/{name(p)}' for p in tr]}
split={k:[p for p in v if os.path.exists(p)] for k,v in split.items()}
json.dump(split,open('/home/user/work/split.json','w'))
print(len(tr),len(va),{k:len(v) for k,v in split.items()}, 'val durations max', [round(r[3],1) for r in inter[:6]])
