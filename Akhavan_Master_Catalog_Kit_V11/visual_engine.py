"""Non-destructive, print-resolution scene assets; no invented product pixels."""
from pathlib import Path
from PIL import Image, ImageColor, ImageFilter, ImageCms
import numpy as np
import hashlib, html
ROOT=Path('scene_assets')
def _save(im, key):
    ROOT.mkdir(exist_ok=True)
    p=ROOT/(hashlib.sha256(repr(key).encode()).hexdigest()[:20]+'.png')
    if not p.exists(): im.save(p, dpi=(300,300), icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
    return p.as_posix()
def tonal_field(color, width_mm, height_mm, strength=.24, focus=(.35,.25)):
    """Opaque RGB tonal field, rasterized at 300 ppi for legacy CMYK pipeline."""
    w,h=[max(1,round(v*300/25.4)) for v in (width_mm,height_mm)]
    x,y=np.meshgrid(np.linspace(0,1,w,dtype=np.float32),np.linspace(0,1,h,dtype=np.float32))
    light=np.exp(-((x-focus[0])**2+(y-focus[1])**2)*4)
    base=np.array(ImageColor.getrgb(color),dtype=np.float32)
    a=np.clip((light-.5)*strength*2,-.5,.5)[...,None]
    rgb=np.where(a>0,base+(255-base)*a,base*(1+a))
    return _save(Image.fromarray(np.uint8(np.clip(rgb,0,255))),('field-v1',color,w,h,strength,focus))
def shadow_asset(width_mm,height_mm, direction=.25, opacity=.28):
    w,h=[max(2,round(v*300/25.4)) for v in (width_mm,height_mm)]
    x,y=np.meshgrid(np.linspace(-1,1,w),np.linspace(-1,1,h))
    ambient=np.exp(-((x-direction)/.48)**2-(y/.42)**2)*opacity
    contact=np.exp(-(x/.38)**2-(y/.12)**2)*.34
    a=np.uint8(np.clip(ambient+contact,0,1)*255)
    rgba=np.zeros((h,w,4),dtype=np.uint8); rgba[...,3]=a
    return _save(Image.fromarray(rgba),('shadow-v1',w,h,direction,opacity))
def shadow_html(xc,base,w,sw=1):
    width=max(3,w*sw*1.65); height=max(3,w*.28)
    p=shadow_asset(width,height)
    return f'<img aria-hidden="true" class="a" src="{p}" style="left:{xc-width/2:.2f}mm;top:{base-height/2:.2f}mm;width:{width:.2f}mm;height:{height:.2f}mm">'
def photo_html(path,x,y,w,h):
    """Place an approved photographic ingredient/environment asset without distortion."""
    p=Path(path)
    if not p.is_file(): raise FileNotFoundError(p)
    return f'<img class="a" src="{html.escape(p.as_posix(),quote=True)}" style="left:{x}mm;top:{y}mm;width:{w}mm;height:{h}mm;object-fit:contain">'

def silhouette_shadow(path, width_mm, height_mm, direction=.25, opacity=.25):
    """Approximate projected alpha silhouette; not physical relighting. Transparent source required."""
    with Image.open(path) as src:
        alpha=src.convert('RGBA').getchannel('A')
        if alpha.getextrema()==(255,255): raise ValueError('Approved transparent cutout required')
        w,h=[max(2,round(v*300/25.4)) for v in (width_mm,height_mm)]
        a=alpha.resize((max(1,int(w*.7)),max(1,int(h*.55))),Image.Resampling.LANCZOS)
        mask=Image.new('L',(w,h)); mask.paste(a,(int((w-a.width)*max(0,min(1,.5+direction))),int(h*.15)))
        mask=mask.filter(ImageFilter.GaussianBlur(max(1,h*.08))).point(lambda v:round(v*opacity))
        im=Image.new('RGBA',(w,h)); im.putalpha(mask)
        return _save(im,('silhouette-v3',hashlib.sha256(Path(path).read_bytes()).hexdigest(),w,h,direction,opacity))
