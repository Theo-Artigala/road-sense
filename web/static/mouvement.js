// Moteur de mouvement RoadSense — JavaScript pur, sans librairie.
// Défilement amorti, progression au scroll, thèmes de couleur, apparitions,
// compteurs, ruban de panneaux, inclinaison des cartes, curseur, menu mobile.
// Tout s'arrête ou se simplifie avec prefers-reduced-motion.

(() => {
  const racine = document.documentElement;
  const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const pointeurFin = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const borner = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];

  // -------------------------------------------------------------------------
  // 1. Défilement amorti à la molette (ordinateur uniquement)
  // -------------------------------------------------------------------------
  let cible = scrollY;
  let courant = scrollY;
  let amortiActif = false;
  const amortiPossible = pointeurFin && !reduit;

  function boucleAmortie() {
    courant += (cible - courant) * 0.11;
    if (Math.abs(cible - courant) < 0.5) courant = cible;
    scrollTo({ top: courant, behavior: "instant" });
    if (courant !== cible) requestAnimationFrame(boucleAmortie);
    else amortiActif = false;
  }

  function defilerVers(y) {
    const max = racine.scrollHeight - innerHeight;
    cible = borner(y, 0, max);
    if (!amortiPossible) {
      scrollTo({ top: cible, behavior: reduit ? "instant" : "smooth" });
      return;
    }
    if (!amortiActif) {
      amortiActif = true;
      courant = scrollY;
      requestAnimationFrame(boucleAmortie);
    }
  }
  window.defilerVers = defilerVers;

  if (amortiPossible) {
    addEventListener(
      "wheel",
      (e) => {
        if (e.ctrlKey || e.defaultPrevented || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
        if (e.target.closest("textarea, select, [data-defilement-natif]")) return;
        e.preventDefault();
        const facteur = e.deltaMode === 1 ? 32 : e.deltaMode === 2 ? innerHeight : 1;
        if (!amortiActif) cible = scrollY;
        defilerVers(cible + e.deltaY * facteur);
      },
      { passive: false }
    );
    // clavier, barre de défilement, ancres : on se resynchronise
    addEventListener("scroll", () => {
      if (!amortiActif) cible = courant = scrollY;
    });
  }

  // ancres internes : défilement amorti aussi
  document.addEventListener("click", (e) => {
    const lien = e.target.closest('a[href^="#"]');
    if (!lien || lien.getAttribute("href").length < 2) return;
    const dest = document.querySelector(lien.getAttribute("href"));
    if (!dest) return;
    e.preventDefault();
    defilerVers(dest.getBoundingClientRect().top + scrollY - 80);
    dest.setAttribute("tabindex", "-1");
    dest.focus({ preventScroll: true });
  });

  // -------------------------------------------------------------------------
  // 1 bis. Lettrage peint : l'étirement vertical (transform) ne prend pas de
  // place dans la page. On réserve au-dessus de chaque titre la hauteur
  // ajoutée, mesurée sur le titre réel (une ou plusieurs lignes).
  // -------------------------------------------------------------------------
  function compenserPeint() {
    for (const el of $$(".peint")) {
      if (!el.offsetHeight) continue;
      const cs = getComputedStyle(el);
      const etire = parseFloat(cs.getPropertyValue("--etire")) || 1;
      const parent = el.parentElement;
      const empile = parent.classList.contains("lignes") && getComputedStyle(parent).display !== "flex"
        && el.previousElementSibling && el.previousElementSibling.classList.contains("peint");
      const ecart = empile ? parseFloat(cs.fontSize) * 0.1 : 0;
      el.style.marginTop = `${((etire - 1) * el.offsetHeight + ecart).toFixed(1)}px`;
    }
  }
  compenserPeint();
  let minuteurPeint;
  addEventListener("resize", () => {
    clearTimeout(minuteurPeint);
    minuteurPeint = setTimeout(compenserPeint, 120);
  });
  window.compenserPeint = compenserPeint;

  // -------------------------------------------------------------------------
  // 2. Découpage en mots pour les textes qui se révèlent au scroll
  // -------------------------------------------------------------------------
  for (const bloc of $$("[data-mots]")) {
    const mots = bloc.textContent.trim().split(/\s+/);
    bloc.setAttribute("aria-label", bloc.textContent.trim());
    bloc.innerHTML = mots
      .map((m, i) => `<span class="mot" aria-hidden="true" style="--i:${i}">${m}</span>`)
      .join(" ");
    bloc.style.setProperty("--n", mots.length);
  }

  // -------------------------------------------------------------------------
  // 3. Progression au scroll : --p de 0 à 1 sur chaque élément concerné
  //    data-progress : traversée de l'écran ; data-epingle : section collante
  // -------------------------------------------------------------------------
  const suivis = $$("[data-progress], [data-epingle]");
  const rotations = $$("[data-rotation]");
  const parallaxes = $$("[data-parallaxe]");
  const barre = document.querySelector(".progression");
  const entete = document.querySelector(".entete");
  let dernierY = scrollY;
  let vitesse = 0;
  let enAttente = false;

  function surScroll() {
    enAttente = false;
    const y = scrollY;
    const h = innerHeight;
    vitesse = y - dernierY;
    dernierY = y;

    for (const el of suivis) {
      const r = el.getBoundingClientRect();
      if (r.bottom < -h || r.top > 2 * h) continue;
      let p;
      if (el.hasAttribute("data-epingle")) p = borner(-r.top / Math.max(1, r.height - h));
      else if (el.dataset.progress === "sortie") p = borner(-r.top / Math.max(1, r.height));
      else p = borner((h - r.top) / (h + r.height));
      el.style.setProperty("--p", p.toFixed(4));
      if (el._surProgres) el._surProgres(p);
    }

    if (!reduit) {
      for (const el of rotations) {
        el.style.transform = `rotate(${(y * parseFloat(el.dataset.rotation)).toFixed(2)}deg)`;
      }
      for (const el of parallaxes) {
        const r = el.getBoundingClientRect();
        const decalage = (r.top + r.height / 2 - h / 2) * parseFloat(el.dataset.parallaxe);
        el.style.transform = `translate3d(0, ${decalage.toFixed(1)}px, 0)`;
      }
    }

    if (barre) {
      const total = racine.scrollHeight - h;
      barre.style.transform = `scaleX(${total > 0 ? (y / total).toFixed(4) : 0})`;
    }

    if (entete) {
      entete.toggleAttribute("data-defile", y > 40);
      // l'en-tête se range quand on descend, revient quand on remonte
      if (y > 400 && vitesse > 4 && !entete.matches(":focus-within") && !racine.hasAttribute("data-menu")) entete.setAttribute("data-cache", "");
      else if (vitesse < -4 || y < 400) entete.removeAttribute("data-cache");
    }
  }

  function demanderScroll() {
    if (!enAttente) {
      enAttente = true;
      requestAnimationFrame(surScroll);
    }
  }
  addEventListener("scroll", demanderScroll, { passive: true });
  addEventListener("resize", demanderScroll);
  surScroll();
  window.surScrollRoadSense = demanderScroll;

  // -------------------------------------------------------------------------
  // 4. Thèmes de couleur : la page change de teinte selon la section au centre
  // -------------------------------------------------------------------------
  const sectionsTheme = $$("[data-theme]");
  if (sectionsTheme.length) {
    const observateur = new IntersectionObserver(
      (entrees) => {
        for (const e of entrees) {
          if (e.isIntersecting) document.body.dataset.theme = e.target.dataset.theme;
        }
      },
      { rootMargin: "-48% 0px -48% 0px" }
    );
    sectionsTheme.forEach((s) => observateur.observe(s));
  }

  // -------------------------------------------------------------------------
  // 5. Apparitions et compteurs
  // -------------------------------------------------------------------------
  const formatFr = (v, dec) =>
    v.toLocaleString("fr-FR", { minimumFractionDigits: dec, maximumFractionDigits: dec }).replace(/ /g, " ");

  function compter(el) {
    const fin = parseFloat(el.dataset.compte);
    const dec = parseInt(el.dataset.decimales || "0", 10);
    const duree = parseInt(el.dataset.duree || "1600", 10);
    if (reduit) {
      el.textContent = formatFr(fin, dec);
      return;
    }
    const debut = performance.now();
    const etape = (t) => {
      const k = borner((t - debut) / duree);
      const e = 1 - Math.pow(1 - k, 4);
      el.textContent = formatFr(fin * e, dec);
      if (k < 1) requestAnimationFrame(etape);
    };
    requestAnimationFrame(etape);
  }

  const apparitions = new IntersectionObserver(
    (entrees) => {
      for (const e of entrees) {
        if (!e.isIntersecting) continue;
        e.target.classList.add("visible");
        if (e.target.dataset.compte) compter(e.target);
        for (const c of $$("[data-compte]", e.target)) compter(c);
        apparitions.unobserve(e.target);
      }
    },
    { rootMargin: "0px 0px -12% 0px" }
  );
  $$("[data-reveal], [data-compte]").forEach((el) => {
    if (el.closest("[data-reveal]") && el.hasAttribute("data-compte") && !el.hasAttribute("data-reveal")) return;
    apparitions.observe(el);
  });

  // -------------------------------------------------------------------------
  // 6. Ruban de panneaux : défile en continu, accéléré et inversé par le scroll
  // -------------------------------------------------------------------------
  for (const ruban of $$(".ruban")) {
    const piste = ruban.querySelector(".ruban-piste");
    if (!piste || reduit) continue;
    piste.innerHTML += piste.innerHTML; // deux copies pour une boucle sans couture
    let x = 0;
    let sens = -1;
    let elan = 0;
    let visible = false;
    let derniere = performance.now();
    new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible) {
        derniere = performance.now();
        requestAnimationFrame(tourner);
      }
    }).observe(ruban);

    function tourner(t) {
      if (!visible || document.hidden) return;
      const dt = Math.min(64, t - derniere);
      derniere = t;
      if (Math.abs(vitesse) > 1) sens = vitesse > 0 ? -1 : 1;
      elan += (Math.min(40, Math.abs(vitesse)) - elan) * 0.08;
      vitesse *= 0.9;
      const moitie = piste.scrollWidth / 2;
      x += sens * (0.06 + elan * 0.03) * dt * (parseFloat(ruban.dataset.vitesse || "1"));
      if (x <= -moitie) x += moitie;
      if (x > 0) x -= moitie;
      piste.style.transform = `translate3d(${x.toFixed(2)}px, 0, 0) skewX(${(sens * -elan * 0.35).toFixed(2)}deg)`;
      requestAnimationFrame(tourner);
    }
  }

  // -------------------------------------------------------------------------
  // 7. Cartes inclinables et boutons aimantés (souris uniquement)
  // -------------------------------------------------------------------------
  if (pointeurFin && !reduit) {
    for (const carte of $$("[data-tilt]")) {
      let rx = 0, ry = 0, cx = 0, cy = 0, anim = false;
      const boucle = () => {
        rx += (cx - rx) * 0.12;
        ry += (cy - ry) * 0.12;
        carte.style.transform = `perspective(900px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`;
        if (Math.abs(cx - rx) > 0.01 || Math.abs(cy - ry) > 0.01) requestAnimationFrame(boucle);
        else anim = false;
      };
      const lancer = () => { if (!anim) { anim = true; requestAnimationFrame(boucle); } };
      carte.addEventListener("pointermove", (e) => {
        const r = carte.getBoundingClientRect();
        const px = (e.clientX - r.left) / r.width;
        const py = (e.clientY - r.top) / r.height;
        cy = (px - 0.5) * 10;
        cx = (0.5 - py) * 8;
        carte.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
        carte.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
        lancer();
      });
      carte.addEventListener("pointerleave", () => { cx = cy = 0; lancer(); });
    }

    for (const el of $$("[data-aimant]")) {
      el.addEventListener("pointermove", (e) => {
        const r = el.getBoundingClientRect();
        const dx = e.clientX - (r.left + r.width / 2);
        const dy = e.clientY - (r.top + r.height / 2);
        el.style.translate = `${(dx * 0.22).toFixed(1)}px ${(dy * 0.3).toFixed(1)}px`;
      });
      el.addEventListener("pointerleave", () => { el.style.translate = "0 0"; });
    }

    // curseur : un anneau qui suit avec retard et grossit sur ce qui se clique
    const anneau = document.createElement("div");
    anneau.className = "curseur";
    anneau.setAttribute("aria-hidden", "true");
    document.body.append(anneau);
    let ax = innerWidth / 2, ay = innerHeight / 2, sx = ax, sy = ay, actif = false;
    const suivre = () => {
      ax += (sx - ax) * 0.2;
      ay += (sy - ay) * 0.2;
      anneau.style.transform = `translate3d(${ax.toFixed(1)}px, ${ay.toFixed(1)}px, 0)`;
      if (Math.abs(sx - ax) > 0.1 || Math.abs(sy - ay) > 0.1) requestAnimationFrame(suivre);
      else actif = false;
    };
    addEventListener("pointermove", (e) => {
      sx = e.clientX;
      sy = e.clientY;
      anneau.dataset.visible = "";
      anneau.toggleAttribute("data-survol", !!e.target.closest("a, button, label, input, select, [data-tilt]"));
      if (!actif) { actif = true; requestAnimationFrame(suivre); }
    }, { passive: true });
    document.addEventListener("pointerleave", () => anneau.removeAttribute("data-visible"));
    addEventListener("pointerdown", () => anneau.setAttribute("data-appui", ""));
    addEventListener("pointerup", () => anneau.removeAttribute("data-appui"));
  }

  // -------------------------------------------------------------------------
  // 8. Boutons « Copier » (le libellé se fond en « Copié »)
  // -------------------------------------------------------------------------
  document.addEventListener("click", async (e) => {
    const bouton = e.target.closest("[data-copier]");
    if (!bouton) return;
    const source = document.querySelector(bouton.dataset.copier);
    if (!source) return;
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
      bouton.setAttribute("data-copie", "");
      clearTimeout(bouton._minuteur);
      bouton._minuteur = setTimeout(() => bouton.removeAttribute("data-copie"), 1600);
    } catch {
      // presse-papiers refusé : on sélectionne le texte pour une copie manuelle
      const plage = document.createRange();
      plage.selectNodeContents(source);
      getSelection().removeAllRanges();
      getSelection().addRange(plage);
    }
  });

  // -------------------------------------------------------------------------
  // 9. Menu mobile
  // -------------------------------------------------------------------------
  const boutonMenu = document.querySelector(".bouton-menu");
  if (boutonMenu) {
    const fermer = () => {
      racine.removeAttribute("data-menu");
      boutonMenu.setAttribute("aria-expanded", "false");
    };
    boutonMenu.addEventListener("click", () => {
      const ouvert = racine.toggleAttribute("data-menu");
      boutonMenu.setAttribute("aria-expanded", String(ouvert));
    });
    addEventListener("keydown", (e) => { if (e.key === "Escape") fermer(); });
    $$(".nav a").forEach((a) => a.addEventListener("click", fermer));
  }
})();
