// Le « lecteur » de la page démo : montre ce que voit le modèle (l'image réduite
// en 32 × 32), puis peint le résultat renvoyé par l'API. JavaScript pur.

const MOUVEMENT_REDUIT = window.matchMedia("(prefers-reduced-motion: reduce)");
const DUREE_BALAYAGE = 700; // doit correspondre à la transition CSS de .lecteur-pixels
const DUREE_SORTIE = 150;

const attendre = (ms) => new Promise((r) => setTimeout(r, ms));
const image_suivante = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

function formaterPourcentage(valeur) {
  if (valeur >= 0.99995) return "> 99,99 %";
  if (valeur < 0.0001) return "< 0,01 %";
  return (valeur * 100).toFixed(2).replace(".", ",") + " %";
}

function formaterMs(valeur) {
  return valeur.toFixed(valeur < 10 ? 2 : 0).replace(".", ",") + " ms";
}

class Lecteur {
  constructor(racine) {
    this.racine = racine;
    this.source = racine.querySelector(".lecteur-source");
    this.pixels = racine.querySelector(".lecteur-pixels");
    this.sortie = racine.querySelector(".lecteur-sortie");
    this.contexte = this.pixels.getContext("2d");
    this.jeton = 0;
  }

  set phase(valeur) {
    this.racine.dataset.phase = valeur;
  }

  // Réduit l'image en 32 × 32 comme le prétraitement du modèle (Resize((32, 32)))
  dessinerPixels(image) {
    this.contexte.imageSmoothingEnabled = true;
    this.contexte.imageSmoothingQuality = "high";
    this.contexte.clearRect(0, 0, 32, 32);
    this.contexte.drawImage(image, 0, 0, 32, 32);
  }

  // Affiche directement un état, sans animation (premier affichage)
  async afficherDirectement(url, alt, resultat) {
    const image = await this.charger(url);
    this.source.src = url;
    this.source.alt = alt;
    this.dessinerPixels(image);
    this.remplir(resultat);
    this.phase = "resultat";
  }

  async charger(url) {
    const image = new Image();
    image.src = url;
    await image.decode();
    return image;
  }

  /**
   * Lit une image : sortie de l'ancienne, balayage, puis résultat.
   * `obtenirResultat` est une fonction qui renvoie une promesse (appel API ou donnée connue).
   * `changerImage` (optionnel) permet à l'appelant d'envelopper le changement d'image
   * dans une View Transition.
   */
  async lire({ url, alt, obtenirResultat, changerImage }) {
    const jeton = ++this.jeton;
    const promesseResultat = obtenirResultat();
    promesseResultat.catch(() => {}); // l'erreur est traitée plus bas

    const image = await this.charger(url).catch(() => null);
    if (jeton !== this.jeton) return;

    const ancienne = this.racine.dataset.phase;
    if (!changerImage && ancienne !== "vide") {
      this.phase = "sortie";
      await attendre(DUREE_SORTIE);
      if (jeton !== this.jeton) return;
    }

    const appliquer = () => {
      this.source.src = url;
      this.source.alt = alt;
      if (image) this.dessinerPixels(image);
      this.phase = "source";
    };
    if (changerImage) await changerImage(appliquer);
    else appliquer();

    // on laisse le navigateur peindre l'état « source » avant de lancer le balayage
    void this.racine.offsetWidth;
    await image_suivante();
    if (jeton !== this.jeton) return;
    this.phase = "lecture";

    let resultat;
    let erreur;
    try {
      [resultat] = await Promise.all([promesseResultat, attendre(MOUVEMENT_REDUIT.matches ? 0 : DUREE_BALAYAGE)]);
    } catch (e) {
      erreur = e;
    }
    if (jeton !== this.jeton) return;

    if (erreur) {
      this.remplirErreur(erreur.message);
      this.phase = "erreur";
      return { erreur };
    }
    this.remplir(resultat);
    this.phase = "resultat";
    return { resultat };
  }

  remplir(r) {
    const faible = r.confiance < 0.6;
    this.racine.toggleAttribute("data-faible", faible);

    const meta = [`<span>Classe <b>${r.classe}</b></span>`, `<span>Confiance <b>${formaterPourcentage(r.confiance)}</b></span>`];
    if (r.latence_ms !== undefined) meta.push(`<span>Latence modèle <b>${formaterMs(r.latence_ms)}</b></span>`);
    if (r.aller_retour !== undefined) meta.push(`<span>Aller-retour <b>${formaterMs(r.aller_retour)}</b></span>`);

    let alerte = "";
    if (r.attendu && r.attendu !== r.nom) {
      alerte = `<p class="resultat-alerte"><svg aria-hidden="true"><use href="#i-alerte"/></svg>Erreur du modèle : c'était « ${echapper(r.attendu)} »</p>`;
    } else if (faible) {
      alerte = `<p class="resultat-alerte"><svg aria-hidden="true"><use href="#i-alerte"/></svg>Confiance faible : le modèle hésite</p>`;
    }

    this.sortie.innerHTML = `
      <p class="resultat-nom">${echapper(r.nom)}</p>
      <p class="resultat-meta">${meta.join("")}</p>
      <div class="jauge" role="meter" aria-label="Confiance" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(r.confiance * 100)}"><i style="--c:${r.confiance}"></i></div>
      ${alerte}
      ${r.top5 ? `<p class="top5-titre">Les 5 classes les plus probables</p><ol class="top5">${r.top5
        .map((t, i) => `<li style="--i:${i}"><span>${echapper(t.nom)}</span><b>${formaterPourcentage(t.confiance)}</b><i style="--v:${t.confiance}"></i></li>`)
        .join("")}</ol>` : ""}`;
  }

  remplirErreur(message) {
    this.racine.removeAttribute("data-faible");
    this.sortie.innerHTML = `<p class="resultat-erreur"><svg aria-hidden="true"><use href="#i-alerte"/></svg><span>${echapper(message)}</span></p>`;
  }
}

function echapper(texte) {
  return String(texte).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

window.Lecteur = Lecteur;
