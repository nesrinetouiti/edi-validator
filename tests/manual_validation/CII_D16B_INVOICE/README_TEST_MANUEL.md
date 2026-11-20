# Validation manuelle — facture CII D16B

Profil : `CII_D16B_INVOICE` (UN/CEFACT Cross Industry Invoice D16B, binding CEN EN 16931,
sous-ensemble SCRDM distribué par CEN/TC 434). Ce dossier sert à vérifier à la main, dans
l'interface Streamlit, ce que le validateur affiche réellement pour une facture CII.

Il ne remplace pas les tests automatisés. Le corpus automatisé reste dans
`tests/fixtures/invoice_cii_d16b/` (362 fichiers, non déplacés, non renommés). Les 180 fichiers
présents ici en sont des **copies identiques**, choisies pour être parlantes ; le test
`tests/test_manual_validation_cii_d16b_invoice.py` vérifie que chaque copie est identique à sa
source et que les résultats attendus du catalogue sont ceux que le moteur produit, dans le mode
d'essai indiqué pour chaque fichier.

Provenance des fichiers :

- fixtures synthétiques du projet (données fictives) : leur nom commence par `cii_` comme
  dans le corpus ;
- exemples officiels de la validation CEN EN 16931 1.3.16 : nom préfixé par `cii_cen_` ;
- mutations du référentiel V1.2.5, dérivées d'un exemple officiel CEN : nom préfixé par
  `cii_mutation_`.

Les exemples officiels et les mutations sont distribués sous licence EUPL 1.2 : la copie
identique de la licence est jointe (`LICENSE.txt`). Aucun fichier Factur-X ni aucun fichier
D22B n'est copié ici, leur redistribution n'étant pas établie. Le `.gitattributes` du dossier
protège les octets des copies, comme celui du corpus (aucune conversion de fins de ligne) ; il
désactive aussi le contrôle des espaces de fin de ligne pour les huit copies dont des lignes se
terminent par des espaces : la fixture du numéro fait d'espaces et sept exemples officiels.

## Contenu

| Dossier | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| `01_valides/` | 16 | Aucun message d'erreur, et la mention de contrôle partiel bien visible : facture de référence, facture riche (plusieurs lignes, taux, remises et charges), deux devises, écritures décimales, et onze exemples officiels CEN contrôlés **sans case** grâce au choix par compatibilité structurelle |
| `02_erreurs_simples/` | 74 | Une anomalie principale par fichier : un fichier pour chacune des 74 règles exécutées (compléments syntaxiques, règles métier, sept listes de codes et dix-huit gardes de cardinalité) |
| `03_multi_erreurs/` | 11 | Plusieurs anomalies dans une même facture (au moins trois règles) : un message par anomalie, dans l'ordre des règles ; une facture par lot de règles |
| `04_xml_xsd/` | 13 | Document illisible ou refusé à l'entrée, erreurs de structure (case de cible cochée : le détail des écarts est affiché), et trois documents dont la structure n'est pas compatible avec le format CII D16B (sans case : rien n'est contrôlé) |
| `05_profils_versions/` | 21 | Spécification absente, vide, répétée, d'une CIUS ou d'un autre guide (dont FERD), autre écriture de la spécification, bordures D22B, cible explicite, racine qui n'est pas CII, et les trois fichiers « frontière » de la sélection du profil |
| `06_cas_limites/` | 45 | Arrondis, espaces et casse, espace insécable, commentaires, indicateurs écrits « 0 », « 1 » ou entourés d'espaces, règles non évaluables, ventilations captées par une règle antérieure, totaux absents ou nuls |

`CATALOGUE.csv` décrit chaque fichier : objectif, règles attendues en violation, bandeau
attendu, messages et recommandations visibles attendus (mot pour mot), règles non
évaluées, façon de le tester dans Streamlit, empreinte SHA-256 et fichier source.

## Lancer l'interface

Depuis la racine du projet, dans PowerShell :

```powershell
.\venv\Scripts\python.exe -m streamlit run a10_prototype.py
```

Streamlit indique dans la console l'adresse à ouvrir (http://localhost:8501/ par défaut).

## Tester un fichier

1. Dans la zone de dépôt, choisir un fichier de ce dossier (un seul à la fois).
2. Lire la colonne `testable_dans_streamlit` de sa ligne dans `CATALOGUE.csv`, cocher la case
   qu'elle indique s'il y en a une, puis cliquer sur **Lancer la validation**.
3. Comparer l'affichage avec la ligne du fichier dans `CATALOGUE.csv`.
4. Cliquer sur **Réinitialiser** avant de passer au fichier suivant.

**Aucune case n'est à cocher pour une facture CII** : dès que le validateur reconnaît un
fichier CII, il le confie au moteur multiprofil, qui choisit lui-même le profil de
validation lorsque le document se réclame de la norme EN 16931 et que sa structure est
compatible avec le format CII D16B (avenant A4 du 20/11/2026). Pour les 159 autres fichiers
que ceux cités ci-dessous, la colonne indique « oui » : aucune case n'est cochée.

Deux cases existent pourtant, et le catalogue les demande pour quelques fichiers :

- « oui, case « Contrôler ce document comme une facture CII D16B (EN 16931) » cochée » :
  18 fichiers. Cette case n'est proposée que pour un fichier CII. Elle demande le contrôle
  selon le format CII D16B (cible explicite) : pour un document de structure incorrecte, le
  détail des écarts de structure est affiché ; pour un document qui n'indique pas exactement
  la spécification EN 16931, la demande est refusée avec la valeur lue. Le profil est alors
  présenté comme « demandé ».
- « oui, case « Identifier automatiquement le profil de la facture » cochée » : 3 fichiers
  (`04_xml_xsd/cii_entree_xml_illisible.xml`, `04_xml_xsd/cii_entree_doctype_entite_externe.xml`,
  `05_profils_versions/cii_racine_autre_espace_de_noms.xml`). L'écran ne les reconnaît pas
  comme des fichiers CII : sans case, ils suivraient le parcours historique AIFE BASE, comme
  toute facture dont le profil n'est pas reconnu, et les attendus du catalogue ne
  s'appliqueraient pas (vignette « Profil » `BASE`, étape `Règles métier (19)`).

Tester un fichier « oui » case de cible cochée donne le même contrôle, mais le profil est
présenté comme « demandé » et la phrase du choix par compatibilité structurelle disparaît.
Tester sans case un fichier qui demande la case de cible donne le refus sans cible : profil
non reconnu ou structure non compatible, rien n'est contrôlé.

## Ce qu'il faut observer

**Le bandeau de résultat.** Trois cas possibles :

- `AUCUNE ANOMALIE` — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle
  partiel : la conformité complète à EN 16931 (CII D16B) n'est pas établie ». Le validateur
  ne contrôle qu'une partie des règles : ce résultat n'est pas une certification.
- `REJETÉE` — « Facture non conforme — corrections requises » : au moins une anomalie de
  structure ou de règle métier a été trouvée.
- `NON ÉVALUÉ` — « Contrôle non conclu — la conformité de la facture n'a pas été
  évaluée » : le document, sa spécification ou sa structure n'ont pas permis de mener le
  contrôle. Ce n'est pas une non-conformité démontrée.

**Les vignettes.** « Profil » affiche `Facture CII D16B`. Sans case, une ligne « Profil
appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE » donne l'identifiant
complet ; case de cible cochée, elle commence par « Profil demandé et appliqué ». Une cible
refusée affiche `Non appliqué` ; un document sans profil choisi, `Non reconnu`. Quand le
contrôle n'est pas conclu, la vignette du décompte s'intitule « Nb messages » au lieu de
« Nb erreurs ».

**Les phrases de l'avenant A4.** La version du format CII n'est jamais lue dans le
document : avec ou sans case, le rapport contient la phrase « La version du format CII
utilisée par l'émetteur ne peut pas être établie à partir du document. » Lorsque le profil a
été choisi sans case, la mention de portée commence en plus par « Ce document se réclame de
la norme EN 16931 et sa structure est compatible avec le format CII D16B ; il a été contrôlé
selon ce format. » La compatibilité de structure n'est jamais présentée comme une
conformité. Quand aucun profil n'est choisi (spécification absente, répétée ou différente,
structure non compatible), la phrase sur la version figure dans le message affiché. Les
trois fichiers que l'écran ne reconnaît pas comme CII n'en portent aucune.

**La mention de contrôle partiel.** Le bloc « Portée du contrôle — couverture partielle »
rappelle que le contrôle est partiel, au regard de EN 16931 (CII D16B), et donne le décompte
des règles appelées, applicables, évaluées, non évaluées et en violation. Pour la facture de
référence (`01_valides/cii_valide_reference.xml`) : 74 règles appelées, 67 évaluées, 7 non
évaluées, 0 en violation. Sans erreur, le texte « Aucune erreur détectée. » est suivi de la
même mention, qui dit que la conformité complète à EN 16931 (CII D16B) n'a pas été établie.
Case de cible cochée, le bloc est affiché aussi pour une cible refusée ou une erreur de
structure, avec un décompte à zéro ; il est absent quand aucun profil n'est choisi ou que le
document est illisible.

**Les règles non évaluées.** Le même bloc liste chaque règle non évaluée avec sa raison.
Dans la facture de référence, sept règles n'ont rien à contrôler (pas de remise ni de charge
de niveau document : « l'élément concerné par la règle est absent du document »). Quatre
fichiers de `06_cas_limites/` illustrent l'autre raison, « plusieurs valeurs sont
déclarées : la règle officielle ne peut pas être évaluée sans ambiguïté » (totaux répétés,
deux noms d'article, deux bases imposables, deux montants de TVA dans une ventilation). Une
règle non évaluée n'est jamais comptée comme satisfaite.

**L'étape des règles dans le parcours.** Le parcours affiché indique `Règles métier EN 16931
(CII D16B) (74)` quand les règles ont été exécutées, `Règles métier (non exécutées)` sinon,
et `Règles métier (19)` le parcours AIFE (fichier « Identifier automatiquement » testé sans
case).

**Chaque message.** Pour une règle métier, le titre de la carte est le nom du champ
concerné (par exemple « Numéro de la facture »). « Description » dit ce qui ne va pas,
« Action corrective » dit quoi corriger : ce sont les textes des colonnes
`messages_visibles_attendus` et `recommandations_visibles_attendues` du catalogue. Les
éléments techniques (référence de la règle, terme métier, emplacement XML, ligne) sont dans
les étiquettes de la carte. Pour une erreur de structure, le titre est « Structure du
document ».

**Aucune trace technique.** Aucun écran ne doit montrer de trace d'exécution Python, de
chemin de fichier temporaire ou de nom de module. Un incident technique serait présenté par
le message « Le contrôle de ce document a été interrompu par un incident technique. Sa
conformité n'a pas été évaluée. »

**Le rapport JSON.** Il garde ses codes d'origine (`ACCEPTEE`, `250`, `NOT_EVALUATED`…) :
seule la présentation est en français. La colonne `statuts_attendus` du catalogue reprend
ces codes.

## Les 74 règles exécutées

Chaque règle exécutée a un fichier dans `02_erreurs_simples/` :

| Règle | Fichier |
|---|---|
| CII-SR-014 | `cii_r18_br04_type_absent.xml` |
| CII-DT-097 | `cii_r18_dt097_date_avec_tirets.xml` |
| CII-DT-037 | `cii_r18_dt037_regime_minuscules.xml` |
| BR-02 | `cii_r18_br02_numero_vide.xml` |
| BR-03 | `cii_r18_br03_date_autre_format.xml` |
| BR-04 | `cii_r18_br04_type_vide.xml` |
| BR-05 | `cii_r18_br05_devise_absente.xml` |
| CII-SR-477 | `cii_r18_sr477_total_lignes_en_double.xml` |
| CII-SR-478 | `cii_r18_sr478_total_charges_en_double.xml` |
| CII-SR-479 | `cii_r18_sr479_total_remises_en_double.xml` |
| CII-SR-480 | `cii_r18_sr480_total_hors_tva_deux_devises.xml` |
| CII-SR-481 | `cii_r18_sr481_arrondi_en_double.xml` |
| CII-SR-482 | `cii_r18_sr482_total_ttc_trois_fois.xml` |
| CII-SR-483 | `cii_r18_sr483_montant_information_en_double.xml` |
| CII-SR-484 | `cii_r18_sr484_montant_paye_en_double.xml` |
| CII-SR-485 | `cii_r18_sr485_total_remise_en_double.xml` |
| CII-SR-486 | `cii_r18_sr486_montant_en_double.xml` |
| CII-SR-487 | `cii_r18_sr487_montant_a_payer_en_double.xml` |
| CII-SR-488 | `cii_r18_sr488_montant_en_double.xml` |
| CII-SR-489 | `cii_r18_sr489_montant_meme_devise.xml` |
| CII-SR-490 | `cii_r18_sr490_montant_en_double.xml` |
| CII-SR-491 | `cii_r18_sr491_montant_trois_fois.xml` |
| CII-SR-492 | `cii_r18_sr492_montant_en_double.xml` |
| CII-SR-493 | `cii_r18_sr493_montant_en_double.xml` |
| CII-SR-494 | `cii_r18_sr494_montant_en_double.xml` |
| BR-12 | `cii_r18_br12_total_lignes_absent.xml` |
| BR-13 | `cii_r18_br13_total_hors_tva_absent.xml` |
| BR-14 | `cii_r18_br14_total_ttc_absent.xml` |
| BR-15 | `cii_r18_br15_montant_a_payer_absent.xml` |
| BR-CO-10 | `cii_r18_brs08_base_suit_les_lignes.xml` |
| BR-CO-11 | `cii_r18_brs08_remise_s_total_des_remises_faux.xml` |
| BR-CO-12 | `cii_r18_brs08_charge_s_total_des_charges_faux.xml` |
| BR-CO-13 | `cii_r18_brco13_ecart_remises_et_charges.xml` |
| BR-CO-14 | `cii_r18_brco14_ecart.xml` |
| BR-CO-15 | `cii_r18_brco15_ecart.xml` |
| BR-CO-16 | `cii_r18_brco16_ecart.xml` |
| BR-CO-17 | `cii_r18_brco17_taux_nul_montant_non_nul.xml` |
| BR-S-09 | `cii_r18_brs09_arrondi_et_borne.xml` |
| BR-CL-01 | `cii_r18_brcl01_type_hors_liste.xml` |
| BR-CL-03 | `cii_r18_brcl03_devise_tva_hors_liste.xml` |
| BR-CL-04 | `cii_r18_brcl04_devise_hors_liste_sans_total_de_tva.xml` |
| BR-CL-14 | `cii_r18_brcl14_pays_hors_liste.xml` |
| BR-CL-16 | `cii_r18_brcl16_moyens_hors_liste.xml` |
| BR-CL-17 | `cii_r18_br32_code_vide.xml` |
| BR-CL-18 | `cii_r18_brcl18_categories_hors_liste.xml` |
| BR-06 | `cii_r18_br06_nom_vendeur_absent.xml` |
| BR-07 | `cii_r18_br07_nom_acheteur_absent.xml` |
| BR-08 | `cii_r18_br08_adresse_vendeur_absente.xml` |
| BR-09 | `cii_r18_br09_pays_vendeur_absent.xml` |
| BR-10 | `cii_r18_br10_adresse_acheteur_absente.xml` |
| BR-11 | `cii_r18_br11_pays_acheteur_absent.xml` |
| BR-45 | `cii_r18_br45_base_absente.xml` |
| BR-46 | `cii_r18_br46_montant_absent_deux_bases.xml` |
| BR-47 | `cii_r18_brs01_ventilation_s_et_ventilation_sans_categorie.xml` |
| BR-48 | `cii_r18_br48_taux_absent_categorie_o_espace.xml` |
| BR-16 | `cii_r18_brs08_aucune_ligne_base_nulle.xml` |
| BR-21 | `cii_r18_br21_identifiant_absent.xml` |
| BR-22 | `cii_r18_br22_quantite_absente.xml` |
| BR-23 | `cii_r18_br23_unite_absente.xml` |
| BR-24 | `cii_r18_br24_montant_net_absent.xml` |
| BR-25 | `cii_r18_br25_nom_absent.xml` |
| BR-26 | `cii_r18_br26_prix_net_absent.xml` |
| BR-CO-18 | `cii_r18_brco18_aucune_ventilation.xml` |
| BR-S-01 | `cii_r18_brs01_ligne_s_sans_ventilation_s.xml` |
| BR-S-02 | `cii_r18_brs02_aucun_identifiant.xml` |
| BR-31 | `cii_r18_br31_montant_absent.xml` |
| BR-32 | `cii_r18_br32_categorie_absente.xml` |
| BR-33 | `cii_r18_br33_motif_absent.xml` |
| BR-36 | `cii_r18_br36_montant_absent.xml` |
| BR-37 | `cii_r18_br37_categorie_absente.xml` |
| BR-38 | `cii_r18_br38_motif_absent.xml` |
| BR-49 | `cii_r18_br49_code_absent.xml` |
| BR-50 | `cii_r18_br50_compte_sans_identifiant.xml` |
| BR-S-08 | `cii_r18_brs08_ecart.xml` |

Les noms viennent du corpus, qui range chaque fichier sous le lot où il a été écrit : par
exemple, le fichier de BR-CO-10 a été écrit pour le lot de BR-S-08 (base qui suit les lignes,
total des lignes faux), et celui de BR-CL-17 pour le lot de BR-32 (catégorie de TVA d'une
remise au code vide).

Soixante-quatre de ces fichiers ne déclenchent que leur règle. Dix en déclenchent une autre,
parce que la même donnée est lue par plusieurs règles :

- `cii_r18_br04_type_absent.xml` : CII-SR-014, puis BR-04. L'en-tête ne porte aucun code de
  type : la garde de cardinalité le signale (aucun code, un seul attendu), puis la règle
  métier (code non renseigné), avec deux phrases différentes ;
- `cii_r18_br04_type_vide.xml` : BR-04, puis BR-CL-01. Un code vide n'est pas renseigné, et
  il ne figure pas dans la liste des codes de type de document ;
- `cii_r18_br12_total_lignes_absent.xml` : BR-12, puis BR-CO-10 et BR-CO-13, qui lisent ce
  total ;
- `cii_r18_br13_total_hors_tva_absent.xml` : BR-13, puis BR-CO-13 et BR-CO-15, qui lisent
  ce total ;
- `cii_r18_br14_total_ttc_absent.xml` : BR-14, puis BR-CO-15 et BR-CO-16, qui lisent ce
  total ;
- `cii_r18_br15_montant_a_payer_absent.xml` : BR-15, puis BR-CO-16, qui lit ce montant ;
- `cii_r18_br08_adresse_vendeur_absente.xml` : BR-08, puis BR-09. Sans adresse, le code de
  pays de l'adresse manque aussi ;
- `cii_r18_br10_adresse_acheteur_absente.xml` : BR-10, puis BR-11, pour la même raison ;
- `cii_r18_br22_quantite_absente.xml` : BR-22, puis BR-23. Sans quantité, l'unité de la
  quantité manque aussi ;
- `cii_r18_br24_montant_net_absent.xml` : BR-24, puis BR-S-08. La ligne sans montant net
  n'entre plus dans la base recalculée au taux normal. Le corpus n'a qu'un fichier où BR-24
  est seule (`cii_r18_brco10_ligne_sans_montant_net.xml`), dont les textes ne sont pas écrits
  à la main dans les tests du profil : il n'est pas copié ici.

Ces dix règles ne sont signalées seules dans aucun fichier de la zone : le corpus n'en
contient pas (sauf BR-24, ci-dessus). Les 64 autres le sont au moins une fois.

## Les 3 règles arrêtées par la sélection du profil

La liste fermée du profil compte 77 lignes : 74 règles exécutées et 3 règles arrêtées
avant les règles métier par la sélection du profil, qui exige une spécification déclarée
exactement une fois, avec la valeur exacte `urn:cen.eu:en16931:2017`. Un document qui les
violerait n'est jamais contrôlé : le message affiché est celui de la sélection, jamais celui
de la règle, et la règle n'est pas comptée comme évaluée.

| Règle | Fichier frontière | Étape qui intercepte |
|---|---|---|
| BR-01 | `05_profils_versions/cii_marqueur_absent.xml` | Sélection du profil |
| CII-SR-009 | `05_profils_versions/cii_marqueur_parametre_en_double.xml` | Sélection du profil |
| CII-SR-010 | `05_profils_versions/cii_marqueur_identifiant_en_double.xml` | Sélection du profil |

Les deux premiers se testent sans case (aucun profil choisi, profil non reconnu) ; le
troisième, case de cible cochée (la cible est refusée avant le contrôle de structure, avec
les deux valeurs lues). La couverture métier de BR-01 (`COV-CII-01`) n'est donc pas livrée :
19 couvertures métier sur 20.

## Limites connues et réserves

- **Contrôle partiel** : 74 règles exécutées (46 règles métier, 3 compléments syntaxiques,
  7 listes de codes, 18 gardes de cardinalité). Un résultat `AUCUNE ANOMALIE` vaut pour ces
  règles seulement : la conformité complète à EN 16931 n'est pas établie, et le validateur
  n'en délivre aucune certification.
- **Réserve « version non établie »** : la version du format CII utilisée par l'émetteur n'est jamais
  établie à partir du document, avec ou sans case. Sans case, « D16B » désigne le format
  selon lequel le document a été contrôlé, choisi parce que sa structure est compatible avec
  ce format ; un document D22B dont la structure est aussi valide en D16B
  (`05_profils_versions/cii_bordure_d22b_valide_aussi_d16b.xml`) est contrôlé selon D16B,
  et un document qui porte un élément propre à D22B
  (`05_profils_versions/cii_bordure_d22b_element_propre_a_d22b.xml`) n'est pas contrôlé,
  sans aucun repli vers D22B.
- **Listes de codes (réserve R-CL)** : une règle de liste vérifie seulement que le code
  figure dans la liste recopiée du test de l'assertion des artefacts de validation CEN
  EN 16931 1.3.16 ; l'édition de chaque liste n'est établie que par ce fichier.
- **Factur-X** : aucun fichier Factur-X n'est copié (redistribution non établie) ; la
  spécification d'un autre guide est illustrée par les exemples officiels FERD et par des
  identifiants fictifs. Un XML Factur-X de profil EN 16931 dont la structure est compatible
  serait contrôlé selon le format CII D16B, sans aucune règle Factur-X ; un profil Factur-X
  MINIMUM, BASIC ou EXTENDED n'est jamais contrôlé.
- **Fichiers de validation officiels** : le fichier Schematron du CEN est lu comme source ;
  il n'est jamais exécuté. Les règles sont réécrites et testées dans le validateur.
- **Exemples officiels** : `CII_example2.xml` (octets identiques à
  `CII_business_example_01.xml`) et la version de l'instantané de `CII_example3.xml` ne sont
  pas copiés ; ils restent dans le corpus.
- **Fichiers non reconnus comme CII par l'écran** : sans case, ils sont contrôlés selon AIFE
  BASE (voir « Tester un fichier »).
- **Messages de structure** : ils viennent du contrôle de structure et citent le nom des
  balises et leur chemin.
- **Attendus du catalogue** : ils servent à détecter une dérive du validateur. Ils ne
  prouvent pas à eux seuls la conformité à la norme.
- **Empreintes** : la colonne `sha256_lf` est calculée sur le contenu avec des fins de
  ligne LF ; les copies, protégées par le `.gitattributes` du dossier, gardent les octets de
  leur source.
