#include "platform/device.h"
#include "diagnostics.h"
#include "jit.h"
#include "profile.h"
#include <stdint.h>
#include <stdlib.h>

static H2CodeBuffer block;
static void *cache;
static unsigned cache_size, sync_calls, sync_bytes;

void *map_jit_block(unsigned size)
{
    if (h2_code_alloc(&block, size)) {
        h1_diag("JIT_ALLOC_END ready=0 reason=memory"); return 0;
    }
    /* Leave room for the minimum ROM page cache and video buffer.
     * If memory is tight the frontend can use the interpreter. */
    void *reserve = h2_malloc(1024u*1024u+128u*1024u);
    if (!reserve) {
        h2_code_free(&block);
        h1_diag("JIT_ALLOC_END ready=0 reason=ROM_cache");
        return 0;
    }
    h2_free(reserve);
    cache = block.data; cache_size = size;
    sync_calls = sync_bytes = 0;
    h1_diag("JIT_ALLOC_END ready=1 ptr=%p bytes=%u", cache, size);
    return cache;
}
void unmap_jit_block(void *address, unsigned size)
{
    if (address != cache || size != cache_size) return;
    h1_diag("JIT_FREE_BEGIN ptr=%p bytes=%u sync_calls=%u sync_bytes=%u",
            cache, size, sync_calls, sync_bytes);
    h2_code_free(&block); cache = 0; cache_size = 0;
    h1_diag("JIT_FREE_END");
}
int h1_jit_ready(void) { return cache != 0; }
void h1_jit_report(void)
{
    extern int dynarec_enable;
    h1_diag("JIT_STATE enabled=%d cache=%p bytes=%u", dynarec_enable, cache, cache_size);
}
void h1_jit_cache_sync(void *start, void *end)
{
    if (start >= end) return;
    size_t bytes = (uintptr_t)end - (uintptr_t)start;
    if (!h2_code_sync(&block, (uintptr_t)start - (uintptr_t)cache, bytes)) {
        ++sync_calls;
        sync_bytes += bytes;
    }
}
