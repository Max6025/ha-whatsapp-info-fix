"""Verpackt die PNG aus wetterszenen_rendern.py als WebP: szenen_packen.py QUELLE ZIEL"""
import sys,os
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
S,Z=sys.argv[1:]; HUB=130; K=(80,410+HUB,860,710+HUB)
def f(n):
    b=n[:-4]; i=Image.open(f'{S}/{n}')
    if b.endswith('_v') or b.split('_')[0] in('tag','nacht'):
        i=i.convert('RGBA'); bb=i.getchannel('A').getbbox(); i.crop(K).save(f'{Z}/{b}.webp',quality=90,method=5,alpha_quality=95)
        return bb if not b.endswith('_v') else None
    g=i.convert('RGB'); o=Image.new('RGB',(1080,1920),g.getpixel((540,1915))); o.paste(g,(0,-HUB)); o.save(f'{Z}/{b}.webp',quality=90,method=5)
if __name__=='__main__':
    os.makedirs(Z,exist_ok=True)
    with ProcessPoolExecutor(10) as p: r=[x for x in p.map(f,sorted(os.listdir(S))) if x]
    if r: print('Zahlen von',min(x[0] for x in r),min(x[1] for x in r)-HUB,'bis',max(x[2] for x in r),max(x[3] for x in r)-HUB,'Rahmen',K)
