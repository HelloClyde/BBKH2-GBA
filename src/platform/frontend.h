#ifndef H1_FRONTEND_H
#define H1_FRONTEND_H
#include <stdint.h>
#include <stddef.h>
#define GBA_DIRECTORY "B:\\GBA"
#define GBA_ROOT GBA_DIRECTORY "\\"
enum { H1_SCALE_NATIVE, H1_SCALE_ASPECT, H1_SCALE_STRETCH, H1_SCALE_LINEAR, H1_SCALE_COUNT };
typedef struct {
    uint8_t held[45], mapping[45];
    unsigned mapping_ready;
    int pause_requested;
    uint16_t mask, touch_mask;
    unsigned touch_group;
    int exit_requested, menu_requested, scale, skip;
    unsigned scale_changed, skip_changed;
} input_state;
uint32_t crc32_bytes(const void *, size_t);
static inline uint16_t input_buttons(const input_state *s) { return s->mask | s->touch_mask; }
void pad_init(void);
int pad_right_visible(void);
int pad_toggle_right(void);
void pad_poll(input_state *, int event);
void pad_render(uint16_t *pixels,const input_state *,unsigned width,unsigned height);
void input_mapping_defaults(input_state *);
int input_map_button(input_state *, unsigned logical_id, unsigned key);
int input_key_reserved(unsigned key);
void input_event(input_state *, int pressed, int key);
void input_frame(input_state *);
void input_poll(input_state *);
void scale_frame(uint16_t *, const void *, size_t pitch, int scale);
void scale_frame_dimensions(uint16_t *, const void *, size_t pitch, int scale, unsigned width, unsigned height);
#endif
