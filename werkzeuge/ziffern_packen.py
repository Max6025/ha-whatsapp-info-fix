"""Verpackt die Zeichen aus wetterszenen_rendern.py: ziffern_packen.py QUELLE ZIELORDNER_SZENE"""
import sys,json,glob,os
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
S,Z=sys.argv[1:]; HUB=130; OBEN=400; UNTEN=760; FEHLT=1080
def f(n):
    i=Image.open(n).convert('RGBA'); b=i.getchannel('A').getbbox(); assert b[1]-HUB>=OBEN and b[3]-HUB<=UNTEN,(n,b)
    i.crop((0,OBEN+HUB,1080,UNTEN+HUB)).save(f'{Z}/wetter/{os.path.basename(n)[:-4]}.webp',quality=90,method=5,alpha_quality=95)
if __name__=='__main__':
    with ProcessPoolExecutor(8) as p: list(p.map(f,sorted(glob.glob(S+'/*_z*_?.png'))))
    J=[json.load(open(x)) for x in glob.glob(S+'/ziffern_tag_*.json')]; bilder={}
    for j in J:
        for b in j['bilder']: l,t,r,u=b['kasten']; bilder.setdefault(b['zeichen'],{})[b['k']]=[b['datei'].split('_z')[1],l,t,r-l,u-t]
    # Lage der Grundlinie im Bild: x=(ax+b)/(ex+1), y=(cx+d)/(ex+1)
    M=[];V=[]
    for x,px,py in J[0]['punkte']: M+=[[x,1,0,0,-px*x],[0,0,x,1,-py*x]]; V+=[px,py]
    lage=np.linalg.lstsq(np.array(M),np.array(V),rcond=None)[0]
    breiten=dict(zip('0123456789,\u2212°',(.4264,.2575,.3746,.3783,.4387,.3814,.4073,.3974,.4177,.4073,.1873,.382,.2563)))
    json.dump(dict(groesse=3.5,mitte=.26,luft=.024,x0=J[0]['x0'],schritt=J[0]['schritt'],oben=OBEN,lage=[float(f'{v:.9g}') for v in lage],breiten=breiten,bilder=bilder),open(f'{Z}/ziffern.json','w'),ensure_ascii=False,separators=(',',':'))
    print({k:len(v) for k,v in bilder.items()})
