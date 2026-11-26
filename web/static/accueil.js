// Accueil : la route en 3D (les panneaux défilent et sont lus au passage)
// et la roue des 43 panneaux pilotée par le scroll. JavaScript pur.

(() => {
  const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const borner = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));

  // Résultats réels du modèle sur les 8 images de test (python -m src.predict)
  const EXEMPLES = [
    { f: "14", classe: 14, nom: "Stop", conf: "> 99,99 %" },
    { f: "01", classe: 1, nom: "Limitation 30 km/h", conf: "> 99,99 %" },
    { f: "40", classe: 40, nom: "Carrefour giratoire", conf: "> 99,99 %" },
    { f: "13", classe: 13, nom: "Cédez le passage", conf: "> 99,99 %" },
    { f: "28", classe: 29, nom: "Débouché de cyclistes", conf: "46,87 % · c'était « enfants »", erreur: true },
    { f: "25", classe: 25, nom: "Travaux", conf: "> 99,99 %" },
    { f: "33", classe: 33, nom: "Tourner à droite", conf: "> 99,99 %" },
    { f: "17", classe: 17, nom: "Sens interdit", conf: "> 99,99 %" },
  ];

  // -------------------------------------------------------------------------
  // La route
  // -------------------------------------------------------------------------
  const scene = document.querySelector(".scene");
  const conteneur = document.getElementById("scene-panneaux");
  const tirets = scene && scene.querySelector(".route-tirets");

  if (scene && conteneur && tirets) {
    const F = 380; // distance focale (même valeur que la perspective CSS)
    const ESPACE = 950; // distance entre deux panneaux
    const ZMAX = ESPACE * EXEMPLES.length;
    const PERIODE = 600; // motif des tirets

    const panneaux = EXEMPLES.map((ex, i) => {
      const el = document.createElement("div");
      el.className = "passant";
      if (ex.erreur) el.dataset.erreur = "";
      el.innerHTML = `
        <img src="/static/img/exemples/classe_${ex.f}.png" alt="" width="64" height="64" decoding="async">
        <span class="passant-cadre"></span>
        <span class="passant-etiquette">${ex.nom}<small>Classe ${ex.classe} · ${ex.conf}</small></span>`;
      conteneur.append(el);
      return { el, z: ESPACE * (i + 0.6), cote: i % 2 ? 1 : -1, lu: false };
    });

    let L = 0, H = 0, k = 1;
    const mesurer = () => {
      L = scene.clientWidth;
      H = scene.clientHeight;
      k = H / 820;
    };
    mesurer();
    addEventListener("resize", mesurer);

    function placer(p) {
      const s = F / (F + p.z);
      const S = s * k;
      const vx = L / 2;
      const vy = H * 0.58; // même valeur que perspective-origin en CSS
      const ecart = 760; // au-delà des lignes de rive (la chaussée fait 1 050 unités de large)
      // sur grand écran, le texte occupe la gauche : tous les panneaux passent à droite
      const cote = L >= 768 ? 1 : p.cote;
      const x = vx + cote * ecart * s;
      const sol = vy + (H - vy) * s * 1.05;
      const tx = x - 100 * S;
      const ty = sol - 460 * S;
      p.el.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(${S.toFixed(4)})`;
      p.el.style.opacity = borner((s - 0.07) / 0.12).toFixed(3);
      p.el.style.zIndex = String(Math.round(s * 100));
      const lu = s > 0.3 && s < 1.6;
      if (lu !== p.lu) {
        p.lu = lu;
        p.el.toggleAttribute("data-lu", lu);
      }
    }

    let decalage = 0;
    let vitesse = 0.75; // unités par milliseconde
    let elan = 0;
    let dernierY = scrollY;
    let derniere = performance.now();
    let visible = true;
    let tourne = false;

    addEventListener("scroll", () => {
      const dy = Math.abs(scrollY - dernierY);
      dernierY = scrollY;
      elan = Math.min(5, elan + dy * 0.02);
    }, { passive: true });

    function image(t) {
      if (!visible || document.hidden) { tourne = false; return; }
      const dt = Math.min(50, t - derniere);
      derniere = t;
      elan *= 0.94;
      vitesse += (0.75 * (1 + elan) - vitesse) * 0.08;
      const pas = vitesse * dt;

      decalage = (decalage + pas) % PERIODE;
      tirets.style.transform = `translate3d(0, ${decalage.toFixed(1)}px, 0)`;

      // panneaux masqués sur mobile : on ne calcule rien pour eux
      if (L >= 768) for (const p of panneaux) {
        p.z -= pas;
        if (p.z < -F * 0.62) p.z += ZMAX;
        placer(p);
      }
      requestAnimationFrame(image);
    }

    function demarrer() {
      if (tourne || reduit) return;
      tourne = true;
      derniere = performance.now();
      requestAnimationFrame(image);
    }

    // première image (et image fixe si mouvement réduit)
    panneaux.forEach(placer);

    new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible) demarrer();
    }).observe(scene);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) demarrer(); });
  }

  // -------------------------------------------------------------------------
  // La roue des 43 panneaux
  // -------------------------------------------------------------------------
  const CLASSES = [
    "Limitation de vitesse 20 km/h", "Limitation de vitesse 30 km/h", "Limitation de vitesse 50 km/h",
    "Limitation de vitesse 60 km/h", "Limitation de vitesse 70 km/h", "Limitation de vitesse 80 km/h",
    "Fin de limitation 80 km/h", "Limitation de vitesse 100 km/h", "Limitation de vitesse 120 km/h",
    "Interdiction de dépasser", "Interdiction de dépasser pour les plus de 3,5 t", "Priorité à l'intersection suivante",
    "Route prioritaire", "Cédez le passage", "Stop", "Circulation interdite", "Interdit aux véhicules de plus de 3,5 t",
    "Sens interdit", "Danger (autres dangers)", "Virage dangereux à gauche", "Virage dangereux à droite",
    "Succession de virages", "Chaussée déformée", "Chaussée glissante", "Chaussée rétrécie par la droite", "Travaux",
    "Feux tricolores", "Passage piétons", "Endroit fréquenté par les enfants", "Débouché de cyclistes",
    "Risque de neige ou de verglas", "Passage d'animaux sauvages", "Fin de toutes les interdictions",
    "Tourner à droite", "Tourner à gauche", "Tout droit obligatoire", "Tout droit ou à droite", "Tout droit ou à gauche",
    "Contournement par la droite", "Contournement par la gauche", "Carrefour à sens giratoire",
    "Fin d'interdiction de dépasser", "Fin d'interdiction de dépasser pour les plus de 3,5 t",
  ];

  const roue = document.getElementById("roue");
  const anneau = document.getElementById("roue-anneau");
  if (roue && anneau) {
    const N = CLASSES.length;
    const PAS = 360 / N;
    const numero = document.getElementById("roue-numero");
    const nom = document.getElementById("roue-nom");

    const labels = CLASSES.map((c, i) => {
      const el = document.createElement("div");
      el.className = "roue-label";
      el.style.transform = `rotate(${(i * PAS).toFixed(3)}deg)`;
      el.innerHTML = `<span>${c}</span>`;
      anneau.append(el);
      return el;
    });

    let cible = 0;
    let actuelle = 0;
    let actif = -1;
    let anime = false;

    function dessiner() {
      actuelle += (cible - actuelle) * (reduit ? 1 : 0.14);
      if (Math.abs(cible - actuelle) < 0.002) actuelle = cible;
      // la classe « actuelle » arrive en face du repère (à gauche, 180°)
      const rotation = 180 - actuelle * PAS;
      anneau.style.transform = `rotate(${rotation.toFixed(3)}deg)`;

      for (let i = 0; i < N; i++) {
        const a = (((rotation + i * PAS) % 360) + 360) % 360;
        const retourne = a > 90 && a < 270;
        if (labels[i]._r !== retourne) {
          labels[i]._r = retourne;
          labels[i].toggleAttribute("data-flip", retourne);
        }
      }

      const i = Math.round(actuelle);
      if (i !== actif) {
        if (labels[actif]) labels[actif].removeAttribute("data-actif");
        actif = i;
        labels[i].setAttribute("data-actif", "");
        numero.textContent = String(i).padStart(2, "0");
        nom.textContent = CLASSES[i];
      }

      if (actuelle !== cible) requestAnimationFrame(dessiner);
      else anime = false;
    }

    roue._surProgres = (p) => {
      cible = borner(p) * (N - 1);
      if (!anime) {
        anime = true;
        requestAnimationFrame(dessiner);
      }
    };
    roue._surProgres(0);
    if (window.surScrollRoadSense) window.surScrollRoadSense();
  }
})();
