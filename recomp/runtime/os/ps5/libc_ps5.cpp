// Portage PS5 : fonctions de la libc que le runtime appelle et qu'aucun module chargé par un titre n'exporte
// (scripts/simbolos_runtime_ps5.sh les liste). Gardées locales à l'exécutable au lien : un titre ne doit rien exporter
// (comme Longshot, ps5/tools/link.sh local.map).
//   timegm, fnmatch : reprises de Longshot sur PS5 (host/ps5/win32_ps5.c, GPL-3.0, comme ce projet) ;
//   posix_fadvise : un conseil de lecture, sans effet ici ;
//   strsignal : le nom d'un signal (journal de plantage) ;
//   fork, execl : pas de second processus sur la console. vk_render.cpp (precompile_enfant) gère l'échec (pid < 0).
#include <cerrno>
#include <csignal>
#include <ctime>
#include <sys/types.h>
#include <unistd.h>

extern "C" {

time_t timegm(struct tm* t) {
    long long y = t->tm_year + 1900LL, m = t->tm_mon;
    y += m / 12, m %= 12;
    if (m < 0) m += 12, y--;
    y -= m < 2;
    const long long era = (y >= 0 ? y : y - 399) / 400, yoe = y - era * 400;
    const long long doy = (153 * (m + (m > 1 ? -2 : 10)) + 2) / 5 + t->tm_mday - 1;
    const long long doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    const long long days = era * 146097 + doe - 719468;
    return (time_t)(days * 86400 + t->tm_hour * 3600LL + t->tm_min * 60LL + t->tm_sec);
}

int fnmatch(const char* pattern, const char* s, int flags) {
    const int fold = (flags & 0x10) != 0;   // (FNM_CASEFOLD)
    const char *star = nullptr, *resume = nullptr;
    while (*s) {
        const char a = fold && *pattern >= 'A' && *pattern <= 'Z' ? (char)(*pattern + 32) : *pattern;
        const char b = fold && *s >= 'A' && *s <= 'Z' ? (char)(*s + 32) : *s;
        if (*pattern == '*') {
            star = ++pattern, resume = s;
            continue;
        }
        if (*pattern && (*pattern == '?' || a == b)) {
            pattern++, s++;
            continue;
        }
        if (!star) return 1;
        pattern = star, s = ++resume;
    }
    while (*pattern == '*') pattern++;
    return *pattern ? 1 : 0;
}

int posix_fadvise(int, off_t, off_t, int) { return 0; }

// pathconf : les limites d'un chemin (libc++ s'en sert, std::filesystem) ; aucun module chargé par un titre ne l'exporte
// (l'import serait nul : le lien le refuse, armar_titulo_ps5.sh). Celles d'un système de fichiers FreeBSD ordinaire.
long pathconf(const char*, int nom) {
    switch (nom) {
    case _PC_NAME_MAX: return 255;
    case _PC_PATH_MAX: return 1024;
    case _PC_LINK_MAX: return 32767;
    case _PC_PIPE_BUF: return 512;
    default: errno = EINVAL; return -1;
    }
}

char* strsignal(int sig) {
    switch (sig) {
    case SIGSEGV: return (char*)"Segmentation fault";
    case SIGBUS: return (char*)"Bus error";
    case SIGILL: return (char*)"Illegal instruction";
    case SIGFPE: return (char*)"Floating point exception";
    case SIGABRT: return (char*)"Abort trap";
    default: return (char*)"Unknown signal";
    }
}

pid_t fork(void) {
    errno = ENOSYS;
    return -1;
}

int execl(const char*, const char*, ...) {
    errno = ENOSYS;
    return -1;
}

}  // extern "C"
