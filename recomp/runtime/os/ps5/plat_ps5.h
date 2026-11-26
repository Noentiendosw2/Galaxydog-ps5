// Portage PS5 (StarFox PS5) : ce que la console n'a pas de Linux, pour la branche « non Windows » du runtime
// (plat_linux.h et les #else de chaque fichier). Inclus en tête de chaque unité par la construction PS5
// (-include os/ps5/plat_ps5.h) ; jamais sous Windows ni sous Linux.
//
// La console est un FreeBSD sans /proc, sans futex Linux et sans <malloc.h> : les en-têtes de remplacement sont dans
// os/ps5/include (malloc.h, sys/sysinfo.h), placé devant ceux du SDK par -I. Ce fichier ne contient que les petites
// différences de noms ; la mémoire, les piles, les fibres, l'affichage, le son et les manettes ont leur propre code PS5
// (étapes 2 et 3 de PLAN_FASE3.md).
#pragma once
#ifndef __PROSPERO__
#error "plat_ps5.h : construction PS5 seulement"
#endif

#include <errno.h>
#include <pthread.h>
#include <pthread_np.h>   // pthread_getthreadid_np
#include <sys/mman.h>

// MAP_NORESERVE n'existe pas sous FreeBSD : une plage réservée n'y prend de mémoire qu'au premier accès de toute façon.
// (Sur la console, la zone du jeu n'utilise pas mmap : mémoire directe, étape 3.)
#ifndef MAP_NORESERVE
#define MAP_NORESERVE 0
#endif
// Linux : « à cette adresse, sans écraser ce qui y est » ; FreeBSD : MAP_FIXED | MAP_EXCL (refusé si la plage est prise).
#ifndef MAP_FIXED_NOREPLACE
#define MAP_FIXED_NOREPLACE (MAP_FIXED | MAP_EXCL)
#endif

// dlopen et dlsym : rien à charger sur la console (pas de bibliothèque partagée à nous). Ils répondent depuis une table
// (os/ps5/sdl_ps5.cpp) : « libvulkan.so.1 » est RADV, lié dans l'exécutable, et les fonctions de manette de SDL que
// input.cpp cherche par leur nom sont celles de la mini-SDL. Les macros précèdent <dlfcn.h>, qui déclare alors ces noms.
#define dlopen sfx_ps5_dlopen
#define dlsym sfx_ps5_dlsym
#define dlclose sfx_ps5_dlclose
#define dlerror sfx_ps5_dlerror

// mmap, mprotect, munmap : les piles (MAP_STACK : fils de kernel.cpp, fibres de plat_linux.h) vont en mémoire directe,
// adossées à mesure qu'elles servent (os/ps5/memoire_ps5.cpp) ; le reste va à la console tel quel.
#ifdef __cplusplus
extern "C" {
#endif
void* sfx_ps5_mmap(void* adresse, size_t n, int prot, int flags, int fd, off_t off);
int sfx_ps5_mprotect(void* adresse, size_t n, int prot);
int sfx_ps5_munmap(void* adresse, size_t n);
#ifdef __cplusplus
}
#endif
#define mmap sfx_ps5_mmap
#define mprotect sfx_ps5_mprotect
#define munmap sfx_ps5_munmap

// readlink("/proc/self/exe") et _exit (os/ps5/demarrage_ps5.cpp) : la console n'a pas /proc, et un titre se ferme par le
// shell (sceSystemServiceLoadExec("exit")), pas par _exit, que la console signale comme un plantage.
#include <unistd.h>
#ifdef __cplusplus
extern "C" {
#endif
ssize_t sfx_ps5_readlink(const char* chemin, char* buf, size_t taille);
__attribute__((noreturn)) void sfx_ps5_exit(int code);
#ifdef __cplusplus
}
#endif
#define readlink sfx_ps5_readlink
#define _exit sfx_ps5_exit

// setpriority (SetThreadPriority de plat_linux.h, sur l'identifiant du fil) : sous FreeBSD, PRIO_PROCESS désigne le
// processus entier (Grapnel : « setpriority would take the process »). Sur la console, la priorité d'un fil n'est pas
// changée : sans effet, réussi.
#include <sys/resource.h>
#define setpriority(qui, id, prio) ((void)(qui), (void)(id), (void)(prio), 0)

#ifdef __cplusplus
extern "C" {
#endif
// gettid de Linux : l'identifiant du fil, que FreeBSD donne par pthread_getthreadid_np (comme Longshot, hos_ps5_tid).
static inline int gettid(void) { return pthread_getthreadid_np(); }

// pthread_tryjoin_np de Linux (kernel.cpp : le fil principal du jeu est-il fini ?) : la console n'a que
// pthread_timedjoin_np, à échéance absolue ; une échéance déjà passée (l'origine des temps) n'attend pas.
static inline int pthread_tryjoin_np(pthread_t fil, void** retour) {
    const struct timespec passe = {0, 0};
    const int r = pthread_timedjoin_np(fil, retour, &passe);
    return r == ETIMEDOUT ? EBUSY : r;
}
#ifdef __cplusplus
}
#endif
