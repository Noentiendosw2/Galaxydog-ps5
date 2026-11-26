// Portage PS5 : le changement de contexte des fibres (ps5/fibre_ps5.h). Repris de Grapnel (PS5_Grapnel
// host/posix/ps5_fiber.c, GPL-3.0-or-later, Copyright (C) 2026 morpheus302 and the Grapnel contributors), essayé sur la
// console par sa sonde de plateforme.
#include <cstddef>
#include <cstdint>
#include <cstring>

__asm__(".text\n"
        ".globl sfx_ps5_fibre_bascule\n"
        ".type sfx_ps5_fibre_bascule,@function\n"
        "sfx_ps5_fibre_bascule:\n"   // (void** sauve_rsp: %rdi, void* vers_rsp: %rsi)
        "    pushq %rbp\n"
        "    pushq %rbx\n"
        "    pushq %r12\n"
        "    pushq %r13\n"
        "    pushq %r14\n"
        "    pushq %r15\n"
        "    subq $8, %rsp\n"
        "    stmxcsr (%rsp)\n"
        "    fnstcw 4(%rsp)\n"
        "    movq %rsp, (%rdi)\n"
        "    movq %rsi, %rsp\n"
        "    ldmxcsr (%rsp)\n"
        "    fldcw 4(%rsp)\n"
        "    addq $8, %rsp\n"
        "    popq %r15\n"
        "    popq %r14\n"
        "    popq %r13\n"
        "    popq %r12\n"
        "    popq %rbx\n"
        "    popq %rbp\n"
        "    ret\n"
        ".size sfx_ps5_fibre_bascule, .-sfx_ps5_fibre_bascule\n"
        ".type sfx_ps5_fibre_tremplin,@function\n"
        "sfx_ps5_fibre_tremplin:\n"   // (premier passage d'une fibre : l'entrée dans r12, son argument dans r13)
        "    movq %r13, %rdi\n"
        "    callq *%r12\n"
        "    ud2\n"
        ".size sfx_ps5_fibre_tremplin, .-sfx_ps5_fibre_tremplin\n");

extern "C" char sfx_ps5_fibre_tremplin[];

// La pile neuve telle que sfx_ps5_fibre_bascule en laisse une : depuis son sommet S aligné sur 16, le tremplin en S-24
// (la pile est alignée sur 16 pour son appel après le ret) ; rbp, rbx, r12 (entrée), r13 (argument), r14, r15 dessous ;
// puis MXCSR et le mot de contrôle x87, ceux du créateur (sans drapeaux d'exception collants).
extern "C" void* sfx_ps5_fibre_preparer(void* pile, size_t taille, void (*entree)(void*), void* arg) {
    uint64_t* const sommet = (uint64_t*)(((uintptr_t)pile + taille) & ~(uintptr_t)15);
    uint64_t* const sp = sommet - 10;
    memset(sp, 0, 10 * sizeof *sp);   // (premier accès à la pile : la faute l'adosse, memoire_ps5.cpp)
    unsigned m = 0;
    unsigned short cw = 0;
    __asm__ volatile("stmxcsr %0\n\tfnstcw %1" : "=m"(m), "=m"(cw));
    m &= ~0x3fu;
    memcpy(sp, &m, 4);
    memcpy((char*)sp + 4, &cw, 2);
    sp[1] = 0, sp[2] = 0;                              // r15, r14
    sp[3] = (uint64_t)(uintptr_t)arg;                  // r13
    sp[4] = (uint64_t)(uintptr_t)entree;               // r12
    sp[5] = 0, sp[6] = 0;                              // rbx, rbp
    sp[7] = (uint64_t)(uintptr_t)sfx_ps5_fibre_tremplin;   // l'adresse de retour, en S-24
    return sp;
}
