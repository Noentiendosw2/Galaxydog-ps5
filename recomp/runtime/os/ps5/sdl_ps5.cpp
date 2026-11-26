// Portage PS5 (StarFox PS5) : une mini-SDL3 pour la console.
//
// Sous Linux, le runtime passe par SDL3 pour la fenêtre et ses événements (present.cpp), le son (audio_out.cpp) et les
// manettes (input.cpp). Plutôt que de réécrire ces trois fichiers, la construction PS5 les garde tels quels et leur
// fournit ici les fonctions de SDL3 qu'ils appellent (en-têtes officiels de SDL 3.4.20 : mêmes signatures), faites avec
// la console :
//   - manette : la DualSense par scePad (os/ps5/platform.c, MIT, Mihawk), aux positions des boutons de SDL ;
//   - son : le mixage du jeu (48 kHz, stéréo, flottant) envoyé à sceAudioOut par platform.c (16 bits) ;
//   - « fenêtre » : l'écran entier, à la taille du mode d'affichage choisi (1920×1080 par défaut) ;
//   - événements : une file entre fils (SDL_PushEvent, SDL_WaitEventTimeout…) ; ni clavier ni souris ;
//   - Vulkan : la surface d'un plan de l'écran (VK_KHR_display sur VideoOut, RADV lié dans l'exécutable).
// dlopen/dlsym (input.cpp charge les fonctions de manette par leur nom, vk_render.cpp « libvulkan.so.1 ») répondent
// depuis une table : il n'y a pas de bibliothèque partagée à charger sur la console.
//
// Réglage : SFX_PS5_DISPLAY=LxH (1920x1080 par défaut ; 2560x1440, 3840x2160).
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>   // (avant SDL_vulkan.h, qui ne déclare alors que ses fonctions)
#include <SDL3/SDL.h>
#include <SDL3/SDL_vulkan.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <mutex>
#include <string>
#include <vector>

extern "C" {
#include "platform.h"
VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vk_icdGetInstanceProcAddr(VkInstance instance, const char* name);
}

namespace {

// ------------------------------------------------------------------------------------------------- erreurs
thread_local std::string t_erreur;
bool erreur(const char* fmt, ...) {
    char b[256];
    va_list a;
    va_start(a, fmt);
    vsnprintf(b, sizeof b, fmt, a);
    va_end(a);
    t_erreur = b;
    return false;
}

// ------------------------------------------------------------------------------------------------- démarrage
// klog pour stderr (le journal du runtime) et l'écran de démarrage du shell retiré : avant tout le reste.
__attribute__((constructor(101))) void demarrer_console() { platform_init("starfox"); }

// ------------------------------------------------------------------------------------------------- écran
struct Ecran {
    int w = 1920, h = 1080;
    float hz = 59.94f;
    void choisir() {
        if (const char* e = getenv("SFX_PS5_DISPLAY")) {
            int a = 0, b = 0;
            if (sscanf(e, "%dx%d", &a, &b) == 2 && a > 0 && b > 0) w = a, h = b;
        }
    }
} g_ecran;

struct Fenetre {
    SDL_WindowFlags flags = SDL_WINDOW_VULKAN | SDL_WINDOW_FULLSCREEN | SDL_WINDOW_INPUT_FOCUS;
    std::string titre;
};
Fenetre g_fenetre;
bool g_fenetre_ouverte = false;

// ------------------------------------------------------------------------------------------------- événements
std::mutex g_ev_mx;
std::condition_variable g_ev_cv;
std::deque<SDL_Event> g_ev;
std::atomic<uint32_t> g_ev_utilisateur{SDL_EVENT_USER};

// ------------------------------------------------------------------------------------------------- manette
// Un seul joueur (input.cpp : toutes les manettes pilotent le joueur 1) : la DualSense de l'utilisateur qui a lancé le
// titre. Ses lectures brutes (0..255) sont rendues dans les unités de SDL ; input.cpp applique sa propre zone morte.
constexpr SDL_JoystickID ID_MANETTE = 1;
std::mutex g_pad_mx;
bool g_pad_ouvert = false, g_pad_present = false;
struct pad_reading g_lecture{};
uint32_t g_boutons = 0;
// Une manette posée, qu'on ne touche pas, se dit « déconnectée » puis « connectée » une fois par seconde (Grapnel,
// docs/ps5-port.md, runs 3 et 4) : elle reste branchée tant qu'elle a dit l'être dans les 2 dernières secondes.
double g_vue_connectee = -1e9;
bool g_connectee = false;

int16_t axe(uint8_t v) { return (int16_t)std::clamp(((int)v - 128) * 256, -32768, 32767); }
int16_t gachette(uint8_t v) { return (int16_t)(v * 32767 / 255); }

// ------------------------------------------------------------------------------------------------- son
struct SDL_AudioStreamPS5 {
    SDL_AudioStreamCallback rappel = nullptr;
    void* user = nullptr;
    std::vector<float> recu;   // ce que le rappel a mis par SDL_PutAudioStreamData pendant cet appel
};
SDL_AudioStreamPS5 g_flux;
std::atomic<bool> g_flux_ouvert{false};

void remplir_son(int16_t* trames, int n, void*) {
    g_flux.recu.clear();
    if (g_flux.rappel) g_flux.rappel(g_flux.user, (SDL_AudioStream*)&g_flux, n * 8, n * 8);
    const size_t dispo = std::min<size_t>(g_flux.recu.size(), (size_t)n * 2);
    for (size_t i = 0; i < dispo; i++)
        trames[i] = (int16_t)std::clamp((int)(g_flux.recu[i] * 32767.0f), -32768, 32767);
    for (size_t i = dispo; i < (size_t)n * 2; i++) trames[i] = 0;
}

}  // namespace

extern "C" {

// ------------------------------------------------------------------------------------------------- général
const char* SDL_GetError(void) { return t_erreur.c_str(); }
int SDL_GetVersion(void) { return SDL_VERSION; }
bool SDL_SetHint(const char*, const char*) { return true; }
void SDL_free(void* p) { free(p); }
const char* SDL_GetBasePath(void) { return "/app0/"; }
bool SDL_Init(SDL_InitFlags f) { return SDL_InitSubSystem(f); }
bool SDL_InitSubSystem(SDL_InitFlags f) {
    if (f & (SDL_INIT_GAMEPAD | SDL_INIT_JOYSTICK)) {
        std::lock_guard<std::mutex> l(g_pad_mx);
        if (!g_pad_ouvert) {
            g_pad_ouvert = true;
            g_pad_present = pad_open();
            say("[sdl_ps5] manette : %s", g_pad_present ? "ouverte" : "aucune");
        }
    }
    if (f & SDL_INIT_VIDEO) g_ecran.choisir();
    return true;
}

// ------------------------------------------------------------------------------------------------- événements
void SDL_PumpEvents(void) {}
Uint32 SDL_RegisterEvents(int n) { return n > 0 ? g_ev_utilisateur.fetch_add((uint32_t)n) : 0; }
bool SDL_PushEvent(SDL_Event* e) {
    {
        std::lock_guard<std::mutex> l(g_ev_mx);
        g_ev.push_back(*e);
    }
    g_ev_cv.notify_one();
    return true;
}
bool SDL_PollEvent(SDL_Event* e) {
    std::lock_guard<std::mutex> l(g_ev_mx);
    if (g_ev.empty()) return false;
    if (e) *e = g_ev.front();
    g_ev.pop_front();
    return true;
}
bool SDL_WaitEventTimeout(SDL_Event* e, Sint32 ms) {
    std::unique_lock<std::mutex> l(g_ev_mx);
    if (!g_ev_cv.wait_for(l, std::chrono::milliseconds(ms < 0 ? 1000000 : ms), [] { return !g_ev.empty(); })) return false;
    if (e) *e = g_ev.front();
    g_ev.pop_front();
    return true;
}

// ------------------------------------------------------------------------------------------------- clavier (aucun)
const bool* SDL_GetKeyboardState(int* n) {
    static const bool aucune[SDL_SCANCODE_COUNT] = {};
    if (n) *n = SDL_SCANCODE_COUNT;
    return aucune;
}
SDL_Keycode SDL_GetKeyFromScancode(SDL_Scancode, SDL_Keymod, bool) { return SDLK_UNKNOWN; }
const char* SDL_GetKeyName(SDL_Keycode) { return ""; }

// ------------------------------------------------------------------------------------------------- écran et fenêtre
const char* SDL_GetCurrentVideoDriver(void) { return "ps5-videoout"; }
SDL_DisplayID SDL_GetPrimaryDisplay(void) { return 1; }
bool SDL_GetDisplayUsableBounds(SDL_DisplayID, SDL_Rect* r) {
    if (r) *r = SDL_Rect{0, 0, g_ecran.w, g_ecran.h};
    return true;
}
const SDL_DisplayMode* SDL_GetDesktopDisplayMode(SDL_DisplayID) {
    static SDL_DisplayMode m{};
    m.displayID = 1, m.format = SDL_PIXELFORMAT_XRGB8888, m.w = g_ecran.w, m.h = g_ecran.h;
    m.pixel_density = 1.0f, m.refresh_rate = g_ecran.hz;
    return &m;
}
float SDL_GetDisplayContentScale(SDL_DisplayID) { return 1.0f; }
SDL_Window* SDL_CreateWindow(const char* titre, int, int, SDL_WindowFlags) {
    if (g_fenetre_ouverte) {
        erreur("une seule fenêtre sur la console");
        return nullptr;
    }
    g_fenetre_ouverte = true;
    g_fenetre.titre = titre ? titre : "";
    say("[sdl_ps5] fenêtre : écran entier %dx%d", g_ecran.w, g_ecran.h);
    return (SDL_Window*)&g_fenetre;
}
SDL_WindowFlags SDL_GetWindowFlags(SDL_Window* w) { return w ? ((Fenetre*)w)->flags : 0; }
float SDL_GetWindowPixelDensity(SDL_Window*) { return 1.0f; }
bool SDL_GetWindowSizeInPixels(SDL_Window*, int* w, int* h) {
    if (w) *w = g_ecran.w;
    if (h) *h = g_ecran.h;
    return true;
}
bool SDL_SetWindowTitle(SDL_Window* w, const char* t) {
    if (w && t) ((Fenetre*)w)->titre = t;
    return true;
}
bool SDL_SetWindowIcon(SDL_Window*, SDL_Surface*) { return true; }
bool SDL_SetWindowFullscreen(SDL_Window*, bool) { return true; }
bool SDL_SetWindowFullscreenMode(SDL_Window*, const SDL_DisplayMode*) { return true; }

// Images (icône de la fenêtre, intégration au bureau Linux) : sans objet sur la console. Une surface est quand même
// créée pour qui en demande une (icone_jeu, present.cpp), sans PNG.
SDL_Surface* SDL_CreateSurface(int w, int h, SDL_PixelFormat f) {
    if (w <= 0 || h <= 0) return nullptr;
    SDL_Surface* s = (SDL_Surface*)calloc(1, sizeof(SDL_Surface));
    if (!s) return nullptr;
    s->format = f, s->w = w, s->h = h, s->pitch = w * 4, s->refcount = 1;
    s->pixels = calloc((size_t)h, (size_t)s->pitch);
    if (!s->pixels) {
        free(s);
        return nullptr;
    }
    return s;
}
void SDL_DestroySurface(SDL_Surface* s) {
    if (!s) return;
    free(s->pixels);
    free(s);
}
SDL_Surface* SDL_ScaleSurface(SDL_Surface*, int, int, SDL_ScaleMode) { return nullptr; }
SDL_Surface* SDL_LoadPNG(const char*) { return nullptr; }
bool SDL_SavePNG(SDL_Surface*, const char*) { return erreur("pas de PNG sur la console"); }

// ------------------------------------------------------------------------------------------------- Vulkan
bool SDL_Vulkan_LoadLibrary(const char*) { return true; }
const char* const* SDL_Vulkan_GetInstanceExtensions(Uint32* n) {
    static const char* const ext[] = {VK_KHR_SURFACE_EXTENSION_NAME, VK_KHR_DISPLAY_EXTENSION_NAME};
    if (n) *n = 2;
    return ext;
}
// La surface : le plan de l'écran, au mode dont la taille est celle demandée (sinon le premier, et la « fenêtre »
// prend sa taille). Même chemin que le « hola mundo » (ps5/hola/hola.c), qui a tourné sur la console.
bool SDL_Vulkan_CreateSurface(SDL_Window*, VkInstance inst, const VkAllocationCallbacks* alloc, VkSurfaceKHR* out) {
#define CHARGER(nom) auto nom = (PFN_##nom)vk_icdGetInstanceProcAddr(inst, #nom)
    CHARGER(vkEnumeratePhysicalDevices);
    CHARGER(vkGetPhysicalDeviceDisplayPropertiesKHR);
    CHARGER(vkGetDisplayModePropertiesKHR);
    CHARGER(vkCreateDisplayPlaneSurfaceKHR);
#undef CHARGER
    if (!vkEnumeratePhysicalDevices || !vkGetPhysicalDeviceDisplayPropertiesKHR || !vkGetDisplayModePropertiesKHR ||
        !vkCreateDisplayPlaneSurfaceKHR)
        return erreur("VK_KHR_display absent de l'instance");
    uint32_t n = 1;
    VkPhysicalDevice gpu = VK_NULL_HANDLE;
    if (vkEnumeratePhysicalDevices(inst, &n, &gpu) < VK_SUCCESS || !gpu) return erreur("aucun GPU");
    VkDisplayPropertiesKHR ecran{};
    n = 1;
    if (vkGetPhysicalDeviceDisplayPropertiesKHR(gpu, &n, &ecran) < VK_SUCCESS || !n) return erreur("aucun écran");
    VkDisplayModePropertiesKHR modes[16];
    n = 16;
    vkGetDisplayModePropertiesKHR(gpu, ecran.display, &n, modes);
    if (!n) return erreur("l'écran n'a aucun mode");
    // le mode demandé ; sinon 1920x1080 ; sinon le premier (la console liste 3840x2160 d'abord : pas par défaut)
    uint32_t k = UINT32_MAX, hd = UINT32_MAX;
    for (uint32_t i = 0; i < n; i++) {
        const VkExtent2D t = modes[i].parameters.visibleRegion;
        say("[sdl_ps5] mode %u : %ux%u à %.3f Hz", i, t.width, t.height, modes[i].parameters.refreshRate / 1000.0);
        if ((int)t.width == g_ecran.w && (int)t.height == g_ecran.h) k = i;
        if (t.width == 1920 && t.height == 1080) hd = i;
    }
    if (k == UINT32_MAX) k = hd != UINT32_MAX ? hd : 0;
    const VkExtent2D t = modes[k].parameters.visibleRegion;
    g_ecran.w = (int)t.width, g_ecran.h = (int)t.height, g_ecran.hz = modes[k].parameters.refreshRate / 1000.0f;
    VkDisplaySurfaceCreateInfoKHR ci{VK_STRUCTURE_TYPE_DISPLAY_SURFACE_CREATE_INFO_KHR};
    ci.displayMode = modes[k].displayMode;
    ci.transform = VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR;
    ci.alphaMode = VK_DISPLAY_PLANE_ALPHA_OPAQUE_BIT_KHR;
    ci.imageExtent = t;
    const VkResult r = vkCreateDisplayPlaneSurfaceKHR(inst, &ci, alloc, out);
    if (r != VK_SUCCESS) return erreur("vkCreateDisplayPlaneSurfaceKHR : %d", (int)r);
    say("[sdl_ps5] surface : mode %u, %ux%u à %.3f Hz", k, t.width, t.height, g_ecran.hz);
    return true;
}

// ------------------------------------------------------------------------------------------------- son
const char* SDL_GetCurrentAudioDriver(void) { return "sceAudioOut"; }
SDL_AudioStream* SDL_OpenAudioDeviceStream(SDL_AudioDeviceID, const SDL_AudioSpec* spec, SDL_AudioStreamCallback rappel,
                                           void* user) {
    if (!spec || spec->format != SDL_AUDIO_F32 || spec->channels != 2 || spec->freq != 48000) {
        erreur("format non pris en charge (48 kHz stéréo flottant seulement)");
        return nullptr;
    }
    if (g_flux_ouvert.exchange(true)) {
        erreur("un seul flux de sortie");
        return nullptr;
    }
    g_flux.rappel = rappel, g_flux.user = user;
    return (SDL_AudioStream*)&g_flux;
}
SDL_AudioDeviceID SDL_GetAudioStreamDevice(SDL_AudioStream*) { return SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK; }
bool SDL_GetAudioDeviceFormat(SDL_AudioDeviceID, SDL_AudioSpec* spec, int* trames) {
    if (spec) *spec = SDL_AudioSpec{SDL_AUDIO_S16, 2, 48000};
    if (trames) *trames = 256;   // (platform.c : 256 trames par sortie)
    return true;
}
const char* SDL_GetAudioDeviceName(SDL_AudioDeviceID) { return "PS5 (sceAudioOut)"; }
bool SDL_ResumeAudioStreamDevice(SDL_AudioStream*) {
    static bool lance = false;
    if (!lance) lance = audio_start(remplir_son, nullptr);
    return lance || erreur("sceAudioOut indisponible");
}
bool SDL_PutAudioStreamData(SDL_AudioStream* s, const void* p, int octets) {
    auto* f = (SDL_AudioStreamPS5*)s;
    const float* x = (const float*)p;
    f->recu.insert(f->recu.end(), x, x + octets / 4);
    return true;
}

// ------------------------------------------------------------------------------------------------- manettes
void SDL_UpdateGamepads(void) {
    std::lock_guard<std::mutex> l(g_pad_mx);
    if (!g_pad_present) return;
    struct pad p{};
    pad_poll(&p);
    const struct pad_reading* r = nullptr;
    const int n = pad_readings(&r);
    if (n > 0) g_lecture = r[n - 1];   // la plus récente
    const double t = now_seconds();
    if (g_lecture.connected) g_vue_connectee = t;
    g_connectee = t - g_vue_connectee < 2.0;
    g_boutons = (g_lecture.buttons & PAD_INTERCEPTED) ? 0 : g_lecture.buttons;   // shell au premier plan : rien
}
SDL_JoystickID* SDL_GetGamepads(int* n) {
    std::lock_guard<std::mutex> l(g_pad_mx);
    const bool la = g_pad_present && g_connectee;
    SDL_JoystickID* ids = (SDL_JoystickID*)calloc(2, sizeof(SDL_JoystickID));
    if (ids && la) ids[0] = ID_MANETTE;
    if (n) *n = la ? 1 : 0;
    return ids;
}
SDL_Gamepad* SDL_OpenGamepad(SDL_JoystickID id) { return id == ID_MANETTE ? (SDL_Gamepad*)&g_lecture : nullptr; }
void SDL_CloseGamepad(SDL_Gamepad*) {}
bool SDL_GamepadConnected(SDL_Gamepad* g) {
    std::lock_guard<std::mutex> l(g_pad_mx);
    return g && g_pad_present && g_connectee;
}
// Positions de SDL : SOUTH = croix, EAST = rond, WEST = carré, NORTH = triangle. BACK = pavé tactile (le bouton
// Create de la DualSense reste au système) ; avec START (Options), ils ouvrent le menu en jeu (input.cpp).
bool SDL_GetGamepadButton(SDL_Gamepad* g, SDL_GamepadButton b) {
    if (!g) return false;
    std::lock_guard<std::mutex> l(g_pad_mx);
    uint32_t m = 0;
    switch (b) {
    case SDL_GAMEPAD_BUTTON_SOUTH: m = PAD_CROSS; break;
    case SDL_GAMEPAD_BUTTON_EAST: m = PAD_CIRCLE; break;
    case SDL_GAMEPAD_BUTTON_WEST: m = PAD_SQUARE; break;
    case SDL_GAMEPAD_BUTTON_NORTH: m = PAD_TRIANGLE; break;
    case SDL_GAMEPAD_BUTTON_BACK: m = PAD_TOUCH_PAD; break;
    case SDL_GAMEPAD_BUTTON_START: m = PAD_OPTIONS; break;
    case SDL_GAMEPAD_BUTTON_LEFT_STICK: m = PAD_L3; break;
    case SDL_GAMEPAD_BUTTON_RIGHT_STICK: m = PAD_R3; break;
    case SDL_GAMEPAD_BUTTON_LEFT_SHOULDER: m = PAD_L1; break;
    case SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER: m = PAD_R1; break;
    case SDL_GAMEPAD_BUTTON_DPAD_UP: m = PAD_UP; break;
    case SDL_GAMEPAD_BUTTON_DPAD_DOWN: m = PAD_DOWN; break;
    case SDL_GAMEPAD_BUTTON_DPAD_LEFT: m = PAD_LEFT; break;
    case SDL_GAMEPAD_BUTTON_DPAD_RIGHT: m = PAD_RIGHT; break;
    case SDL_GAMEPAD_BUTTON_TOUCHPAD: m = PAD_TOUCH_PAD; break;
    default: return false;   // GUIDE (le bouton PS est au système), MISC, palettes
    }
    return (g_boutons & m) != 0;
}
Sint16 SDL_GetGamepadAxis(SDL_Gamepad* g, SDL_GamepadAxis a) {
    if (!g) return 0;
    std::lock_guard<std::mutex> l(g_pad_mx);
    if (g_lecture.buttons & PAD_INTERCEPTED) return 0;
    switch (a) {
    case SDL_GAMEPAD_AXIS_LEFTX: return axe(g_lecture.left_x);
    case SDL_GAMEPAD_AXIS_LEFTY: return axe(g_lecture.left_y);   // (bas positif, comme SDL)
    case SDL_GAMEPAD_AXIS_RIGHTX: return axe(g_lecture.right_x);
    case SDL_GAMEPAD_AXIS_RIGHTY: return axe(g_lecture.right_y);
    case SDL_GAMEPAD_AXIS_LEFT_TRIGGER: return gachette(g_lecture.l2);
    case SDL_GAMEPAD_AXIS_RIGHT_TRIGGER: return gachette(g_lecture.r2);
    default: return 0;
    }
}
bool SDL_RumbleGamepad(SDL_Gamepad* g, Uint16 basse, Uint16 haute, Uint32) {
    if (!g) return false;
    pad_vibrate(basse / 65535.0f, haute / 65535.0f);
    return true;
}
const char* SDL_GetGamepadName(SDL_Gamepad*) { return "DualSense (PS5)"; }
SDL_GamepadType SDL_GetGamepadType(SDL_Gamepad*) { return SDL_GAMEPAD_TYPE_PS5; }

// ------------------------------------------------------------------------------------------------- dlopen / dlsym
// Table des noms que le runtime cherche à l'exécution (plat_ps5.h redirige dlopen/dlsym/dlclose/dlerror ici).
void* sfx_ps5_dlopen(const char* nom, int) {
    if (nom && (!strcmp(nom, "libvulkan.so.1") || !strcmp(nom, "libvulkan.so"))) return (void*)&vk_icdGetInstanceProcAddr;
    erreur("%s : pas de bibliothèque partagée sur la console", nom ? nom : "(null)");
    return nullptr;
}
void* sfx_ps5_dlsym(void* module, const char* nom) {
    if (!nom) return nullptr;
    if (module == (void*)&vk_icdGetInstanceProcAddr)
        return !strcmp(nom, "vkGetInstanceProcAddr") ? (void*)&vk_icdGetInstanceProcAddr : nullptr;
    static const struct {
        const char* nom;
        void* f;
    } table[] = {
#define F(n) {#n, (void*)&n}
        F(SDL_Init), F(SDL_SetHint), F(SDL_GetError), F(SDL_GetVersion), F(SDL_PumpEvents), F(SDL_UpdateGamepads),
        F(SDL_GetGamepads), F(SDL_OpenGamepad), F(SDL_CloseGamepad), F(SDL_GamepadConnected), F(SDL_GetGamepadButton),
        F(SDL_GetGamepadAxis), F(SDL_RumbleGamepad), F(SDL_GetGamepadName), F(SDL_GetGamepadType), F(SDL_free),
#undef F
    };
    for (const auto& e : table)
        if (!strcmp(e.nom, nom)) return e.f;
    erreur("%s : introuvable", nom);
    return nullptr;
}
int sfx_ps5_dlclose(void*) { return 0; }
char* sfx_ps5_dlerror(void) { return t_erreur.empty() ? nullptr : (char*)t_erreur.c_str(); }

}  // extern "C"
