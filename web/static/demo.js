// Logique de la page « Démo client » — JavaScript pur, sans librairie.
// S'appuie sur window.Lecteur (lecteur.js) pour l'affichage animé.

const lecteur = new window.Lecteur(document.getElementById("lecteur-demo"));
const champFichier = document.getElementById("fichier");
const depot = document.getElementById("depot");
const exemples = document.getElementById("exemples");
const journal = document.getElementById("journal");
const journalListe = document.getElementById("journal-liste");
const etatServeur = document.getElementById("etat-serveur");
const apercu = document.getElementById("apercu");

const TAILLE_MAX = 5 * 1024 * 1024; // même limite que le serveur
const ENTREES_JOURNAL = 5;
const mouvementReduit = window.matchMedia("(prefers-reduced-motion: reduce)");

let urlCourante = null;

// Envoie l'image au serveur et renvoie la réponse JSON (+ temps d'aller-retour)
async function predire(blob, nomFichier) {
  const donnees = new FormData();
  donnees.append("image", blob, nomFichier);

  const debut = performance.now();
  let reponse;
  try {
    reponse = await fetch("/api/predict", { method: "POST", body: donnees });
  } catch {
    throw new Error("Serveur injoignable. Vérifiez que « python -m web.app » tourne, puis réessayez.");
  }
  const allerRetour = performance.now() - debut;
  const json = await reponse.json().catch(() => ({}));
  if (!reponse.ok) {
    throw new Error(json.detail || `Erreur du serveur (${reponse.status}).`);
  }
  return { ...json, aller_retour: allerRetour };
}

// Transition partagée : la vignette cliquée « vole » jusqu'au cadre
function transitionDepuis(vignette) {
  if (!document.startViewTransition || mouvementReduit.matches || !vignette) return undefined;
  return async (appliquer) => {
    vignette.style.viewTransitionName = "panneau";
    const transition = document.startViewTransition(async () => {
      vignette.style.viewTransitionName = "";
      apercu.style.viewTransitionName = "panneau";
      appliquer();
      await apercu.decode().catch(() => {});
    });
    await transition.updateCallbackDone;
    transition.finished.finally(() => {
      apercu.style.viewTransitionName = "";
    });
  };
}

async function classifier(blob, nomFichier, { vignette = null, attendu } = {}) {
  if (blob.size > TAILLE_MAX) {
    lecteur.remplirErreur("Image trop lourde (5 Mo maximum).");
    lecteur.phase = "erreur";
    return;
  }
  if (blob.type && !blob.type.startsWith("image/")) {
    lecteur.remplirErreur("Ce fichier n'est pas une image. Formats acceptés : PNG, JPG, PPM…");
    lecteur.phase = "erreur";
    return;
  }

  // sur mobile, le résultat est sous les exemples : on l'amène à l'écran
  // (et on renonce alors à faire voler la vignette, qui sortirait de l'écran)
  const cadre = document.getElementById("lecteur-demo");
  const haut = cadre.getBoundingClientRect().top;
  if (haut > window.innerHeight * 0.55 || haut < -cadre.offsetHeight / 2) {
    vignette = null;
    cadre.scrollIntoView({ behavior: mouvementReduit.matches ? "auto" : "smooth", block: "start" });
  }

  if (urlCourante) URL.revokeObjectURL(urlCourante);
  const url = URL.createObjectURL(blob);
  urlCourante = url;

  const issue = await lecteur.lire({
    url,
    alt: `Image envoyée : ${nomFichier}`,
    obtenirResultat: () => predire(blob, nomFichier).then((r) => ({ ...r, attendu })),
    changerImage: transitionDepuis(vignette),
  });

  if (issue && issue.resultat) ajouterAuJournal(blob, issue.resultat);
}

function ajouterAuJournal(blob, r) {
  const ligne = document.createElement("li");
  const vignette = document.createElement("img");
  vignette.src = URL.createObjectURL(blob);
  vignette.alt = "";
  vignette.width = 36;
  vignette.height = 36;
  vignette.onload = () => URL.revokeObjectURL(vignette.src);

  const nom = document.createElement("span");
  nom.textContent = r.nom;

  const conf = document.createElement("span");
  conf.className = "conf" + (r.confiance < 0.6 ? " faible" : "");
  conf.textContent = r.confiance >= 0.99995 ? "> 99,99 %" : (r.confiance * 100).toFixed(1).replace(".", ",") + " %";

  ligne.append(vignette, nom, conf);
  journalListe.prepend(ligne);
  while (journalListe.children.length > ENTREES_JOURNAL) journalListe.lastElementChild.remove();
  journal.hidden = false;
}

function marquerExemple(bouton) {
  for (const b of exemples.querySelectorAll("button")) {
    b.setAttribute("aria-pressed", String(b === bouton));
  }
}

// 1) Fichier choisi : on classe tout de suite, sans bouton intermédiaire
champFichier.addEventListener("change", () => {
  const fichier = champFichier.files[0];
  if (!fichier) return;
  marquerExemple(null);
  classifier(fichier, fichier.name);
  champFichier.value = ""; // permet de renvoyer le même fichier
});

// 2) Glisser-déposer
let profondeur = 0;
depot.addEventListener("dragenter", (e) => {
  e.preventDefault();
  profondeur++;
  depot.toggleAttribute("data-survol", true);
});
depot.addEventListener("dragover", (e) => e.preventDefault());
depot.addEventListener("dragleave", () => {
  profondeur = Math.max(0, profondeur - 1);
  if (profondeur === 0) depot.removeAttribute("data-survol");
});
depot.addEventListener("drop", (e) => {
  e.preventDefault();
  profondeur = 0;
  depot.removeAttribute("data-survol");
  const fichier = e.dataTransfer.files[0];
  if (fichier) {
    marquerExemple(null);
    classifier(fichier, fichier.name);
  }
});

// 3) Coller une image (Ctrl + V)
document.addEventListener("paste", (e) => {
  const element = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith("image/"));
  if (!element) return;
  const fichier = element.getAsFile();
  marquerExemple(null);
  classifier(fichier, fichier.name || "image-collee.png");
});

// 4) Clic sur une image d'exemple : on la récupère puis on l'envoie
exemples.addEventListener("click", async (evenement) => {
  const bouton = evenement.target.closest("button");
  if (!bouton) return;
  marquerExemple(bouton);
  const reponse = await fetch(bouton.dataset.src);
  const blob = await reponse.blob();
  classifier(blob, bouton.dataset.src.split("/").pop(), {
    vignette: bouton.querySelector("img"),
    attendu: bouton.dataset.attendu,
  });
});

// 5) État du serveur : le modèle met environ 30 s à se charger au démarrage
async function verifierServeur(essai = 0) {
  try {
    const reponse = await fetch("/api/health", { cache: "no-store" });
    const json = await reponse.json();
    if (json.modele_charge) {
      etatServeur.dataset.etat = "ok";
      etatServeur.textContent = "Modèle chargé, prêt à lire.";
      return;
    }
    etatServeur.textContent = "Chargement du modèle…";
  } catch {
    etatServeur.dataset.etat = "ko";
    etatServeur.textContent = "Serveur injoignable. Lancez « python -m web.app ».";
  }
  if (essai < 10) setTimeout(() => verifierServeur(essai + 1), 3000);
}
verifierServeur();
