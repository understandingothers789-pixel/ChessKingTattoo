"""Continuous, size-faithful weak-perspective decal, with directional visibility.
No auto-fitting, homography, or per-frame mesh/fallback switch.
"""
import math
import cv2
import numpy as np
from pose3d import reference_quad, FOREHEAD, UPPER, span, fade, rigid_fit

# MediaPipe face oval, in contour order. The upper boundary is a model estimate,
# not the hairline; a small frontal extension is allowed and removed on tilt.
OVAL=np.array([10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109])

def make_decal(ref, shape, x, y, size, angle):
    q=reference_quad(ref[:,:2],shape,x,y,size,angle)
    if q is None:return None
    unit=span(ref);center=q.mean(0)
    if unit<15:return None
    # Estimate depth at the anchor from a regularized local fit, independent of size.
    p=ref[FOREHEAD];xy=(p[:,:2]-center)/unit;z=p[:,2]/unit
    weights=np.exp(-np.sum(xy*xy,axis=1)/.30**2)+.005
    A=np.column_stack((xy,np.ones(len(xy))))
    try: b=np.linalg.solve(A.T@(weights[:,None]*A)+np.diag([.07,.07,0.]),A.T@(weights*z))
    except np.linalg.LinAlgError:return None
    # Curvature prior: outer forehead slopes away from the camera, with a signed
    # normal (left/right). Use measured depth too, but suppress noisy reversals.
    a,e=sorted((ref[33,:2],ref[263,:2]),key=lambda p:p[0]);axis=(e-a)/unit
    side=float(np.dot(center-(a+e)/2,axis)/unit)
    slope=float(np.clip(side*1.45,-.85,.85))
    gradient=.35*np.clip(b[:2],-.75,.75)+.65*slope*axis
    b0=float(np.average(z-xy@gradient,weights=weights))
    d=np.column_stack((q,((q-center)/unit@gradient+b0)*unit))
    normal=np.array([gradient[0],gradient[1],-1.]);normal/=np.linalg.norm(normal)
    return d,normal,side

def pitch_visibility(pitch, absolute_pitch=None):
    """Full ink until a narrow, asymmetric terminal transition.
    Negative pitch is upward. Absolute pose is a conservative cross-check.
    Empirical limits compensate for the imperfect weak-perspective model.
    """
    if not np.isfinite(pitch):return 0.
    a=abs(pitch)
    if absolute_pitch is not None:
        if not np.isfinite(absolute_pitch):return 0.
        a=max(a,abs(absolute_pitch))
    down=1-fade(pitch,8.,22.)
    return fade(a,48.+14.*down,56.+14.*down)

def vertical_weight(pitch, yaw):
    # Preserve the validated side-only behavior. Smoothly enable the vertical
    # refinement for pitch-dominant poses, not extreme combined side turns.
    return (1-fade(abs(pitch),4.,12.))*fade(abs(yaw),15.,35.)

def remove_camera_pitch(R,n):
    # Row-vector rotation about camera x: align forward normal to xz plane.
    a=math.atan2(n[1],-n[2]); c,s=math.cos(a),math.sin(a)
    return R@np.array([[1.,0.,0.],[0.,c,-s],[0.,s,c]])

def projection(decal,ref,points,fit,absolute=None,perspective=True):
    if decal is None or fit is None or points is None:return None,0.,'Waiting for stable geometry'
    d,normal,side=decal;R,s,t,error=fit
    if not np.isfinite(R).all() or not np.isfinite(s):return None,0.,'Invalid pose'
    n=np.array([0.,0.,-1.])@R
    yaw=math.degrees(math.atan2(n[0],max(1e-8,-n[2])))
    pitch=math.degrees(math.atan2(n[1],math.hypot(n[0],n[2])))
    # Local visibility is asymmetric: a tattoo on the far temple goes out of
    # view first, while the near temple remains visible much longer.
    facing=float(-(normal@R)[2]); neutral=max(.15,-normal[2]);facing/=neutral
    # Additional signed angle gate protects against inaccurate depth near profile.
    far=abs(side)>.06 and side*yaw>0
    yaw_limit=(44,62) if far else (66,83)
    weight=vertical_weight(pitch,yaw)
    Rh=remove_camera_pitch(R,n) if weight>0 else R
    horizontal_facing=float(-(normal@Rh)[2])/neutral
    # The old broad facing gate is retained for horizontal poses. For vertical
    # movement use the pitch-removed gate plus a short actual tangent guard.
    original_facing=1-fade(facing,.12,.46)
    vertical_facing=(1-fade(horizontal_facing,.12,.46))*(1-fade(facing,.035,.15))
    vis=((1-weight)*original_facing+weight*vertical_facing)*fade(abs(yaw),*yaw_limit)*pitch_visibility(pitch,absolute[1] if absolute is not None else None)*fade(error,.055,.13)
    if absolute is not None:vis*=fade(absolute[0],76,89)
    q=(s*d@R+t)[:,:2]; center=q.mean(0)
    # Small local landmark correction, without allowing an unstable homography.
    pred=(s*ref[FOREHEAD]@R+t)[:,:2]
    dist=np.linalg.norm(ref[FOREHEAD,:2]-d[:,:2].mean(0),axis=1)/max(span(ref),1)
    w=np.exp(-dist**2/.27**2); res=points[FOREHEAD,:2]-pred
    cap=max(2.,span(points)*.045);res*=np.minimum(1,cap/np.maximum(np.linalg.norm(res,axis=1),1e-6))[:,None]
    center+=.65*np.average(res,axis=0,weights=w+1e-6)
    e=np.array([q[1]-q[0],q[3]-q[0]]);base=d[[1,3],:2]-d[0,:2]
    lengths=np.linalg.norm(base,axis=1)*s
    if min(lengths)<1 or not np.isfinite(e).all():return None,0.,'Invalid projection'
    # Bound singular values rather than discard whole frames. Preserve requested
    # neutral dimensions, allow natural foreshortening, and never grow wildly.
    B=base.T*s
    if np.linalg.det(B)<=0:return None,0.,'Invalid reference'
    J=e.T@np.linalg.inv(B)
    try:U,S,Vt=np.linalg.svd(J)
    except np.linalg.LinAlgError:return None,0.,'Invalid projection'
    det=float(np.linalg.det(J))
    if weight>0:
        horizontal_det=float(np.linalg.det((s*(d[[1,3]]-d[0])@Rh)[:,:2].T@np.linalg.inv(B)))
        det_gate=(1-weight)*(1-fade(det,.015,.12))+weight*(1-fade(horizontal_det,.015,.12))*(1-fade(det,.015,.075))
    else:det_gate=1-fade(det,.015,.12)
    vis*=det_gate
    if det<=0:return None,0.,'Forehead turned away'
    if perspective: J=(U*np.clip(S,.12,1.08))@Vt
    else:J=U@Vt
    u,v=(J@B).T
    q=np.float32([center-u/2-v/2,center+u/2-v/2,center+u/2+v/2,center-u/2+v/2])
    if not np.isfinite(q).all():return None,0.,'Invalid projection'
    return q,float(np.clip(vis,0,1)),f'Yaw {yaw:+.0f}° | pitch {pitch:+.0f}° | '+('Far side' if far else 'Near/front')

class Temporal:
    """Never reset opacity on slider edits or one failed detection. Short bounded
    hold on missing pose, then fade; no use after stale timeout."""
    def __init__(self):self.reset()
    def reset(self):self.quad=None;self.alpha=0.;self.last=None;self.points=None;self.angles=None
    def update(self,q,target,points,angles,now,dt,edited=False):
        dt=float(np.clip(dt,.001,.10))
        if q is not None and points is not None:
            # Tiny pose smoothing; slider changes are immediate, not interpolated.
            if self.quad is not None and not edited and self.last is not None and now-self.last<.06:
                travel=float(np.max(np.linalg.norm(q-self.quad,axis=1)))
                k=1-math.exp(-dt/(.012/(1+travel/8)))
                self.quad=self.quad+(q-self.quad)*k
            else:self.quad=q.copy()
            self.last=now;self.points=points;self.angles=angles
        elif self.last is not None and now-self.last<=.07:
            # Brief missed result: keep a valid decal; do not blink.
            target=self.alpha if target is None else target
        else:target=0.
        if target is None:target=self.alpha
        # Smooth reappearance and disappearance; explicit invalid/back-face fades fast.
        tau=.095 if target>self.alpha else .055
        if q is not None and angles is not None and np.isfinite(angles).all():
            weight=vertical_weight(angles[1],angles[0])
            # Time constant ~20ms yields ~60ms to settle at 95%; no long fade.
            tau=(1-weight)*tau+weight*.020
        self.alpha+= (float(np.clip(target,0,1))-self.alpha)*(1-math.exp(-dt/tau))
        if self.last is None or now-self.last>.13 or self.alpha<.005 and target==0:
            self.alpha=0.;return None,0.,self.points,self.angles
        return self.quad,self.alpha,self.points,self.angles

def face_polygon(points,angles,extra_top=0.):
    poly=np.asarray(points[OVAL,:2],np.float32).copy()
    a,b=sorted((points[33,:2],points[263,:2]),key=lambda p:p[0]);unit=span(points);axis=(b-a)/max(unit,1);up=np.array([axis[1],-axis[0]])
    # The top landmarks may be well inside actual exposed forehead. Expand only
    # the central upper arc, progressively retract when looking up/down or away.
    yaw,pitch=angles if angles is not None else (0.,0.)
    top=(.30+extra_top)*unit*fade(abs(pitch),12,38)*fade(abs(yaw),20,55)
    upper=set(UPPER); mid=(a+b)/2
    for k,i in enumerate(OVAL):
        if i in upper:
            lateral=abs(float((poly[k]-mid)@axis))/max(unit,1)
            poly[k]+=up*top*max(0,1-(lateral/.83)**2)
    return poly

def coverage_visibility(coverage,angles=None):
    """A coarse confidence gate, never a per-pixel cutout.

    The model's face oval is not a reliable hairline. If most of the decal is
    within that oval, render the whole decal at full requested opacity.
    Only substantial loss of coverage reduces the entire decal's opacity.
    """
    if not np.isfinite(coverage):return 0.
    weight=vertical_weight(angles[1],angles[0]) if angles is not None and np.isfinite(angles).all() else 0.
    # The oval underestimates exposed forehead during vertical tilt. Keep whole
    # ink above 45% estimated coverage; retain a low-overlap safety cutoff.
    return (1-weight)*(1-fade(coverage,.20,.65))+weight*(1-fade(coverage,.28,.45))

class CoverageGuard:
    """Time-smoothed whole-decal confidence, with emergency off-face cutoff."""
    def __init__(self):self.reset()
    def reset(self):self.value=1.
    def update(self,coverage,dt,angles=None):
        target=coverage_visibility(coverage,angles)
        if not np.isfinite(coverage) or coverage<=.08:
            self.value=0.;return 0.
        tau=.045 if target<self.value else .090
        self.value+=(target-self.value)*(1-math.exp(-float(np.clip(dt,.001,.1))/tau))
        return float(np.clip(self.value,0,1))

def composite(frame,prop,quad,opacity,points,angles,skin_blend=True,guard=None,dt=1/60):
    """Composite intact PNG. The polygon is a scalar confidence check only."""
    if quad is None or opacity<=.002 or points is None:return 0.
    h,w=frame.shape[:2];ph,pw=prop.shape[:2]
    if not np.isfinite(quad).all() or min(ph,pw)<2:return 0.
    x0=max(0,int(np.floor(quad[:,0].min()))-2);x1=min(w,int(np.ceil(quad[:,0].max()))+3)
    y0=max(0,int(np.floor(quad[:,1].min()))-2);y1=min(h,int(np.ceil(quad[:,1].max()))+3)
    if x1<=x0 or y1<=y0:return 0.
    M=cv2.getAffineTransform(np.float32([[0,0],[pw-1,0],[0,ph-1]]),np.float32(quad[[0,1,3]]-[x0,y0]))
    overlay=cv2.warpAffine(prop,M,(x1-x0,y1-y0),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    ink=overlay[:,:,3];total=float(ink.sum())
    if total<1e-6:return 0.
    poly=face_polygon(points,angles)
    if not np.isfinite(poly).all():return 0.
    # No blur or per-pixel multiplication: the silhouette only estimates coverage.
    mask=np.zeros(ink.shape,np.uint8)
    cv2.fillPoly(mask,[np.rint(poly-[x0,y0]).astype(np.int32)],1)
    coverage=float(np.clip((ink*mask).sum()/total,0,1))
    visibility=guard.update(coverage,dt,angles) if guard is not None else coverage_visibility(coverage,angles)
    strength=float(np.clip(opacity*visibility,0,1))
    if strength<=.002:return coverage
    a=ink[:,:,None]*strength;roi=frame[y0:y1,x0:x1];skin=roi.astype(np.float32)
    if skin_blend:
        rgb=overlay[:,:,:3]/np.maximum(ink[:,:,None],1e-6);out=skin*(1-a)+skin*(.32+.68*rgb)*a
    else:out=skin*(1-a)+overlay[:,:,:3]*strength*255
    roi[:]=np.clip(out,0,255).astype(np.uint8)
    return coverage
