"""Face-relative positioning and premultiplied-alpha compositing."""
import math
from pathlib import Path
import cv2
import numpy as np

def pose(points, offset_x=-0.37, offset_y=0.0, size=0.30, angle=0.0):
    a,b=sorted((np.asarray(points[33], dtype=float), np.asarray(points[263], dtype=float)), key=lambda p:p[0])
    mid=(a+b)/2; delta=b-a; span=float(np.linalg.norm(delta))
    if span<12: return None
    x=delta/span; up=np.array([x[1],-x[0]])
    forehead=np.asarray(points[10], dtype=float)
    rise=float(np.dot(forehead-mid,up))
    if rise<3: return None
    center=mid+x*(offset_x*span)+up*(0.54*rise+offset_y*span)
    theta=math.atan2(x[1],x[0])+math.radians(angle)
    return np.array([*center,span*size,theta], dtype=float)

def smooth(old, new, dt, strength):
    if old is None or strength<=0: return new.copy()
    tau=0.015+0.16*strength
    a=1-math.exp(-max(dt,0.001)/tau)
    diff=new-old; diff[3]=(diff[3]+math.pi)%(2*math.pi)-math.pi
    return old+a*diff

def load_prop(path):
    # Python opens Unicode Windows paths reliably, including extracted ZIPs.
    encoded = np.frombuffer(Path(path).read_bytes(), np.uint8)
    if not encoded.size:
        raise ValueError('The PNG file is empty.')
    try:
        rgba = cv2.imdecode(encoded, cv2.IMREAD_UNCHANGED)
    except cv2.error as error:
        raise ValueError('Could not decode PNG.') from error
    if (rgba is None or rgba.ndim != 3 or rgba.shape[2] != 4 or
            rgba.dtype not in (np.uint8, np.uint16)):
        raise ValueError('Choose an 8-bit or 16-bit PNG with an alpha channel.')
    # Bound the alpha channel without allocating a pair of 64-bit coordinates
    # for every nontransparent pixel. Preserve faint 16-bit edge pixels.
    x, y, w, h = cv2.boundingRect(np.uint8(rgba[:, :, 3] != 0))
    if not w or not h: raise ValueError('PNG is fully transparent.')
    p=rgba[y:y+h,x:x+w].astype(np.float32)/np.iinfo(rgba.dtype).max
    p[:,:,:3]*=p[:,:,3:4]
    return p

def composite(frame, prop, p, opacity):
    if p is None or opacity<=0: return frame
    cx,cy,height,theta=p; ph,pw=prop.shape[:2]
    scale=height/ph
    if not np.isfinite(p).all() or scale<=0: return frame
    c,s=math.cos(theta)*scale,math.sin(theta)*scale
    extent=math.ceil(math.hypot(pw,ph)*scale/2)+3
    fh,fw=frame.shape[:2]; x0=max(0,int(cx)-extent); y0=max(0,int(cy)-extent); x1=min(fw,int(cx)+extent+1); y1=min(fh,int(cy)+extent+1)
    if x1<=x0 or y1<=y0: return frame
    mat=np.array([[c,-s,cx-x0-c*(pw-1)/2+s*(ph-1)/2],[s,c,cy-y0-s*(pw-1)/2-c*(ph-1)/2]],np.float32)
    overlay=cv2.warpAffine(prop,mat,(x1-x0,y1-y0),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=(0,0,0,0))
    roi=frame[y0:y1,x0:x1]; a=overlay[:,:,3:4]*opacity
    roi[:]=np.clip(roi.astype(np.float32)*(1-a)+overlay[:,:,:3]*(255*opacity),0,255).astype(np.uint8)
    return frame
