// Portage PS5 (StarFox PS5) : le démarrage et la fin du titre sur la console.
//
//   - Le dossier de données, /data/starfox (comme /data/grapnel de Grapnel) : la copie du jeu, les sauvegardes, les
//     réglages et le journal, hors du dossier du titre, qu'une nouvelle version remplace entier. Le dossier en 0777 :
//     un fichier fait par le titre en 0644 ne se remplace ni ne s'efface par FTP (Oberon) ; s'il en reste, chmod -R
//     777 sur /data/starfox depuis le client FTP.
//   - Réglages : la console ne passe ni ligne de commande ni environnement à un titre. Les variables que le runtime lit
//     (RECOMP_*, SFX_PS5_*, RADV_*) viennent de /data/starfox/starfox_env.txt, sinon de /app0/starfox_env.txt
//     (NOM=valeur par ligne, # pour un commentaire, comme longshot_env.txt de Longshot), puis des valeurs par défaut
//     ci-dessous pour ce que le fichier ne dit pas.
//   - La copie du joueur (.nup) : RECOMP_NUP si le fichier le donne, sinon le premier .nup trouvé dans les dossiers
//     connus (/data/starfox, …). Lue sur place, jamais copiée ni modifiée.
//   - Le dossier de l'exécutable : le runtime en déduit tous ses chemins (manifeste, recomp.ini, caches, images du code
//     dans <racine>/work). Sous Linux il lit /proc/self/exe, que la console n'a pas : readlink répond ici, et le titre
//     reprend la disposition du PC (/app0/recomp/build/full/recomp_main, racine /app0/).
//   - Les sauvegardes : $XDG_DATA_HOME/SpaceAnimalsRecomp/save (svc_fs.cpp), donc /data/starfox/SpaceAnimalsRecomp/save ;
//     le journal : /data/starfox/recomp_run.log (host_main.cpp).
//   - La fin : un titre se ferme en demandant au shell de le fermer (sceSystemServiceLoadExec("exit")) ; _exit et
//     exit le tuent, et la console signale alors un plantage (Longshot, host/ps5/win32_ps5.h). plat_ps5.h redirige
//     _exit ici ; la fin de main passe par catchReturnFromMain (os/ps5/platform.c).
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>

#include "memoire_ps5.h"

#undef readlink
#undef _exit

extern "C" {
#include "platform.h"
int sceSystemServiceLoadExec(const char* path, const char* const* argv);
int sceKernelUsleep(unsigned microseconds);
}

namespace {

constexpr const char* EXE = "/app0/recomp/build/full/recomp_main";
constexpr const char* DONNEES = "/data/starfox";
constexpr const char* FICHIERS_REGLAGES[] = {"/data/starfox/starfox_env.txt", "/app0/starfox_env.txt"};
// Dossiers où chercher la copie du joueur, dans l'ordre (le premier .nup trouvé)
constexpr const char* DOSSIERS_NUP[] = {"/data/starfox", "/data/starfox/roms", "/data/homebrew/starfox",
                                        "/mnt/usb0/starfox", "/mnt/usb1/starfox", "/app0"};

void lire_reglages() {
    FILE* f = nullptr;
    const char* lu = nullptr;
    for (const char* p : FICHIERS_REGLAGES)
        if ((f = fopen(p, "r"))) {
            lu = p;
            break;
        }
    if (!f) {
        say("réglages : pas de %s (valeurs par défaut)", FICHIERS_REGLAGES[0]);
        return;
    }
    char ligne[1024];
    int n = 0;
    while (fgets(ligne, sizeof ligne, f)) {
        char* p = ligne;
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '#' || *p == '\n' || *p == '\r' || !*p) continue;
        char* egal = strchr(p, '=');
        if (!egal) continue;
        *egal = 0;
        char* v = egal + 1;
        v[strcspn(v, "\r\n")] = 0;
        char* fin = egal - 1;
        while (fin > p && (*fin == ' ' || *fin == '\t')) *fin-- = 0;
        setenv(p, v, 1);
        say("réglage : %s=%s", p, v);
        n++;
    }
    fclose(f);
    say("réglages : %d lus dans %s", n, lu);
}

std::string chercher_nup() {
    for (const char* d : DOSSIERS_NUP) {
        DIR* dir = opendir(d);
        if (!dir) continue;
        std::string trouve;
        while (dirent* e = readdir(dir)) {
            const size_t n = strlen(e->d_name);
            if (n > 4 && !strcasecmp(e->d_name + n - 4, ".nup")) {
                trouve = std::string(d) + "/" + e->d_name;
                break;
            }
        }
        closedir(dir);
        if (!trouve.empty()) return trouve;
    }
    return "";
}

// Après platform_init (os/ps5/sdl_ps5.cpp, priorité 101) : stderr va déjà au klog.
__attribute__((constructor(102))) void demarrer() {
    // (umask n'est pas exporté à un titre, comme Longshot l'a vu : chmod du dossier à la place)
    if (mkdir(DONNEES, 0777) && errno != EEXIST)
        say("dossier de données %s : impossible à créer (%d) ; ShadowMountPlus 1.7beta3 ou plus rend /data visible", DONNEES,
            errno);
    chmod(DONNEES, 0777);
    // le journal de la partie précédente est gardé à côté (le lanceur du PC fait de même)
    rename("/data/starfox/recomp_run.log", "/data/starfox/recomp_run_precedent.log");
    lire_reglages();
    // valeurs par défaut (le fichier de réglages passe avant : setenv sans écraser)
    setenv("HOME", DONNEES, 0);
    setenv("XDG_DATA_HOME", DONNEES, 0);
    // La GPU de la PS5 de base est une GFX10.1 que PS5_Mesa annonce GFX10.3 : son chemin de géométrie NGG bloque le GPU
    // sur de longues suites de dessins éclairés (Longshot Oberon) ; sans lui, rien de perdu.
    setenv("RADV_DEBUG", "nongg", 0);
    // Grapnel (ps5/hookshot_env.default.txt, « GPU stability ») : le pilote attend le moteur de calcul après chaque
    // envoi, sans allocation tardive du cache de paramètres : « la combinaison qui tourne sans blocage du GPU sur cette
    // console ». Lus par le RADV construit avec les correctifs de Grapnel (ps5/mesa-patches) ; sans eux, sans effet.
    setenv("RADV_PS5_SYNC_CS", "1", 0);
    setenv("RADV_PS5_LATE_ALLOC", "off", 0);
    // le cache de shaders du pilote dans le dossier de données : il survit au remplacement du dossier du titre
    setenv("MESA_SHADER_CACHE_DIR", "/data/starfox/radv-shader-cache", 0);
    setenv("MESA_SHADER_CACHE_MAX_SIZE", "2G", 0);
    // pas de vidage des étages de shaders inconnus (outil de traduction hors ligne du PC ; écritures lentes ici)
    setenv("RECOMP_NO_SHADER_DUMP", "1", 0);
    // memmove / memcpy / strcmp du jeu (SDK de la Switch, recompilées) plutôt que celles de libc.prx : avec celles de la
    // console, une donnée du jeu se corrompait en chargeant le tutoriel (2026-11-25, 5e et 6e essais ; passé au 7e)
    setenv("RECOMP_NO_HOST_LIBC", "1", 0);
    // dossier courant : celui de l'exécutable, comme le lanceur du PC le donne (chemins relatifs des outils de
    // diagnostic : shaders/, drawdump/)
    if (chdir("/app0/recomp/build/full")) say("chdir /app0/recomp/build/full : %d", errno);
    if (!getenv("RECOMP_NUP")) {
        const std::string nup = chercher_nup();
        if (!nup.empty()) setenv("RECOMP_NUP", nup.c_str(), 1);
    }
    const char* nup = getenv("RECOMP_NUP");
    say("copie du jeu : %s", nup ? nup : "AUCUNE (mettre le .nup dans /data/starfox/)");
}

}  // namespace

extern "C" {

// readlink("/proc/self/exe") : l'exécutable dans la disposition du PC (plat_exe_path, plat_linux.h)
ssize_t sfx_ps5_readlink(const char* chemin, char* buf, size_t taille) {
    if (chemin && !strcmp(chemin, "/proc/self/exe")) {
        const size_t n = strlen(EXE);
        if (!buf || !taille) return 0;
        const size_t k = n < taille ? n : taille;
        memcpy(buf, EXE, k);
        return (ssize_t)k;
    }
    return readlink(chemin, buf, taille);
}

// _exit : le shell ferme le titre (jamais de retour)
void sfx_ps5_exit(int code) {   // (sans retour : déclarée __attribute__((noreturn)) dans plat_ps5.h)
    uint64_t jeu = 0, piles = 0, libre = 0;
    hos::ps5mem::stats(&jeu, &piles, &libre);
    say("fin (code %d) : %llu Mo de jeu, %llu Mo de piles adossés ; le shell ferme le titre", code,
        (unsigned long long)(jeu >> 20), (unsigned long long)(piles >> 20));
    fflush(nullptr);
    (void)sceSystemServiceLoadExec("exit", nullptr);
    for (;;) sceKernelUsleep(100000);
}

}  // extern "C"
