/* Service worker minimal du mode hors ligne (Lot 2, F1).
 *
 * Portée : / (ce fichier est servi sous /sw.js, avec compatibilité /recherche/sw.js).
 * Ce qui est mis en cache :
 * - la page Mes réponses consultées (/recherche/mes-reponses/) ;
 * - chaque page de réponse déjà ouverte (/recherche/questions/<id>/).
 * Rien d'autre n'est mis en cache, et rien n'est promis au-delà :
 * ce qui n'est pas téléchargé n'est pas disponible hors ligne.
 * La page Mes réponses consultées est servie en réseau d'abord
 * (version fraîche), avec repli sur le cache hors ligne. Les pages
 * de réponses, au contenu stable, sont servies depuis le cache
 * d'abord, puis mises à jour en arrière-plan quand le réseau
 * répond.
 */
const CACHE = "mizane-global-v1";

self.addEventListener("install", (evenement) => {
  evenement.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.add("/recherche/mes-reponses/"))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (evenement) => {
  evenement.waitUntil(
    caches
      .keys()
      .then((cles) =>
        Promise.all(
          cles
            .filter((cle) => cle !== CACHE)
            .map((cle) => caches.delete(cle))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (evenement) => {
  const url = new URL(evenement.request.url);
  if (evenement.request.method !== "GET") {
    return;
  }
  if (url.origin !== self.location.origin) {
    return;
  }
  if (url.pathname === "/recherche/mes-reponses/") {
    evenement.respondWith(
      fetch(evenement.request)
        .then((reponse) => {
          if (reponse && reponse.ok) {
            const copie = reponse.clone();
            caches
              .open(CACHE)
              .then((cache) => cache.put(evenement.request, copie));
          }
          return reponse;
        })
        .catch(() => caches.match(evenement.request))
    );
    return;
  }
  if (url.pathname.startsWith("/recherche/questions/")) {
    evenement.respondWith(
      caches.match(evenement.request).then((enCache) => {
        const reseau = fetch(evenement.request)
          .then((reponse) => {
            if (reponse && reponse.ok) {
              const copie = reponse.clone();
              caches
                .open(CACHE)
                .then((cache) => cache.put(evenement.request, copie));
            }
            return reponse;
          })
          .catch(() => enCache);
        return enCache || reseau;
      })
    );
    return;
  }
});
