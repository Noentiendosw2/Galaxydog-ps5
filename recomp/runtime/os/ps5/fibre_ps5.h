// Portage PS5 : les fibres (nn::os, hle_os.cpp) sans getcontext/makecontext/swapcontext.
//
// Sur la console, ces appels corrompent le tas : leurs enregistrements de contexte ne sont pas ce que le ucontext_t du
// SDK contient (48 octets de plus avant les registres ; état FPU plus grand). La sonde de Grapnel est tombée en libérant
// sa première fibre ucontext (PS5_Grapnel docs/ps5-port.md, T13) ; Grapnel et Longshot ont pris un changement de contexte
// à eux. Celui-ci est celui de Grapnel (host/posix/ps5_fiber.c, GPL-3.0) : il garde sur l'ancienne pile ce que l'ABI
// System V fait garder à l'appelé (rbx, rbp, r12-r15, la pile, MXCSR, le mot de contrôle x87) et charge ceux de la
// nouvelle ; rien d'autre n'est écrit nulle part.
//
// Mêmes appels que les fibres de Windows et que la version Linux de plat_linux.h (qui inclut ce fichier à la place de la
// sienne sur la console) : une fibre a sa propre pile hôte (mmap MAP_STACK, mémoire directe adossée à mesure :
// os/ps5/memoire_ps5.cpp) ; une fonction de fibre qui revient termine le fil (plat_fin_fil).
#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <sys/mman.h>

extern "C" void sfx_ps5_fibre_bascule(void** sauve_rsp, void* vers_rsp);   // (ps5/fibre_ps5.cpp)
extern "C" void* sfx_ps5_fibre_preparer(void* pile, size_t taille, void (*entree)(void*), void* arg);

#define FIBER_FLAG_FLOAT_SWITCH 0x1
#define WINAPI
struct PlatFibre {
    void* rsp = nullptr;   // pile sauvée par sfx_ps5_fibre_bascule (fibre qui ne tourne pas)
    void* pile = nullptr;
    size_t taille = 0;
    void (*fn)(void*) = nullptr;
    void* arg = nullptr;
};
inline thread_local PlatFibre* t_plat_fibre = nullptr;
// Fin d'un fil depuis n'importe quelle profondeur (comme la version Linux de plat_linux.h)
inline thread_local jmp_buf* t_plat_sortie = nullptr;
[[noreturn]] inline void plat_fin_fil() {
    if (t_plat_sortie) longjmp(*t_plat_sortie, 1);
    pthread_exit(nullptr);
}
inline void plat_fibre_depart(void* p) {
    PlatFibre* f = (PlatFibre*)p;
    f->fn(f->arg);
    plat_fin_fil();   // (Windows : une fonction de fibre qui revient termine le fil)
}
inline bool IsThreadAFiber() { return t_plat_fibre != nullptr; }
inline void* GetCurrentFiber() { return t_plat_fibre; }
inline void* ConvertThreadToFiberEx(void*, unsigned) {
    if (!t_plat_fibre) t_plat_fibre = new PlatFibre;   // (le fil tel qu'il est : sa pile reste la sienne)
    return t_plat_fibre;
}
inline void* CreateFiberEx(size_t, size_t reserve, unsigned, void (*fn)(void*), void* arg) {
    auto* f = new PlatFibre;
    f->taille = (reserve + 0xffff) & ~(size_t)0xffff;
    f->pile = mmap(nullptr, f->taille, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_STACK, -1, 0);
    if (f->pile == MAP_FAILED) {
        delete f;
        return nullptr;
    }
    f->fn = fn;
    f->arg = arg;
    f->rsp = sfx_ps5_fibre_preparer(f->pile, f->taille, plat_fibre_depart, f);
    return f;
}
inline void SwitchToFiber(void* cible) {
    PlatFibre* de = t_plat_fibre;
    PlatFibre* vers = (PlatFibre*)cible;
    if (!de || de == vers) return;
    t_plat_fibre = vers;
    sfx_ps5_fibre_bascule(&de->rsp, vers->rsp);
}
inline void DeleteFiber(void* p) {
    PlatFibre* f = (PlatFibre*)p;
    if (!f) return;
    if (f->pile) munmap(f->pile, f->taille);
    delete f;
}
