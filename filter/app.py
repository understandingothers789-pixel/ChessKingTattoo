"""Windows local webcam filter, latest-frame capture/inference, stable directional decal."""
import argparse, sys, time, threading, urllib.request
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
import numpy as np
try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None  # built-in Tk PPM fallback
from game_feed import GameFeed
from geometry import load_prop
from pose3d import STABLE, absolute_angles, rigid_fit, span
from motion import Adaptive
from settings import VERSION, PRESET, DEFAULT, RANGES, load, save, normalize, reset_one
from forehead import make_decal
from skin import PROFILE, SkinTracker
from renderer import projection, Temporal, composite, filter_texture
BASE=Path(__file__).resolve().parent
MODEL=BASE/'face_landmarker.task'
MODEL_URL='https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
WINDOW=f'ChessKingTattoo {VERSION} - Clean Camera'

def enable_dpi_awareness():
    """Set physical-pixel coordinates before creating any Tk windows on Windows."""
    if sys.platform != 'win32': return
    import ctypes
    try:
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except (AttributeError, OSError):
        pass
    try:
        if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:
            return
    except (AttributeError, OSError):
        pass
    try: ctypes.windll.user32.SetProcessDPIAware()
    except (AttributeError, OSError): pass


def preview_limit(root):
    """Fit the preview inside the desktop work area, leaving room for window chrome.
    Capture and tracking still operate on the original full-resolution frames.
    """
    w,h=root.winfo_screenwidth(),root.winfo_screenheight()
    if sys.platform=='win32':
        try:
            import ctypes
            from ctypes import wintypes
            rect=wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030,0,ctypes.byref(rect),0):
                w,h=rect.right-rect.left,rect.bottom-rect.top
        except (AttributeError,OSError):
            pass
    return max(1,w-48),max(1,h-96)


def preview_frame(frame,limit):
    """Full field of view, no crop, no stretching, no added pixels or bars."""
    h,w=frame.shape[:2]
    max_w,max_h=limit
    if w<=max_w and h<=max_h:return frame
    # Exact source aspect ratio when practical (e.g. 1920x1080 -> 1600x900).
    from math import gcd
    g=gcd(w,h); aw,ah=w//g,h//g
    units=min(g,max_w//aw,max_h//ah)
    if units>=1:
        size=(aw*units,ah*units)
    else:
        scale=min(max_w/w,max_h/h)
        size=(max(1,round(w*scale)),max(1,round(h*scale)))
    # Only the local monitor is rescaled. Keep area averaging for large
    # reductions, where bilinear sampling would discard source detail.
    method = cv2.INTER_LINEAR if w <= 1.6*size[0] and h <= 1.6*size[1] else cv2.INTER_AREA
    return cv2.resize(frame,size,interpolation=method)


class CleanPreview:
    """A fixed-size Tk client containing nothing except the complete camera image.

    Avoid HighGUI's separate image and host-window sizing (especially on Windows
    with DPI scaling). No toolbars, resize handles, padding, or letterboxing.
    The video is fitted to the work area before sizing the window, never cropped.
    """
    def __init__(self, root, close):
        # 1280x720 is larger than the Shorts camera panel and keeps display
        # overhead low. The original capture stays 1920x1080; no FOV is lost.
        mw,mh=preview_limit(root)
        self.limit=(min(mw,1280),min(mh,720))
        self.window=tk.Toplevel(root)
        self.window.withdraw()
        self.window.title(WINDOW)
        self.window.resizable(False,False)
        self.window.protocol('WM_DELETE_WINDOW',close)
        self.window.bind('<Escape>',lambda _event:close())
        self.canvas=tk.Canvas(self.window,bd=0,highlightthickness=0,relief='flat',bg='black')
        self.canvas.place(x=0,y=0,relwidth=1,relheight=1)
        self.item=self.canvas.create_image(0,0,anchor='nw')
        self.photo=None
        self.size=None

    def show(self,frame):
        view=preview_frame(frame,self.limit)
        h,w=view.shape[:2]
        rgb=cv2.cvtColor(view,cv2.COLOR_BGR2RGB)
        if ImageTk is not None:
            image=Image.fromarray(rgb)
        else:
            data=f'P6\n{w} {h}\n255\n'.encode('ascii')+rgb.tobytes()
        if self.size!=(w,h):
            first=self.size is None
            self.size=(w,h)
            # Clear any previous size lock before applying a changed camera mode.
            self.window.minsize(1,1)
            self.window.maxsize(max(self.limit[0],w),max(self.limit[1],h))
            self.window.geometry(f'{w}x{h}'+('+20+20' if first else ''))
            self.window.minsize(w,h)
            self.window.maxsize(w,h)
            self.photo=(ImageTk.PhotoImage(image,master=self.window) if ImageTk is not None
                        else tk.PhotoImage(master=self.window,data=data,format='PPM'))
            self.canvas.itemconfigure(self.item,image=self.photo)
            if first: self.window.deiconify()
            self.window.update_idletasks()
        else:
            if ImageTk is not None: self.photo.paste(image)
            else: self.photo.configure(data=data,format='PPM')

    def destroy(self):
        try: self.window.destroy()
        except tk.TclError: pass



# OBS receives the processed frame directly, not pixels from a desktop window.
# Loopback only; no third-party service or additional Python dependency.
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

OBS_PORT=8765
OBS_URL=f'http://127.0.0.1:{OBS_PORT}/'
CAMERA_PAGE=b'''<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:100%;height:100%;overflow:hidden;background:transparent}
canvas{display:block;width:100%;height:100%;object-fit:contain}
</style></head><body><canvas id="video" width="1920" height="1080"></canvas><script>
const c=document.getElementById('video'), ctx=c.getContext('2d');
let seq='0', last=0;
async function pump(){
  try {
    const r=await fetch('/frame?after='+encodeURIComponent(seq),{cache:'no-store',signal:AbortSignal.timeout(2500)});
    if(r.status===200){
      const bitmap=await createImageBitmap(await r.blob());
      if(c.width!==bitmap.width||c.height!==bitmap.height){c.width=bitmap.width;c.height=bitmap.height;}
      ctx.drawImage(bitmap,0,0);bitmap.close();seq=r.headers.get('X-Frame-Id')||'0';last=performance.now();
    } else if(r.status!==204) { throw Error('camera unavailable'); }
    if(performance.now()-last>2200)ctx.clearRect(0,0,c.width,c.height);
    setTimeout(pump,r.status===204?20:0);
  } catch(e){seq='0';if(performance.now()-last>2200)ctx.clearRect(0,0,c.width,c.height);setTimeout(pump,350);}
}
pump();
</script></body></html>'''

class LocalCameraFeed:
    """Single latest-frame encoder and loopback HTTP server; bounded buffering."""
    def __init__(self,port=OBS_PORT):
        self.cv=threading.Condition();self.pending=None;self.jpeg=None;self.closed=False;self.last_request=0.
        feed=self
        class Handler(BaseHTTPRequestHandler):
            protocol_version='HTTP/1.1'
            # Send the JPEG immediately after the headers. On a persistent
            # connection, small frames can otherwise wait for a delayed ACK.
            disable_nagle_algorithm = True
            def log_message(self,*args):pass
            def reply(self,status,data=b'',kind='text/plain',seq=None):
                self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('Cross-Origin-Resource-Policy','same-origin');self.send_header('X-Content-Type-Options','nosniff')
                if seq is not None:self.send_header('X-Frame-Id',str(seq))
                self.end_headers()
                if data:self.wfile.write(data)
            def do_GET(self):
                try:
                    host=self.headers.get('Host','')
                    if host not in (f'127.0.0.1:{feed.port}',f'localhost:{feed.port}') or self.headers.get('Sec-Fetch-Site')=='cross-site':
                        self.reply(403);return
                    u=urlsplit(self.path)
                    if u.path=='/':self.reply(200,CAMERA_PAGE,'text/html; charset=utf-8');return
                    if u.path!='/frame':self.reply(404);return
                    try:after=int(parse_qs(u.query).get('after',['0'])[0])
                    except ValueError:after=0
                    with feed.cv:
                        feed.last_request=time.monotonic();feed.cv.notify_all()
                        feed.cv.wait_for(lambda:feed.closed or (feed.jpeg is not None and feed.jpeg[0]!=after and time.monotonic()-feed.jpeg[2]<2),timeout=.8)
                        item=feed.jpeg
                        valid=not feed.closed and item is not None and item[0]!=after and time.monotonic()-item[2]<2
                    if valid:self.reply(200,item[1],'image/jpeg',item[0])
                    else:self.reply(204)
                except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError,TimeoutError):pass
        self.server=ThreadingHTTPServer(('127.0.0.1',port),Handler);self.server.daemon_threads=True;self.port=self.server.server_address[1]
        self.http=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.1},daemon=True);self.http.start()
        self.encoder=threading.Thread(target=self.encode,daemon=True);self.encoder.start()
    def publish(self,frame):
        with self.cv:
            if self.closed:return
            self.pending=(time.monotonic_ns(),frame,time.monotonic());self.cv.notify_all()
    def encode(self):
        last=None
        while True:
            with self.cv:
                self.cv.wait_for(lambda:self.closed or (self.pending is not None and self.pending[0]!=last and time.monotonic()-self.last_request<3),timeout=.5)
                if self.closed:return
                if self.pending is None or self.pending[0]==last or time.monotonic()-self.last_request>=3:continue
                seq,frame,stamp=self.pending;last=seq
            ok,buf=cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,92])
            if ok:
                with self.cv:
                    self.jpeg=(seq,buf.tobytes(),stamp);self.cv.notify_all()
    def close(self):
        with self.cv:self.closed=True;self.pending=None;self.jpeg=None;self.cv.notify_all()
        self.server.shutdown();self.server.server_close();self.encoder.join(timeout=1)


def camera_landmarks(result, width, height, origin=(0., 0.)):
    if not result.face_landmarks or len(result.face_landmarks[0]) < 468:
        return None
    points = np.asarray([(p.x*width, p.y*height, p.z*width)
                         for p in result.face_landmarks[0]], float)
    points[:, :2] += origin
    return points if np.isfinite(points).all() else None


class FaceRetry:
    """Check a recent face location again on the current, unpainted image."""

    def __init__(self):
        self.previous = None

    def update(self, points, frame, timestamp, detect):
        if points is None and self.previous is not None:
            last, shape, previous = self.previous
            if shape == frame.shape and 0 < timestamp - last <= .35:
                points = self._retry(frame, previous, detect)
            else:
                self.previous = None
        if points is not None:
            self.previous = timestamp, frame.shape, points
        return points

    @staticmethod
    def _retry(frame, previous, detect):
        # Include the whole face, with room for motion and a partial profile.
        bounds = previous[:468, :2]
        lo, hi = bounds.min(0), bounds.max(0)
        extent = float(max(hi - lo))
        if not 48 <= extent <= max(frame.shape[:2]):
            return None
        side = extent * 1.65
        origin = (lo + hi - side) / 2
        step = side / 448
        matrix = np.float32([[step, 0, origin[0]], [0, step, origin[1]]])
        crop = cv2.warpAffine(frame, matrix, (448, 448),
                              flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                              borderValue=(96, 96, 96))
        # Lift shadows only for inference. OBS always receives the source lighting.
        if cv2.mean(cv2.cvtColor(crop[112:336, 112:336], cv2.COLOR_BGR2GRAY))[0] < 100:
            crop = cv2.LUT(crop, np.uint8(255 * (np.arange(256)/255.)**.62))
        result = detect(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        candidate = camera_landmarks(result, side, side, origin)
        if candidate is None:
            return None
        movement = np.linalg.norm(candidate[STABLE, :2] - previous[STABLE, :2], axis=1)
        size = np.ptp(candidate[:468, :2], axis=0).max()
        if np.median(movement) > extent*.30 or not .7*extent < size < 1.35*extent:
            return None
        return candidate


class Pipeline:
    """Two bounded latest-value mailboxes. No backlog, no GUI work on workers."""
    def __init__(self,args):
        self.args=args;self.stop=threading.Event();self.lock=threading.Lock();self.wake=threading.Event();self.frame=None;self.result=None;self.error=None;self.count=0;self.inferred=0;self.threads=[]
        self._resize_lock = threading.Lock()
        self._prepared = None

    def tracking_images(self, packet):
        """Share the tracking input for this exact capture. Never block capture."""
        seq, _, frame = packet
        with self._resize_lock:
            if self._prepared is not None and self._prepared[0] == seq:
                return self._prepared[1]
            h, w = frame.shape[:2]
            tw = min(w, self.args.tracking_width)
            size = (tw, max(1, round(h*tw/w)))
            small = frame if tw == w else cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            images = small, cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            # The slower consumer can arrive after a newer frame was prepared.
            if self._prepared is None or seq > self._prepared[0]:
                self._prepared = seq, images
            return images
    def fail(self,e):
        with self.lock:self.error=str(e) or type(e).__name__
        self.stop.set();self.wake.set()
    def start(self):
        for fn in (self.capture,self.infer):
            t=threading.Thread(target=fn,daemon=True);t.start();self.threads.append(t)
    def close(self):
        self.stop.set();self.wake.set()
        for t in self.threads:t.join(timeout=2)
    def snapshot(self):
        with self.lock:return self.frame,self.result,self.error,self.inferred
    def camera_modes(self):
        a = self.args
        windows = sys.platform == 'win32'
        primary = cv2.CAP_DSHOW if windows else cv2.CAP_ANY
        requested = (a.width, a.height, a.fps)
        modes = [(primary, requested)]
        if a.fps > 30:
            modes.append((primary, (a.width, a.height, 30)))
        if a.width > 1280 and a.height > 720:
            modes.append((primary, (1280, 720, min(a.fps, 30))))
        modes.append((primary, None))
        if windows:
            modes.extend([(cv2.CAP_MSMF, requested), (cv2.CAP_MSMF, None)])
        return modes

    def stream(self, backend, mode):
        from obs_bridge import MAX_HEIGHT, MAX_WIDTH
        names = {cv2.CAP_DSHOW: 'DirectShow', cv2.CAP_MSMF: 'Media Foundation'}
        label = names.get(backend, 'automatic')
        fmt = '%dx%d at %d fps' % mode if mode else 'device defaults'
        print(f'Camera {self.args.camera}: trying {label}, {fmt}', flush=True)
        cap = cv2.VideoCapture(self.args.camera, backend)
        try:
            if not cap.isOpened():
                print('Could not open camera.', flush=True)
                return
            if mode:
                width, height, fps = mode
                if backend != cv2.CAP_MSMF:
                    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                cap.set(cv2.CAP_PROP_FPS, fps)
            started = False
            missed = 0
            while not self.stop.is_set():
                ok, img = cap.read()
                if not ok or img is None or not img.size or img.ndim != 3 or img.shape[2] != 3:
                    missed += 1
                    if missed >= (6 if started else 12):
                        print(f'No usable frames after {missed} reads.', flush=True)
                        return
                    self.stop.wait(.05)
                    continue
                # Drivers may silently ignore the requested mode. Reject an
                # incompatible stream here so capture can try its next mode.
                if img.dtype != np.uint8 or (self.args.obs_bridge and
                        (img.shape[1] > MAX_WIDTH or img.shape[0] > MAX_HEIGHT)):
                    print(f'Unsupported camera frame {img.shape}, {img.dtype}.', flush=True)
                    return
                missed = 0
                now = time.monotonic()
                if not started:
                    print(f'Receiving {img.shape[1]}x{img.shape[0]} via {label}.', flush=True)
                    started = True
                self.count += 1
                with self.lock:
                    self.frame = (self.count, now, img)
                self.wake.set()
        finally:
            cap.release()

    def capture(self):
        try:
            for backend, mode in self.camera_modes():
                if self.stop.is_set():
                    return
                try:
                    self.stream(backend, mode)
                except cv2.error as error:
                    print(f'Camera driver error: {error}', flush=True)
                if self.stop.wait(.15):
                    return
            raise RuntimeError(
                f'Camera {self.args.camera} could not sustain video. Close other webcam apps, '
                'deactivate direct webcam sources in OBS, and check Windows camera privacy '
                'settings for desktop apps. For another webcam try --camera 1.')
        except Exception as error:
            self.fail(error)

    def infer(self):
        try:
            import mediapipe as mp
            a=self.args; opt=mp.tasks.vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),running_mode=mp.tasks.vision.RunningMode.VIDEO,num_faces=1,min_face_detection_confidence=.5,min_face_presence_confidence=.5,min_tracking_confidence=.5,output_facial_transformation_matrixes=True)
            retry_options = mp.tasks.vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
                running_mode=mp.tasks.vision.RunningMode.IMAGE, num_faces=1,
                min_face_detection_confidence=.4, min_face_presence_confidence=.5)
            retry = FaceRetry()
            last=0;stamp=-1;due=0.
            create = mp.tasks.vision.FaceLandmarker.create_from_options
            with create(opt) as tracker, create(retry_options) as detector:
                def detect(rgb):
                    return detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))

                while not self.stop.is_set():
                    delay=due-time.monotonic()
                    if delay>0 and self.stop.wait(delay):break
                    with self.lock:packet=self.frame
                    if packet is None or packet[0]==last:
                        self.wake.wait(.01);self.wake.clear();continue
                    seq,ts,frame=packet;last=seq;start=time.monotonic();due=start+1/a.tracking_fps
                    h, w = frame.shape[:2]
                    small, gray = self.tracking_images(packet)
                    rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                    stamp=max(stamp+1,int(ts*1000))
                    r=tracker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb),stamp)
                    points = retry.update(camera_landmarks(r, w, h), frame, ts, detect)
                    matrices=r.facial_transformation_matrixes;angles=absolute_angles(matrices[0]) if len(matrices) else None
                    with self.lock:
                        self.result=(seq,ts,points,angles,gray,(time.monotonic()-start)*1000,frame);self.inferred+=1
        except Exception as e:self.fail(e)

def run():
    p=argparse.ArgumentParser();p.add_argument('--camera',type=int,default=0);p.add_argument('--width',type=int,default=1920);p.add_argument('--height',type=int,default=1080);p.add_argument('--fps',type=int,default=60);p.add_argument('--tracking-fps',type=int,choices=range(15,61),default=60);p.add_argument('--tracking-width',type=int,choices=[480,640,768,960,1280],default=768);p.add_argument('--opencv-threads',type=int,choices=range(1,9),default=2);p.add_argument('--sync',action='store_true',help='Output only frames processed by the face tracker. Motion stabilization still applies.');p.add_argument('--obs-bridge',action='store_true',help='Publish processed frames to native OBS source (Windows only).');p.add_argument('--browser-feed',action='store_true',help='Use the JPEG browser fallback instead of native shared memory.');p.add_argument('--no-preview',action='store_true',help='Hide the camera preview; OBS feed remains active.');args=p.parse_args()
    if args.obs_bridge and args.browser_feed:p.error('Choose either native shared memory or browser fallback.')
    if min(args.width, args.height, args.fps) < 1:
        p.error('Camera width, height and FPS must be positive.')
    args.obs_bridge=not args.browser_feed
    if args.obs_bridge and sys.platform!='win32':p.error('OBS shared memory bridge requires Windows')
    cv2.setNumThreads(args.opencv_threads)
    if not MODEL.exists():
        print('Downloading official Google MediaPipe face model...',flush=True);tmp=MODEL.with_suffix('.part');urllib.request.urlretrieve(MODEL_URL,tmp);tmp.replace(MODEL)
    cfg,source=load(BASE)
    enable_dpi_awareness()
    root=tk.Tk();root.title(f'ChessKingTattoo {VERSION} - Filter Controls');root.resizable(False,False)
    panel=ttk.Frame(root,padding=14);panel.pack(fill='both',expand=True)
    vals={k:tk.DoubleVar(value=cfg[k]) for k in RANGES};flags={k:tk.BooleanVar(value=cfg[k]) for k in ['enabled','mirror','skin_blend','mesh','skin_tracking']}
    status=tk.StringVar(value='Starting camera...');notice=tk.StringVar(value='Loaded '+source if source else 'Factory defaults (no saved preset yet)')
    prop = prop_path = reference = mesh = mesh_key = texture = None
    samples = []
    calibrating = alive = True
    skin = SkinTracker()
    previous_center = previous_stamp = None
    filt = Adaptive()
    temporal = Temporal()
    filtered = good_result = None
    last_result = last_frame = -1
    held = None
    last_good_time = 0.
    frame_count = skipped = prev_capture = prev_inferred = 0
    period = previous_render = time.monotonic()
    matched_until = 0.
    tracking_shape = None
    def close():
        nonlocal alive;alive=False
    root.protocol('WM_DELETE_WINDOW',close)
    artwork = {name: BASE / 'art' / f'King-{name}.png'
               for name in ('Original', 'Engraved', 'Weathered', 'Stencil')}
    style = tk.StringVar(value='Original')

    def use_prop(path):
        nonlocal prop,prop_path,mesh_key
        path=Path(path);path=path if path.is_absolute() else BASE/path
        prop=load_prop(path);prop_path=path;mesh_key=None
        style.set(next((name for name, file in artwork.items() if file == path), 'Custom PNG'))

    def change_style(event):
        try:
            use_prop(artwork[style.get()])
        except (ValueError, OSError) as error:
            style.set(next((name for name, file in artwork.items() if file == prop_path), 'Custom PNG'))
            messagebox.showerror('Artwork unavailable', str(error))

    try:use_prop(cfg['prop'])
    except (ValueError,OSError):use_prop(DEFAULT['prop']);notice.set('Saved PNG unavailable; using original king.')
    def choose():
        path=filedialog.askopenfilename(initialdir=str(BASE/'art'),filetypes=[('PNG image','*.png')]);
        if path:
            try:use_prop(path);notice.set('PNG changed (not saved).')
            except (ValueError,OSError) as e:messagebox.showerror('PNG error',str(e))
    def get_cfg():
        try:propname=prop_path.relative_to(BASE).as_posix()
        except ValueError:propname=str(prop_path)
        return normalize({**{k:v.get() for k,v in vals.items()},**{k:v.get() for k,v in flags.items()},'prop':propname})
    def apply_cfg(d):
        for k,v in {**vals,**flags}.items():v.set(d[k])
        try:use_prop(d['prop'])
        except (ValueError,OSError):use_prop(DEFAULT['prop']);return False
        return True
    def save_settings():
        try:save(BASE,get_cfg());notice.set(f'Saved preset to {PRESET}.')
        except OSError as e:messagebox.showerror('Save failed',str(e))
    def restore():
        d,src=load(BASE)
        if not src:notice.set('No saved preset found. Save settings first.');return
        ok=apply_cfg(d);notice.set('Restored '+src+('' if ok else ' (original PNG substituted).'))
    def reset():
        apply_cfg(DEFAULT);notice.set('Factory defaults previewed. Saved preset is unchanged.')
    def reset_setting(k):
        value=reset_one(get_cfg(),k)[k]
        if k in vals:vals[k].set(value)
        elif k in flags:flags[k].set(value)
        elif k=='prop':use_prop(value)
        notice.set(f'Reset {k} only. Saved preset unchanged.')
    def calibrate():
        nonlocal reference,samples,calibrating,mesh_key,filtered,last_good_time,good_result
        nonlocal previous_center
        skin.reset()
        previous_center = None
        reference = mesh_key = good_result = filtered = None
        samples = []
        calibrating = True
        last_good_time = 0.
        filt.reset()
        temporal.reset()
        notice.set('Face camera straight and hold still.')
    def location():
        sign = -1 if flags['mirror'].get() else 1
        return (sign * vals['offset_x'].get(), vals['offset_y'].get())

    def confirm_skin():
        skin_dialog.destroy()
        if skin.location != location() or not skin.views:
            notice.set('Hold still facing the camera until a skin view is learned.')
            return
        try:
            skin.save()
            notice.set('Saved skin profile. Save settings separately to restore placement.')
        except (ValueError, OSError) as error:
            notice.set(f'Could not save skin profile. {error}')

    skin_dialog = None
    def save_skin():
        nonlocal skin_dialog
        if skin.location != location() or not skin.views:
            notice.set('Hold still facing the camera until a skin view is learned.')
            return
        # A blocking message box pauses publication and blanks OBS after 1 s.
        if skin_dialog is not None and skin_dialog.winfo_exists():
            skin_dialog.lift()
            return
        skin_dialog = tk.Toplevel(root)
        skin_dialog.title('Save skin profile')
        skin_dialog.transient(root)
        skin_dialog.grab_set()
        ttk.Label(skin_dialog, wraplength=380,
                  text=f'Save small grayscale skin patches locally to {PROFILE}? '
                       'This replaces the previous profile.').pack(padx=16, pady=12)
        ttk.Button(skin_dialog, text='Cancel', command=skin_dialog.destroy).pack(side='right', padx=8, pady=8)
        ttk.Button(skin_dialog, text='Save', command=confirm_skin).pack(side='right')

    def load_skin():
        try:
            skin.load(location())
            flags['skin_tracking'].set(True)
            flags['mesh'].set(True)
            notice.set(f'Loaded {len(skin.views)} skin views.')
        except (ValueError, OSError) as error:
            notice.set(f'Could not load skin profile. {error}')

    ttk.Label(panel,text=f'ChessKingTattoo {VERSION}',font=('Segoe UI',15,'bold')).grid(row=0,column=0,columnspan=4,sticky='w',pady=(0,8))
    labels=['Horizontal offset','Vertical offset','King size','Opacity','Rotation offset','Smoothing']
    for row,((k,(lo,hi)),label) in enumerate(zip(RANGES.items(),labels),1):
        ttk.Label(panel,text=label).grid(row=row,column=0,sticky='w');ttk.Scale(panel,from_=lo,to=hi,variable=vals[k],length=190).grid(row=row,column=1,padx=8,pady=4)
        value=tk.StringVar(value=f'{vals[k].get():.2f}');ttk.Label(panel,textvariable=value,width=7).grid(row=row,column=2);vals[k].trace_add('write',lambda *_a,k=k,d=value:d.set(f'{vals[k].get():.2f}'))
        ttk.Button(panel,text='Reset',width=6,command=lambda k=k:reset_setting(k)).grid(row=row,column=3,padx=(3,0))
    for row,(k,label) in enumerate([('enabled','Enable king'),('mirror','Mirror camera'),('mesh','Curved forehead tracking'),('skin_blend','Skin ink blend')],7):
        ttk.Checkbutton(panel,text=label,variable=flags[k]).grid(row=row,column=0,columnspan=3,sticky='w')
        ttk.Button(panel,text='Reset',width=6,command=lambda k=k:reset_setting(k)).grid(row=row,column=3,padx=(3,0))
    ttk.Label(panel, text='King design').grid(row=11, column=0, sticky='w')
    styles = ttk.Combobox(panel, textvariable=style, values=list(artwork), state='readonly')
    styles.grid(row=11, column=1, sticky='ew', padx=8)
    styles.bind('<<ComboboxSelected>>', change_style)
    ttk.Button(panel,text='Choose PNG',command=choose).grid(row=11,column=2,sticky='ew',padx=2,pady=4)
    ttk.Button(panel,text='Reset',width=6,command=lambda:reset_setting('prop')).grid(row=11,column=3)
    ttk.Button(panel,text='Save settings',command=save_settings).grid(row=12,column=0,columnspan=2,padx=2,pady=4,sticky='ew')
    ttk.Button(panel,text='Load saved settings',command=restore).grid(row=12,column=2,columnspan=2,padx=2,pady=4,sticky='ew')
    ttk.Button(panel,text='Reset all to defaults',command=reset).grid(row=13,column=0,columnspan=2,sticky='ew',padx=2)
    ttk.Button(panel,text='Calibrate forehead',command=calibrate).grid(row=13,column=2,columnspan=2,sticky='ew',padx=2)
    ttk.Checkbutton(panel, text='Track skin texture', variable=flags['skin_tracking']).grid(row=14, column=0, sticky='w')
    ttk.Button(panel, text='Save skin profile', command=save_skin).grid(row=14, column=1, sticky='ew')
    ttk.Button(panel, text='Load skin profile', command=load_skin).grid(row=14, column=2, columnspan=2)
    ttk.Label(panel,textvariable=notice,wraplength=490).grid(row=15,column=0,columnspan=4,sticky='w',pady=8)
    ttk.Label(panel,textvariable=status,wraplength=490).grid(row=16,column=0,columnspan=4,sticky='w')
    ttk.Label(panel,text=('OBS bridge active; add Chess Potter Live Camera in OBS.\n' if args.obs_bridge else 'OBS Browser Source: '+OBS_URL+' (minimize preview freely).\n')+'Save explicitly; Reset never overwrites a preset.',wraplength=490).grid(row=17,column=0,columnspan=4,sticky='w')
    bridge=feed=None
    try:
        if args.obs_bridge:
            from obs_bridge import Publisher
            bridge=Publisher()
            print('OBS native shared memory: BGRA.',flush=True)
        else:
            feed=LocalCameraFeed()
            print('OBS browser fallback:',OBS_URL,flush=True)
    except Exception:
        root.destroy();raise
    game = None
    try:
        game = GameFeed()
    except (OSError, UnicodeError) as error:
        print('Mittens sharing unavailable:', error, flush=True)

    def pair(replace=False):
        try:
            key = game.pairing_key(replace)
        except OSError as error:
            notice.set(f'Could not save Mittens key. {error}')
            return
        if replace:
            notice.set('Old key revoked. Pair Mittens again to resume sharing.')
        else:
            root.clipboard_clear()
            root.clipboard_append(key)
            notice.set('Private key copied. Paste it only in your local Mittens camera settings.')

    if game is not None:
        ttk.Button(panel, text='Copy Mittens key', command=pair).grid(row=18, column=0, columnspan=2)
        ttk.Button(panel, text='Revoke Mittens key', command=lambda: pair(True)).grid(
            row=18, column=2, columnspan=2)
    else:
        ttk.Label(panel, text='Mittens unavailable. Check port 18766 and the key file.').grid(
            row=18, column=0, columnspan=4)
    preview=None if args.no_preview else CleanPreview(root,close)
    pipe=Pipeline(args);pipe.start()
    try:
        while alive:
            root.update_idletasks();root.update()
            if not alive:break
            packet,result,error,inferred=pipe.snapshot();now=time.monotonic();capture_seq=packet[0] if packet else 0
            if error:raise RuntimeError(error)
            if result is not None and result[0]!=last_result:
                last_result, ts, raw, angles, _, _, _ = result
                if tracking_shape is not None and result[6].shape != tracking_shape:
                    calibrate()
                tracking_shape = result[6].shape
                if now - ts > .15:
                    samples = []
                    good_result = filtered = None
                    filt.reset()
                else:
                    if calibrating:
                        if raw is not None and angles is not None and max(angles) < 12 and span(raw) > 35:
                            # Bound total movement throughout the calibration window.
                            if samples:
                                delta = raw[:468, :2] - samples[0][:468, :2]
                                if np.median(np.linalg.norm(delta, axis=1)) > max(2., span(raw)*.025):
                                    samples = []
                            samples.append(raw.copy())
                            if len(samples) >= 7:
                                reference = np.median(samples, axis=0)
                                filt.reset()
                                calibrating = False
                                mesh_key = None
                                if flags['skin_tracking'].get() and flags['mesh'].get():
                                    notice.set('Calibrated. Look for Front locked before turning. Soft light helps.')
                                else:
                                    notice.set('Calibrated. Enable curved tracking and skin texture to lock onto skin.')
                        else:
                            samples = []
                    h, w = tracking_shape[:2]
                    # A distorted profile can return landmarks but fail the
                    # calibrated fit. Treat that frame like a detector miss
                    # before it replaces the last pose used for optical flow.
                    if reference is not None and raw is not None and rigid_fit(reference, raw) is None:
                        raw = None
                        result = (last_result, ts, None, None, *result[4:])
                    filtered = filt.update(raw, ts, vals['smoothing'].get(), result[4], w, h)
                    good_result = result if filtered is not None else None
                    last_good_time = ts
            # After a rejected bridge, briefly present complete inference frames.
            # Never rewind the stream to an already published sequence number.
            late = good_result is not None and .075 < now - last_good_time <= .15
            if args.sync or now < matched_until or late:
                packet = (result[0], result[1], result[6]) if result is not None else None
            if packet is None or packet[0] <= last_frame or held == (packet[0], last_result):
                time.sleep(.002)
                continue
            seq, frame_ts, source_frame = packet
            points = None
            angles = good_result[3] if good_result is not None else None
            reason = 'Face camera straight to calibrate' if calibrating else 'Tracking lost / stale'
            enabled = flags['enabled'].get() and not calibrating
            if (enabled and good_result is not None and filtered is not None
                    and now - last_good_time <= .15
                    and 0 <= frame_ts - last_good_time <= .075):
                if seq == good_result[0]:
                    points = filtered
                elif seq > good_result[0] and source_frame.shape == good_result[6].shape:
                    if frame_ts <= filt.recovery_deadline():
                        _, new_gray = pipe.tracking_images(packet)
                        h, w = source_frame.shape[:2]
                        points = filt.predict(new_gray, w, h)
                    if points is None:
                        matched_until = now + .25
                        if good_result[0] > last_frame:
                            seq, frame_ts, source_frame = good_result[0], good_result[1], good_result[6]
                            points = filtered
                        reason = 'Waiting for frame-aligned tracking'
            projected = None
            if points is not None:
                direction = -1 if flags['mirror'].get() else 1
                key = (*location(), vals['size'].get(), direction * vals['angle'].get(), id(prop))
                if skin.location != key[:2]:
                    skin.reset(key[:2])
                if key != mesh_key:
                    previous_center = None
                    mesh = make_decal(reference, prop.shape, *key[:4])
                    texture = filter_texture(prop, span(reference) * key[2])
                    mesh_key = key
                fit = rigid_fit(reference, points)
                projected, visibility, reason = projection(
                    mesh, reference, points, fit, angles, flags['mesh'].get())
            if not enabled:
                temporal.reset()
                previous_center = None
                skin.clear_motion()
            elif projected is None and temporal.hold_frame(now):
                # This sequence has not gone to OBS. If inference catches up,
                # its own result can still rescue the frame, including in sync mode.
                held = (seq, last_result)
                continue
            last_frame = seq
            held = None
            frame = source_frame
            h, w = frame.shape[:2]
            dt = now - previous_render
            previous_render = now
            if projected is not None:
                recovering = good_result[2] is None
                if flags['skin_tracking'].get() and flags['mesh'].get() and visibility > .15:
                    projected = skin.refine(source_frame, mesh, projected, fit[0], frame_ts,
                                            learn=not recovering and visibility > .85,
                                            recovering=recovering)
                    if recovering and skin.confirmed:
                        filt.skin_confirmed = frame_ts
                    state = 'Front locked' if skin.front_locked else skin.status
                    reason += f' | {state} ({len(skin.views)} views)'
                else:
                    skin.clear_motion()
                if recovering:
                    visibility *= filt.recovery_visibility(frame_ts)
                motion = None
                if previous_center is not None and 0 < frame_ts - previous_stamp < .075:
                    motion = projected.center - previous_center
                previous_center, previous_stamp = projected.center, frame_ts
                alpha = temporal.update(visibility, now, dt)
                # The capture and inference workers share the clean source.
                # Only allocate an output copy when there is ink to composite.
                opacity = alpha * vals['opacity'].get()
                coverage = 0.
                if opacity > .002:
                    frame = source_frame.copy()
                    coverage = composite(frame, texture, mesh, projected, opacity, points,
                                         flags['skin_blend'].get(), motion)
                mode = 'Matched' if seq == good_result[0] else 'Flow'
                if recovering:
                    mode = 'Recovering with skin' if skin.confirmed else 'Recovering'
                reason += f' | {mode} | Visibility {alpha * coverage:.0%}'
            if flags['mirror'].get():frame=cv2.flip(frame,1)
            if bridge is not None and not bridge.publish(frame):
                skipped += 1
            if game is not None:game.publish(frame)
            if feed is not None:feed.publish(frame)
            if preview is not None and (preview.size is None or preview.window.state()=='normal'):
                preview.show(frame)
            frame_count+=1
            if now-period>=1:
                elapsed = now - period
                video_fps = (frame_count - skipped) / elapsed
                tracking_fps = (inferred - prev_inferred) / elapsed
                camera_fps = (capture_seq - prev_capture) / elapsed
                prev_capture, prev_inferred = capture_seq, inferred
                if skipped:
                    reason += f' | {skipped} OBS writes skipped'
                frame_count = skipped = 0
                period = now
                ms=result[5] if result is not None else 0.;age=(now-result[1])*1000 if result is not None else 0.
                status.set(f'{w} × {h} camera | {video_fps:.1f} output FPS | {camera_fps:.1f} camera FPS\n{tracking_fps:.1f} tracking FPS\nAI {ms:.1f} ms | result age {age:.0f} ms | {reason}')
    finally:
        pipe.close()
        if game is not None:game.close()
        if feed is not None:feed.close()
        if bridge is not None:bridge.close()
        if preview is not None:preview.destroy()
        try:root.destroy()
        except tk.TclError:pass

if __name__=='__main__':
    try:run()
    except Exception as e:print(f'ERROR: {e}',file=sys.stderr);raise
