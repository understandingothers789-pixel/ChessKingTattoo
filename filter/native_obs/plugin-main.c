/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Chess Potter Native Camera: video-only OBS input; full BGRA frames, no codec. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <process.h>
#include <obs-module.h>
#include <util/platform.h>
#include "frame_protocol.h"

OBS_DECLARE_MODULE()
#define SOURCE_ID "chess_potter_native_camera"
struct camera {
    obs_source_t *source;
    HANDLE stop, thread;
    HANDLE mapping, mutex;
    const uint8_t *view;
    uint8_t *pixels;
    uint64_t last_seq;
    ULONGLONG last_frame_ms;
    bool visible_frame;
};
static void disconnect(struct camera *c)
{
    if (c->view) UnmapViewOfFile(c->view);
    if (c->mapping) CloseHandle(c->mapping);
    if (c->mutex) CloseHandle(c->mutex);
    c->view=NULL; c->mapping=NULL; c->mutex=NULL;
}
static bool connect(struct camera *c)
{
    c->mutex=OpenMutexW(SYNCHRONIZE|MUTEX_MODIFY_STATE,FALSE,CP_MUTEX_NAME);
    if (!c->mutex) return false;
    c->mapping=OpenFileMappingW(FILE_MAP_READ,FALSE,CP_MAP_NAME);
    if (c->mapping) c->view=MapViewOfFile(c->mapping,FILE_MAP_READ,0,0,CP_CAPACITY);
    if (c->view) return true;
    disconnect(c); return false;
}
static void blank(struct camera *c)
{
    if(c->visible_frame){obs_source_output_video(c->source,NULL);c->visible_frame=false;}
}
static unsigned __stdcall receive(void *arg)
{
    struct camera *c=arg;
    while (WaitForSingleObject(c->stop,0)==WAIT_TIMEOUT) {
        if (!c->view && !connect(c)) {
            blank(c);
            if (WaitForSingleObject(c->stop,200)!=WAIT_TIMEOUT) break;
            continue;
        }
        DWORD r=WaitForSingleObject(c->mutex,0);
        bool fresh=false, invalid=false;
        struct cp_header h={0}; size_t n=0;
        if (r==WAIT_OBJECT_0) {
            if(cp_validate(c->view,CP_CAPACITY,&h,&n)) {
                if(h.seq!=c->last_seq) {
                    memcpy(c->pixels,c->view+CP_HEADER_SIZE,n);
                    c->last_seq=h.seq; fresh=true;
                }
            } else invalid=true;
            ReleaseMutex(c->mutex);
        } else if (r==WAIT_ABANDONED) {
            /* Producer may have died halfway through its write. Never trust it. */
            ReleaseMutex(c->mutex); invalid=true;
        } else if (r!=WAIT_TIMEOUT) invalid=true;
        ULONGLONG now=GetTickCount64();
        if(fresh) {
            struct obs_source_frame f={0};
            f.data[0]=c->pixels; f.linesize[0]=h.stride;
            f.width=h.width; f.height=h.height;
            f.timestamp=os_gettime_ns(); f.format=VIDEO_FORMAT_BGRA;
            f.full_range=true;
            /* OBS copies the submitted frame. No lock is held during this call. */
            obs_source_output_video(c->source,&f);
            c->last_frame_ms=now; c->visible_frame=true;
        } else if(invalid || (c->visible_frame && now-c->last_frame_ms>1000)) {
            blank(c); disconnect(c);
            if(WaitForSingleObject(c->stop,100)!=WAIT_TIMEOUT) break;
        }
        /* A bounded polling interval; there is no frame backlog. */
        if(WaitForSingleObject(c->stop,2)!=WAIT_TIMEOUT) break;
    }
    disconnect(c);
    return 0;
}
static const char *camera_name(void *unused)
{
    (void)unused;return "Chess Potter Live Camera (Native)";
}
static void *camera_create(obs_data_t *settings,obs_source_t *source)
{
    (void)settings;
    struct camera *c=bzalloc(sizeof(*c));
    c->source=source;
    c->pixels=bmalloc(CP_MAX_BYTES);
    c->stop=CreateEventW(NULL,TRUE,FALSE,NULL);
    if(!c->stop){bfree(c->pixels);bfree(c);return NULL;}
    obs_source_set_async_unbuffered(source,true);
    c->thread=(HANDLE)_beginthreadex(NULL,0,receive,c,0,NULL);
    if(!c->thread){CloseHandle(c->stop);bfree(c->pixels);bfree(c);return NULL;}
    return c;
}
static void camera_destroy(void *data)
{
    struct camera *c=data;
    if(!c)return;
    SetEvent(c->stop);
    WaitForSingleObject(c->thread,INFINITE);
    CloseHandle(c->thread);CloseHandle(c->stop);
    bfree(c->pixels);bfree(c);
}
static struct obs_source_info source_info={
    .id=SOURCE_ID,
    .type=OBS_SOURCE_TYPE_INPUT,
    .output_flags=OBS_SOURCE_ASYNC_VIDEO|OBS_SOURCE_DO_NOT_DUPLICATE,
    .get_name=camera_name,.create=camera_create,.destroy=camera_destroy,
    .icon_type=OBS_ICON_TYPE_CAMERA,
};
bool obs_module_load(void)
{
    obs_register_source(&source_info);
    blog(LOG_INFO,"[Chess Potter Native Camera] Shared-memory BGRA source registered");
    return true;
}
const char *obs_module_description(void)
{
    return "Chess Potter local shared-memory camera (video only; no additional compression).";
}
