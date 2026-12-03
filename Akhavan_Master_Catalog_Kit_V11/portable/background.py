"""Art-directed page backgrounds shared by the full and offline compositors."""
import math
import re

from PIL import Image, ImageChops, ImageColor, ImageOps

def color(value):
    if not isinstance(value,str) or not re.fullmatch(r"#[a-fA-F0-9]{6}",value):
        raise ValueError("Use #RRGGBB background colors")
    return ImageColor.getrgb(value)


def make_background(spec, size, offset=0, frame_width=None, asset=None, min_scale=1):
    """Render a page window from a continuous full-bleed design frame.

    Offsets and frame width are pixels. The asset supplies reviewed photography
    or a composed backdrop, including a mixed or multiaxis treatment.
    """
    if spec is None or isinstance(spec,str):
        return Image.new("RGB",size,color(spec or "#ffffff"))
    if not isinstance(spec,dict):
        raise ValueError("Provide a background color, gradient or approved asset ID")
    w,h=size
    full_width=frame_width or w
    if set(spec)=={"asset"}:
        if asset is None or asset.getchannel("A").getextrema()!=(255,255):
            raise ValueError("A full-bleed backdrop must be an approved opaque image")
        if min(asset.width/full_width,asset.height/h)<min_scale:
            raise ValueError("Background photography is below 300 effective PPI")
        fitted=ImageOps.fit(asset.convert("RGB"),(full_width,h),Image.Resampling.LANCZOS)
        return fitted.crop((offset,0,offset+w,h))
    if "colors" not in spec or set(spec)-{"colors","angle_deg"} or not 2<=len(spec["colors"])<=16:
        raise ValueError("A linear gradient needs two to sixteen colors and an optional angle")
    colors=[color(v) for v in spec["colors"]]
    degrees=spec.get("angle_deg",0)
    if not isinstance(degrees,(int,float)) or not math.isfinite(degrees):
        raise ValueError("Gradient angle must be finite")
    angle=math.radians(degrees)
    dx,dy=math.cos(angle),math.sin(angle)
    start_x=min(0,dx*(full_width-1))
    start_y=min(0,dy*(h-1))
    span=abs(dx)*(full_width-1)+abs(dy)*(h-1)
    if span<=0:
        return Image.new("RGB",size,colors[0])
    # Each directed ramp is derived from the same spread coordinates.
    horizontal=Image.new("L",(w,1))
    horizontal.putdata([round(255*(dx*(x+offset)-start_x)/span) for x in range(w)])
    vertical=Image.new("L",(1,h))
    vertical.putdata([round(255*(dy*y-start_y)/span) for y in range(h)])
    ramp=ImageChops.add(horizontal.resize(size),vertical.resize(size))
    channels=[]
    for i in range(3):
        curve=[]
        for level in range(256):
            pos=level*(len(colors)-1)/255
            left=min(int(pos),len(colors)-2)
            frac=pos-left
            curve.append(round(colors[left][i]*(1-frac)+colors[left+1][i]*frac))
        channels.append(ramp.point(curve))
    return Image.merge("RGB",channels)
