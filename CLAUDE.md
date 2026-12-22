# Calypso — notes de travail

Visionneuse de documents PDF GTK4 / libadwaita en Python sur Poppler (la bibliothèque de Papers et
d'Evince) : tout ce que fait Papers, plus les outils PDF d'Odysseus (compresser, fusionner, filigrane,
pages). Ossature reprise de Nausicaa (`ToFpon/Nausicaa`, elle-même reprise d'Ithaca et d'Odysseus) :
i18n, réglages, fonctionnalités, vrais dialogues, tests, paquet.

## Règles

- Répondre à Tof en français, tutoiement, avis francs. Messages de commit en français.
- Dossiers des dépôts chez Tof (la casse compte, dans les commandes à lui donner) : ~/argos, ~/Calypso,
  ~/Ithaca, ~/Nausicaa, ~/Odysseus, ~/Sirene, ~/Telemaque. Toujours donner les commandes complètes, `git pull` compris.
- Cible : Zorin OS 18.1 (Ubuntu 24.04, GNOME 46, X11, GTK 4.14, libadwaita 1.5, Poppler 24.02 —
  gir1.2-poppler-0.18 —, Python 3.12). Pas d'API plus récente (pas d'Adw.Dialog, Adw.AlertDialog…).
  Paquets apt seulement.
- Thème GTK du système : `data/base.css` ne fait que de la mise en page. Seule couleur fixe : le blanc
  du papier (et son ombre), inversé en mode nuit.
- Dialogues : de vraies fenêtres (`common.AlertDialog`, `common.DialogWindow`, `Adw.PreferencesWindow`,
  `Adw.AboutWindow`).
- Chaque fonctionnalité facultative est dans `calypso/features.py` (resume, link_preview, auto_reload) et
  se consulte au moment de l'usage.
- Tout texte visible passe par `tr()` / `ntr()`. Après modification : `python3.12 tools/update-pot.py`,
  compléter `data/locale/en.po` et `de.po`, puis `msgfmt -c --statistics` et `msgcmp`.
- Toute fonction passée à `idle_add` / `timeout_add` renvoie False (sauf répétition voulue).
- Travail directement sur main (accord de Tof, après validation de la 0.1).

## Feuille de route (plan validé par Tof)

1. Ossature et lecture — FAIT (0.1.0) : fenêtre, ouverture, défilement continu / page par page, page
   double (première page seule en option), zoom (ajuster largeur / page, libre, Ctrl+molette, pincement),
   rotation, mode nuit, plein écran, miniatures, sommaire, recherche (résultats surlignés + liste), sélection
   et copie du texte, liens (internes avec historique, Web, autres fichiers), aperçu des liens au survol,
   clic droit (copier, lien, enregistrer / copier une image), mot de passe, rechargement automatique,
   reprise (page, zoom, disposition par document), accueil avec documents récents, propriétés.
2. Annotations, formulaires, enregistrement — FAIT (0.2.0) : notes, surligner / souligner / barrer /
   onduler, rectangle, ellipse ; bulle (commentaire, couleur, supprimer), panneau « Annotations », auteur
   (Préférences), Ctrl+Z / Ctrl+Maj+Z ; formulaires (texte, multiligne, cases, radios, listes) ; Ctrl+S
   (dans le fichier même), Ctrl+Maj+S, question « Enregistrer les modifications ? » à la fermeture.
   Reste pour plus tard : texte libre et dessin à main levée (Poppler 24.02 ne sait pas les CRÉER :
   pas d'AnnotFreeText.new ni d'AnnotInk → pypdf, qui a FreeText / PolyLine).
3. Outils — FAIT (0.3.0), menu « Outils » de l'en-tête : organiser les pages (glisser, pivoter, dupliquer,
   supprimer, extraire, éclater ; « Remplacer le document » avec « Annuler »), fusionner, compresser,
   filigrane (aperçu), caviarder, protéger par un mot de passe (générateur + jauge de Pressoir), retirer
   le mot de passe.
4. FAIT (publiée en 1.0.0) : présentation (F5), impression (Ctrl+P), signatures (bandeau + panneau, signer, importer
   un .p12), paquet (.deb, workflow, PPA, site, README). Pas fait : mode curseur (F7, rare). Plus tard
   peut-être : DjVu, TIFF, BD (CBZ / CBR) comme Papers ; texte libre et encre (pypdf).

## Architecture

- `backend/document.py` : `Document` = Poppler.Document + `lock` (Poppler n'accepte pas deux appels
  simultanés sur un même document : rendu, recherche et fil principal passent tous par lui). Coordonnées :
  points de la page SANS rotation, origine en HAUT à gauche. Poppler donne liens, images et résultats de
  recherche avec l'origine en BAS (`_rect_top_left`) ; texte (`get_text_layout`) et sélection
  (`get_selected_region`) sont déjà en haut. `render(page, échelle, rotation, tuile)` : fond blanc, cairo
  ARGB32. `selection()` = celle de Poppler entre deux points (ordre de lecture, mots, lignes : comme
  Evince). `IndexIter.new` lève TypeError sans sommaire (constructeur NULL). `PasswordNeeded(wrong)`.
- `backend/render.py` : un fil de rendu par document, canaux « view » (pages / tuiles visibles), « preview »
  (aperçus 0,3 Mpx montrés étirés pendant un défilement rapide ou un zoom), « thumbs » (miniatures) ;
  `want()` REMPLACE la file d'un canal (ce qui n'est plus visible n'est jamais dessiné). Textures
  `Gdk.MemoryTexture` B8G8R8A8_PREMULTIPLIED (= ARGB32 de cairo en petit-boutiste).
- `ui/view.py` : `DocView(Gtk.Widget, Gtk.Scrollable)` dans un Gtk.ScrolledWindow (propriétés
  hadjustment / vadjustment / *-scroll-policy en GObject.Property ; un `__gtype_name__` d'au moins 3
  lettres, sinon « could not create new GType »). Ne dessine que le visible (`do_snapshot`). Page entière
  jusqu'à 4 Mpx, au-delà tuiles de 1024 px (seulement les visibles). Cache 320 Mo (LRU, les tuiles
  visibles restent), 120 aperçus. 100 % = 96 ppp (`PX_PER_PT`). Zoom à la molette : aperçus d'abord, rendu
  net 150 ms après le dernier cran (`_settle_zoom`). Point d'ancrage (`_capture_anchor` / `_apply_anchor`)
  : le zoom garde le point sous le pointeur, un redimensionnement garde le haut de la page. Mode non
  continu : seule la ligne courante est mise en page, Page↓ / molette en bas = page suivante. Historique
  (Alt+← / →) : liens, sommaire, numéro tapé, miniatures. Mode nuit = matrice de couleur inversée sur le
  papier et la texture (`INVERT`). Sélection : GestureClick (1 / 2 / 3 clics = glyphes / mot / ligne) +
  GestureDrag (défilement auto près des bords) ; clic sans glisser sur un lien = lien suivi.
- `ui/window.py` : une fenêtre par document comme Papers (`app.open_path` : déjà ouvert → sa fenêtre ;
  sinon la fenêtre vide active, sinon une nouvelle). Ouverture dans un fil (`_open_gen` : la plus récente
  gagne). Raccourcis : GTK 4 traite ceux de l'application AVANT le widget qui a le focus → `TEXT_KEYS` en
  capture rend Ctrl+A / C / X / V / Z, Ctrl+← / → et Ctrl+Début / Fin au champ de saisie qui a le focus
  (sinon Ctrl+A dans la recherche sélectionnait tout le document, Ctrl+← pivotait la page). Échap en
  CAPTURE (plein écran, puis recherche) : sinon la vue le prenait pour effacer sa sélection. Rechargement :
  Gio.FileMonitor, 700 ms après le dernier événement, seulement si taille / date ont changé.
- `ui/sidebar.py` : miniatures (Gtk.ListView, rendues à la demande des cellules liées), sommaire
  (Gtk.TreeListModel, entrées ouvertes comme dans le document), résultats de recherche (triés par page).
- `ui/search.py` : recherche dans un fil depuis la page affichée, résultats page par page, génération pour
  abandonner l'ancienne ; accents et casse ignorés (IGNORE_DIACRITICS), mots coupés en fin de ligne trouvés
  (MULTILINE) ; options casse / mots entiers.
- Accueil (`ui/welcome.py`) : vignettes des récents ; petite croix au survol (idée de Tof, aussi au focus
  clavier) = « Retirer de la liste », toast « Annuler » (`History.forget` renvoie l'entrée, `put_back`).
  Vignette = Gtk.Overlay (bouton + croix) : pas de bouton dans un bouton.
- `backend/history.py` : récents + état par document (chemin réel), 300 au plus, valeurs du bon type
  seulement. `backend/thumbs.py` : vignettes des récents (PNG en cache, clé = chemin + taille + date).

- Annotations / formulaires (`backend/document.py` `_AnnotsMixin`, `ui/annotations.py` `Annotator`) :
  l'Annotator est le seul à modifier le document ; chaque changement → pile d'annulation (opérations
  en LISTES : une annotation remise est une copie neuve qui remplace l'ancienne), `view.invalidate_page`
  (anciennes tuiles gardées jusqu'aux nouvelles : pas de passage par le flou), `window.document_changed`
  (« • » dans le titre). `Document.dirty`. Outils de la vue (`DocView.tool`) : select (clic sur un champ
  → `activate_field`, sur une annotation → bulle), note (clic), surligner… (glisser = sélection, puis
  annotation à la fin du glisser — `_on_drag_end` : GestureClick n'émet pas « released » après un
  glisser), rectangle / ellipse (tracé). Champ texte en saisie = widget ENFANT de la vue (`open_editor`,
  placé dans `do_size_allocate`, `snapshot_child` ; un size_allocate fait à part n'était pas dessiné),
  fond `@view_bg_color` (`.calypso-field`, sinon transparent).
- Pièges de Poppler 24.02 (glib, par PyGObject), tous contournés et testés :
  - `Quadrilateral.p1` renvoie une COPIE : poser des `Poppler.Point` neufs (`_quad`) — sinon QuadPoints
    à 0, surlignage ni dessiné ni enregistré.
  - `get_quadrilaterals` : « free(): invalid pointer » → jamais appelé ; nos quadrilatères sont gardés
    (`_quads`), sinon le rectangle sert de quadrilatère.
  - Une annotation retirée puis RAJOUTÉE telle quelle n'est pas écrite à l'enregistrement →
    `restore_annot` pose une copie (`_clone`).
  - Chaque lecture des annotations d'une page donne de NOUVEAUX objets Python sans nom (/NM) →
    `find_annot` compare type + rectangle.
  - Formulaire en NeedAppearances : une case cochée puis REDESSINÉE s'enregistre avec une apparence à
    un seul état (relue décochée) → `backend/formfix.repair` remet, après l'écriture, les /AP à états du
    fichier d'origine (pypdf ; sans pypdf ou document chiffré : rien).
  - AnnotFreeText / AnnotInk : pas de constructeur.
- GTK 4.14 : une bulle (Gtk.Popover) DÉTRUITE juste après sa fermeture fait planter la fenêtre
  (`gtk_window_native_layout` → `gdk_surface_request_motion(NULL)`, vu avec Échap dans la bulle d'une
  note, comme dans Odysseus) → une seule bulle de chaque sorte, gardée et réutilisée (annotation, liste
  d'un champ, aperçu de lien), détachée seulement à la fermeture de la fenêtre (`teardown`).
- Enregistrement (`Document.save`) : nom caché dans le dossier de destination, fsync, `os.replace`,
  fsync du dossier ; droits du fichier remplacé gardés ; document chiffré : reste chiffré (Poppler).
  Fait dans un fil ; notre propre écriture ne déclenche pas le rechargement (date notée) ; document
  modifié : jamais rechargé tout seul. Fichier en lecture seule : « Enregistrer sous ».

- Outils (`backend/pdftools.py`, repris d'Odysseus `backend/pdf.py` ; `backend/jobs.py` = Job réduit ;
  `ui/tools.py`, `ui/organizer.py`, `ui/progress.py`) : travaillent sur le FICHIER → document modifié :
  « Enregistrer d'abord ? » (`MainWindow._with_saved`). Sortie nouvelle à côté, « nom (compressé).pdf »…,
  jamais par-dessus un fichier (`place_new` : lien dur puis retrait du nom caché ; repli renommage sans
  liens durs) ; remplacement voulu par `replace_into` (droits gardés, fsync). Document protégé : copie
  déchiffrée dans un dossier privé 0700, effacée après (`plain`). Toast « Ouvrir » (`tool_result`) ;
  document remplacé : relu à la même page (`reopen_after_tool`), « Annuler » remet la copie gardée dans
  ~/.cache/calypso/undo (organiser). Progression : fenêtre après 0,4 s, « Annuler » tue le programme
  (groupe de processus). Organiser = UNE commande qpdf (`--pages` dans l'ordre + `--rotate=+N:pages`).
  Caviarder : pages touchées redessinées en IMAGE (zones peintes en noir) puis remises par qpdf — le texte
  dessous n'existe plus (testé). Compression plus grosse que l'original : rien n'est produit.
  Organiseur : sélection gérée par nous (`sel`, clic / Ctrl / Maj, classe `calypso-picked`) — en sélection
  MULTIPLE, la FlowBox prenait le glisser pour son cadre de sélection (et sans adjustment : CRITICAL
  gtk_adjustment_get_value) : les miniatures ne partaient jamais. Vrai glisser testé dans ui_mouse (le
  glisser xdotool tourne dans un FIL : la boucle GTK doit traiter les mouvements au fil de l'eau).

- Signatures (`backend/signing.py`, `ui/signatures.py`) : base NSS choisie UNE fois par processus, avant
  toute opération NSS (`ensure_nss` → `Poppler.set_nss_dir`) : CALYPSO_NSS_DIR (tests), sinon profil Firefox
  (classique ou snap), sinon ~/.pki/nssdb (créé vide par certutil). Vérification dans un fil, sans OCSP
  (rien sur le réseau). Signer : document RELU du fichier (Poppler signe dans son fil, sans notre verrou),
  copie « nom (signé).pdf » ; Poppler 24.02 avorte (« basic_string: construction from null ») si une des
  chaînes de SigningData manque → toutes posées ; SigningData et document gardés vivants jusqu'à la fin
  (sinon « No signature given »). Import .p12 : pk12util. Test : certificat auto-signé fait par openssl
  (`samples.make_nss`) → « certificat non reconnu comme de confiance » (avertissement, pas valide).
- Présentation (`ui/presentation.py`) : fenêtre plein écran noire (seule couleur fixe), page à la taille de
  l'écran, rendu dans un fil (page + voisines), b / w écran noir / blanc, numéro + Entrée. Impression
  (`ui/printing.py`) : Gtk.PrintOperation, `render_for_printing` (vectoriel), quart de tour si l'orientation
  du papier diffère ; `export_pdf` pour les tests.
- Application par défaut (Préférences → Général, demande de Tof, comme l'interrupteur d'Odysseus) : `defaultapp.py`
  (même module dans Calypso, Nausicaa et Télémaque, seuls `TYPES` changent) — activé : `set_default_app` sur
  chaque type (alias de mimeapps.list compris, lignes de « <bureau>-mimeapps.list » retirées, repris
  d'Odysseus), application d'avant notée par type (`previous_defaults`) ; coupé : elle revient, sinon
  `reset_type_associations` + nos lignes retirées. État = celui du système (`MAIN`). Grisé sans lanceur
  installé (lancé depuis les sources). Testé : `test_defaultapp` (vrais mimeapps.list, processus à part : GIO
  garde les dossiers XDG du premier usage ; lanceur copié avec Exec=true, GIO ignore un Exec introuvable).
  Types : les 4 PDF du lanceur.

## Audit de novembre 2026 (repris de celui d'Odysseus, tests `test_audit` : ils échouent sur l'ancien code)

- Ghostscript : « % » de -sOutputFile est un gabarit de numéro de page → `pdftools._gs_output` (« %% ») ; dossier
  « TVA 20 % » : la compression échouait (« Unable to open the initial device ») et le filigrane aplati était annoncé
  réussi avec un PDF vide. Filet `_check_output` (vide ou pages manquantes → « Le PDF produit est vide ou
  incomplet ») après compression et aplatissement.
- PDF ouvert par un lien symbolique : organiser sur place, « Annuler » d'un outil (`replace_into`, `_tmp_near`) et
  Ctrl+S (`Document.save`) remplaçaient le LIEN par un fichier, le vrai PDF restait tel quel → `realpath`.
- `page_count` : sortie de qpdf en `errors="replace"`.

## Chasse de décembre 2026 (tests `test_hunt`, `chasse_decembre` d'ui_smoke : ils échouent sur l'ancien code)

- « Organiser » un PDF protégé RETIRAIT son mot de passe sans rien dire (copie déchiffrée remise à sa place), et perdait
  sommaire et titre : `arrange(whole=True)` = `qpdf --password=… src --pages . …` (chiffrement et sommaire gardés).
  Extraire / Éclater : `whole=False` (`--empty`, pages seules).
- Document ouvert par un lien symbolique : enregistré, il restait « modifié » (chemins comparés par `realpath`).
- `Document.dirty` = compteur de changements (`touch`, `_rev`) : une annotation posée PENDANT l'écriture reste à
  enregistrer. Une seule écriture à la fois (`_save_next`).
- Fichier réécrit par un autre programme pendant qu'on annote : question avant de l'écraser (`_stamp`). Ctrl+R avec des
  modifications : question. « Annuler » d'Organiser refusé si le document a changé depuis.
- Champ ou commentaire en cours de saisie : `commit_edits` avant fermer / enregistrer / outils (la saisie du premier champ
  était perdue en fermant, et Ctrl+S était grisé).
- Gtk.TextView (commentaire, champ sur plusieurs lignes) : raccourcis rendus au texte (Ctrl+Z y retirait la note).
- Extension oubliée dans « Enregistrer sous » : `with_ext`, nom libre (« rapport » écrasait « rapport.pdf » sans question).
- Chemin non UTF-8 : historique et réglages en ASCII (plus rien n'était retenu). Mot de passe commençant par « - » :
  `--user-password=`. Copies d'« Annuler » (~/.cache/calypso/undo) balayées après un jour. Noms avec « & » dans les outils.
- LAISSÉ : fusionner / caviarder ne gardent pas le sommaire ; caviarder ou extraire d'un PDF protégé donne une copie
  SANS mot de passe (nouveau fichier).

## Publication (comme Nausicaa)

Nom du PAQUET, de la COMMANDE et du PROCESSUS : `calypso-pdf` (depuis 1.0.1 ; processus depuis 1.0.4 — le
Moniteur système trouve l'icône en comparant le nom du processus à l'Exec du .desktop : avec « calypso », pas
d'icône, vu chez Tof). Ubuntu / Debian ont déjà un paquet
« calypso » (serveur CalDAV : /usr/bin/calypso, calypso.1, module Python `calypso` dans dist-packages) en
version 2.1, qu'apt installait à la place de la 1.0.0 (vu chez Tof). L'application reste « Calypso »
(menu, fenêtre, site), identifiant io.github.calypso.Calypso et réglages inchangés ; code privé dans
/usr/share/calypso-pdf (notre lanceur le met en tête des chemins d'import : le module `calypso` du serveur,
s'il est installé, n'est jamais pris). Vérifier qu'un nom est libre AVANT de publier (packages.ubuntu.com,
`apt-cache policy NOM`).

PPA `ppa:nourpon/calypso` (créé par Tof) : `tools/ppa.sh` chez Tof (noble puis resolute,
puis le site par `tools/site.sh`, dossier Calypso des pages perso Free). Nouvelle version : version dans
`calypso/__init__.py`, `debian/calypso.1`, `<release>` de la fiche AppStream, entrée de `debian/changelog`
(« X~noble1 », date RÉELLE — `date -R`), commit « Version X » sur main : `.github/workflows/release-deb.yml`
publie le .deb dans les Releases — SEULEMENT pour un commit dont le message commence par « Version »
(un changelog préparé à l'avance ne publie rien). Site : `site/index.html` (anglais, tons turquoise ;
Odysseus bleu, Ithaca violet, Nausicaa orange), captures de `site/img/` en anglais (`LANGUAGE=en`, sombre
sauf light.png), captures du README dans `docs/captures/` en français. Version dans la pastille et
l'accroche du site : à tenir à jour. Paquet vérifié ici : dpkg-buildpackage, lintian, appstreamcli.

## Tests

Le `python3` du bac à sable n'a pas `gi` : utiliser `python3.12`.

```sh
python3.12 -m unittest discover -s tests            # moteur (vrai Poppler, PDF faits par cairo)
xvfb-run -a -s "-screen 0 1400x1000x24" python3.12 tests/ui_smoke.py   # doit finir par « Aucune erreur. »
LANGUAGE=en … ; LANGUAGE=de …
xvfb-run -a -s "-screen 0 1400x1000x24" python3.12 tests/ui_mouse.py   # vrais gestes (xdotool, openbox)
python3 -m pyflakes calypso tests tools
```

Documents d'essai : `tests/samples.py` (livre de 12 pages avec sommaire, liens, image ; pages de tailles
différentes ; chiffré par qpdf ; formulaire écrit à la main : texte, multiligne, case, radios, liste).
Une capture ou un test qui quitte avec un document modifié doit poser `dirty = False` (sinon la question
« Enregistrer ? » attend). Captures : `xvfb-run -a -s "-screen 0 1400x1000x24" python3.12
tools/screenshot.py SORTIE.png [--dark] [--sidebar=outline] [--search=TEXTE] [--welcome] …`.
