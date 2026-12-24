#define _GNU_SOURCE
#include <dlfcn.h>
#include <stddef.h>
#include <stdlib.h>

void *malloc(size_t sz) {
    static void *(*real_malloc)(size_t) = NULL;
    if (!real_malloc)
        real_malloc = dlsym(RTLD_NEXT, "malloc");
    /* Controlled fault injection: simulate OOM specifically on malloc(sizeof(int))
     * after the slave receives HC_OPEN (triggered via env var FAIL_MALLOC4=1). */
    if (sz == sizeof(int) && getenv("FAIL_MALLOC4"))
        return NULL;
    return real_malloc(sz);
}
