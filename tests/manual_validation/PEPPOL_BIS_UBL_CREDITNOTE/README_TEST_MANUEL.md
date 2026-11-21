# Validation manuelle — avoir Peppol BIS (UBL CreditNote)

Profil : `PEPPOL_BIS_UBL_CREDITNOTE` (Peppol BIS Billing 3.0, avoir UBL 2.1, processus de
facturation Billing 01). Ce dossier sert à vérifier à la main, dans l'interface Streamlit, ce
que le validateur affiche réellement pour un avoir Peppol.

Il ne remplace pas les tests automatisés. Le corpus automatisé reste dans
`tests/fixtures/creditnote_peppol/` (166 fichiers, non déplacés, non renommés). Les 163 fichiers
présents ici en sont des **copies identiques**, choisies pour être parlantes ; le test
`tests/test_manual_validation_peppol_creditnote.py` vérifie que chaque copie est identique à sa
source et que les résultats attendus du catalogue sont ceux que le moteur produit. Trois
fichiers du corpus ne sont pas copiés, parce qu'ils répètent un cas déjà présent avec la même
formulation : `cnp_r20_r051_base_imposable_devise_differente.xml`,
`cnp_r20_r054_deux_totaux_sans_devise.xml` et `cnp_r20_f001_date_de_livraison.xml`.

Tous les fichiers sont synthétiques : ils ne contiennent aucune donnée réelle et dérivent des
avoirs synthétiques du projet. Rien n'est copié de la release officielle Peppol, dont la
redistribution n'est pas établie ; l'exemple d'avoir d'OpenPeppol suivi par les tests
automatisés reste dans `data/real_cases/peppol/unsupported/`. Le corpus ne contient aucune
facture Peppol : la comparaison avec la facture se fait dans
`tests/manual_validation/PEPPOL_BIS_UBL_INVOICE/`.

## Contenu

| Dossier | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| `01_valides/` | 13 | Aucun message d'erreur, et la mention de contrôle partiel bien visible : l'avoir de référence, un avoir de plusieurs lignes et taux avec remise et charge, des données riches, une pièce jointe admise, deux notes entre parties allemandes, la version UBL 2.1 déclarée |
| `02_erreurs_simples/` | 34 | Une anomalie principale par fichier : un fichier pour chacune des 26 règles Peppol qui peuvent signaler une anomalie, et huit fichiers pour des règles EN 16931 de l'avoir exécutées sur un avoir Peppol |
| `03_multi_erreurs/` | 5 | Plusieurs anomalies dans un même avoir (au moins trois règles) : un message par anomalie, dans l'ordre des règles |
| `04_xml_xsd/` | 4 | Document illisible, DOCTYPE refusé, erreurs de structure (dont les fichiers « frontière » interceptés par le contrôle de structure) |
| `05_profils_versions/` | 28 | Avoir non reconnu comme avoir Peppol (dont les deux fichiers « frontière » de la reconnaissance du profil), processus autres que Billing 01, spécification qui n'est pas Peppol BIS Billing, avoir EN 16931 sans marqueur Peppol, extension déclarée, version UBL refusée ou non contrôlée |
| `06_cas_limites/` | 79 | Marges et arrondis, signes tels qu'écrits, espaces, casse, espace insécable, indicateurs écrits « 0 » ou « 1 », commentaires qui coupent un texte, règles non évaluables, première règle du pattern, éléments placés dans une extension, éléments vides |

`CATALOGUE.csv` décrit chaque fichier : objectif, provenance, règles attendues en violation,
bandeau attendu, statuts, messages et recommandations visibles attendus (mot pour mot), règles
non évaluées, façon de le tester dans Streamlit, empreinte SHA-256 et fichier source.

## Lancer l'interface

Depuis la racine du projet, dans PowerShell :

```powershell
.\venv\Scripts\python.exe -m streamlit run a10_prototype.py
```

Streamlit indique dans la console l'adresse à ouvrir (http://localhost:8501/ par défaut).

## Tester un fichier

1. Dans la zone de dépôt, choisir un fichier de ce dossier (un seul à la fois).
2. Cliquer sur **Lancer la validation**. **Aucune case n'est à cocher pour un avoir Peppol** :
   dès que le validateur reconnaît un avoir UBL, il le confie au moteur multiprofil, qui
   identifie lui-même son profil.
3. Comparer l'affichage avec la ligne du fichier dans `CATALOGUE.csv`.
4. Cliquer sur **Réinitialiser** avant de passer au fichier suivant.

La case « Identifier automatiquement le profil de la facture » ne sert donc pas ici, sauf
pour les quatre fichiers que l'écran **ne reconnaît pas comme un avoir** :
`04_xml_xsd/cnp_entree_xml_illisible.xml`, `04_xml_xsd/cnp_entree_doctype_entite_externe.xml`,
`05_profils_versions/cnp_self_billing_racine.xml` et
`05_profils_versions/cnp_racine_namespace_faux.xml` (document illisible ou refusé, racine
d'un autre type, racine d'un espace de noms inconnu). Pour ces fichiers, la colonne
`testable_dans_streamlit` du catalogue indique « oui, case « Identifier automatiquement le
profil de la facture » cochée » : les attendus du catalogue décrivent l'affichage obtenu case
cochée. Pour les 159 autres fichiers, la colonne indique « oui » : la case est sans effet.

**Si l'un de ces quatre fichiers est testé sans cocher la case**, il suit le service
historique AIFE BASE, comme toute facture dont le profil n'est pas reconnu : le bandeau
affiche `REJETÉE` (« Facture non conforme — corrections requises »), la vignette « Profil »
`INCONNU`, et le bloc « Portée du contrôle » est absent. Les deux racines inconnues y sont
refusées par le message historique « Format 'UNKNOWN' détecté… ». Les attendus du catalogue
ne s'appliquent alors pas.

## Ce qu'il faut observer

**Le bandeau de résultat.** Trois cas possibles pour un avoir :

- `AUCUNE ANOMALIE` — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle
  partiel : la conformité complète à Peppol BIS Billing 3.0 n'est pas établie ». Le
  validateur ne contrôle qu'une partie des règles : ce résultat n'est pas une certification.
  Pour l'avoir EN 16931 sans marqueur Peppol
  (`05_profils_versions/cnp_en16931_strict_processus_billing_01.xml`), la fin du texte est
  « … à EN 16931 n'est pas établie ».
- `REJETÉE` — « Avoir non conforme — corrections requises » : au moins une anomalie de
  structure ou de règle métier a été trouvée.
- `NON ÉVALUÉ` — « Contrôle non conclu — la conformité de l'avoir n'a pas été évaluée » : le
  document, son profil, son processus ou sa version n'ont pas permis de mener le contrôle. Ce
  n'est pas une non-conformité démontrée.

**Jamais le mot « facture » pour un avoir reconnu.** Les messages, les recommandations, le
bandeau et les vignettes parlent de « l'avoir », de « la ligne d'avoir », de la « quantité
créditée ». Deux exceptions, attendues : la recommandation générale d'un profil non reconnu
cite les deux types de document (« … correspond au type de document transmis (facture ou
avoir) … ») ; et les quatre fichiers que l'écran ne reconnaît pas comme un avoir (voir plus
haut) sont présentés avec les libellés d'une facture (« la conformité de la facture n'a pas été
évaluée ») : l'écran n'a aucun moyen d'établir qu'il s'agit d'un avoir.

**Les vignettes.** « Profil » affiche `Avoir Peppol BIS` ; une ligne « Profil appliqué : Avoir
Peppol BIS — identifiant technique : PEPPOL_BIS_UBL_CREDITNOTE » donne l'identifiant complet.
Un profil non reconnu affiche `Non reconnu`, un profil reconnu mais non appliqué (version UBL
refusée ou non contrôlée) `Non pris en charge`. Quand le contrôle n'est pas conclu, la vignette
du décompte s'intitule « Nb messages » au lieu de « Nb erreurs ». La vignette du numéro
s'intitule « Avoir ID ».

**Les étapes du parcours.** Le parcours affiché indique `Règles métier Peppol BIS Billing 3.0
(57)` quand les règles ont été exécutées : les 30 règles EN 16931 de l'avoir, puis les 27
règles Peppol. Il indique `Règles métier (non exécutées)` sinon (structure en erreur, version
refusée ou non contrôlée, profil non reconnu). `Règles métier EN 16931 (30)` signale un avoir
reconnu comme avoir EN 16931.

**La mention de contrôle partiel.** Le bloc « Portée du contrôle — couverture partielle »
rappelle que le contrôle est partiel, au regard de Peppol BIS Billing 3.0, et donne le
décompte des règles appelées, applicables, évaluées, non évaluées et en violation. Pour l'avoir
de référence (`01_valides/cnp_valide_billing_01.xml`) : 57 règles appelées, 41 évaluées, 16 non
évaluées, 0 en violation. Sans erreur, le texte « Aucune erreur détectée. » est suivi de la
même mention, qui se termine par « La conformité complète à Peppol BIS Billing 3.0 n'a pas été
établie. » Quand le profil est reconnu mais que les règles ne sont pas exécutées (erreur de
structure, version UBL refusée ou non contrôlée), le bloc est affiché avec un décompte à zéro ;
il est absent quand le profil n'est pas reconnu ou que le document est illisible.

**Les règles non évaluées.** Le même bloc liste chaque règle non évaluée avec sa raison. Dans
l'avoir de référence, seize règles n'ont rien à contrôler (pas de période, de virement, de
devise de comptabilisation, de remise, de charge, de pièce jointe… : « l'élément concerné par la
règle est absent du document »). Deux autres raisons sont illustrées dans `06_cas_limites/` :
« le texte de la donnée est coupé en plusieurs morceaux par un commentaire placé à
l'intérieur : la règle officielle ne peut pas être évaluée » (six fichiers, par exemple
`cnp_r20_r004_commentaire_au_milieu.xml`) et « le résultat du contrôle dépend du nombre de
décimales conservées pour une division qui ne tombe pas juste : la règle officielle ne peut pas
être évaluée sans ambiguïté » (`cnp_r20_r120_division_non_decimale.xml`). Une règle non
évaluée n'est jamais comptée comme satisfaite.

**Chaque message.** Pour une règle métier, le titre de la carte est le nom du champ concerné
(par exemple « Référence de l'acheteur ou du bon de commande »). « Description » dit ce qui ne
va pas, « Action corrective » dit quoi corriger : ce sont les textes des colonnes
`messages_visibles_attendus` et `recommandations_visibles_attendues` du catalogue. Les éléments
techniques (référence de la règle, référence du champ, emplacement XML, ligne) sont dans les
étiquettes de la carte, jamais dans la phrase. Pour une erreur de structure, le titre est
« Structure du document ».

**Aucune trace technique.** Aucun message ne montre de trace d'exception, de nom de fonction,
de chemin de fichier du poste ou de marqueur de gabarit (accolades).

**Le rapport JSON.** Il garde ses codes d'origine (`ACCEPTEE`, `250`, `NOT_EVALUATED`…) : seule
la présentation est en français. La colonne `statuts_attendus` du catalogue reprend ces codes.

## Les 27 règles Peppol livrées

Chaque règle qui peut signaler une anomalie a un fichier dans `02_erreurs_simples/` :

| Règle | Fichier |
|---|---|
| PEPPOL-EN16931-R007 | `cnp_r20_r007_texte_apres_commentaire.xml` |
| PEPPOL-EN16931-R003 | `cnp_r20_r003_reference_absente.xml` |
| PEPPOL-EN16931-R010 | `cnp_r20_r010_acheteur_sans_adresse.xml` |
| PEPPOL-EN16931-R020 | `cnp_r20_r020_vendeur_sans_adresse.xml` |
| PEPPOL-EN16931-R051 | `cnp_r20_r051_devise_total_differente.xml` |
| PEPPOL-EN16931-R053 | `cnp_r20_r053_deux_totaux_ventiles.xml` |
| PEPPOL-EN16931-R054 | `cnp_r20_r054_second_total_sans_devise.xml` |
| PEPPOL-EN16931-R055 | `cnp_r20_r055_signes_opposes.xml` |
| PEPPOL-EN16931-R005 | `cnp_r20_r005_devise_identique.xml` |
| PEPPOL-EN16931-R040 | `cnp_r20_r040_document_montant_errone.xml` |
| PEPPOL-EN16931-R041 | `cnp_r20_r041_pourcentage_sans_base.xml` |
| PEPPOL-EN16931-R042 | `cnp_r20_r042_base_sans_pourcentage.xml` |
| PEPPOL-EN16931-R043 | `cnp_r20_r043_indicateur_zero.xml` |
| PEPPOL-EN16931-R120 | `cnp_r20_r120_montant_net_errone.xml` |
| PEPPOL-EN16931-R121 | `cnp_r20_r121_quantite_de_base_nulle.xml` |
| PEPPOL-EN16931-R130 | `cnp_r20_r130_unite_differente.xml` |
| PEPPOL-EN16931-F001 | `cnp_r20_f001_fuseau_horaire.xml` |
| PEPPOL-EN16931-R008 | `cnp_r20_r008_note_vide.xml` |
| PEPPOL-EN16931-R002 | `cnp_r20_r002_deux_notes.xml` |
| PEPPOL-EN16931-R100 | `cnp_r20_r100_deux_references.xml` |
| PEPPOL-EN16931-R101 | `cnp_r20_r101_code_different.xml` |
| PEPPOL-EN16931-R080 | `cnp_r20_r080_deux_references_de_projet.xml` |
| PEPPOL-EN16931-CL002 | `cnp_r20_cl002_code_hors_liste.xml` |
| PEPPOL-EN16931-CL003 | `cnp_r20_cl003_code_hors_liste.xml` |
| PEPPOL-EN16931-CL006 | `cnp_r20_cl006_code_hors_liste.xml` |
| PEPPOL-EN16931-CL001 | `cnp_r20_cl001_type_hors_liste.xml` |

La vingt-septième règle, PEPPOL-EN16931-R004 (identifiant de spécification Peppol), n'a pas de
fichier dans `02_erreurs_simples/` : elle ne signale jamais d'anomalie. Un avoir dont
l'identifiant de spécification est refusé n'est pas reconnu comme avoir Peppol
(`05_profils_versions/cnp_marqueur_double_deux_points.xml`) ; pour un avoir reconnu, la règle
est satisfaite, ou bien non évaluable lorsqu'un commentaire coupe l'identifiant
(`06_cas_limites/cnp_r20_r004_commentaire_au_milieu.xml`).

Vingt-quatre de ces fichiers ne déclenchent que leur règle. Deux en déclenchent une autre,
parce que la même donnée est lue par deux règles :

- `cnp_r20_r053_deux_totaux_ventiles.xml` : BR-CO-15, puis PEPPOL-EN16931-R053. Avec deux
  totaux de TVA dans la devise de l'avoir, la règle EN 16931 ne peut plus vérifier le total
  TTC. Aucun fichier du corpus ne montre PEPPOL-EN16931-R053 seule pour l'avoir lui-même ;
- `cnp_r20_r005_devise_identique.xml` : PEPPOL-EN16931-R054, puis PEPPOL-EN16931-R005. Dès
  qu'une devise de comptabilisation est indiquée, un total de TVA dans cette devise est
  attendu ; il manque ici. Aucun fichier du corpus ne montre PEPPOL-EN16931-R005 seule.

Huit autres fichiers de `02_erreurs_simples/` montrent des règles EN 16931 de l'avoir exécutées
sur un avoir Peppol, avant les règles Peppol (ce sont tous les cas que le corpus Peppol de
l'avoir contient) :

- `cnp_r20_r130_sans_quantite_creditee.xml` : BR-22 seule ;
- `cnp_r20_r120_quantite_absente.xml` : BR-22, puis PEPPOL-EN16931-R120 (quantité comptée
  pour 1) ;
- `cnp_r20_r120_prix_absent.xml` : BR-26, puis PEPPOL-EN16931-R120 (prix compté pour 0) ;
- `cnp_r20_r120_montant_net_absent.xml` : BR-24, puis PEPPOL-EN16931-R120 ;
- `cnp_r20_r051_devise_document_absente.xml` : BR-05, puis PEPPOL-EN16931-R051 pour chacun
  des neuf montants ;
- `cnp_r20_r010_acheteur_sans_partie.xml` : BR-07 et BR-10, puis PEPPOL-EN16931-R008 (bloc de
  l'acheteur vide) ; PEPPOL-EN16931-R010 est sans objet ;
- `cnp_r20_r055_total_dans_autre_devise.xml` : BR-53, puis PEPPOL-EN16931-R055 ;
- `cnp_r20_r053_aucun_total_ventile.xml` : BR-CO-15, puis PEPPOL-EN16931-R053.

Le détail des 30 règles EN 16931 de l'avoir, avec un fichier par règle, est dans
`tests/manual_validation/EN16931_CORE_UBL_CREDITNOTE/`.

## Les 6 règles interceptées avant les règles métier

Ces règles ne sont pas exécutées comme règles métier : le défaut qu'elles visent est arrêté
plus tôt, par la reconnaissance du profil ou par le contrôle de structure. Le message affiché
est donc celui de cette étape, jamais celui de la règle, et la règle n'est pas comptée comme
évaluée.

| Règle | Fichier frontière | Étape qui intercepte |
|---|---|---|
| PEPPOL-EN16931-R001 | `05_profils_versions/cnp_processus_absent.xml` | Reconnaissance du profil |
| BR-01 | `05_profils_versions/cnp_marqueur_customization_absent.xml` | Reconnaissance du profil |
| BR-03 | `04_xml_xsd/cnp_structure_plusieurs_erreurs.xml` | Contrôle de structure |
| BR-15 | `04_xml_xsd/cnp_structure_une_erreur.xml` | Contrôle de structure |

Les deux premiers fichiers se testent sans case : ce sont des avoirs, mais sans identifiant de
processus ou sans identifiant de spécification ; aucun profil n'est reconnu et rien n'est
contrôlé. Les deux autres sont reconnus comme avoirs Peppol et rejetés par le contrôle de
structure. `cnp_structure_plusieurs_erreurs.xml` n'a pas non plus de ligne d'avoir (défaut visé
par BR-16) : le schéma signale le premier écart de chaque bloc, si bien que l'absence de ligne
n'est pas citée, mais l'avoir est arrêté avant les règles. Les fichiers frontière dédiés de
BR-16 et de BR-46 (ventilation de TVA sans montant) sont dans
`tests/manual_validation/EN16931_CORE_UBL_CREDITNOTE/04_xml_xsd/`.

## Les 3 règles retenues sans livraison

Ces règles de listes de codes figurent dans la liste du profil, mais ne sont pas livrées
(réserve A3) : elles ne sont ni exécutées ni comptées, et n'ont aucun fichier.

| Règle | Donnée concernée | Motif |
|---|---|---|
| PEPPOL-EN16931-CL007 | Devise des montants | Liste propre à l'artefact Peppol, dont la licence de redistribution n'est pas établie |
| PEPPOL-EN16931-CL008 | Schéma de l'adresse électronique | Liste propre à l'artefact Peppol, dont la licence de redistribution n'est pas établie |
| PEPPOL-EN16931-P0101 | Code de type d'avoir | Liste propre à l'artefact Peppol, dont la licence de redistribution n'est pas établie |

## Limites connues

- **Contrôle partiel** : la liste du profil compte 62 règles. 53 sont exécutées (26 règles
  EN 16931 de l'avoir et 27 règles Peppol), 6 sont interceptées avant les règles métier
  (BR-01, BR-03, BR-15, BR-16, BR-46, PEPPOL-EN16931-R001) et 3 sont retenues sans livraison.
  Les 4 autres règles EN 16931 de l'avoir (BR-29, BR-50, BR-53, BR-E-01) sont exécutées
  aussi, soit 57 règles appelées. Un résultat `AUCUNE ANOMALIE` vaut pour ces règles
  seulement : contrôle partiel : la conformité complète à Peppol BIS Billing 3.0 n'est pas
  établie, ni la conformité complète à EN 16931.
- **Réserve A3** : PEPPOL-EN16931-CL007, CL008 et P0101 ne sont pas livrées (voir plus haut) ;
  une décision de la responsable est attendue.
- **Réserve R-CL (listes de codes)** : une règle de liste vérifie seulement que le code figure
  dans la liste de l'assertion correspondante des artefacts de validation CEN EN 16931
  (version 1.3.16) ; l'édition des listes UNTDID correspondantes n'est pas établie par ces
  artefacts. Aucune liste n'est reprise de l'artefact Peppol.
- **PEPPOL-EN16931-R004 et R001** : elles sont contrôlées pour la racine du fichier seule, qui
  est le document reconnu. Un élément CreditNote ou Invoice placé dans une extension
  (`06_cas_limites/cnp_r20_r003_document_dans_extension.xml`, par exemple) n'est contrôlé par
  aucune des deux, alors que les autres règles le contrôlent.
- **Processus Billing 01 seul** : pour l'avoir, seul le processus de facturation
  « urn:fdc:peppol.eu:2017:poacc:billing:01:1.0 » est pris en charge (décision de la
  responsable). Les trois autres processus officiels (`cnp_processus_02_reponse.xml`,
  `cnp_processus_france_regulated.xml`, `cnp_processus_france_non_regulated.xml`) reçoivent un
  message « hors de sa capacité », qui précise que le document n'est pas invalide au regard de
  Peppol ; la recommandation affichée est celle, générale, d'une identification insuffisante.
- **Fichiers de validation officiels** : les fichiers Schematron de Peppol et du CEN sont lus
  comme sources ; ils ne sont jamais exécutés. Les règles sont réécrites et testées dans le
  validateur.
- **Valeurs multiples** : aucun fichier du corpus Peppol de l'avoir n'illustre une règle non
  évaluable parce qu'une donnée est déclarée plusieurs fois ; ce cas est illustré dans la zone
  de l'avoir EN 16931.
- **Devise vide citée « () »** : dans `03_multi_erreurs/cnp_r20_r005_devises_vides.xml`, deux
  règles EN 16931 de l'avoir (BR-53, BR-CO-15) citent la devise vide sous la forme « () »,
  alors que la règle Peppol PEPPOL-EN16931-R054 l'omet. C'est le texte actuel du validateur,
  repris tel quel par le catalogue.
- **Fichiers non reconnus comme avoir** : sans la case, ils suivent le service historique
  (voir « Tester un fichier ») ; case cochée, ils sont présentés avec les libellés d'une
  facture.
- **Messages de structure** : ils viennent du contrôle de structure et citent le nom des
  balises et leur chemin.
- **Attendus du catalogue** : ils servent à détecter une dérive du validateur. Ils ne prouvent
  pas à eux seuls la conformité à la norme.
- **Empreintes** : la colonne `sha256_lf` est calculée sur le contenu avec des fins de ligne
  LF, forme sous laquelle Git conserve ces fichiers ; une copie de travail Windows peut les
  présenter avec des fins de ligne CRLF sans que le contenu change.
