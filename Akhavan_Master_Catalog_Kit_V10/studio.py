"""Non-destructive 2D studio compositing. Requires approved alpha masks; no relighting."""
import argparse,json,math
from pathlib import Path
from PIL import Image,ImageFilter,ImageCms,ImageOps
import numpy as np

def compose(spec,root=Path('.')):
    w,h=spec['canvas']; canvas=Image.new('RGBA',(w,h),spec.get('background','#ffffff')); report=[]; layers=[]
    for item in spec['products']:
        p=root/item['image']; im=Image.open(p).convert('RGBA'); a=im.getchannel('A')
        if a.getextrema()==(255,255): raise ValueError(f'{p}: approved transparent mask required')
        im=im.crop(a.getbbox()); original=im.size; height=item['height']; width=round(im.width*height/im.height); im=im.resize((width,height),Image.Resampling.LANCZOS)
        x,y=item['x'],item['baseline']; box=(x,y-height,x+width,y)
        if min(box[:2])<0 or box[2]>w or box[3]>h: raise ValueError(f'Clipped product: {p}')
        for prev in report:
            b=prev['box']; overlap=max(0,min(b[2],box[2])-max(b[0],box[0]))*max(0,min(b[3],box[3])-max(b[1],box[1]))
            if overlap: raise ValueError(f'Product overlap requires manual composition: {p}')
        report.append({'id':item['id'],'box':box,'source_pixels':original,'upscaled':height>original[1]}); layers.append((im,x,y))
    for im,x,y in layers:
        a=im.getchannel('A'); sw=im.width; sh=max(2,round(im.height*.22)); a=a.resize((sw,sh)); mask=Image.new('L',(w,h)); mask.paste(a,(x+round(im.height*.12),y-sh//3)); mask=mask.filter(ImageFilter.GaussianBlur(max(2,sh*.16))).point(lambda v:int(v*.24)); shadow=Image.new('RGBA',(w,h)); shadow.putalpha(mask); canvas=Image.alpha_composite(canvas,shadow)
        contact=Image.new('L',(w,h)); from PIL import ImageDraw
        ImageDraw.Draw(contact).ellipse((x,y-4,x+sw,y+5),fill=85); contact=contact.filter(ImageFilter.GaussianBlur(5)); shadow.putalpha(contact); canvas=Image.alpha_composite(canvas,shadow)
    for im,x,y in layers: canvas.alpha_composite(im,(x,y-im.height))
    return canvas.convert('RGB'),report
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('spec'); p.add_argument('output'); a=p.parse_args(); path=Path(a.spec); im,r=compose(json.loads(path.read_text()),path.parent); im.save(a.output,dpi=(300,300),icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()); Path(a.output+'.json').write_text(json.dumps(r,indent=2))
