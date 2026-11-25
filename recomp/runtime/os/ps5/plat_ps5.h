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

#ifdef __cplusplus
extern "C" {
#endif
// gettid de Linux : l'identifiant du fil, que FreeBSD donne par pthread_getthreadid_np (comme Longshot, hos_ps5_tid).
static inline int gettid(void) { return pthread_getthreadid_np(); }
#ifdef __cplusplus
}
#endif
