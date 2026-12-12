#include "device.h"
#include "audio.h"
#include "diagnostics.h"
#include <string.h>

#define OUTPUT_RATE 32000u
static H2Pcm *stream;
static unsigned rate, phase, used, volume=100;
static int32_t accumulator;
static int16_t pending[4096];
static unsigned dropped;

void gba_audio_set_volume(unsigned percent)
{
    volume=percent>100?100:percent;
}
int gba_audio_open(unsigned source_rate)
{
    gba_audio_close();
    if (!source_rate || source_rate>65536) return 0;
    rate=source_rate;
    stream=h2_pcm_open(OUTPUT_RATE,1);
    h1_diag("AUDIO_OPEN source=%u ready=%d",rate,stream!=0);
    return stream!=0;
}
/* H2 accepts multiples of 16 bytes. Keep the tail and any unsent
 * samples across frames, including when the DMA queue is full. */
void gba_audio_flush(void)
{
    while (stream && used>=8) {
        size_t n=h2_pcm_write(stream,pending,used);
        if (!n) break;
        used-=n;
        memmove(pending,pending+n,used*sizeof(*pending));
    }
}
static void output(int16_t sample)
{
    if (used==sizeof pending/sizeof *pending) {
        ++dropped;
        return;
    }
    pending[used++]=(int16_t)((int)sample*(int)volume/100);
}
size_t gba_audio_write(const int16_t *stereo, size_t frames)
{
    size_t i;
    if (!stream || !stereo) return frames;
    gba_audio_flush();
    /* Weighted box resampling, preserving fractional position across batches.
     * Fold stereo to mono before filtering; accumulation stays within int32. */
    for (i = 0; i < frames; ++i) {
        int32_t sample = ((int32_t)stereo[i * 2] + stereo[i * 2 + 1]) / 2;
        unsigned remaining = OUTPUT_RATE;
        while (remaining) {
            unsigned weight = rate - phase;
            if (weight > remaining) weight = remaining;
            accumulator += sample * (int32_t)weight;
            phase += weight; remaining -= weight;
            if (phase == rate) {
                int32_t average = rate == 32768u ? accumulator / 32768 :
                                  rate == 65536u ? accumulator / 65536 : accumulator / (int32_t)rate;
                output((int16_t)average); phase = 0; accumulator = 0;
            }
        }
    }
    return frames;
}
void gba_audio_close(void)
{
    if (stream) {
        h2_pcm_discard(stream);
        h2_pcm_close(stream);
        stream=NULL;
        h1_diag("AUDIO_CLOSE dropped=%u",dropped);
    }
    used=phase=dropped=0;
    accumulator=0;
}
void gba_audio_pause(void) { gba_audio_close(); }
int gba_audio_resume(void) { return rate && gba_audio_open(rate); }
