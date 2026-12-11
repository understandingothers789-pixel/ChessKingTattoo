"""Optional Windows-only, local-session, latest-frame shared memory transport.
One producer; multiple OBS consumers. No network or physical camera access by readers.
"""
import struct, time, mmap, ctypes
import numpy as np
import cv2
MAGIC=0x43504631
VERSION=1
HEADER=struct.Struct('<IIQIIII')
MAX_WIDTH=3840
MAX_HEIGHT=2160
CAPACITY=HEADER.size+MAX_WIDTH*MAX_HEIGHT*4
MAP_NAME=r'Local\ChessPotterCamera50Frames'
MUTEX_NAME=r'Local\ChessPotterCamera50Mutex'
OWNER_NAME=r'Local\ChessPotterCamera50Producer'

def frame_header(seq,w,h):
    if not (0<w<=MAX_WIDTH and 0<h<=MAX_HEIGHT):raise ValueError('Bridge supports up to 3840x2160')
    return HEADER.pack(MAGIC,VERSION,seq,w,h,w*4,0)

class Publisher:
    def __init__(self):
        import sys
        if sys.platform!='win32':raise RuntimeError('Windows-only OBS bridge')
        from ctypes import wintypes as W
        k=ctypes.WinDLL('kernel32',use_last_error=True);self.k=k
        k.CreateMutexW.argtypes=[ctypes.c_void_p,W.BOOL,W.LPCWSTR];k.CreateMutexW.restype=W.HANDLE
        k.WaitForSingleObject.argtypes=[W.HANDLE,W.DWORD];k.WaitForSingleObject.restype=W.DWORD
        for name in ['ReleaseMutex','CloseHandle']:
            fn=getattr(k,name);fn.argtypes=[W.HANDLE];fn.restype=W.BOOL
        self.owner=self.mutex=self.map=None
        try:
            ctypes.set_last_error(0)
            self.owner=k.CreateMutexW(None,True,OWNER_NAME)
            err=ctypes.get_last_error()
            if not self.owner:raise ctypes.WinError(err)
            if err==183:
                k.CloseHandle(self.owner);self.owner=None;raise RuntimeError('Another Chess Potter bridge producer is already open')
            self.mutex=k.CreateMutexW(None,False,MUTEX_NAME)
            if not self.mutex:raise ctypes.WinError(ctypes.get_last_error())
            self.map=mmap.mmap(-1,CAPACITY,tagname=MAP_NAME,access=mmap.ACCESS_WRITE)
            if self.k.WaitForSingleObject(self.mutex,1000) not in (0,128):
                raise RuntimeError('Cannot initialize shared camera buffer')
            try:self.map[:HEADER.size]=bytes(HEADER.size)
            finally:self.k.ReleaseMutex(self.mutex)
        except BaseException:self.close();raise
    def publish(self,bgr):
        h,w=bgr.shape[:2];header=frame_header(time.monotonic_ns(),w,h)
        if bgr.dtype != np.uint8 or bgr.shape != (h,w,3):
            raise ValueError('Expected an 8-bit BGR camera frame')
        # Don't let OBS hold up capture. Skip a frame on contention.
        if self.k.WaitForSingleObject(self.mutex,0) not in (0,128):return False
        try:
            self.map[:HEADER.size]=bytes(HEADER.size)
            # Write directly to the mapped pixel buffer. Readers hold the same
            # mutex and cannot see a partial frame. Publish the header last.
            pixels=np.ndarray((h,w,4),np.uint8,buffer=self.map,offset=HEADER.size)
            cv2.cvtColor(bgr,cv2.COLOR_BGR2BGRA,dst=pixels)
            self.map[:HEADER.size]=header
            return True
        finally:self.k.ReleaseMutex(self.mutex)
    def close(self):
        if self.map is not None:
            if self.k.WaitForSingleObject(self.mutex,50) in (0,128):
                try:self.map[:HEADER.size]=bytes(HEADER.size)
                finally:self.k.ReleaseMutex(self.mutex)
            self.map.close();self.map=None
        if self.mutex:self.k.CloseHandle(self.mutex);self.mutex=None
        if self.owner:self.k.ReleaseMutex(self.owner);self.k.CloseHandle(self.owner);self.owner=None
