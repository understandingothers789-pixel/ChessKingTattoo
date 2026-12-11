"""Windows-only visual smoke test. Does not access webcam. Stop filter first."""
import pathlib,sys,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np
import cv2
from obs_bridge import Publisher
w,h=1920,1080
frame=np.zeros((h,w,3),np.uint8)
frame[:h//2,:w//2]=(0,0,255);frame[:h//2,w//2:]=(0,255,0)
frame[h//2:,:w//2]=(255,0,0);frame[h//2:,w//2:]=(255,255,255)
for x,y,label in [(40,70,'TOP LEFT: RED'),(w//2+40,70,'TOP RIGHT: GREEN'),(40,h//2+70,'BOTTOM LEFT: BLUE'),(w//2+40,h//2+70,'BOTTOM RIGHT: WHITE')]:
    cv2.putText(frame,label,(x,y),cv2.FONT_HERSHEY_SIMPLEX,1.4,(0,0,0) if x>w//2 else (255,255,255),3)
cv2.rectangle(frame,(0,0),(w-1,h-1),(255,0,255),8)
p=Publisher(); start=time.monotonic();n=0
print('Synthetic 1080p camera is running. Add the native source in OBS. Ctrl+C to stop.',flush=True)
try:
    while True:
        f=frame.copy();cv2.circle(f,(40+(n*13)%(w-80),h//2),25,(0,255,255),-1)
        p.publish(f);n+=1;time.sleep(max(0,start+n/60-time.monotonic()))
        if time.monotonic()-start-n/60>.1:start=time.monotonic()-n/60
except KeyboardInterrupt:pass
finally:p.close()
