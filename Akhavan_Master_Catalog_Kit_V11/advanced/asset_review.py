"""Audit source resolution, alpha, ICC and hashes without modifying sources."""
from PIL import Image
from pathlib import Path
import hashlib,json,sys

def audit(path, width_mm):
    p=Path(path)
    with Image.open(p) as im:
        return dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),pixels=im.size,mode=im.mode,icc=bool(im.info.get('icc_profile')),effective_ppi=round(im.width*25.4/width_mm,1),alpha='A' in im.getbands())
if __name__=='__main__': print(json.dumps(audit(sys.argv[1],float(sys.argv[2])),indent=2))
