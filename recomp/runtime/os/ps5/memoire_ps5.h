// Portage PS5 : la mémoire du jeu et les piles en mémoire directe (os/ps5/memoire_ps5.cpp).
#pragma once
#include <cstddef>
#include <cstdint>

namespace hos {
namespace ps5mem {

// Zone du jeu [debut, fin) : réservée sans mémoire derrière (mem_init).
bool reserver(uint64_t debut, uint64_t fin);
// Plage engagée par le jeu : adossée tout de suite, ou à son premier accès si a_la_demande (mem_commit_lazy).
bool engager(uint64_t a, uint64_t b, bool a_la_demande);
// Plage rendue par le jeu : ses unités entières retournent au réservoir, les bords se relisent à zéro.
void rendre(uint64_t a, uint64_t b);
// Plage qui doit lire zéro sans perdre sa mémoire (importée par le GPU) : remise à zéro sur place.
void effacer(uint64_t a, uint64_t b);
// Avant une écriture du noyau ou du GPU (lecture de fichier, IPC, import Vulkan) : adossée maintenant.
bool assurer(uint64_t a, uint64_t n);
// Faute à addr (gestionnaire de signaux) : vrai si une unité engagée vient d'être adossée (ou l'était déjà), l'accès
// peut reprendre ; faux sinon (vraie faute du jeu).
bool faute(uint64_t addr);
// Pour le journal : octets adossés (jeu, piles) et mémoire directe encore libre.
void stats(uint64_t* jeu, uint64_t* piles, uint64_t* libre);

// Début d'un fil hôte : pile de secours pour le gestionnaire de signaux (une faute de croissance de pile se traite
// sur une autre pile).
void fil_debut();

}  // namespace ps5mem
}  // namespace hos
