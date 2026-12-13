#include "device.h"
#include "diagnostics.h"

/* Translate the H2 keyboard snapshot to one event per transition.
 * Enter and Escape each have only one identity on the H2. */
unsigned device_scancode(unsigned key)
{
    static const uint8_t scan[45]={
        0,16,17,18,19,20,21,22,30,31,32,33,34,35,36,104,
        44,45,46,47,48,49,109,H2_KEY_SPACE,H2_KEY_ESCAPE,H2_KEY_ENTER,
        0,H2_KEY_DOWN,0,23,24,25,37,38,86,H2_KEY_RIGHT,50,H2_KEY_UP,
        111,0,H2_KEY_LEFT,0,42,0,0
    };
    return key < sizeof scan ? scan[key] : 0;
}

static H2Pointer pen;
static int pen_valid;

int h1_touch_position(int *x,int *y)
{
    *x=pen.x; *y=pen.y;
    return pen_valid;
}
void h1_event_fetch(int *code,int *key)
{
    static uint8_t old[45];
    static int pressed;
    H2Keys keys;
    H2Pointer next;
    *code=*key=-1;
    /* The picker has already left the GUI message loop. Poll the kernel
     * directly and keep the last valid coordinate for menu pen-up. */
    if (h2_poll_pointer(&next)==0) {
        int down=(next.buttons & H2_POINTER_PRESSED)!=0;
        if (down) {
            pen=next;
            pen_valid=1;
        }
        if (down!=pressed) {
            pressed=down;
            *code=down?11:8;
            return;
        }
    }
    if (h2_poll_keys(&keys)<0) return;
    for (unsigned k=1;k<=42;++k) {
        unsigned scan=device_scancode(k);
        if (!scan || old[k]==keys.down[scan]) continue;
        old[k]=keys.down[scan];
        *key=(int)k;
        *code=old[k]?H1_EVENT_KEY_DOWN:H1_EVENT_KEY_UP;
        return;
    }
}

/* Legacy RTC and checkpoint intervals use units of 1/80 second. */
uint32_t h1_raw_tick_80hz(void)
{
    uint32_t ms=h2_gui()->get_tick_count();
    return ms/25*2 + (ms%25>=13);
}

static int precise;
static uint32_t last_ms, last_gui;
void h1_timer_start(void)
{
    precise=h2_frame_clock_start()==0;
    last_ms=0;
    last_gui=h2_gui()->get_tick_count();
}
uint32_t h1_timer_read_ms(void)
{
    uint32_t gui=h2_gui()->get_tick_count();
    uint64_t ticks;
    if (precise) {
        int failed=h2_frame_clock_read(&ticks);
        if (!failed) {
            uint32_t ms=(uint32_t)((ticks*1000)/H2_FRAME_CLOCK_HZ);
            if (ms!=last_ms) {
                last_ms=ms;
                last_gui=gui;
            }
            /* TCU5 can report success yet keep returning the same count. */
            if (gui-last_gui<100u) return ms;
        }
        precise=0;
        h2_frame_clock_stop();
        h1_diag("TIMER_FALLBACK reason=%s",failed?"read":"stalled");
    }
    /* Anchor the fallback at the last good sample, including across wrap. */
    return last_ms+(gui-last_gui);
}
void h1_timer_stop(void)
{
    h2_frame_clock_stop();
    precise=0;
}
