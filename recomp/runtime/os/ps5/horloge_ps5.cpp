// Portage PS5 (StarFox PS5) : l'horloge du jeu sur le compteur du processeur (TSC).
//
// Sur la console, clock_gettime est un appel système : 935 ns la lecture (deuxième essai), contre ~20 ns sur un PC.
// host_ns (runtime.cpp) donne le temps du jeu : chaque lecture de CNTVCT/CNTPCT du code traduit (rt_cntvct) et le
// GetSystemTick du SDK ; Grapnel (Zelda, PS5) en compte ~1 200 par image dans les scènes chargées. Ici elles lisent le
// TSC (rdtsc, ~10 ns), à la cadence mesurée contre CLOCK_MONOTONIC : comme refs/PS5_Grapnel/host/posix/tsc_clock.h
// (porté de Mihawk, heydemoura/PS5_Longshot), ce fichier en suit la méthode.
//   - Jusqu'à la mesure, host_ns lit CLOCK_MONOTONIC comme avant.
//   - La cadence est mesurée entre une paire prise au démarrage (constructeur) et une autre prise au moins 250 ms plus
//     tard, à la première lecture d'après : chaque paire est une lecture de CLOCK_MONOTONIC entre deux du TSC, la plus
//     serrée de 8. L'horloge part de la seconde paire : pas de saut au passage.
//   - Ce qui attend sur une échéance (futex, conditions, RADV, std::chrono) garde CLOCK_MONOTONIC : seul le temps du
//     jeu passe au TSC. SFX_PS5_TSC=0 garde l'ancienne lecture.
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <mutex>

extern "C" int sceKernelDebugOutText(int channel, const char* text);

namespace {
struct Paire {
    uint64_t avant = 0, apres = 0;
    int64_t ns = 0;
};
int64_t monotone() {
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}
Paire paire() {   // la plus serrée de 8 (une lecture interrompue dans son appel système ne dit pas quand elle a eu lieu)
    Paire p;
    for (int i = 0; i < 8; i++) {
        const uint64_t a = __builtin_ia32_rdtsc();
        const int64_t n = monotone();
        const uint64_t b = __builtin_ia32_rdtsc();
        if (i == 0 || b - a < p.apres - p.avant) p.avant = a, p.apres = b, p.ns = n;
    }
    return p;
}

Paire g_debut;
std::atomic<int> g_etat{0};   // 0 : CLOCK_MONOTONIC ; 1 : TSC ; -1 : TSC refusé (CLOCK_MONOTONIC pour de bon)
int64_t g_ns0 = 0;
uint64_t g_tsc0 = 0, g_mult = 0;   // ns = g_ns0 + (tsc - g_tsc0) * g_mult / 2^32
std::mutex g_mx;

__attribute__((constructor(103))) void horloge_debut() {
    const char* e = getenv("SFX_PS5_TSC");   // (starfox_env.txt est lu au constructeur 102)
    if (e && *e == '0') {
        g_etat = -1;
        return;
    }
    g_debut = paire();
}

void mesurer() {   // g_mx tenu
    const Paire b = paire();
    const uint64_t ma = g_debut.avant + (g_debut.apres - g_debut.avant) / 2, mb = b.avant + (b.apres - b.avant) / 2;
    const int64_t dns = b.ns - g_debut.ns;
    char ligne[200];
    if (dns <= 0 || mb <= ma) {
        g_etat = -1;
        snprintf(ligne, sizeof ligne, "[horloge] TSC non mesurable : CLOCK_MONOTONIC (appel système) reste l'horloge du jeu\n");
        sceKernelDebugOutText(0, ligne);
        return;
    }
    const double hz = (double)(mb - ma) * 1e9 / (double)dns;
    if (hz < 1e8 || hz > 1e10) {
        g_etat = -1;
        snprintf(ligne, sizeof ligne, "[horloge] cadence du TSC improbable (%.0f Hz) : CLOCK_MONOTONIC reste l'horloge du jeu\n", hz);
        sceKernelDebugOutText(0, ligne);
        return;
    }
    const double ppm = ((double)(g_debut.apres - g_debut.avant) + (double)(b.apres - b.avant)) / 2.0 / (double)(mb - ma) * 1e6;
    const Paire s = paire();
    g_ns0 = s.ns, g_tsc0 = s.avant;
    g_mult = (uint64_t)(((unsigned __int128)1000000000u << 32) / (uint64_t)(hz + 0.5));
    g_etat.store(1, std::memory_order_release);
    snprintf(ligne, sizeof ligne, "[horloge] temps du jeu sur le TSC : %.6f GHz, mesuré sur %.0f ms (à %.2f ppm)\n", hz / 1e9,
             dns / 1e6, ppm);
    sceKernelDebugOutText(0, ligne);
}
}  // namespace

// ns de CLOCK_MONOTONIC (l'origine de la console), lus sur le TSC une fois sa cadence mesurée
extern "C" int64_t sfx_ps5_ns() {
    const int etat = g_etat.load(std::memory_order_acquire);
    if (etat == 1) {
        const int64_t d = (int64_t)(__builtin_ia32_rdtsc() - g_tsc0);   // (le TSC d'un autre cœur, un peu derrière)
        return g_ns0 + (int64_t)(((unsigned __int128)(uint64_t)(d > 0 ? d : 0) * g_mult) >> 32);
    }
    const int64_t n = monotone();
    if (etat == 0 && n - g_debut.ns >= 250000000LL) {
        std::lock_guard<std::mutex> lk(g_mx);
        if (g_etat.load() == 0) mesurer();
    }
    return n;
}
