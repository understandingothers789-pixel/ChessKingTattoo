#include "frame_protocol.h"
#include <assert.h>
#include <stdio.h>
int main(void){
    struct cp_header good={CP_MAGIC,CP_VERSION,123,1920,1080,7680,0},h;
    size_t n;
    assert(cp_validate(&good,CP_CAPACITY,&h,&n)&&n==8294400);
    assert(!cp_validate(&good,31,&h,&n));
    assert(!cp_validate(&good,CP_HEADER_SIZE+10,&h,&n));
    good.width=3841;assert(!cp_validate(&good,CP_CAPACITY,&h,&n));
    good.width=1920;good.stride=1;assert(!cp_validate(&good,CP_CAPACITY,&h,&n));
    good.stride=7680;good.seq=0;assert(!cp_validate(&good,CP_CAPACITY,&h,&n));
    good.seq=1;good.magic=0;assert(!cp_validate(&good,CP_CAPACITY,&h,&n));
    good.magic=CP_MAGIC;good.version=2;assert(!cp_validate(&good,CP_CAPACITY,&h,&n));
    good.version=1;good.height=0;assert(!cp_validate(&good,CP_CAPACITY,&h,&n));
    good.width=3840;good.height=2160;good.stride=15360;assert(cp_validate(&good,CP_CAPACITY,&h,&n)&&n==CP_MAX_BYTES);
    puts("PASS protocol bounds, layout, dimensions, invalid header, max frame");return 0;
}
