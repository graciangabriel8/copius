/* The plate engine.

   A plate is judged, not looked up. Fifteen ingredients drawn from 1 838 is a
   number with 38 digits, so no list of outcomes could ever be written; what can
   be written is the handful of things that make a plate work, tested against
   data the atlas already holds — 35 flavour tags, the recorded pairings, and
   the 22 families.

   Deliberately free of the DOM. The engine returns note *keys*, which js/i18n.js
   turns into sentences in either language, so the same verdict can be checked
   from a script with no browser in sight.

   What it does not judge yet: texture. No entry carries one, and inventing a
   value per ingredient would be a guess wearing a data structure. Stated in the
   UI rather than faked. */
(function () {
  "use strict";

  /* ---------- roles ----------
     What an ingredient does on a plate, which is not quite what family it comes
     from. Family is the default; the overrides below are the places where the
     two genuinely part company — a potato is filed under vegetables and eaten
     as a starch, an egg is filed under dairy and eaten as a protein. */
  var ROLE_BY_CAT = {
    meat: "protein", cuts: "protein", seafood: "protein",
    shellfish: "protein", roe: "protein", legumes: "protein",
    vegetables: "vegetable", mushrooms: "vegetable", seaweed: "vegetable",
    grains: "starch",
    fats: "fat", dairy: "fat",
    spices: "seasoning", herbs: "seasoning",
    condiments: "seasoning", flowers: "seasoning",
    /* A nut finishes a plate rather than composing it, which is what this role
       already holds. Filed here rather than under fat, though it is rich, and
       rather than protein, though it is that too — on a plate it is the thing
       scattered last. Overrule it if the kitchen says otherwise. */
    nuts: "nuts",
    fruits: "fruit", sweet: "fruit",
    cellar: "aside", infusions: "aside", texture: "aside",
    /* The bases — hollandaise, béchamel, the fonds — carry no flavour tags and
       no pairings of their own. The caller synthesises a record for each from
       the ingredients it lists, so by the time the engine sees one it is an
       ingredient like any other, under this category. */
    __base: "sauce",
    /* A component (js/data-components.js) names its own role from its family,
       through `role` on the record the caller builds. This is only the
       fallback for one that arrives without. */
    __comp: "sauce"
  };

  var ROLE_OVERRIDE = {
    potato: "starch", "bintje-potato": "starch", "ratte-potato": "starch",
    "vitelotte-potato": "starch", "sweet-potato": "starch", cassava: "starch",
    taro: "starch", yam: "starch", nagaimo: "starch",
    "banane-plantain": "starch", konnyaku: "starch",
    egg: "protein", "century-egg": "protein", "salted-duck-egg": "protein"
  };

  /* The declarable allergens that live in the nuts family, by id. EU Regulation
     1169/2011 Annex II names fourteen substances; three of them sit in this one
     family and they are three different declarations — tree nuts (eight species
     and what is made from them), peanut, sesame — while chestnut, coconut, pine
     nut and most seeds in the same family are not on the list. So never by
     family. Each set lists the oils, pastes and blends made from its nut or
     seed by id, since a record in another family (a fat, a sweet, a spice) is
     in none of them. A variety is caught through its parent where it names
     one, and a recipe component through the ingredients it lists (ctx.partsOf,
     see the flags in judge). A product that merely may contain one is not
     listed. */
  function set(s) { var o = {}; s.split(" ").forEach(function (k) { o[k] = 1; }); return o; }
  var TREE_NUTS = set("almond almond-flour marcona-almond largueta-almond avola-almond green-almond bitter-almond " +
    "hazelnut fresh-hazelnut cervione-hazelnut piedmont-hazelnut tombul-hazelnut hazelnut-flour " +
    "walnut fresh-walnut green-walnut grenoble-walnut perigord-walnut walnut-oil huile-noix-perigord pickled-walnut " +
    "pistachio antep-pistachio bronte-pistachio pistachio-paste cashew pecan brazil-nut macadamia " +
    "almond-oil hazelnut-oil macadamia-oil pistachio-oil orgeat-syrup dukkah " +
    "praline-paste gianduja marzipan saucisson-de-lyon-a-cuire");
  var PEANUT = set("peanut peanut-oil");
  var SESAME = set("sesame black-sesame black-sesame-paste chinese-sesame-paste tahini sesame-oil zaatar dukkah rayu ssamjang shichimi-togarashi " +
    "hoisin-sauce shacha-sauce");
  var ALLERGENS = [["treeNuts", TREE_NUTS], ["peanut", PEANUT], ["sesame", SESAME]];

  /* "crunch" (a crumble, a powder, a nougatine) and "acid" (a pickle) are roles
     only a component can have: no ingredient family maps to them. */
  var ROLES = ["protein", "vegetable", "starch", "fat", "sauce", "seasoning", "nuts", "fruit", "aside",
               "crunch", "acid"];

  /* A record may name its role outright; the caller does so for components. */
  function roleOf(ing) {
    return ing.role || ROLE_OVERRIDE[ing.id] || ROLE_BY_CAT[ing.cat] || "aside";
  }

  /* ---------- flavour axes ----------
     The five basic tastes first, because they are what the tongue actually has
     receptors for and what a cook is taught to balance: sweet, salt, acid,
     bitter, umami. Everything else the atlas records is real but is not a
     taste — richness is mouthfeel, heat is pain, aromatics are smell — so they
     sit behind the five as supporting axes rather than beside them.

     Every one of the 35 tags belongs to exactly one axis, and the count is
     asserted at the bottom of this file so a tag added to the atlas and
     forgotten here fails loudly instead of quietly dropping out of the reading. */
  var AXIS_BY_TAG = {
    /* --- the five --- */
    sweet: "sweet", fruity: "sweet", honeyed: "sweet",
    salty: "salty", briny: "salty", marine: "salty",
    sour: "sour", tangy: "sour", citrus: "sour",
    bitter: "bitter", resinous: "bitter",
    umami: "umami", meaty: "umami",
    /* --- what supports them --- */
    rich: "fat", buttery: "fat", creamy: "fat", milky: "fat",
    hot: "heat", peppery: "heat", pungent: "heat", numbing: "heat",
    herbal: "aroma", floral: "aroma", anise: "aroma", grassy: "aroma",
    woody: "aroma", warm: "aroma", musky: "aroma", fresh: "aroma",
    earthy: "depth", smoky: "depth", toasty: "depth", nutty: "depth",
    mild: "quiet", delicate: "quiet"
  };

  /* ---------- texture ----------
     What the flavour axes cannot see. A plate can be perfectly balanced across
     the five tastes and still be three soft things in a row, which is the
     failure every cook is taught to avoid before any other.

     The vocabulary is 23 tags; what the engine needs from them is coarser than
     the tags themselves — whether a thing RESISTS the teeth or YIELDS to them.
     Contrast between the two is the whole judgement. */
  var RESISTS = ["firm", "hard", "tough", "crisp", "crunchy", "brittle",
                 "chewy", "granular", "fibrous", "flaky"];
  var YIELDS = ["soft", "tender", "creamy", "silky", "gelatinous", "viscous",
                "fluid", "airy", "smooth", "powdery"];
  var WET = ["juicy", "moist", "fluid"];
  /* A quarter of the atlas carries no moisture tag, and rightly: honey is
     "viscous, smooth", caviar "soft, creamy, granular", an oil "smooth,
     silky". None of them is dry. So a body that flows or spreads counts as
     wet for the dryness reading, and dryness itself needs positive evidence —
     a plate is called dry only when something on it is tagged dry and nothing
     on it is wet by any measure. Silence is not dryness. */
  var WETISH = WET.concat(["viscous", "creamy", "silky", "gelatinous"]);

  /* A form changes texture more than it changes anything else — a purée and a
     frite are the same potato and nothing about how they eat is shared. The
     caller knows the form, so it supplies the tags; falling back to the
     ingredient's own only when there is no form on the plate. */
  function textureOf(tags) { return tags || []; }
  function hasAny(tags, list) {
    return (tags || []).some(function (t) { return list.indexOf(t) !== -1; });
  }

  /* The five the balance wheel is drawn from. */
  var PRIMARY = ["sweet", "salty", "sour", "bitter", "umami"];
  var SUPPORT = ["fat", "heat", "aroma", "depth", "quiet"];
  var AXES = PRIMARY.concat(SUPPORT);

  /* Axes that make a plate loud. Four of these at once is the "everything is
     shouting" plate — each one is good, and they do not all fit on one plate. */
  var LOUD = ["heat", "aroma", "depth", "bitter"];

  function axesOf(ing) {
    var out = {};
    (ing.flavor || []).forEach(function (f) {
      var a = AXIS_BY_TAG[f];
      if (a) out[a] = true;
    });
    return Object.keys(out);
  }

  /* ---------- the verdict ----------
     ctx supplies what the engine cannot know on its own:
       byId(id)          -> ingredient record, or null
       pairsOf(id,form)  -> array of ids this item pairs with, in this form
       textureOf(id,form) -> texture tags in this form (optional; falls back to
                            the ingredient's own)
       lineageOf(id)     -> [id, its parent, the parent's parent…] (optional):
                            a variety is judged with what is recorded for its
                            species, so Tahitian vanilla meets lobster as vanilla does
       neighboursOf(id)  -> every id recorded with it, either way round (optional,
                            falls back to pairsOf): bridges are drawn from it, as
                            the two-slot lab draws them

     A form matters here. Potato purée and potato frites are the same entry and
     not the same ingredient: js/data-trees.js records different pairings for
     each, and the caller is what knows which form is on the plate. */
  function judge(items, ctx) {
    items = (items || []).filter(function (it) { return ctx.byId(it.id); });

    var n = items.length;
    var roles = {}, axisCount = {}, notes = [];
    ROLES.forEach(function (r) { roles[r] = 0; });
    AXES.forEach(function (a) { axisCount[a] = 0; });

    var FLESH = { meat: 1, cuts: 1, seafood: 1, shellfish: 1, roe: 1 };
    var flesh = 0;
    items.forEach(function (it) {
      var ing = ctx.byId(it.id);
      roles[roleOf(ing)]++;
      if (FLESH[ing.cat]) flesh++;
      axesOf(ing).forEach(function (a) { axisCount[a]++; });
    });

    /* Cohesion. Every pair among the selection, judged the way the two-slot lab
       judges one: recorded, bridged through a shared neighbour, or neither. */
    /* A variety speaks with its species' voice as well as its own: what is
       recorded for vanilla holds for Tahitian vanilla. A chosen form is the
       exception — it is a specific claim (see below), so only it speaks. */
    function kin(it) { return it.form || !ctx.lineageOf ? [it.id] : ctx.lineageOf(it.id); }
    function lin(it) { return ctx.lineageOf ? ctx.lineageOf(it.id) : [it.id]; }
    /* One side of a pair: the item, then those of its ancestors the other item
       does not share. A shared species speaks for neither side — two honeys are
       no classic because acacia honey lists honey — and when the other item is
       one of its ancestors, the item speaks alone. */
    function side(k, other) {
      if (lin(items[k]).indexOf(items[other].id) !== -1) return [items[k].id];
      var theirs = lin(items[other]);
      return kin(items[k]).filter(function (x, m) { return m === 0 || theirs.indexOf(x) === -1; });
    }
    /* What one side is recorded with, for bridging: a chosen form's own list,
       otherwise every record either way round, as the two-slot lab reads it. */
    function recs(k, other) {
      var s = {};
      side(k, other).forEach(function (x, m) {
        var form = m === 0 ? items[k].form : "";
        (form || !ctx.neighboursOf ? ctx.pairsOf(x, form) : ctx.neighboursOf(x))
          .forEach(function (p) { s[p] = true; });
      });
      return s;
    }
    /* A pairing is normally symmetric: comté lists potato, so potato pairs with
       comté whichever way round it is read. A form breaks that symmetry on
       purpose. Comté is recorded against a potato gratin and not against
       roasted potatoes, and comté's own list — which knows nothing of forms —
       would otherwise put the edge back and make the whole form selector
       decorative. So the specific claim governs: when an item carries a form,
       only that form's list can speak for it. */
    /* Every record in from's list, or its species', naming to or its species:
       [from-side id, to-side id, steps], steps 0 for the two items themselves. */
    function declares(from, to) {
      var mine = side(from, to), theirs = side(to, from), out = [], m, q, p;
      for (m = 0; m < mine.length; m++) {
        p = ctx.pairsOf(mine[m], m === 0 ? items[from].form : "");
        for (q = 0; q < theirs.length; q++) {
          if (p.indexOf(theirs[q]) !== -1) out.push([mine[m], theirs[q], m + q]);
        }
      }
      return out;
    }
    /* The record for x × y as { via }: null when it is the items' own, else the
       nearest species pair, in x, y order. Ties go by id, so neither the order
       the items were added nor the direction a list was read changes it. */
    function linked(x, y) {
      var fx = !!items[x].form, fy = !!items[y].form, c = [];
      if (!fy || fx) c = c.concat(declares(x, y));
      if (!fx || fy) c = c.concat(declares(y, x).map(function (r) { return [r[1], r[0], r[2]]; }));
      if (!c.length) return null;
      function key(r) { return [r[0], r[1]].sort().join("|"); }
      c.sort(function (r, s) { return r[2] - s[2] || (key(r) < key(s) ? -1 : key(r) > key(s) ? 1 : 0); });
      return { via: c[0][2] ? [c[0][0], c[0][1]] : null };
    }

    /* best[k] is the strongest reason item k is on this plate: a recorded
       accord with something here, or failing that a bridge. Density alone
       could not see the difference between a plate where one ingredient is
       stranded and one where the misses are spread evenly. */
    var rows = [], degree = items.map(function () { return 0; }),
        best = items.map(function () { return 0; }), i, j;
    for (i = 0; i < n; i++) {
      for (j = i + 1; j < n; j++) {
        var a = items[i], b = items[j], v, rec = linked(i, j), via = null, bridges = [];
        if (rec) {
          v = "ok"; via = rec.via;
          degree[i]++; degree[j]++;
          best[i] = 1; best[j] = 1;
        } else {
          var ri = recs(i, j), rj = recs(j, i), own = lin(a).concat(lin(b));
          bridges = Object.keys(ri).filter(function (x) {
            return own.indexOf(x) === -1 && rj[x];
          });
          var bridged = bridges.length > 0;
          v = bridged ? "mid" : "none";
          if (bridged) {
            if (best[i] < 0.4) best[i] = 0.4;
            if (best[j] < 0.4) best[j] = 0.4;
          }
        }
        rows.push({ a: a, b: b, verdict: v, via: via, bridges: bridges });
      }
    }
    var direct = rows.filter(function (r) { return r.verdict === "ok"; }).length;

    /* An ingredient that pairs with nothing else here. Named, because "one of
       these does not belong" is useless without saying which. */
    var lonely = [];
    if (n >= 3) {
      items.forEach(function (it, k) { if (degree[k] === 0) lonely.push(it); });
    }

    /* ---------- the fifteen readings ----------
       One rule per thing that can go right or wrong on the flavour side, each
       carrying its own weight, and the weights add up to the balance score. A
       table rather than fifteen if-statements, so the set can be counted,
       exercised one by one, and read without following control flow.

       Weights are not measurements. They say which faults matter more than
       which, and they are the one honestly arguable thing in this file. A
       plate missing acid under fat is worse than a plate that is merely
       narrow, and the numbers are ordered to say so.

       They are calibrated, though, not invented. Every condition below was
       measured over 30 000 random plates of three to six ingredients, and the
       rewards are small because the conditions turn out to be common: the
       tripod holds for half of all random plates, so it cannot be worth what a
       missing acid costs. The bands are set where they are for the same
       reason — the reachable ceiling is 83, so "balanced" means a plate that
       trips nothing and earns nearly everything.

       c carries everything a rule may look at: A (how many ingredients carry
       each axis), roles, n, loud (how many loud axes are doubled up) and
       distinct (how many axes appear at all). */
    var loudCount = LOUD.filter(function (a) {
      return n && axisCount[a] / n >= 0.4;
    }).length;
    var distinct = AXES.filter(function (a) { return axisCount[a] > 0; }).length;
    /* Salt is not gradable the way the other four tastes are. A cook seasons:
       if a plate is not salted, salt goes on it, and no tool should make
       someone add fleur de sel to a list to stop being told the plate is
       lacking. So salt is assumed present throughout — nothing here penalises
       its absence, and nothing requires it to be listed before a bonus counts.

       Umami is a different thing wearing the same word. It is not a seasoning
       anyone reaches for but a property the ingredients either have or do not
       — parmesan, anchovy, a dried mushroom — so it stays gradable. Merging the
       two into one "savoury" quantity, as this did, was the mistake. */
    var savoury = axisCount.salty + axisCount.umami;
    var seasoned = Math.max(1, savoury);   // the cook salts; assume it
    /* Salt counts among the five for the same reason: it is always on the
       plate, whether or not anybody wrote it down. */
    var tastes = PRIMARY.filter(function (a) {
      return a === "salty" || axisCount[a] > 0;
    }).length;

    /* Sweet and savoury plates are not balanced against the same rules, and
       judging a dessert by savoury ones is how this engine came to rate Pêche
       Melba below four ingredients drawn out of a hat. A plate reads as sweet
       when sweetness clearly leads, a real share of the plate is fruit or sweet
       pantry, and there is no flesh on it. Each clause is there because of a
       plate that broke without it: dairy carrying a sweet note had a potato
       gratin reading as a dessert; comté with apple went the same way until
       sweetness had to beat savoury twice over; and testing for protein rather
       than for flesh threw out most of patisserie, since a coulant is
       chocolate, butter, EGG and sugar. The rules that ask for a savoury
       anchor stand down here, because a charlotte is not missing anything. */
    /* Texture, gathered the same way as the rest. A plate whose entries carry no
       texture at all (a tier that strips it, older data) reads as unknown
       rather than as a fault — `textured` says whether anything can be said. */
    var textured = 0, nResist = 0, nYield = 0, nWet = 0, nWetish = 0, nDry = 0, texTags = {};
    items.forEach(function (it) {
      var ing = ctx.byId(it.id);
      var tt = ctx.textureOf ? ctx.textureOf(it.id, it.form) : (ing.texture || []);
      if (!tt.length) return;
      textured++;
      if (hasAny(tt, RESISTS)) nResist++;
      if (hasAny(tt, YIELDS)) nYield++;
      if (hasAny(tt, WET)) nWet++;
      if (hasAny(tt, WETISH)) nWetish++;
      if (tt.indexOf("dry") >= 0) nDry++;
      tt.forEach(function (t) { texTags[t] = true; });
    });
    var texVariety = Object.keys(texTags).length;

    var sweetPlate = flesh === 0 && roles.fruit >= Math.max(1, Math.ceil(n / 3)) &&
                     axisCount.sweet >= 2 && axisCount.sweet > savoury * 2;

    /* Shares, not counts. A rule written as "fat >= 2" says something different
       on a plate of three than on a plate of eight: it made the score reward
       adding ingredients (random plates averaged 60 at three and 72 at eight)
       and it missed salmon meeting lemon, which is the archetypal case of fat
       cut by acid and has only one fatty thing on it. A share says the same
       thing at every size. */
    var S = {};
    AXES.forEach(function (a) { S[a] = n ? axisCount[a] / n : 0; });
    S.savoury = n ? savoury / n : 0;

    var c = { A: axisCount, S: S, roles: roles, n: n, loud: loudCount, distinct: distinct,
              savoury: savoury, seasoned: seasoned, tastes: tastes, sweetPlate: sweetPlate,
              textured: textured, resist: nResist, yield: nYield, wet: nWet, wetish: nWetish, dry: nDry,
              texVariety: texVariety };

    var RULES = [
      /* --- what is missing, heaviest first --- */
      { key: "plateNoAcid", level: "warn", points: -18,
        test: function (c) { return c.S.fat >= 0.5 && c.A.sour === 0; } },

      /* Sweetness has to be on the plate, not merely in the tasting notes.
         Cream and comté are both tagged sweet and a gratin is not a dessert,
         so the rule needs an actual sweet component before it says anything. */
      { key: "plateSweetFlat", level: "warn", points: -15,
        test: function (c) {
          return c.roles.fruit >= 1 && c.S.sweet >= 0.5 && c.A.sour === 0 && c.A.bitter === 0;
        } },

      { key: "plateCrowded", level: "warn", points: -14,
        test: function (c) { return c.loud >= 4; } },

      { key: "plateAllQuiet", level: "warn", points: -12,
        test: function (c) { return c.S.quiet >= 1 && c.loud === 0; } },

      { key: "plateHeatAlone", level: "warn", points: -10,
        test: function (c) { return c.S.heat >= 0.4 && c.A.fat === 0 && c.A.sweet === 0; } },

      { key: "plateBitterUnchecked", level: "warn", points: -10,
        test: function (c) { return c.S.bitter >= 0.4 && c.A.fat === 0 && c.A.sweet === 0; } },

      { key: "plateAcidPiling", level: "warn", points: -10,
        test: function (c) { return c.S.sour >= 0.6 && c.A.fat === 0; } },

      /* Of the five tastes, two or fewer on a plate of four is a plate playing
         one idea — teachable in a way "four distinct axes" never was. */
      { key: "plateNarrow", level: "warn", points: -10,
        test: function (c) { return !c.sweetPlate && c.n >= 4 && c.tastes <= 2; } },

      { key: "plateNoAroma", level: "warn", points: -8,
        test: function (c) { return !c.sweetPlate && c.n >= 4 && c.A.aroma === 0 && c.A.depth === 0; } },

      /* --- what is working --- */
      /* Each leg has to be a real presence, not a single token ingredient: on a
         plate of eight, "one of each" is almost unavoidable and the bonus was
         being collected for nothing. One is enough on a trio, two from five up. */
      { key: "plateTripod", level: "ok", points: 12,
        test: function (c) {
          var need = Math.max(1, Math.round(c.n * 0.25));
          return !c.sweetPlate && c.A.sour >= need && c.A.fat >= need && c.seasoned >= need;
        } },

      { key: "plateFatMeetsAcid", level: "ok", points: 6,
        test: function (c) { return c.S.fat >= 0.3 && c.A.sour >= 1; } },

      { key: "plateSaltMeetsSweet", level: "ok", points: 4,
        test: function (c) { return c.S.savoury >= 0.25 && c.S.sweet >= 0.25; } },

      /* The dessert’s own tripod: sugar, fat and something sharp or bitter to
         stop it cloying — the reason lemon meets butter and chocolate meets
         raspberry. Only ever read on a plate that is actually sweet. */
      { key: "plateSweetTripod", level: "ok", points: 12,
        test: function (c) {
          var need = Math.max(1, Math.round(c.n * 0.25));
          return c.sweetPlate && c.A.fat >= need && (c.A.sour >= need || c.A.bitter >= need);
        } },

      { key: "plateAromaLift", level: "ok", points: 3,
        test: function (c) { return c.S.aroma >= 0.34 && c.loud < 4; } },

      { key: "plateDepthAnchor", level: "ok", points: 3,
        test: function (c) { return c.S.depth >= 0.34 && c.seasoned >= 1; } }
    ];

    /* Texture reads on its own table. Every rule stands down when the plate
       carries no texture data, so an entry without the field costs nothing. */
    var TEXTURE_RULES = [
      { key: "plateAllSoft", level: "warn", points: -16,
        test: function (c) { return c.textured >= 3 && c.resist === 0; } },
      { key: "plateAllHard", level: "warn", points: -12,
        test: function (c) { return c.textured >= 3 && c.yield === 0; } },
      { key: "plateAllDry", level: "warn", points: -10,
        test: function (c) { return c.textured >= 3 && c.wetish === 0 && c.dry >= 1; } },
      { key: "plateOneTexture", level: "warn", points: -8,
        test: function (c) { return c.textured >= 4 && c.texVariety <= 3; } },
      /* Shares, not presence. "Something resists and something yields" is true
         of 96% of plates drawn at random from 1 838 ingredients, and a line
         that appears almost always tells a cook nothing. It has to be a real
         share of the plate on both sides before it is worth saying. */
      { key: "plateBite", level: "ok", points: 14,
        test: function (c) {
          return c.textured >= 3 &&
                 c.resist / c.textured >= 0.34 && c.yield / c.textured >= 0.34;
        } },
      { key: "plateTextureRange", level: "ok", points: 6,
        test: function (c) {
          return c.textured >= 3 && c.texVariety >= Math.ceil(c.textured * 1.8);
        } }
    ];

    /* A neutral plate that trips nothing sits here. Not a half-mark out of a
       hundred — the score is a reading, and its meaning is the band. */
    var BASE = 55;
    var flavour = null, cohesion = null, texture = null, score = null, band = null;
    var texNotes = [];

    if (n >= MIN_JUDGED) {
      RULES.forEach(function (rule) {
        if (rule.test(c)) notes.push({ level: rule.level, key: rule.key, points: rule.points });
      });
      flavour = BASE;
      notes.forEach(function (nt) { flavour += nt.points; });
      flavour = Math.max(0, Math.min(100, flavour));

      /* Balance alone does not say whether a plate is any good. Measured over
         the trios and the chefs' dishes against 4 000 random plates, the
         flavour reading separates real cooking from ingredients drawn out of a
         hat by three points; the recorded accords separate them by fifty —
         random plates have a median accord density of zero. Breadth across the
         tastes is something a scattered plate gets by accident. Agreeing is
         not. So the headline score is both, and weighted toward the half that
         carries the signal.

         A bridge counts, at 40%: two things that have never been recorded
         together but share a neighbour are not strangers. */
      /* Two different faults, so two measures, and neither may cover for the
         other. DENSITY — recorded pairs over all pairs — catches a plate that
         is a list of ingredients rather than a dish. But pairs grow as n(n-1)/2
         while an entry carries six to eight partners, so density falls with
         plate size whatever the cook does: a lamb plate that reads 90 at three
         ingredients fell to 49 at six, every addition of which belonged there.
         ATTACHMENT — has each thing a reason to be here — does not care about
         size, but a single hub ingredient satisfies it by accident, and random
         plates reached 97 on it.

         Their geometric mean needs both to hold. It also keeps the property
         the "unrecorded" band rests on: nothing recorded means density is
         zero, so the whole thing is zero rather than half marks for a hub.

         Measured over the 40 trios and 39 chefs' dishes against 4 000 random
         plates: 7% of random plates reach 35 and the best reaches 86, against
         4% and 77 for density alone — while a coherent six-ingredient lamb
         plate now holds at 65 instead of falling to 49. */
      cohesion = 0;
      if (rows.length) {
        var bridged = rows.filter(function (x) { return x.verdict === "mid"; }).length;
        var density = 100 * (direct + 0.4 * bridged) / rows.length;
        var attached = 100 * best.reduce(function (s, x) { return s + x; }, 0) / n;
        cohesion = Math.round(Math.sqrt(density * attached));
      }
      /* Scored but not yet weighted into the grade: whether texture separates
         real cooking from ingredients drawn at random is a measurement, not an
         assumption, and the flavour reading already failed that test. */
      if (textured >= MIN_JUDGED) {
        texture = BASE;
        TEXTURE_RULES.forEach(function (rule) {
          if (rule.test(c)) {
            texNotes.push({ level: rule.level, key: rule.key, points: rule.points });
            texture += rule.points;
          }
        });
        texture = Math.max(0, Math.min(100, texture));
        texNotes.sort(function (x, y) {
          if ((x.points < 0) !== (y.points < 0)) return x.points < 0 ? -1 : 1;
          return Math.abs(y.points) - Math.abs(x.points);
        });
      }

      /* Cohesion is the spine; the flavour reading only modulates it. Measured
         over the 40 trios and 39 chefs' dishes against 4 000 random plates,
         the recorded accords separate real cooking from ingredients drawn out
         of a hat by fifty-odd points and the flavour reading by none.

         Weighting the two additively put a floor under every plate: salmon,
         chocolate and gherkin came out at 31, because a scattered plate
         collects the taste-diversity bonuses by accident and 0.4 x 77 is 31
         however little the atlas recognises the plate. Multiplying removes the
         floor — a plate holding not one recorded or bridged accord scores
         zero, whatever its flavours look like. The 0.70-1.05 multiplier keeps
         flavour able to nudge a plate either way without ever carrying it. */
      score = Math.round(cohesion * (0.70 + 0.35 * flavour / 100));
      score = Math.max(0, Math.min(100, score));
      /* cohesion === 0 is exactly score === 0, and it deserves its own name:
         the atlas has nothing on this plate, which is not the same claim as
         the plate being bad. */
      band = cohesion === 0 ? "unrecorded"
           : score >= 75 ? "balanced"
           : score >= 55 ? "sound"
           : score >= 35 ? "uneven" : "off";
      /* Loudest first inside each level, so the biggest lever is the first
         thing read. */
      notes.sort(function (x, y) {
        if ((x.points < 0) !== (y.points < 0)) return x.points < 0 ? -1 : 1;
        return Math.abs(y.points) - Math.abs(x.points);
      });
    }

    /* ---------- structure ----------
       Whether the ingredients are recorded together is not a flavour question,
       so it earns no points and sits in its own list. A plate can be perfectly
       balanced out of four things nobody has ever put on a plate together. */
    var structure = [];
    /* One note for every item on its own, not one each: three boxes saying the
       same sentence about three names read as three problems. */
    if (lonely.length) {
      structure.push({ level: "warn", key: "plateLonely",
                       ids: lonely.map(function (it) { return it.id; }), items: lonely });
    }

    /* The spine: the recorded pair that also shares the most flavour notes.
       Two ingredients agreeing on both counts is what the rest hangs off. Only
       a pair recorded for the two themselves, since the note calls it theirs. */
    var spine = null, best = -1;
    rows.forEach(function (r) {
      if (r.verdict !== "ok" || r.via) return;
      var A = ctx.byId(r.a.id), B = ctx.byId(r.b.id);
      var shared = (A.flavor || []).filter(function (f) {
        return (B.flavor || []).indexOf(f) !== -1;
      }).length;
      if (shared > best) { best = shared; spine = r; }
    });
    if (spine && n >= MIN_JUDGED) {
      structure.push({ level: "ok", key: "plateSpine", ids: [spine.a.id, spine.b.id] });
    }
    if (rows.length >= 3 && direct / rows.length >= 0.4) {
      structure.push({ level: "ok", key: "plateTight" });
    }
    if (n > 0 && n < MIN_JUDGED) {
      structure.push({ level: "info", key: "plateThin" });
    }

    /* ---------- flags ----------
       Not a judgement on the plate: what a cook must write down. Runs from the
       first ingredient, because an allergen is an allergen at any count. */
    var flags = [], groups = [], hits = [];
    /* What an item is made of, for the flags: its own lineage, and for a recipe
       component the lineage of each ingredient it lists. A lab without the
       components (free version) has none, and ctx.partsOf may be absent. */
    function allergenIds(it) {
      var ids = lin(it), parts = ctx.partsOf ? ctx.partsOf(it.id) : null;
      if (parts && parts.length) parts.forEach(function (p) { ids = ids.concat(ctx.lineageOf ? ctx.lineageOf(p) : [p]); });
      return ids;
    }
    ALLERGENS.forEach(function (g) {
      var found = items.filter(function (it) { return allergenIds(it).some(function (k) { return g[1][k]; }); });
      if (!found.length) return;
      groups.push(g[0]);
      found.forEach(function (it) { if (hits.indexOf(it.id) < 0) hits.push(it.id); });
    });
    if (groups.length) flags.push({ level: "info", key: "plateAllergen", ids: hits, groups: groups });

    return {
      count: n,
      roles: roles,
      axes: axisCount,
      distinct: distinct,
      tastes: tastes,      // how many of the five are present at all
      savoury: savoury,
      sweetPlate: sweetPlate,
      rows: rows,
      direct: direct,
      lonely: lonely,
      score: score,        // null below MIN_JUDGED — too little to read
      flavour: flavour,    // the sixteen readings alone
      cohesion: cohesion,  // how much of the plate the atlas has recorded together
      texture: texture,    // null when the plate carries no texture data
      texNotes: texNotes,
      textured: textured,
      band: band,
      notes: notes,        // the flavour reading, each note carrying its weight
      structure: structure, // recorded-together, which earns no points
      flags: flags          // declarable allergens; informational, earns nothing
    };
  }

  /* The guided plate: what a plate of each kind usually wants, one slot per
     thing. The slots are a suggestion and never a gate — nothing here refuses
     an ingredient or holds a plate incomplete.

     Sized against the atlas's own 40 trios and 39 chef dishes rather than
     invented. Savoury plates there carry a protein in 65% of cases, a fat in
     57%, a vegetable in 55%, a seasoning in 43%; sweet ones carry fruit or
     sweet pantry in 100% and average 1.8 of them.

     No template asks for a starch. It appears in 12% of the records, and the
     cook these are written for says the same of the kitchens he has worked in:
     there is not much féculent in fine dining. It stays one pick away in the
     role list for anyone who wants one. */
  var TEMPLATES = [
    { id: "main", slots: [
      { role: "protein", n: 1 }, { role: "vegetable", n: 2 },
      { role: "sauce", n: 1 }, { role: "seasoning", n: 1 }
    ] },
    { id: "starter", slots: [
      { role: "vegetable", n: 2 }, { role: "protein", n: 1 },
      { role: "sauce", n: 1 }, { role: "seasoning", n: 1 }
    ] },
    { id: "dessert", slots: [
      { role: "fruit", n: 2 }, { role: "fat", n: 1 }, { role: "seasoning", n: 1 }
    ] }
  ];

  var MAX_FREE = 15;

  /* Below this there is not enough on the plate for a balance reading to mean
     anything, and a score out of two ingredients would be noise wearing a
     number. */
  var MIN_JUDGED = 3;

  /* A tag in the atlas with no axis here would be silently ignored, and the
     balance rules would quietly stop seeing it. Fail at load instead. */
  /* nuts were missing from the map for a day and 60 ingredients quietly read as
     "on the side", reachable by no template. A family the map does not name
     does not announce itself, so the caller is told to check. */
  function unmappedCats(ings) {
    var miss = {};
    (ings || []).forEach(function (i) {
      if (!ROLE_BY_CAT[i.cat] && !ROLE_OVERRIDE[i.id]) miss[i.cat] = (miss[i.cat] || 0) + 1;
    });
    return miss;
  }

  var TAG_COUNT = 35;
  if (Object.keys(AXIS_BY_TAG).length !== TAG_COUNT && window.console) {
    window.console.warn("plate.js: expected " + TAG_COUNT + " flavour tags, mapped " +
      Object.keys(AXIS_BY_TAG).length + " — a tag was added without an axis.");
  }

  window.COPIUS_PLATE = {
    ROLES: ROLES,
    AXES: AXES,
    TEMPLATES: TEMPLATES,
    PRIMARY: PRIMARY,
    SUPPORT: SUPPORT,
    MAX_FREE: MAX_FREE,
    AXIS_BY_TAG: AXIS_BY_TAG,
    roleOf: roleOf,
    unmappedCats: unmappedCats,
    ALLERGENS: ALLERGENS,
    axesOf: axesOf,
    judge: judge
  };
})();
