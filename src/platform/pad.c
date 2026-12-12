#include "device.h"
#include "frontend.h"
#include "diagnostics.h"
#include "save.h"
#include <libretro.h>

#define BIT(name) (1u << RETRO_DEVICE_ID_JOYPAD_##name)
enum { DP_X=62, DP_Y=176, ARM=54, HALF=18, AUX_Y=239,
       AX=444, AY=161, BX=390, BY=202, PX=444, PY=35, RADIUS=25 };
enum { NONE, DIRECTION, AUXILIARY, ACTION, PAUSE_TAP };
enum { LABEL_B, LABEL_A, LABEL_PAUSE };
static save_store settings;
static uint32_t show_right;

void pad_init(void)
{
    show_right=1;
    int result=save_load_controls(&settings,&show_right);
    if (result<0 || show_right>1) show_right=1;
    h1_diag("PAD_GLOBAL load=%d right=%u",result,show_right);
}
int pad_right_visible(void) { return show_right!=0; }
int pad_toggle_right(void)
{
    uint32_t next=!show_right;
    if (save_checkpoint(&settings,&next,sizeof next)<0) return -1;
    show_right=next;
    h1_diag("PAD_GLOBAL saved=%u",show_right);
    return 0;
}

static inline int magnitude(int n) { return n<0?-n:n; }
static inline int square(int n) { return n*n; }

static unsigned directions(int dx,int dy)
{
    int x=magnitude(dx), y=magnitude(dy);
    if (x<9 && y<9) return 0;
    unsigned bits=0;
    if (2*x>=y) bits|=dx<0?BIT(LEFT):BIT(RIGHT);
    if (2*y>=x) bits|=dy<0?BIT(UP):BIT(DOWN);
    return bits;
}

void pad_poll(input_state *s,int event)
{
    /* Only a tap that starts and stays on the pause icon can open the
     * menu. Releasing first keeps the original tap out of the menu. */
    if (event==8) {
        if (s->touch_group==PAUSE_TAP) s->pause_requested=1;
        s->touch_group=NONE;
        s->touch_mask=0;
        return;
    }
    if (!s->touch_group && event!=11) return;
    int x,y;
    s->touch_mask=0;
    if (!h1_touch_position(&x,&y)) return;

    int dx=x-DP_X,dy=y-DP_Y;
    int pad=magnitude(dx)<=60 && magnitude(dy)<=59;
    int aux=x<126 && y>=236;
    int a=square(x-AX)+square(y-AY);
    int b=square(x-BX)+square(y-BY);
    int action=show_right && (a<=32*32 || b<=32*32);
    int pause=square(x-PX)+square(y-PY)<=RADIUS*RADIUS;
    if (event==11)
        s->touch_group=pad?DIRECTION:aux?AUXILIARY:action?ACTION:pause?PAUSE_TAP:NONE;
    switch (s->touch_group) {
    case PAUSE_TAP:
        if (!pause) s->touch_group=NONE;
        break;
    case DIRECTION:
        if (pad) s->touch_mask=directions(dx,dy);
        break;
    case AUXILIARY:
        if (aux) s->touch_mask=x<64?BIT(SELECT):BIT(START);
        break;
    case ACTION:
        if (action) s->touch_mask=a<b?BIT(A):BIT(B);
        break;
    }
}

/* Only the game rectangle is refreshed every frame. Treat pixels in the
 * black bars as zero to avoid blending over the previous overlay. */
typedef struct {
    uint16_t *pixels;
    unsigned left,top,width,height;
} surface;

static inline void shade(const surface *fb,unsigned x,unsigned y,unsigned color)
{
    uint16_t *p=fb->pixels+480*y+x;
    unsigned under=(x-fb->left<fb->width && y-fb->top<fb->height)?*p:0;
    *p=((under&0xf7de)>>1)+((color&0xf7de)>>1);
}

static void draw_cross(const surface *fb,unsigned held)
{
    for (int dy=-ARM;dy<=ARM;++dy) {
        int y=magnitude(dy), span=y>HALF?HALF:ARM;
        for (int dx=-span;dx<=span;++dx) {
            int x=magnitude(dx);
            int major=x>y?x:y,minor=x>y?y:x;
            int corner=major-(ARM-6)+minor-(HALF-6);
            if (major>ARM-6 && minor>HALF-6 && corner>8) continue;
            unsigned key=x>y?(dx<0?BIT(LEFT):BIT(RIGHT)):(dy<0?BIT(UP):BIT(DOWN));
            unsigned color=0x318c;
            if (major>=ARM-1 || (major>=HALF && minor>=HALF-1) ||
                (major>ARM-6 && minor>HALF-6 && corner>=7))
                color=0xa65a;
            else if (major>HALF && (held&key)) color=0x07ba;
            else if (major<9 && x+y<11) color=0x636f;
            if (major>=30 && major<=41 && minor<=41-major && minor<9)
                fb->pixels[480*(DP_Y+dy)+DP_X+dx]=0xffff;
            else
                shade(fb,DP_X+dx,DP_Y+dy,color);
        }
    }
}

static void draw_button(const surface *fb,int x,int y,unsigned label,int pressed)
{
    /* Seven-column dot-matrix labels at 2x, centered on the touch target. */
    static const uint8_t glyphs[][9]={
        {0x7e,0x63,0x63,0x63,0x7e,0x63,0x63,0x63,0x7e},
        {0x1c,0x36,0x63,0x63,0x63,0x7f,0x63,0x63,0x63},
        {0x63,0x63,0x63,0x63,0x63,0x63,0x63,0x63,0x63}
    };
    for (int dy=-RADIUS;dy<=RADIUS;++dy)
        for (int dx=-RADIUS;dx<=RADIUS;++dx) {
            int dist=square(dx)+square(dy);
            if (dist>RADIUS*RADIUS) continue;
            unsigned color=pressed?0x07ba:0x318c;
            if (dist>square(RADIUS-2)) color=pressed?0xffff:0xa65a;
            shade(fb,x+dx,y+dy,color);
        }
    for (int row=0;row<18;++row)
        for (int col=0;col<14;++col)
            if (glyphs[label][row/2]&(64>>(col/2)))
                fb->pixels[(y-9+row)*480+x-7+col]=0xffff;
}

static void draw_aux(int x,const char *name,int label_width,int pressed)
{
    uint16_t color=pressed?0x05b4:0x2128;
    h2_fill_rect(x+3,AUX_Y,50,28,color);
    h2_fill_rect(x,AUX_Y+3,56,22,color);
    h2_text_draw(x+(56-label_width)/2,AUX_Y+6,0xffff,color,name);
}

void pad_render(uint16_t *pixels,const input_state *s,unsigned width,unsigned height)
{
    unsigned w=s->scale==H1_SCALE_STRETCH?480:s->scale?width*272/height:width;
    unsigned h=s->scale?272:height;
    surface fb={pixels,(480-w)/2,(272-h)/2,w,h};
    unsigned held=input_buttons(s);
    draw_cross(&fb,held);
    draw_aux(5,"SELECT",48,held&BIT(SELECT));
    draw_aux(66,"START",40,held&BIT(START));
    draw_button(&fb,PX,PY,LABEL_PAUSE,s->touch_group==PAUSE_TAP);
    if (show_right) {
        draw_button(&fb,AX,AY,LABEL_A,held&BIT(A));
        draw_button(&fb,BX,BY,LABEL_B,held&BIT(B));
    }
}
