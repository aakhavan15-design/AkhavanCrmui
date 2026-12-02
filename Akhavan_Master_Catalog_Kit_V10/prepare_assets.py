"""Preserve source pixels, profiles and aspect ratios; legacy IDs retained."""
import argparse,json,re
from pathlib import Path
from PIL import Image,ImageOps
import numpy as np

def prepare(src,logo=None,out='cut'):
    out=Path(out); out.mkdir(parents=True,exist_ok=True); seen={}; report=[]
    files=sorted(p for p in Path(src).rglob('*') if p.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.tif','.tiff') and p.is_file() and (not logo or p.resolve()!=Path(logo).resolve()) and out.resolve() not in p.resolve().parents)
    for p in files:
        k=re.sub(r'-1$','',p.stem.replace('pdf_','p'))
        if k in seen: raise ValueError(f'Duplicate legacy ID {k}: {seen[k]} and {p}')
        seen[k]=str(p)
    for k,p in seen.items():
        with Image.open(p) as original:
            im=ImageOps.exif_transpose(original).convert('RGBA'); bb=im.getchannel('A').getbbox()
            if not bb: raise ValueError(f'Empty alpha: {p}')
            im=im.crop(bb); profile=original.info.get('icc_profile'); kw={'icc_profile':profile} if profile else {}
            im.save(out/f'{k}.png',**kw)
            report.append(dict(id=k,source=p,pixels=list(im.size),icc=bool(profile),opaque=im.getchannel('A').getextrema()==(255,255),max_print_mm_300ppi=[round(v*25.4/300,2) for v in im.size]))
    if logo:
        with Image.open(logo) as src_logo:
            lg=src_logo.convert('RGBA'); a=np.asarray(lg.getchannel('A'))
            if a.min()==255: a=np.uint8(np.clip((255-np.asarray(lg.convert('L'),dtype=float))/255,0,1)*255)
            mask=Image.fromarray(a); bb=mask.getbbox()
            if not bb: raise ValueError('Empty logo mask')
            for n,c in [('k',0),('w',255)]:
                im=Image.new('RGBA',lg.size,(c,c,c,255)); im.putalpha(mask); im.crop(bb).save(out/f'logo_{n}.png')
    (out/'asset_manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8'); return report
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('src'); p.add_argument('logo',nargs='?'); p.add_argument('--out',default='cut'); a=p.parse_args(); print(len(prepare(a.src,a.logo,a.out)),'assets')
