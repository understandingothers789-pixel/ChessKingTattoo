"""Bounded weak-perspective 3D decal; no projective denominator or extrapolated homography."""
import math
import cv2
import numpy as np
from geometry import pose
def reference_quad(reference, shape, x, y, size, angle):
    p=pose(reference,x,y,size,angle)
    if p is None or not np.isfinite(p).all():return None
    cx,cy,h,theta=p; ph,pw=shape[:2]; w=h*pw/ph
    if min(w,h)<2:return None
    c,s=math.cos(theta),math.sin(theta)
    return (np.array([[-w/2,-h/2],[w/2,-h/2],[w/2,h/2],[-w/2,h/2]])@np.array([[c,s],[-s,c]])+[cx,cy]).astype(np.float32)

def smooth_quad(old,new,dt,strength):
    if old is None or strength<=0:return new.copy()
    alpha=1-math.exp(-max(dt,.001)/(.008+.075*strength))
    return old+(new-old)*alpha

# Ordered MediaPipe upper facial outline and upper eyebrow boundary.
UPPER = [127,162,21,54,103,67,109,10,338,297,332,284,251,389,356]
BROWS = [300,293,334,296,336,9,107,66,105,63,70]
FOREHEAD = np.array(UPPER + BROWS + [151,8])
STABLE = np.array([33,133,362,263,168,6,197,195,5,4,1,10,109,338,67,297,103,332,54,284,127,356])

def fade(value, start, end):
    t=float(np.clip((value-start)/(end-start),0,1)); return 1-t*t*(3-2*t)

def span(p):
    return float(np.linalg.norm(p[33,:2]-p[263,:2]))

def rigid_fit(reference,current):
    """Robust row-vector similarity: current ≈ scale * reference @ R + t."""
    a=np.asarray(reference[STABLE],float); b=np.asarray(current[STABLE],float)
    if not np.isfinite(a).all() or not np.isfinite(b).all() or span(reference)<15:return None
    # In profile the outer eye corners can overlap in the image. Their
    # separation in depth still constrains the fit across the whole face.
    eye_width = np.linalg.norm(current[33, :3] - current[263, :3])
    if eye_width < 15:return None
    weights=np.ones(len(a)); err=None
    for _ in range(3):
        w=weights/weights.sum(); ac=w@a; bc=w@b; x=a-ac; y=b-bc
        try: u,s,vt=np.linalg.svd((x*w[:,None]).T@y)
        except np.linalg.LinAlgError:return None
        signs=np.ones(3); signs[-1]=np.sign(np.linalg.det(u@vt)); R=(u*signs)@vt
        denom=np.sum(w*np.sum(x*x,axis=1))
        if denom<1e-6:return None
        scale=float((s@signs)/denom); t=bc-scale*ac@R
        if not .2<scale<5:return None
        # Normalize against the fitted neutral width. The projected eye span
        # shrinks in profile even when the camera distance is unchanged.
        width = scale * span(reference)
        residual = scale*a@R+t-b
        err = np.linalg.norm(residual, axis=1)
        cutoff = max(2., width*.035, 2*np.median(err))
        weights = np.minimum(1, cutoff/np.maximum(err, 1e-6))
    if width < 15 or not .60*width < eye_width < 1.45*width:return None
    # Depth is inferred and gets noisy on turns. Require accurate screen
    # alignment and retain a separate bound on the full 3D residual.
    image_error = np.median(np.linalg.norm(residual[:, :2], axis=1))
    quality = float(max(image_error, .65*np.median(err)) / width)
    if quality>.13:return None
    return R,scale,t,quality

def absolute_angles(matrix):
    """Absolute yaw/pitch magnitude from MediaPipe canonical-to-camera transform."""
    if matrix is None:return None
    m=np.asarray(matrix,float)
    if m.shape!=(4,4) or not np.isfinite(m).all():return None
    n=m[:3,2]; norm=np.linalg.norm(n)
    if norm<1e-8:return None
    n=n/norm
    return math.degrees(math.atan2(abs(n[0]),abs(n[2]))),math.degrees(math.atan2(abs(n[1]),math.hypot(n[0],n[2])))

def forehead_polygon(points):
    return np.asarray(points[UPPER+BROWS,:2],np.float32)

def build_decal(reference,shape,x,y,size,angle):
    q=reference_quad(reference[:,:2],shape,x,y,size,angle)
    if q is None:return None
    p=reference[FOREHEAD]; center=q.mean(axis=0); unit=span(reference)
    if unit<15 or not np.isfinite(p).all():return None
    # A regularized local depth plane, using the MediaPipe z coordinate in x-pixel units.
    xy=(p[:,:2]-center)/unit; z=p[:,2]/unit
    weights=np.exp(-np.sum(xy*xy,axis=1)/(.35**2))+.015
    A=np.column_stack((xy,np.ones(len(xy))))
    reg=np.diag([.025,.025,0.])
    try: beta=np.linalg.solve(A.T@(weights[:,None]*A)+reg,A.T@(weights*z))
    except np.linalg.LinAlgError:return None
    beta[:2]=np.clip(beta[:2],-.65,.65)
    # Recompute intercept after bounding gradients.
    beta[2]=np.average(z-xy@beta[:2],weights=weights)
    depth=((q-center)/unit@beta[:2]+beta[2])*unit
    return np.column_stack((q,depth))

def project(decal,fit,absolute=None):
    if decal is None or fit is None:return None,0.,'Invalid geometry'
    R,scale,t,error=fit
    # Head facing direction relative to calibration. Absolute pose is an additional gate.
    n=np.array([0.,0.,-1.])@R
    yaw=math.degrees(math.atan2(abs(n[0]),max(1e-8,-n[2])))
    pitch=math.degrees(math.atan2(abs(n[1]),math.hypot(n[0],n[2])))
    if absolute is not None:yaw=max(yaw,absolute[0]); pitch=max(pitch,absolute[1])
    visibility=fade(yaw,32,53)*fade(pitch,23,43)*fade(error,.055,.12)
    # Local plane orientation (outward normal points toward the camera, negative z).
    normal=np.cross(decal[1]-decal[0],decal[3]-decal[0]); norm=np.linalg.norm(normal)
    if norm<1e-8:return None,0.,'Invalid decal'
    normal=-normal/norm; facing=float(-(normal@R)[2]); visibility*=1-fade(facing,.12,.45)
    # No division by depth: a turn can foreshorten, but cannot make the decal explode.
    q=(scale*decal@R+t)[:,:2].astype(np.float32)
    ref=decal[:,:2]; e=np.array([q[1]-q[0],q[3]-q[0]]); base=np.array([ref[1]-ref[0],ref[3]-ref[0]])
    ratios=np.linalg.norm(e,axis=1)/np.maximum(np.linalg.norm(base,axis=1)*scale,1e-8)
    if not np.isfinite(q).all() or not cv2.isContourConvex(q) or cv2.contourArea(q,oriented=True)<=0 or max(ratios)>1.28 or min(ratios)<.12 or visibility<=.002:return None,0.,'Hidden: extreme angle'
    # Even a locally sloped plane may appear to grow as it faces the camera.
    # Cap each axis at 108% of its neutral length after accounting for distance.
    center=q.mean(axis=0); u=e[0]*min(1.,1.08/ratios[0]); v=e[1]*min(1.,1.08/ratios[1])
    q=np.asarray([center-u/2-v/2,center+u/2-v/2,center+u/2+v/2,center-u/2+v/2],np.float32)
    return q,visibility,'Fading: head angle' if visibility<.95 else '3D surface tracked'

def composite_masked(frame,prop,quad,opacity,points,skin_blend=True):
    """Affine warp into small ROI; clip to visible forehead polygon before compositing."""
    if quad is None or points is None or opacity<=0:return 0.
    h,w=frame.shape[:2]; ph,pw=prop.shape[:2]
    x0=max(0,int(np.floor(quad[:,0].min()))-2); x1=min(w,int(np.ceil(quad[:,0].max()))+3)
    y0=max(0,int(np.floor(quad[:,1].min()))-2); y1=min(h,int(np.ceil(quad[:,1].max()))+3)
    if x1<=x0 or y1<=y0 or min(ph,pw)<2:return 0.
    dst=np.asarray(quad[[0,1,3]]-[x0,y0],np.float32)
    M=cv2.getAffineTransform(np.array([[0,0],[pw-1,0],[0,ph-1]],np.float32),dst)
    overlay=cv2.warpAffine(prop,M,(x1-x0,y1-y0),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    poly=forehead_polygon(points)
    if not np.isfinite(poly).all():return 0.
    full_mask=np.zeros((h,w),np.uint8)
    cv2.fillPoly(full_mask,[np.rint(poly).astype(np.int32)],255)
    mask=full_mask[y0:y1,x0:x1].copy(); hard_mask=mask.copy()
    # Erode and feather inward: no ink on the background side of the detected outline.
    margin=int(np.clip(round(span(points)*.012),2,8)); kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*margin+1,2*margin+1))
    mask=cv2.erode(mask,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=255)
    mask=cv2.GaussianBlur(mask,(5,5),0).astype(np.float32)/255
    mask*=hard_mask.astype(np.float32)/255
    ink=overlay[:,:,3]; total=float(ink.sum())
    if total<1e-6:return 0.
    fraction=float((ink*mask).sum()/total)
    # Rather than show a badly chopped sticker, gently fade if little ink remains visible.
    opacity*=1-fade(fraction,.15,.60)
    if opacity<=.002:return fraction
    roi=frame[y0:y1,x0:x1]; skin=roi.astype(np.float32); a=ink[:,:,None]*(mask[:,:,None]*opacity)
    if skin_blend:
        rgb=overlay[:,:,:3]/np.maximum(ink[:,:,None],1e-6); tint=skin*(.32+.68*rgb); out=skin*(1-a)+tint*a
    else:out=skin*(1-a)+overlay[:,:,:3]*(mask[:,:,None]*opacity*255)
    roi[:]=np.clip(out,0,255).astype(np.uint8)
    return fraction
