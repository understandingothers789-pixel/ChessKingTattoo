/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef CP_FRAME_PROTOCOL_H
#define CP_FRAME_PROTOCOL_H
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#include <string.h>
#define CP_MAGIC UINT32_C(0x43504631)
#define CP_VERSION UINT32_C(1)
#define CP_MAX_W 3840u
#define CP_MAX_H 2160u
#define CP_HEADER_SIZE 32u
#define CP_MAX_BYTES ((size_t)CP_MAX_W * CP_MAX_H * 4u)
#define CP_CAPACITY (CP_HEADER_SIZE + CP_MAX_BYTES)
#define CP_MAP_NAME L"Local\\ChessPotterCamera50Frames"
#define CP_MUTEX_NAME L"Local\\ChessPotterCamera50Mutex"
/* Python struct '<IIQIIII'. Windows x64 is little-endian. No pointer or size_t in wire format. */
struct cp_header {
    uint32_t magic, version;
    uint64_t seq;
    uint32_t width, height, stride, reserved;
};
_Static_assert(sizeof(struct cp_header)==CP_HEADER_SIZE,"header size");
_Static_assert(offsetof(struct cp_header,seq)==8,"sequence offset");
_Static_assert(offsetof(struct cp_header,stride)==24,"stride offset");
static inline bool cp_validate(const void *buf, size_t length, struct cp_header *h, size_t *bytes)
{
    if (length < CP_HEADER_SIZE) return false;
    memcpy(h,buf,CP_HEADER_SIZE);
    if (h->magic!=CP_MAGIC || h->version!=CP_VERSION || !h->seq || h->reserved ||
        !h->width || h->width>CP_MAX_W || !h->height || h->height>CP_MAX_H ||
        h->stride!=h->width*4u) return false;
    *bytes=(size_t)h->stride*h->height;
    return *bytes<=length-CP_HEADER_SIZE && *bytes<=CP_MAX_BYTES;
}
#endif
