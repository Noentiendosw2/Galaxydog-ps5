// Portage PS5 : <sys/sysinfo.h> de Linux, que le runtime lit pour la mémoire totale (journal, host_main.cpp ; budget
// d'images, vk_render.cpp). Sur la console, toute la mémoire d'un titre est de la « mémoire directe » : totalram est sa
// taille, freeram ce qui n'en est pas encore alloué (même parcours que Longshot, host/ps5/win32_ps5.c direct_room_now).
#pragma once
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif
size_t sceKernelGetDirectMemorySize(void);
int sceKernelDirectMemoryQuery(int64_t offset, int flags, void* info, size_t size);

struct sysinfo {
    long uptime;
    unsigned long loads[3];
    unsigned long totalram, freeram, sharedram, bufferram, totalswap, freeswap;
    unsigned short procs;
    unsigned long totalhigh, freehigh;
    unsigned int mem_unit;
};

static inline int sysinfo(struct sysinfo* si) {
    struct { int64_t start, end; int type; } q;
    const int64_t total = (int64_t)sceKernelGetDirectMemorySize();
    int64_t off = 0, pris = 0;
    while (off < total && sceKernelDirectMemoryQuery(off, 1, &q, sizeof q) == 0 && q.end > q.start) {
        pris += q.end - q.start;
        off = q.end;
    }
    *si = (struct sysinfo){0};
    si->totalram = (unsigned long)total;
    si->freeram = (unsigned long)(total - pris);
    si->mem_unit = 1;
    return 0;
}
#ifdef __cplusplus
}
#endif
