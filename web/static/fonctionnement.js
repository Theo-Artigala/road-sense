// Page « Fonctionnement » : chaque étape du trajet s'anime selon sa position
// à l'écran (--q de 0 à 1), et l'étape 4 pixellise réellement l'image.

(() => {
  const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const borner = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));

  const trajet = document.getElementById("trajet");
  if (!trajet) return;
  const visuels = [...trajet.querySelectorAll(".etape-visuel")];

  // pixellisation : de 128 × 128 à 32 × 32, comme le prétraitement du modèle
  const toile = document.getElementById("pixellisation");
  const sortie = document.getElementById("resolution");
  const ctx = toile.getContext("2d");
  const image = new Image();
  image.src = "/static/img/exemples/classe_14.png";
  let resolution = 0;

  function pixelliser(q) {
    if (!image.complete || !image.naturalWidth) return;
    const r = Math.round(128 - borner(q) * 96);
    if (r === resolution) return;
    resolution = r;
    toile.width = r;
    toile.height = r;
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(image, 0, 0, r, r);
    sortie.textContent = `${r} × ${r}`;
  }
  image.decode().then(() => pixelliser(reduit ? 1 : 0)).catch(() => {});

  trajet._surProgres = () => {
    const largeur = innerWidth;
    for (const v of visuels) {
      const r = v.getBoundingClientRect();
      // 0 quand l'étape entre par la droite, 1 quand elle est entièrement visible
      const q = reduit ? 1 : borner((largeur * 0.95 - r.left) / (r.width * 0.9));
      v.style.setProperty("--q", q.toFixed(3));
      if (v.querySelector("#pixellisation")) pixelliser(q);
    }
  };
  if (window.surScrollRoadSense) window.surScrollRoadSense();
})();
