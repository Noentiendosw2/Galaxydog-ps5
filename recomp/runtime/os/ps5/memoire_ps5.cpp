// Portage PS5 (StarFox PS5) : la mémoire du jeu et les piles des fils, en mémoire directe.
//
// Sous Linux, memory.cpp réserve la zone du jeu par mmap et « engage » par mprotect : le noyau ne donne la RAM d'une
// page qu'à son premier accès. La console n'a pas cela pour un titre : sa mémoire « flexible » (mmap anonyme) est petite
// et partagée avec les payloads ; les gigaoctets sont de la mémoire directe, prise et projetée à la main. D'où, comme
// Longshot sur PS5 (host/ps5/win32_ps5.c, que ce fichier suit) :
//   - la zone du jeu est réservée (ps5_vrange_reserve_at, par morceaux de 16 Go, le plus que la console accorde) ;
//   - elle est adossée par unités de 64 Ko de mémoire directe, projetées lecture/écriture pour le processeur ET le GPU
//     (le rendu importe les pools du jeu, VK_EXT_external_memory_host : sans les bits GPU, le GPU fauterait dessus) ;
//   - une plage engagée « à la demande » (mem_commit_lazy : le tas, MapPhysicalMemory, 10,4 Go réservés au démarrage
//     dont une partie seulement servira) n'est adossée qu'au premier accès, par la faute qu'il cause (SIGSEGV, page
//     absente) ; tout autre engagement l'est tout de suite ;
//   - ce que le noyau ou le GPU écrivent sans passer par le processeur (lecture de fichier, IPC, import Vulkan) est
//     adossé d'avance : mem_ensure, que la version Windows appelle déjà à ces endroits ;
//   - les unités rendues retournent dans un réservoir, repris par les engagements suivants ;
//   - la mémoire directe est prise par blocs d'au moins 64 Mo, plus petits quand elle est morcelée (Longshot :
//     « 842 Mo libres en 203 morceaux » dans la ville du château).
// Les piles des fils (256 Mo réservés chacun, kernel.cpp) et des fibres (64 Mo, plat_linux.h) passent par mmap avec
// MAP_STACK : plat_ps5.h redirige mmap/mprotect/munmap ici, et ces piles sont réservées puis adossées à mesure qu'elles
// descendent, sur la même faute. Chaque fil a une pile de secours (fil_debut) pour traiter cette faute.
#include "memoire_ps5.h"

#include <algorithm>
#include <atomic>
#include <cerrno>
#include <csignal>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <pthread.h>
#include <sys/mman.h>
#include <vector>

#include <ps5platform/kernel.h>
#include <ps5platform/shm.h>

// (plat_ps5.h redirige ces noms ici ; dans ce fichier, ce sont ceux de la console)
#undef mmap
#undef mprotect
#undef munmap

extern "C" int sceKernelDebugOutText(int channel, const char* text);
extern "C" int sceKernelUsleep(unsigned microseconds);
extern "C" int32_t sceKernelAvailableDirectMemorySize(int64_t start, int64_t end, size_t alignment, int64_t* found,
                                                      size_t* size);

namespace hos {
namespace ps5mem {
namespace {

constexpr uint64_t UNITE = 0x10000;                    // 64 Ko : la granularité d'allocation de Windows et de Longshot
constexpr uint64_t MORCEAU = 16ull << 30;              // réservation par 16 Go
constexpr uint64_t BLOC = 64ull << 20;                 // plus petit bloc de mémoire directe pris d'un coup
constexpr int GPU_RW = PS5_KERNEL_PROT_GPU_READ | PS5_KERNEL_PROT_GPU_WRITE;
constexpr int PROT_JEU = PS5_KERNEL_PROT_CPU_READ | PS5_KERNEL_PROT_CPU_WRITE | GPU_RW;
constexpr int TYPE_DIRECT = 12;                        // écriture différée, cohérent CPU/GPU : le type de RADV et de Longshot

// journal immédiat (le journal du runtime passe par un tube et un fil, qu'une faute peut devancer)
void klog(const char* fmt, ...) {
    char l[320];
    va_list a;
    va_start(a, fmt);
    int n = vsnprintf(l, sizeof l - 2, fmt, a);
    va_end(a);
    if (n < 0) return;
    if (n > (int)sizeof l - 2) n = (int)sizeof l - 2;
    l[n] = '\n', l[n + 1] = 0;
    sceKernelDebugOutText(0, l);
}

std::mutex g_mx;   // tout l'état ci-dessous (pas un verrou de lecture : le gestionnaire de signaux le prend aussi)

// ---------------------------------------------------------------- mémoire directe : blocs et réservoir
int64_t g_bloc_suivant = 0, g_bloc_fin = 0;   // partie du bloc courant pas encore projetée
std::vector<int64_t>* g_reservoir;            // unités rendues (adresses physiques), reprises d'abord
std::atomic<uint64_t> g_octets_jeu{0}, g_octets_piles{0};

// n octets contigus de mémoire directe ; *pris en dit combien (moins que n en fin de bloc) ; -1 s'il n'y en a plus
int64_t prendre(uint64_t n, uint64_t* pris) {
    if (g_reservoir && !g_reservoir->empty()) {
        *pris = UNITE;
        const int64_t p = g_reservoir->back();
        g_reservoir->pop_back();
        return p;
    }
    if (g_bloc_suivant >= g_bloc_fin) {
        uint64_t taille = n > BLOC ? (n + BLOC - 1) & ~(BLOC - 1) : BLOC;
        if (taille > (1ull << 30)) taille = 1ull << 30;
        int64_t ou = 0;
        while (sceKernelAllocateDirectMemory(0, sceKernelGetDirectMemorySize(), taille, UNITE, TYPE_DIRECT, &ou)) {
            if (taille <= UNITE) return -1;
            taille = (taille / 2 + UNITE - 1) & ~(UNITE - 1);   // morcelée : plus petit
        }
        g_bloc_suivant = ou, g_bloc_fin = ou + (int64_t)taille;
    }
    const uint64_t reste = (uint64_t)(g_bloc_fin - g_bloc_suivant);
    *pris = n < reste ? n : reste;
    const int64_t p = g_bloc_suivant;
    g_bloc_suivant += (int64_t)*pris;
    return p;
}

// Fenêtre de mise à zéro : 1 Go d'adresses à nous, [224, 225) Go, juste au-dessus de l'arène des piles. La console rend
// la mémoire directe telle qu'on l'a laissée ; elle est remise à zéro ici AVANT d'être projetée chez le jeu. Remise à
// zéro après coup, à sa place (jusqu'au 7e essai), elle effaçait ce qu'un autre fil venait d'y écrire : dès la
// projection, l'unité est accessible sans faute, et un fil de chargement qui écrivait là perdait ses données (2026-11-25,
// septième essai : un objet du tutoriel relu à zéro, pointeur nul dans f_110f7e9560, 3 s après le début du jeu).
constexpr uint64_t ZERO_FEN = 0x3800000000ull, ZERO_TAILLE = 1ull << 30;
int g_zero_fen = 0;   // 0 pas encore essayée, 1 réservée, -1 refusée (remise à zéro sur place, comme avant)

bool remettre_a_zero(int64_t p, uint64_t n) {   // g_mx tenu
    if (!g_zero_fen) {
        void* ou = (void*)ZERO_FEN;
        g_zero_fen = sceKernelReserveVirtualRange(&ou, ZERO_TAILLE, PS5_KERNEL_MAP_FIXED, UNITE) == 0 &&
                             ou == (void*)ZERO_FEN
                         ? 1
                         : -1;
        klog(g_zero_fen > 0 ? "[ps5mem] fenêtre de mise à zéro réservée : %#llx" :
                              "[ps5mem] fenêtre de mise à zéro %#llx refusée : remise à zéro sur place",
             (unsigned long long)ZERO_FEN);
    }
    if (g_zero_fen < 0) return false;
    for (uint64_t fait = 0; fait < n;) {
        const uint64_t t = std::min(n - fait, ZERO_TAILLE);
        void* ou = (void*)ZERO_FEN;
        sceKernelMunmap(ou, t);
        const bool ok = sceKernelMapDirectMemory(&ou, t, PS5_KERNEL_PROT_CPU_READ | PS5_KERNEL_PROT_CPU_WRITE,
                                                 PS5_KERNEL_MAP_FIXED, p + (int64_t)fait, UNITE) == 0 &&
                        ou == (void*)ZERO_FEN;
        if (ok) memset(ou, 0, t);
        sceKernelMunmap((void*)ZERO_FEN, t);
        ou = (void*)ZERO_FEN;
        if (sceKernelReserveVirtualRange(&ou, t, PS5_KERNEL_MAP_FIXED, UNITE) != 0 || ou != (void*)ZERO_FEN) {
            klog("[ps5mem] fenêtre de mise à zéro perdue : remise à zéro sur place");
            g_zero_fen = -1;
        }
        if (!ok) return false;
        fait += t;
    }
    return true;
}

// Projette de la mémoire directe remise à zéro sur [a, a + n) (réservé, aligné sur l'unité) ; faux s'il n'y en a plus
bool adosser(uint64_t a, uint64_t n, int64_t* phys_par_unite) {
    for (uint64_t fait = 0; fait < n;) {
        uint64_t pris = 0;
        const int64_t p = prendre(n - fait, &pris);
        if (p < 0) return false;
        const bool propre = remettre_a_zero(p, pris);
        void* ou = (void*)(a + fait);
        const int r = sceKernelMapDirectMemory(&ou, pris, PROT_JEU, PS5_KERNEL_MAP_FIXED, p, UNITE);
        if (r || ou != (void*)(a + fait)) {
            klog("[ps5mem] projection de %#llx+%#llx refusée (%#x)", (unsigned long long)(a + fait),
                 (unsigned long long)pris, (unsigned)r);
            return false;
        }
        if (!propre) memset((void*)(a + fait), 0, pris);   // (sans la fenêtre : sur place, avec le risque ci-dessus)
        for (uint64_t k = 0; k < pris / UNITE; k++) phys_par_unite[(fait / UNITE) + k] = p + (int64_t)(k * UNITE);
        fait += pris;
    }
    return true;
}

// Défait la projection de [a, a + n) (unités adossées) et la réserve à nouveau ; leur mémoire va au réservoir
void desadosser(uint64_t a, uint64_t n, const int64_t* phys_par_unite) {
    void* ou = (void*)a;
    if (sceKernelMunmap(ou, n) != 0 || sceKernelReserveVirtualRange(&ou, n, PS5_KERNEL_MAP_FIXED, UNITE) != 0 ||
        ou != (void*)a) {
        klog("[ps5mem] %#llx+%#llx n'a pas pu être réservé à nouveau", (unsigned long long)a, (unsigned long long)n);
        return;   // (mémoire perdue pour le jeu ; ces unités seront adossées à neuf si on y touche)
    }
    if (!g_reservoir) g_reservoir = new std::vector<int64_t>();
    for (uint64_t k = 0; k < n / UNITE; k++) g_reservoir->push_back(phys_par_unite[k]);
}

// ---------------------------------------------------------------- la zone du jeu
enum : uint8_t { LIBRE = 0, A_LA_DEMANDE = 1, ADOSSEE = 2 };
uint64_t g_debut = 0, g_fin = 0;
uint8_t* g_etat = nullptr;     // une case par unité (sur le tas : .bss limité à 176 Mo)
int64_t* g_phys = nullptr;     // mémoire directe d'une unité adossée

bool dans_zone(uint64_t a, uint64_t b) { return g_etat && a >= g_debut && b <= g_fin && a < b; }
uint64_t unite(uint64_t a) { return (a - g_debut) / UNITE; }

// Adosse les unités [u, v) qui ne le sont pas, par suites ; attend un peu quand la mémoire manque (le jeu en rend en
// chargeant la zone suivante : Longshot). g_mx tenu.
bool adosser_unites(uint64_t u, uint64_t v, std::unique_lock<std::mutex>& lk) {
    for (int essai = 0;; essai++) {
        bool ok = true;
        for (uint64_t k = u; k < v && ok;) {
            if (g_etat[k] == ADOSSEE) {
                k++;
                continue;
            }
            uint64_t fin = k;
            while (fin < v && g_etat[fin] != ADOSSEE) fin++;
            ok = adosser(g_debut + k * UNITE, (fin - k) * UNITE, g_phys + k);
            if (ok) {
                for (uint64_t j = k; j < fin; j++) __atomic_store_n(&g_etat[j], ADOSSEE, __ATOMIC_RELEASE);
                g_octets_jeu += (fin - k) * UNITE;
            }
            k = fin;
        }
        if (ok) {
            if (essai) klog("[ps5mem] mémoire trouvée après %d ms", essai * 20);
            return true;
        }
        if (!essai || essai == 500)
            klog("[ps5mem] plus de mémoire directe (%llu Mo pour le jeu, %llu Mo de piles)%s",
                 (unsigned long long)(g_octets_jeu >> 20), (unsigned long long)(g_octets_piles >> 20),
                 essai ? "" : " : attente");
        if (essai == 500) return false;   // 10 s
        lk.unlock();
        sceKernelUsleep(20000);
        lk.lock();
    }
}

// ---------------------------------------------------------------- piles (mmap MAP_STACK)
struct Pile {
    uint64_t base = 0, taille = 0, garde = 0;   // [base, base + garde) : page de garde, jamais adossée
    uint8_t* etat = nullptr;                     // ADOSSEE ou LIBRE par unité
    int64_t* phys = nullptr;
};
constexpr int MAX_PILES = 1024;
Pile g_piles[MAX_PILES];

// Arène des piles : 64 Go d'adresses à nous, [160, 224) Go, hors de la zone du jeu [64, 128), du tas de la plateforme
// [128, 144), de RADV [256, 512) et des bibliothèques du système (vers 32 Go). Laissée au choix de la console
// (ps5_vrange_reserve sans adresse), une pile finissait, au-delà de ~60 fils et fibres, au milieu des modules du
// système (0x8_0000_0000…) où la mémoire directe ne se projette pas (0x80020016) : CreateFiberEx échouait (2026-11-25,
// quatrième essai, en passant la cinématique). Les places rendues sont reprises par taille.
constexpr uint64_t ARENE = 0x2800000000ull, ARENE_TAILLE = 0x1000000000ull;
bool g_arene = false, g_arene_essayee = false;
uint64_t g_arene_suite = ARENE;
std::vector<std::pair<uint64_t, uint64_t>>* g_arene_libres;   // (taille, base) des places rendues

uint64_t arene_prendre(uint64_t taille) {   // g_mx tenu ; 0 si l'arène n'a plus de place
    if (!g_arene_essayee) {
        g_arene_essayee = true;
        g_arene = true;
        for (uint64_t a = ARENE; a < ARENE + ARENE_TAILLE; a += MORCEAU)
            if (ps5_vrange_reserve_at((void*)a, MORCEAU) != 0) {
                klog("[ps5mem] arène des piles : %#llx non réservé ; piles placées par la console",
                     (unsigned long long)a);
                for (uint64_t b = ARENE; b < a; b += MORCEAU) ps5_vrange_release((void*)b, MORCEAU);
                g_arene = false;
                break;
            }
        if (g_arene) klog("[ps5mem] arène des piles réservée : %#llx..%#llx", (unsigned long long)ARENE,
                          (unsigned long long)(ARENE + ARENE_TAILLE));
        g_arene_libres = new std::vector<std::pair<uint64_t, uint64_t>>();
    }
    if (!g_arene) return 0;
    for (size_t i = 0; i < g_arene_libres->size(); i++)
        if ((*g_arene_libres)[i].first == taille) {
            const uint64_t b = (*g_arene_libres)[i].second;
            g_arene_libres->erase(g_arene_libres->begin() + (long)i);
            return b;
        }
    if (g_arene_suite + taille > ARENE + ARENE_TAILLE) return 0;
    const uint64_t b = g_arene_suite;
    g_arene_suite += taille;
    return b;
}
bool dans_arene(uint64_t a) { return g_arene && a >= ARENE && a < ARENE + ARENE_TAILLE; }

Pile* pile_de(uint64_t a) {
    for (Pile& p : g_piles)
        if (p.taille && a >= p.base && a < p.base + p.taille) return &p;
    return nullptr;
}

thread_local int t_fautes_repetees = 0;
thread_local uint64_t t_derniere_faute = 0;

}  // namespace

// ================================================================= zone du jeu
bool reserver(uint64_t debut, uint64_t fin) {
    std::lock_guard<std::mutex> l(g_mx);
    if (g_etat) return true;
    const uint64_t n = (fin - debut) / UNITE;
    g_etat = (uint8_t*)calloc(n, 1);
    g_phys = (int64_t*)calloc(n, sizeof(int64_t));
    if (!g_etat || !g_phys) return false;
    for (uint64_t a = debut; a < fin; a += MORCEAU) {
        const int r = ps5_vrange_reserve_at((void*)a, std::min(MORCEAU, fin - a));
        if (r) {
            klog("[ps5mem] zone du jeu : %#llx+16 Go non réservée (%#x)", (unsigned long long)a, (unsigned)r);
            for (uint64_t b = debut; b < a; b += MORCEAU) ps5_vrange_release((void*)b, std::min(MORCEAU, fin - b));
            free(g_etat), free(g_phys), g_etat = nullptr, g_phys = nullptr;
            return false;
        }
    }
    g_debut = debut, g_fin = fin;
    klog("[ps5mem] zone du jeu réservée : %#llx..%#llx ; mémoire directe %lld Mo", (unsigned long long)debut,
         (unsigned long long)fin, (long long)(sceKernelGetDirectMemorySize() >> 20));
    return true;
}

bool engager(uint64_t a, uint64_t b, bool a_la_demande) {
    if (!dans_zone(a, b)) return false;
    std::unique_lock<std::mutex> lk(g_mx);
    const uint64_t u = unite(a), v = unite(b + UNITE - 1);
    for (uint64_t k = u; k < v; k++)
        if (g_etat[k] == LIBRE) __atomic_store_n(&g_etat[k], A_LA_DEMANDE, __ATOMIC_RELEASE);
    return a_la_demande || adosser_unites(u, v, lk);
}

void rendre(uint64_t a, uint64_t b) {
    if (!dans_zone(a, b)) return;
    std::lock_guard<std::mutex> lk(g_mx);
    const uint64_t ua = (a + UNITE - 1) & ~(UNITE - 1), ub = b & ~(UNITE - 1);
    auto bord = [](uint64_t s, uint64_t e) {   // partie d'unité : relue à zéro si elle est adossée
        if (s < e && g_etat[unite(s)] == ADOSSEE) memset((void*)s, 0, e - s);
    };
    if (ua >= ub) {
        bord(a, b);
        return;
    }
    bord(a, ua);
    bord(ub, b);
    for (uint64_t k = unite(ua); k < unite(ub);) {
        if (g_etat[k] != ADOSSEE) {
            __atomic_store_n(&g_etat[k], LIBRE, __ATOMIC_RELEASE);
            k++;
            continue;
        }
        uint64_t fin = k;
        while (fin < unite(ub) && g_etat[fin] == ADOSSEE) fin++;
        for (uint64_t j = k; j < fin; j++) __atomic_store_n(&g_etat[j], LIBRE, __ATOMIC_RELEASE);
        desadosser(g_debut + k * UNITE, (fin - k) * UNITE, g_phys + k);
        g_octets_jeu -= (fin - k) * UNITE;
        k = fin;
    }
}

void effacer(uint64_t a, uint64_t b) {
    if (!dans_zone(a, b)) return;
    std::lock_guard<std::mutex> lk(g_mx);
    for (uint64_t s = a; s < b;) {
        const uint64_t e = std::min(b, (s & ~(UNITE - 1)) + UNITE);
        if (g_etat[unite(s)] == ADOSSEE) memset((void*)s, 0, e - s);
        s = e;
    }
}

bool assurer(uint64_t a, uint64_t n) {
    if (!n || !dans_zone(a, a + n)) return true;   // (hors zone : mémoire de l'hôte, déjà là)
    std::unique_lock<std::mutex> lk(g_mx);
    const uint64_t u = unite(a), v = unite(a + n + UNITE - 1);
    for (uint64_t k = u; k < v; k++)
        if (g_etat[k] == LIBRE) return false;   // jamais engagée : le jeu se trompe d'adresse, comme sous Windows
    return adosser_unites(u, v, lk);
}

bool faute(uint64_t addr) {
    // une faute qui revient sans fin à la même adresse (unité déjà adossée, mais l'accès refusé pour une autre raison)
    // n'est pas une croissance : elle va au rapport de plantage
    if (addr == t_derniere_faute) {
        if (++t_fautes_repetees > 64) return false;
    } else {
        t_derniere_faute = addr, t_fautes_repetees = 0;
    }
    if (dans_zone(addr, addr + 1)) {
        std::unique_lock<std::mutex> lk(g_mx);
        const uint64_t k = unite(addr);
        if (g_etat[k] == ADOSSEE) return true;   // un autre fil vient de l'adosser
        if (g_etat[k] != A_LA_DEMANDE) return false;
        return adosser_unites(k, k + 1, lk);
    }
    std::unique_lock<std::mutex> lk(g_mx);
    Pile* p = pile_de(addr);
    if (!p || addr < p->base + p->garde) return false;   // hors pile, ou page de garde : débordement
    const uint64_t k = (addr - p->base) / UNITE;
    if (p->etat[k] == ADOSSEE) return true;
    if (!adosser(p->base + k * UNITE, UNITE, p->phys + k)) {
        klog("[ps5mem] pile %#llx : plus de mémoire directe", (unsigned long long)p->base);
        return false;
    }
    __atomic_store_n(&p->etat[k], ADOSSEE, __ATOMIC_RELEASE);
    g_octets_piles += UNITE;
    return true;
}

void stats(uint64_t* jeu, uint64_t* piles, uint64_t* libre) {
    if (jeu) *jeu = g_octets_jeu;
    if (piles) *piles = g_octets_piles;
    if (libre) {
        int64_t ou = 0;
        size_t plus_grand = 0;
        sceKernelAvailableDirectMemorySize(0, sceKernelGetDirectMemorySize(), UNITE, &ou, &plus_grand);
        *libre = plus_grand;
    }
}

void fil_debut() {
    // pile de secours du gestionnaire de signaux (une faute de croissance de pile ne peut pas se traiter sur la pile
    // qui manque) ; 256 Ko, sur le tas de la plateforme, jamais rendue (le fil en garde besoin jusqu'à sa fin)
    static thread_local void* secours = nullptr;
    if (secours) return;
    secours = malloc(256 << 10);
    if (!secours) return;
    stack_t ss{};
    ss.ss_sp = secours;
    ss.ss_size = 256 << 10;
    sigaltstack(&ss, nullptr);
}

}  // namespace ps5mem
}  // namespace hos

// ================================================================= mmap / mprotect / munmap (plat_ps5.h)
// Seules les piles (MAP_STACK) sont à nous ; tout le reste va au mmap de la console.
using namespace hos::ps5mem;

extern "C" void* sfx_ps5_mmap(void* adresse, size_t n, int prot, int flags, int fd, off_t off) {
    if (!(flags & MAP_STACK)) return mmap(adresse, n, prot, flags, fd, off);
    const size_t taille = (n + UNITE - 1) & ~(UNITE - 1);
    void* base = nullptr;
    std::lock_guard<std::mutex> lk(g_mx);
    if (const uint64_t b = arene_prendre(taille)) base = (void*)b;   // (déjà réservé : l'arène entière l'est)
    else if (ps5_vrange_reserve(taille, adresse, UNITE, &base) != 0) {
        errno = ENOMEM;
        return MAP_FAILED;
    }
    for (Pile& p : g_piles) {
        if (p.taille) continue;
        p.etat = (uint8_t*)calloc(taille / UNITE, 1);
        p.phys = (int64_t*)calloc(taille / UNITE, sizeof(int64_t));
        if (!p.etat || !p.phys) break;
        p.base = (uint64_t)base, p.taille = taille, p.garde = 0;
        // Le haut de la pile, adossé tout de suite : un fil neuf écrit sur sa pile dans libkernel avant d'atteindre notre
        // code (et sa pile de secours, fil_debut), et une faute là ne peut être traitée nulle part : le titre meurt
        // (2026-11-25, deuxième essai sur la console : « page not present » sur le haut de la pile du fil principal du
        // jeu, rip dans libkernel). Longshot adosse les 8 Mo du haut, Grapnel 1 Mo ; ici 2 Mo pour un fil (pile de 256
        // Mo), 256 Ko pour une fibre (64 Mo), le reste à la demande. SFX_PS5_PILE_KB les change.
        static const uint64_t demande = [] {
            const char* e = getenv("SFX_PS5_PILE_KB");
            return e ? (uint64_t)atoll(e) << 10 : 0;
        }();
        uint64_t haut = demande ? demande : (taille >= (128ull << 20) ? 2ull << 20 : 256ull << 10);
        haut = std::min<uint64_t>((haut + UNITE - 1) & ~(UNITE - 1), taille - UNITE);   // (l'unité du bas : la garde)
        const uint64_t u0 = (taille - haut) / UNITE;
        if (!adosser(p.base + u0 * UNITE, haut, p.phys + u0)) {
            klog("[ps5mem] pile de %llu Mo : plus de mémoire directe pour son haut", (unsigned long long)(taille >> 20));
            free(p.etat), free(p.phys);
            p = Pile{};
            break;
        }
        for (uint64_t k = u0; k < taille / UNITE; k++) p.etat[k] = ADOSSEE;
        g_octets_piles += haut;
        return base;
    }
    if (dans_arene((uint64_t)base)) g_arene_libres->push_back({taille, (uint64_t)base});
    else ps5_vrange_release(base, taille);
    errno = ENOMEM;
    return MAP_FAILED;
}

extern "C" int sfx_ps5_mprotect(void* adresse, size_t n, int prot) {
    std::lock_guard<std::mutex> lk(g_mx);
    if (Pile* p = pile_de((uint64_t)adresse)) {
        if (prot == PROT_NONE && (uint64_t)adresse == p->base) p->garde = (n + UNITE - 1) & ~(UNITE - 1);   // garde
        return 0;
    }
    return mprotect(adresse, n, prot);
}

extern "C" int sfx_ps5_munmap(void* adresse, size_t n) {
    std::lock_guard<std::mutex> lk(g_mx);
    Pile* p = pile_de((uint64_t)adresse);
    if (!p || (uint64_t)adresse != p->base) return munmap(adresse, n);
    for (uint64_t k = 0; k < p->taille / UNITE;) {
        if (p->etat[k] != ADOSSEE) {
            k++;
            continue;
        }
        uint64_t fin = k;
        while (fin < p->taille / UNITE && p->etat[fin] == ADOSSEE) fin++;
        desadosser(p->base + k * UNITE, (fin - k) * UNITE, p->phys + k);
        g_octets_piles -= (fin - k) * UNITE;
        k = fin;
    }
    // (une place de l'arène reste réservée, pour la pile suivante de même taille ; ailleurs, rendue à la console)
    if (dans_arene(p->base)) g_arene_libres->push_back({p->taille, p->base});
    else ps5_vrange_release((void*)p->base, p->taille);
    free(p->etat), free(p->phys);
    *p = Pile{};
    return 0;
}
