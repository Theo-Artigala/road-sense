// Logique de la page « Démo client » — JavaScript pur, sans librairie.

const champFichier = document.getElementById("fichier");
const boutonEnvoyer = document.getElementById("envoyer");
const apercu = document.getElementById("apercu");
const sortie = document.getElementById("sortie");

// Affiche l'image choisie dans l'aperçu
function afficherApercu(blob) {
  apercu.src = URL.createObjectURL(blob);
}

// Envoie l'image au serveur et affiche la réponse
async function classifier(blob, nomFichier) {
  sortie.innerHTML = "<p>Prédiction en cours…</p>";
  const donnees = new FormData();
  donnees.append("image", blob, nomFichier);

  try {
    const debut = performance.now();
    const reponse = await fetch("/api/predict", { method: "POST", body: donnees });
    const allerRetour = performance.now() - debut;
    const json = await reponse.json();
    if (!reponse.ok) {
      throw new Error(json.detail || "Erreur du serveur");
    }
    sortie.innerHTML = `
      <dl>
        <dt>Classe</dt><dd>${json.classe}</dd>
        <dt>Panneau</dt><dd>${json.nom}</dd>
        <dt>Confiance</dt><dd>${(json.confiance * 100).toFixed(2)} %</dd>
        <dt>Latence modèle</dt><dd>${json.latence_ms.toFixed(2)} ms</dd>
        <dt>Aller-retour</dt><dd>${allerRetour.toFixed(0)} ms</dd>
      </dl>`;
  } catch (erreur) {
    sortie.innerHTML = `<p class="erreur">Erreur : ${erreur.message}</p>`;
  }
}

// 1) Image choisie par l'utilisateur
champFichier.addEventListener("change", () => {
  boutonEnvoyer.disabled = champFichier.files.length === 0;
  if (champFichier.files.length > 0) {
    afficherApercu(champFichier.files[0]);
  }
});

document.getElementById("formulaire").addEventListener("submit", (evenement) => {
  evenement.preventDefault();
  const fichier = champFichier.files[0];
  if (fichier) {
    classifier(fichier, fichier.name);
  }
});

// 2) Clic sur une image d'exemple : on la télécharge puis on l'envoie
document.getElementById("exemples").addEventListener("click", async (evenement) => {
  const bouton = evenement.target.closest("button");
  if (!bouton) return;
  const reponse = await fetch(bouton.dataset.src);
  const blob = await reponse.blob();
  afficherApercu(blob);
  classifier(blob, bouton.dataset.src.split("/").pop());
});
