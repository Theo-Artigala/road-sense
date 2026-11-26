// Page « Inscription » : validation au fil de la saisie, jalons qui avancent,
// création de la clé (POST /api/inscription) puis test réel de la clé.

(() => {
  const formulaire = document.getElementById("formulaire");
  if (!formulaire) return;
  const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const jalons = document.getElementById("jalons");
  const bouton = document.getElementById("envoyer");
  const libelle = bouton.querySelector(".libelle");
  const erreurGenerale = document.getElementById("erreur-formulaire");
  const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/;

  // offre présélectionnée depuis l'accueil (?offre=licence…)
  const offreDemandee = new URLSearchParams(location.search).get("offre");
  const radioOffre = offreDemandee && formulaire.querySelector(`input[name="offre"][value="${CSS.escape(offreDemandee)}"]`);
  if (radioOffre) radioOffre.checked = true;

  const valeur = (nom) => (formulaire.elements[nom].value || "").trim();
  const regles = {
    nom: () => valeur("nom").length >= 2,
    entreprise: () => valeur("entreprise").length >= 2,
    email: () => EMAIL.test(valeur("email")),
  };
  const touche = new Set();

  function verifierChamp(nom, forcer = false) {
    const champ = document.getElementById(`champ-${nom}`);
    const ok = regles[nom]();
    const afficher = !ok && (forcer || touche.has(nom));
    champ.toggleAttribute("data-erreur", afficher);
    formulaire.elements[nom].setAttribute("aria-invalid", String(afficher));
    formulaire.elements[nom].setAttribute("aria-describedby", afficher ? `message-${nom}` : "");
    return ok;
  }

  // les jalons se remplissent au fil de la saisie
  function majJalons(cleCreee = false) {
    const etats = {
      offre: !!formulaire.querySelector('input[name="offre"]:checked'),
      profil: !!formulaire.querySelector('input[name="profil"]:checked'),
      coordonnees: regles.nom() && regles.entreprise() && regles.email(),
      cle: cleCreee,
    };
    let faits = 0;
    for (const li of jalons.children) {
      const fait = etats[li.dataset.jalon];
      li.toggleAttribute("data-fait", fait);
      if (fait) faits++;
    }
    jalons.style.setProperty("--avance", (Math.max(0, faits - 1) / 3).toFixed(3));
  }

  formulaire.addEventListener("input", (e) => {
    const nom = e.target.name;
    if (regles[nom]) verifierChamp(nom);
    if (nom === "profil") document.getElementById("groupe-profil").removeAttribute("data-erreur");
    if (nom === "consentement") document.getElementById("case-consentement").removeAttribute("data-erreur");
    erreurGenerale.textContent = "";
    majJalons();
  });
  formulaire.addEventListener("focusout", (e) => {
    const nom = e.target.name;
    if (regles[nom] && valeur(nom)) {
      touche.add(nom);
      verifierChamp(nom);
    }
  });
  majJalons();

  function occupe(oui) {
    bouton.disabled = oui;
    const icone = bouton.querySelector("svg, .chargement");
    if (oui) {
      libelle.textContent = "Création de la clé…";
      icone.outerHTML = '<span class="chargement" aria-hidden="true"></span>';
    } else {
      libelle.textContent = "Créer ma clé";
      icone.outerHTML = '<svg aria-hidden="true"><use href="#i-fleche"/></svg>';
    }
  }

  formulaire.addEventListener("submit", async (e) => {
    e.preventDefault();
    let premierInvalide = null;

    for (const nom of Object.keys(regles)) {
      touche.add(nom);
      if (!verifierChamp(nom, true) && !premierInvalide) premierInvalide = formulaire.elements[nom];
    }
    const profil = formulaire.querySelector('input[name="profil"]:checked');
    if (!profil) {
      document.getElementById("groupe-profil").setAttribute("data-erreur", "");
      premierInvalide = premierInvalide || formulaire.querySelector('input[name="profil"]');
    }
    const consentement = document.getElementById("consentement");
    if (!consentement.checked) {
      document.getElementById("case-consentement").setAttribute("data-erreur", "");
      erreurGenerale.textContent = "Cochez la case de consentement pour créer la clé.";
      premierInvalide = premierInvalide || consentement;
    }
    if (premierInvalide) {
      premierInvalide.focus();
      return;
    }

    occupe(true);
    const corps = {
      nom: valeur("nom"),
      entreprise: valeur("entreprise"),
      email: valeur("email"),
      profil: profil.value,
      offre: formulaire.querySelector('input[name="offre"]:checked').value,
      consentement: true,
    };

    try {
      const reponse = await fetch("/api/inscription", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(corps),
      });
      const json = await reponse.json().catch(() => ({}));
      if (!reponse.ok) {
        const detail = typeof json.detail === "string" ? json.detail : "Certaines informations sont invalides.";
        throw new Error(detail);
      }
      afficherCle(json);
    } catch (erreur) {
      erreurGenerale.textContent = erreur.message === "Failed to fetch"
        ? "Serveur injoignable. Vérifiez que « python -m web.app » tourne, puis réessayez."
        : erreur.message;
      occupe(false);
    }
  });

  // -------------------------------------------------------------------------
  // Succès : la clé s'affiche en « se décodant », puis on peut la tester
  // -------------------------------------------------------------------------
  function decoder(element, texte) {
    if (reduit) {
      element.textContent = texte;
      return;
    }
    const signes = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    const debut = performance.now();
    const duree = 900;
    const etape = (t) => {
      const k = Math.min(1, (t - debut) / duree);
      const fixes = Math.floor(k * texte.length);
      let s = texte.slice(0, fixes);
      for (let i = fixes; i < texte.length; i++) s += signes[(Math.random() * signes.length) | 0];
      element.textContent = s;
      if (k < 1) requestAnimationFrame(etape);
    };
    requestAnimationFrame(etape);
  }

  function afficherCle({ cle, entreprise }) {
    const zone = document.getElementById("zone-formulaire");
    const carte = document.getElementById("modele-cle").content.firstElementChild.cloneNode(true);
    carte.querySelector(".cle-entreprise").textContent = entreprise;
    carte.querySelector("#cle-curl").textContent =
      `curl -X POST ${location.origin}/api/predict \\\n  -H "X-API-Key: ${cle}" \\\n  -F "image=@panneau.png"`;
    zone.replaceChildren(carte);
    decoder(carte.querySelector("#cle-texte"), cle);
    majJalons(true);
    carte.focus({ preventScroll: true });
    if (window.defilerVers) window.defilerVers(carte.getBoundingClientRect().top + scrollY - 120);

    const sortie = carte.querySelector("#cle-test");
    carte.querySelector("#tester-cle").addEventListener("click", async () => {
      sortie.removeAttribute("data-ok");
      sortie.removeAttribute("data-ko");
      sortie.textContent = "Envoi d'un panneau Stop avec votre clé…";
      try {
        const image = await fetch("/static/img/exemples/classe_14.png").then((r) => r.blob());
        const donnees = new FormData();
        donnees.append("image", image, "classe_14.png");
        const reponse = await fetch("/api/predict", { method: "POST", headers: { "X-API-Key": cle }, body: donnees });
        const json = await reponse.json();
        if (!reponse.ok) throw new Error(json.detail || "Erreur du serveur");
        sortie.dataset.ok = "";
        const conf = json.confiance >= 0.99995 ? "> 99,99 %" : (json.confiance * 100).toFixed(2).replace(".", ",") + " %";
        sortie.textContent = `Clé acceptée. Réponse : « ${json.nom} », confiance ${conf}, ${json.latence_ms.toFixed(2).replace(".", ",")} ms.`;
      } catch (erreur) {
        sortie.dataset.ko = "";
        sortie.textContent = `Échec : ${erreur.message}`;
      }
    });
  }
})();
