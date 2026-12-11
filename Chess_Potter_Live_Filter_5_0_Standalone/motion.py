"""Adaptive landmark smoothing and optical flow, from the validated V4.6 pipeline."""
import math
import cv2
import numpy as np
from pose3d import span, STABLE

class Adaptive:
    """Speed-adaptive low-pass: slow jitter suppressed, fast motion follows quickly."""
    def __init__(self):self.old=None;self.t=None
    def reset(self):self.old=None;self.t=None
    def update(self,p,t,strength):
        if self.old is None or self.t is None or t-self.t>.15 or strength<=0:
            self.old=p.copy();self.t=t;return p.copy()
        dt=max(.001,t-self.t); velocity=np.median(np.linalg.norm(p[:468,:2]-self.old[:468,:2],axis=1))/max(span(p),1)/dt
        cutoff=3+10*(1-strength)+min(70,velocity*18); alpha=1-math.exp(-2*math.pi*cutoff*dt)
        self.old=self.old+(p-self.old)*alpha;self.t=t;return self.old.copy()

def motion_bridge(old_gray,new_gray,points,w,h,anchors=None):
    """Forward/backward sparse optical flow, robust similarity; no extrapolation if unreliable."""
    if old_gray.shape!=new_gray.shape:return None
    gh,gw=old_gray.shape; ratio=np.array([gw/w,gh/h],np.float32)
    p=((points if anchors is None else anchors)[STABLE,:2]*ratio).astype(np.float32).reshape(-1,1,2)
    lk=dict(winSize=(19,19),maxLevel=2,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,20,.03))
    try:
        q,s,_=cv2.calcOpticalFlowPyrLK(old_gray,new_gray,p,None,**lk)
        if q is None:return None
        back,s2,_=cv2.calcOpticalFlowPyrLK(new_gray,old_gray,q,None,**lk)
        if back is None:return None
        keep=(s.ravel()>0)&(s2.ravel()>0)&(np.linalg.norm((back-p).reshape(-1,2),axis=1)<1.5)
        if keep.sum()<8:return None
        M,inliers=cv2.estimateAffinePartial2D(p[keep,0],q[keep,0],method=cv2.RANSAC,ransacReprojThreshold=2.,maxIters=150)
        if M is None or inliers is None or inliers.mean()<.75:return None
        scale=np.linalg.norm(M[:,0]); roll=abs(math.degrees(math.atan2(M[1,0],M[0,0])))
        if not .90<scale<1.10 or roll>10:return None
        out=points.copy(); out[:,:2]=((points[:,:2]*ratio)@M[:,:2].T+M[:,2])/ratio;out[:,2]*=scale
        # Rapid nonrigid motion / out-of-plane turns should await a new AI result.
        residual=np.linalg.norm((p[keep,0]@M[:,:2].T+M[:,2])-q[keep,0],axis=1)
        if np.median(residual)>1.3:return None
        return out
    except cv2.error:return None
