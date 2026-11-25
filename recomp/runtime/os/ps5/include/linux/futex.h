// Portage PS5 : <linux/futex.h>. kernel.cpp attend et réveille les fils du jeu par syscall(SYS_futex, …) (ses deux
// seuls appels à syscall). La console n'a pas de futex Linux : FreeBSD fait la même chose avec _umtx_op, comme
// Longshot sur PS5 (host/ps5/win32_ps5.c hos_ps5_futex). Ici, syscall(SYS_futex, …) est redirigé vers sfx_ps5_futex ;
// tout autre numéro d'appel garde le syscall de la console.
#pragma once
#include <stdint.h>
#include <sys/types.h>
#include <sys/umtx.h>
#include <time.h>
#include <unistd.h>

#define FUTEX_WAIT_PRIVATE 128
#define FUTEX_WAKE_PRIVATE 129
#define SYS_futex (-202)   // (aucun numéro réel : seul sfx_ps5_futex le reconnaît)

static inline long sfx_ps5_futex(volatile uint32_t* mot, int op, uint32_t valeur, const struct timespec* relatif,
                                 const void* = nullptr, int = 0) {
    if (op == FUTEX_WAKE_PRIVATE) return _umtx_op((void*)mot, UMTX_OP_WAKE_PRIVATE, valeur, nullptr, nullptr);
    // un timespec dans uaddr2 avec sa taille dans uaddr : délai relatif (ETIMEDOUT à l'échéance, comme Linux)
    struct timespec t = relatif ? *relatif : (struct timespec){0, 0};
    return _umtx_op((void*)mot, UMTX_OP_WAIT_UINT_PRIVATE, valeur, relatif ? (void*)(uintptr_t)sizeof t : nullptr,
                    relatif ? &t : nullptr);
}

#define syscall(n, ...) ((n) == SYS_futex ? sfx_ps5_futex(__VA_ARGS__) : (long)syscall((n), __VA_ARGS__))
