# Fixtures de la facture CII D16B

Profil : `CII_D16B_INVOICE` (UN/CEFACT Cross Industry Invoice D16B, binding CEN EN 16931, sous-ensemble SCRDM
distribué par CEN/TC 434, variante non couplée). Corpus utilisé par `tests/test_cii_invoice_d16b.py` (support
technique, R17), `tests/test_cii_invoice_rules.py` et `tests/test_cii_invoice_messages.py` (règles, R18).
Catalogue : `CATALOGUE_FIXTURES_INVOICE_CII_D16B.csv` (une ligne par fichier : famille, origine, licence,
empreinte SHA-256, résultat attendu sans cible et sous la cible `CII_D16B_INVOICE`).

À R17, aucune règle métier n'était exécutée : un document reconnu, de structure correcte, était lu puis le
contrôle s'arrêtait (niveau `PARSED`, conformité non évaluée). Depuis R18, lot 1, un tel document exécute un
premier lot de règles EN 16931 (voir « Règles, R18, lot 1 » plus bas) : niveau `SEMANTIC_RULES`, conformité
évaluée sur les seules règles exécutées, portée partielle publiée (`portee_validation`). Le lot 2 y ajoute neuf
gardes de cardinalité sur les totaux de l'en-tête (voir « Règles, R18, lot 2 ») ; le lot 3, les neuf gardes des
autres montants du même bloc (voir « Règles, R18, lot 3 ») ; le lot 4, dix règles sur les totaux de la facture —
présence et calculs (voir « Règles, R18, lot 4 ») ; le lot 5, le montant à payer, la TVA des ventilations et sept
règles de listes de codes (voir « Règles, R18, lot 5 ») ; le lot 6, les parties de la facture et les données de
chaque ventilation de TVA (voir « Règles, R18, lot 6 ») ; le lot 7, les lignes de la facture et la TVA au taux
normal (voir « Règles, R18, lot 7 ») ; le lot 8, dernier lot de R18, les remises et charges de niveau document, les
moyens de paiement et la base imposable au taux normal (voir « Règles, R18, lot 8 ») : soixante-quatorze règles
exécutées, trois règles de la liste fermée étant arrêtées en amont par la sélection du profil.

## Sélection du profil

Le namespace CII est commun aux versions D16B et D22B, et la structure seule ne prouve pas la version. Le profil
n'est donc jamais reconnu automatiquement. Il s'applique seulement si les quatre conditions sont réunies :

1. la racine est `rsm:CrossIndustryInvoice` ;
2. le document déclare sa spécification exactement une fois (un seul
   `ram:GuidelineSpecifiedDocumentContextParameter`, un seul `ram:ID`), avec exactement la valeur
   `urn:cen.eu:en16931:2017` — sans retrait d'espaces, sans changement de casse, sans suffixe ;
3. l'appelant demande explicitement la cible `CII_D16B_INVOICE` ;
4. le document est valide au schéma D16B (`schemas/cii_d16b_scrdm_uncoupled/` : le dossier distribué entier y est
   copié à l'octet, 54 fichiers tenus par `MANIFEST_SHA256.csv` ; seuls le schéma principal et ses trois imports,
   les seuls fichiers réellement chargés, figurent à l'inventaire runtime `resources/resources_inventory.csv`).

Sans cible, tout document CII garde le résultat d'avant R17 : profil non reconnu, rien n'est contrôlé.

**Avenant A4 du 20/11/2026** (`docs/multiprofile/AVENANT_A4_SELECTION_CII_PAR_COMPATIBILITE_2026-11-20.md`,
prévaut sur la phrase précédente, conservée comme trace de R17). Sans cible, lorsque les conditions 1 et 2 sont
réunies, le schéma D16B est exécuté une fois à titre d'observation de compatibilité structurelle (exception R9-A4) :
compatible → le profil de validation `CII_D16B_INVOICE` est choisi par compatibilité structurelle et le document est
contrôlé comme sous cible explicite ; non compatible → aucun profil, rien n'est publié comme exécuté ; ressource ou
schéma indisponible → aucun profil, défaillance technique. La détection n'identifie toujours ni profil ni version, et
le rapport dit, avec ou sans cible, que la version du format CII utilisée par l'émetteur ne peut pas être établie.
Le catalogue et la table des vecteurs rejoués portent une colonne `note_avenant_a4` (attendu d'avant de chaque ligne
actualisée ; vecteur de bordure Factur-X « sans cible » : non rejouable, attendu du référentiel conservé).

## Trois dossiers

| Dossier | Fichiers | Origine | Licence |
|---|---|---|---|
| `officiel_cen/` | 16 | exemples officiels de la validation CEN EN 16931 1.3.16, copiés à l'octet | EUPL 1.2 (`LICENSE.txt`) |
| `mutations_referentiel/` | 7 | mutations du référentiel V1.2.5 (13/11/2026), dérivées d'un exemple officiel CEN, copiées à l'octet du ZIP de preuves | EUPL 1.2 (œuvres dérivées ; la mention de licence est conservée dans chaque fichier) |
| `synthetique/` | 339 | fixtures écrites pour le projet, données fictives, dérivées de `cii_valide_reference.xml` : 34 à R17, 31 à R18, lot 1, 14 à R18, lot 2, 14 à R18, lot 3, 47 à R18, lot 4, 40 à R18, lot 5, 36 à R18, lot 6, 54 à R18, lot 7, et 69 à R18, lot 8 (`cii_r18_*.xml`, 305 fichiers) | projet |

Les octets des trois dossiers sont protégés par le `.gitattributes` local (aucune conversion de fins de ligne) et
vérifiés par l'empreinte du catalogue.

### `officiel_cen/`

Quinze fichiers viennent du ZIP officiel `en16931-cii-1.3.16.zip` (dossier `examples/`). Douze portent la
spécification exacte (onze documents distincts : `CII_business_example_01.xml` et `CII_example2.xml` ont les mêmes
octets) ; trois portent une spécification FERD (`CII-BR-CO-10-RoundingIssue.xml`, `CII_business_example_02.xml`,
`CII_business_example_Z.xml`) et ne sont jamais sélectionnés, même sous la cible.

`CII_example3.xml` existe en deux versions, toutes deux présentes : celle du ZIP officiel (`CII_example3.xml`,
empreinte `eda93977…`) et celle de l'instantané du dépôt officiel (`CII_example3__instantane_cen.xml`, empreinte
`5c2e9de6…`), que citent les vecteurs de détection du référentiel. L'écart est connu
(`D16B_IDENTITE_SNAPSHOT_VS_RELEASE.csv` du référentiel : « identique = NON ») ; il est inscrit tel quel, sans
être expliqué ni résolu ici.

### `mutations_referentiel/`

Sept des mutations du ZIP de preuves du référentiel, retenues parce qu'elles touchent la spécification du document
ou sa structure : `NEG_BR-01` (spécification retirée), `NEG_CII-SR-009` et `NEG_CII-SR-010` (spécification en
double), `NEG_BR-02`, `NEG_BR-03`, `NEG_BR-26` et `NEG_CII-SR-014` (structure D16B invalide). Chacune a passé les
quatre vérifications exigées avant import : provenance (membre du ZIP de preuves, empreinte du ZIP vérifiée),
licence, présence à l'inventaire du référentiel (`D16B_MUTATIONS_RESULTATS.csv`), empreinte.

Leur document de base, `CII-BR-CO-10-RoundingIssue.xml`, porte une spécification FERD : sous la cible, ces sept
fichiers sont donc tous refusés **avant** tout contrôle de structure. Ils montrent que la spécification est
contrôlée avant le schéma. Les mutations qui portent sur des règles métier ne sont pas importées à cette étape.

### `synthetique/`

| Famille | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| Documents lus | `cii_valide_reference.xml`, `cii_donnees_multi_lignes_taux_remises_charges.xml`, `cii_marqueur_commentaire_interne.xml`, `cii_marqueur_processus_et_specification.xml` | sélection sous cible, structure correcte, lecture ; chemins D16B, termes métier, emplacements |
| Totaux répétés | `cii_montants_repetes_ordre_a.xml`, `cii_montants_repetes_ordre_b.xml` | le schéma D16B admet plusieurs occurrences d'un même total : toutes sont conservées, dans l'ordre du document, aucune n'est choisie |
| Devises | `cii_plusieurs_devises_ordre_a.xml`, `cii_plusieurs_devises_ordre_b.xml` | chaque montant garde sa devise telle qu'elle est écrite ; un montant sans devise n'en reçoit aucune |
| Signes et écritures | `cii_signes_et_ecritures_decimales.xml` | montants négatifs, signe plus, zéros, espaces : texte conservé, valeur décimale exacte |
| Dates | `cii_dates_formats_divers.xml` | dates conservées telles quelles, avec leur format déclaré ; aucune date n'est calculée |
| Spécification non confirmée | `cii_marqueur_absent.xml`, `cii_marqueur_identifiant_absent.xml`, `cii_marqueur_autre_parametre.xml`, `cii_marqueur_vide.xml`, `cii_marqueur_espaces_de_bord.xml`, `cii_marqueur_casse_differente.xml`, `cii_marqueur_suffixe_cius.xml`, `cii_marqueur_autre_specification.xml`, `cii_marqueur_parametre_en_double.xml`, `cii_marqueur_identifiant_en_double.xml` | la cible ne force jamais le profil : refus avant tout contrôle |
| Structure | `cii_structure_*.xml` (9 fichiers) | arrêt au contrôle de structure, document non lu ; texte des messages |
| Bordure de version | `cii_bordure_d22b_valide_aussi_d16b.xml`, `cii_bordure_d22b_element_propre_a_d22b.xml` | deux documents valides au schéma D22B : rien n'est sélectionné sans cible ; sous la cible, le premier est contrôlé comme D16B parce que D16B est demandé, le second est refusé par la structure D16B, sans repli |
| Autre racine | `cii_racine_autre_espace_de_noms.xml` | ce n'est pas un document CII |
| Entrée | `cii_entree_doctype_entite_externe.xml`, `cii_entree_xml_illisible.xml` | rejet à l'entrée ; l'entité externe n'est jamais résolue |

La validité au schéma D22B des deux documents de bordure a été constatée hors dépôt le 19/11/2026, avec le schéma
UNECE D22B non couplé (non copié dans le projet : sa licence de redistribution n'est pas établie). Aucun test du
dépôt ne dépend de ce schéma.

## Règles, R18, lot 1 — préconditions

Sept règles sont exécutées, dans cet ordre, pour un document qui a passé la sélection et le contrôle de
structure : `CII-SR-014`, `CII-DT-097`, `CII-DT-037` (compléments syntaxiques), puis `BR-02`, `BR-03`, `BR-04`,
`BR-05` (source : `EN16931-CII-validation-preprocessed.sch`, validation CEN 1.3.16, lue et jamais exécutée).
`BR-01`, `CII-SR-009` et `CII-SR-010` ne sont pas livrées : la sélection du profil (spécification exacte et
unique) les arrête avant ; les fixtures `cii_marqueur_*.xml` et `mutations_referentiel/NEG_BR-01.xml`,
`NEG_CII-SR-009.xml`, `NEG_CII-SR-010.xml` en sont la preuve.

Les 31 fixtures `synthetique/cii_r18_*.xml` du lot 1 (famille « regles R18 lot 1 » du catalogue, sauf les trois
arrêtées à la structure) sont dérivées de `cii_valide_reference.xml` : mêmes données, un défaut par fichier autant
que possible. Leur en-tête indique « R18 ».

| Fichiers | Ce qu'on y vérifie |
|---|---|
| `cii_r18_br02_numero_*.xml` (5) | numéro de facture vide, composé d'espaces, réduit à un commentaire : `BR-02` ; réduit à une espace insécable : aucune violation (ce n'est pas un espace XML) ; en double : arrêt à la structure |
| `cii_r18_br03_*.xml` (7) | date d'émission vide (`CII-DT-097` puis `BR-03` : deux constats), déclarée avec un autre code de format, sans code, avec « 102 » suivi d'une espace, écrite sous la forme date et heure : `BR-03` ; aucune date au format 102 : `CII-DT-097` non applicable ; deux dates : arrêt à la structure |
| `cii_r18_br04_type_*.xml` (3) | code de type absent (`CII-SR-014` puis `BR-04` : deux constats) ; vide ou composé d'espaces : `BR-04` seule |
| `cii_r18_br05_devise_*.xml` (3) | devise absente ou vide : `BR-05` ; en double : arrêt à la structure |
| `cii_r18_dt097_*.xml` (5) | date au format 102 écrite avec des tirets, suivie d'une espace insécable : `CII-DT-097` ; commentaire dans la date, huit dates à la limite de la forme admise : aucune violation ; huit dates fautives à huit emplacements : huit violations, chacune désignant sa date |
| `cii_r18_dt037_*.xml` (7) | régime de taxe autre que « VAT », en minuscules, entouré d'espaces, vide : `CII-DT-037` ; absent : aucune violation ; seconde indication de TVA d'une ligne, remises, sous-total de taxe : quatre violations ; aucun élément de taxe : règle non applicable |
| `cii_r18_lot1_multi_erreurs.xml` | les sept règles, dans l'ordre de la composition |

Les occurrences multiples d'une donnée du lot (numéro, code de type, date d'émission, devise) ne passent pas le
schéma D16B : le cas « non évaluable » de ces règles ne se rencontre donc pas par le pipeline ; il est contrôlé
sur le modèle, dans les deux ordres.

Fixtures de R17 dont l'attendu du catalogue change (elles ne sont pas modifiées) : les 24 documents lus —
13 exemples officiels CEN et 11 fixtures synthétiques — passent du niveau `PARSED` au niveau `SEMANTIC_RULES`.
Vingt-trois n'ont aucune violation ; `synthetique/cii_dates_formats_divers.xml`, dont la date d'émission au
format 102 est écrite « 2026-03-15 », viole `CII-DT-097`.

Les exemples officiels CEN qui atteignent les règles (13 fichiers) passent les sept règles sans aucune violation.

## Règles, R18, lot 2 — gardes de cardinalité des totaux

Neuf gardes s'ajoutent à la suite des sept règles du lot 1, dans cet ordre : `CII-SR-477` à `CII-SR-485` (même
source, lignes 836 à 844 ; contexte ligne 825 : le bloc de totaux de l'en-tête de règlement). Chacune vérifie
qu'un montant du bloc n'y figure pas plus d'une fois, quelle que soit sa devise : total des lignes (`477`), total
des charges (`478`), total des remises (`479`), montant total hors TVA (`480`), montant d'arrondi (`481`), montant
total TTC (`482`), `InformationAmount` (`483`), montant déjà payé (`484`), `TotalDiscountAmount` (`485`). Le
total de TVA n'a pas de garde : il peut figurer dans deux devises. Une garde n'est ni une couverture métier ni un
complément syntaxique : elle est comptée à part.

Le schéma D16B admet plusieurs occurrences de chacun de ces montants : aucune des neuf gardes n'est arrêtée par
le contrôle de structure. Sans bloc de totaux, les neuf gardes sont non applicables.

Les 14 fixtures du lot (`synthetique/cii_r18_sr4*.xml` et `cii_r18_gardes_*.xml`, famille « regles R18 lot 2 » du
catalogue, sauf celle arrêtée à la structure) sont dérivées de `cii_valide_reference.xml`. Leur en-tête indique
« R18 - facture CII D16B - lot 2 ». Aucune ne se termine par une espace : le `.gitattributes` local n'a pas
changé.

| Fichiers | Ce qu'on y vérifie |
|---|---|
| `cii_r18_sr477_total_lignes_en_double.xml`, `cii_r18_sr477_total_lignes_meme_devise.xml` | total des lignes porté deux fois, avec deux valeurs, puis avec la même valeur et la même devise : `CII-SR-477` dans les deux cas |
| `cii_r18_sr478_*.xml`, `cii_r18_sr479_*.xml`, `cii_r18_sr481_*.xml`, `cii_r18_sr483_*.xml`, `cii_r18_sr484_*.xml`, `cii_r18_sr485_*.xml` (6) | le montant porté deux fois : la garde de ce montant, seule |
| `cii_r18_sr480_total_hors_tva_deux_devises.xml` | montant total hors TVA porté dans deux devises : `CII-SR-480` (la devise ne sépare pas les occurrences) |
| `cii_r18_sr482_total_ttc_trois_fois.xml` | montant total TTC porté trois fois : une seule violation, qui cite les trois valeurs |
| `cii_r18_gardes_multi_erreurs.xml` | les neuf montants portés deux fois : neuf violations, dans l'ordre de la composition |
| `cii_r18_gardes_montants_uniques.xml` | chacun des neuf montants une seule fois, total de TVA dans deux devises : aucune violation |
| `cii_r18_gardes_sans_bloc_de_totaux.xml` | aucun bloc de totaux : aucune violation, les neuf gardes non applicables |
| `cii_r18_gardes_montant_vide.xml` | un total des lignes vide et un renseigné : arrêt à la structure (un montant vide n'est pas un nombre décimal) ; ce cas est contrôlé sur le modèle |

Fixtures de R17 dont l'attendu du catalogue change (elles ne sont pas modifiées) :
`synthetique/cii_montants_repetes_ordre_a.xml` et `cii_montants_repetes_ordre_b.xml`, qui portent deux fois le
total des lignes et le montant total TTC, violent désormais `CII-SR-477` et `CII-SR-482` (deux constats chacune,
dans cet ordre quel que soit l'ordre des montants dans le document). `cii_plusieurs_devises_ordre_a.xml` et
`_b.xml` ne changent pas : le seul montant qu'elles répètent est le total de TVA, sans garde.

Les exemples officiels CEN qui atteignent les règles (13 fichiers) passent les seize règles sans aucune violation.

## Règles, R18, lot 3 — gardes de cardinalité des totaux, suite

Neuf gardes s'ajoutent à la suite des neuf du lot 2, dans cet ordre : `CII-SR-486` à `CII-SR-494` (même source,
lignes 845 à 853 ; même contexte, ligne 825). Même vérification — le montant ne figure pas plus d'une fois dans le
bloc de totaux, quelle que soit sa devise — pour : `TotalAllowanceChargeAmount` (`486`), montant à payer
(`DuePayableAmount`, `487`), `RetailValueExcludingTaxInformationAmount` (`488`),
`TotalDepositFeeInformationAmount` (`489`), `ProductValueExcludingTobaccoTaxInformationAmount` (`490`),
`TotalRetailValueInformationAmount` (`491`), `GrossLineTotalAmount` (`492`), `NetLineTotalAmount` (`493`),
`NetIncludingTaxesLineTotalAmount` (`494`). Seul le montant à payer a un terme métier dans la source (BT-115) ;
les huit autres, que EN 16931 n'utilise pas, sont désignés par le nom de leur élément, sans libellé métier.

Après ce lot, les dix-huit montants gardés du bloc de totaux ont chacun leur garde ; le total de TVA
(`TaxTotalAmount`) reste le seul montant sans garde. Vingt-cinq règles sont exécutées : les sept du lot 1, puis
les dix-huit gardes. Le schéma D16B admet plusieurs occurrences de chacun des dix-neuf montants du bloc : aucune
garde n'est arrêtée par le contrôle de structure. Sans bloc de totaux, les dix-huit gardes sont non applicables
(`cii_r18_gardes_sans_bloc_de_totaux.xml`, fixture du lot 2 inchangée).

Les 14 fixtures du lot (famille « regles R18 lot 3 » du catalogue, sauf celle arrêtée à la structure) sont
dérivées de `cii_valide_reference.xml`. Leur en-tête indique « R18 - facture CII D16B - lot 3 ». Aucune ne se
termine par une espace : le `.gitattributes` local n'a pas changé.

| Fichiers | Ce qu'on y vérifie |
|---|---|
| `cii_r18_sr486_montant_en_double.xml`, `cii_r18_sr488_montant_en_double.xml`, `cii_r18_sr490_montant_en_double.xml`, `cii_r18_sr492_montant_en_double.xml`, `cii_r18_sr493_montant_en_double.xml`, `cii_r18_sr494_montant_en_double.xml` | le montant de la garde porté deux fois : cette garde, seule |
| `cii_r18_sr487_montant_a_payer_en_double.xml`, `cii_r18_sr487_montant_a_payer_deux_devises.xml` | montant à payer porté deux fois, avec deux valeurs, puis dans deux devises : `CII-SR-487` dans les deux cas |
| `cii_r18_sr489_montant_meme_devise.xml` | le montant porté deux fois, même valeur et même devise : `CII-SR-489` |
| `cii_r18_sr491_montant_trois_fois.xml` | le montant porté trois fois : une seule violation, qui cite les trois valeurs |
| `cii_r18_gardes_lot3_multi_erreurs.xml` | les neuf montants du lot portés deux fois : neuf violations, dans l'ordre de la composition |
| `cii_r18_gardes_dix_huit_erreurs.xml` | les dix-huit montants gardés portés deux fois, deux totaux de TVA : dix-huit violations, dans l'ordre de la composition ; aucune pour le total de TVA |
| `cii_r18_gardes_dix_huit_montants_uniques.xml` | chacun des dix-huit montants une seule fois, total de TVA dans deux devises : aucune violation |
| `cii_r18_gardes_montant_a_payer_vide.xml` | un montant à payer vide et un renseigné : arrêt à la structure ; ce cas est contrôlé sur le modèle |

Fixtures de R17 dont l'attendu du catalogue change (elles ne sont pas modifiées) :
`synthetique/cii_montants_repetes_ordre_a.xml` et `cii_montants_repetes_ordre_b.xml` portent aussi deux fois le
montant à payer : elles violent désormais `CII-SR-477`, `CII-SR-482` et `CII-SR-487` (trois constats chacune).
Aucune autre fixture ne change de résultat.

Les exemples officiels CEN qui atteignent les règles (13 fichiers) passent les vingt-cinq règles sans aucune
violation.

## Règles, R18, lot 4 — totaux de la facture : présence et calculs

Dix règles s'ajoutent à la suite des gardes (même source, pattern « EN16931-CII-Model ») : `BR-12` à `BR-15`
(lignes 60 à 63 : le total des lignes, le montant total hors TVA, le montant total TTC et le montant à payer
figurent dans le bloc de totaux), puis `BR-CO-10` (ligne 65 : total des lignes = somme des montants nets de
ligne), `BR-CO-11` et `BR-CO-12` (lignes 66 et 67 : total des remises, total des charges = somme des remises, des
charges de niveau document), `BR-CO-13` (ligne 68 : montant total hors TVA = lignes − remises + charges, quatre
branches), `BR-CO-14` (ligne 169 : montant total de TVA exprimé dans la devise de la facture = somme des montants
de TVA des ventilations) et `BR-CO-15` (ligne 96 : montant total TTC = montant total hors TVA + l'unique montant
total de TVA de la devise de la facture, ou montant total TTC = montant total hors TVA).

Trente-cinq règles sont exécutées : les sept du lot 1, les dix-huit gardes, puis ces dix règles. Le schéma D16B
n'impose aucun total : aucune des dix règles n'est arrêtée par le contrôle de structure. Un montant non numérique
ou vide, lui, l'est (fixtures `cii_structure_montant_non_numerique.xml`, `cii_r18_gardes_montant_vide.xml`).

Gardes avant calculs : lorsqu'un total gardé lu par un calcul figure plusieurs fois dans le bloc, la règle de
calcul est non évaluable (aucune occurrence n'est choisie, pas même la première) ; la garde, elle, signale la
répétition. Les règles de présence ne lisent aucune valeur : un total répété est présent. Le total de TVA n'a pas
de garde : `BR-CO-14` contrôle chaque total exprimé dans la devise de la facture, `BR-CO-15` en exige un seul.
Les sommes sont calculées en décimaux exacts et arrondies au centime, les demis vers le haut (100.125 donne
100.13 ; −100.125 donne −100.12).

Les 47 fixtures du lot (`synthetique/cii_r18_br1*.xml`, `cii_r18_brco1*.xml`, `cii_r18_totaux_*.xml`,
`cii_r18_lot4_multi_erreurs.xml` ; famille « regles R18 lot 4 » du catalogue) sont dérivées de
`cii_valide_reference.xml` : les lignes, les ventilations de TVA, les remises et charges, le code de devise et le
bloc de totaux sont réécrits. Leur en-tête indique « R18 - facture CII D16B - lot 4 ». Aucune ne se termine par une
espace : le `.gitattributes` local n'a pas changé.

| Fichiers | Ce qu'on y vérifie |
|---|---|
| `cii_r18_br12_*.xml`, `cii_r18_br13_*.xml`, `cii_r18_br14_*.xml`, `cii_r18_br15_*.xml` (4) | un total obligatoire absent du bloc : la règle de présence, et les calculs qui lisent ce total (le montant à payer n'est lu par aucun calcul du lot) |
| `cii_r18_totaux_bloc_vide.xml`, `cii_r18_totaux_tous_nuls.xml` | bloc de totaux vide : les quatre totaux manquent ; totaux nuls : ils sont présents, aucune violation |
| `cii_r18_totaux_ecritures_decimales_admises.xml`, `cii_r18_totaux_grands_montants.xml` | écritures `+200.00`, `200.0`, `40`, ` 240.00 `, `240.` ; montants de l'ordre de mille milliards : aucune violation |
| `cii_r18_brco10_*.xml` (8) | total des lignes en écart ; arrondi d'une somme à la demi-unité du centime, positive et négative ; ligne sans montant net ; ligne portant deux montants nets (tous deux additionnés) ; aucune ligne |
| `cii_r18_brco11_*.xml`, `cii_r18_brco12_*.xml` (12) | total en écart ; total absent alors qu'une remise ou une charge existe ; total non nul sans remise ni charge ; totaux nuls ; arrondi ; remise portant deux montants (seul le premier est additionné, comme l'écrit la règle) ; indicateurs écrits `0`, `1`, ` false `, ` true ` ; blocs sans indicateur (ni remise ni charge) ; remise de ligne (non additionnée) |
| `cii_r18_brco13_*.xml` (7) | les quatre branches (remises et charges, remises seules, charges seules, ni l'une ni l'autre), valides et en écart ; montant total hors TVA à trois décimales |
| `cii_r18_brco14_*.xml` (8) | total de TVA en écart, un et deux taux ; arrondi ; ventilation portant deux montants ; total dans une devise de comptabilisation (non contrôlé) ; deux totaux dans la devise de la facture (chacun contrôlé, `BR-CO-15` violée) ; total sans indication de devise (`BR-CO-14` sans objet, `BR-CO-15` violée) |
| `cii_r18_brco15_*.xml` (3) | montant total TTC en écart ; montant total TTC égal au montant total hors TVA sans total de TVA (aucune violation) ; code de devise de la facture suivi d'une espace (la comparaison se fait au caractère près) |
| `cii_r18_lot4_multi_erreurs.xml` | montant à payer absent et les six calculs en écart : sept violations, dans l'ordre de la composition |

Fixtures existantes dont l'attendu change (elles ne sont pas modifiées) :

- quatre reçoivent une violation : `cii_r18_gardes_sans_bloc_de_totaux.xml` (`BR-CO-15` : le montant total TTC et
  le montant total hors TVA manquent ; les huit règles dont le contexte est le bloc de totaux, et `BR-CO-14`, y sont
  non applicables), `cii_r18_br05_devise_vide.xml` (`BR-CO-15` : aucun total de TVA ne correspond à un code de
  devise vide), `cii_r18_dt037_aucun_element_de_taxe.xml` (`BR-CO-14` : aucune ventilation, somme nulle),
  `cii_r18_dt037_remises_et_autres_elements.xml` (`BR-CO-11` : une remise de la facture, aucun total des remises) ;
- dix ne changent pas de résultat mais portent un total gardé répété : les calculs qui le lisent y sont non
  évaluables — `cii_montants_repetes_ordre_a.xml` et `_b.xml` (dans les deux ordres : `BR-CO-10`, `BR-CO-13`,
  `BR-CO-15`), `cii_r18_sr477_*.xml` (2), `cii_r18_sr478_*.xml`, `cii_r18_sr479_*.xml`, `cii_r18_sr480_*.xml`,
  `cii_r18_sr482_*.xml`, `cii_r18_gardes_multi_erreurs.xml`, `cii_r18_gardes_dix_huit_erreurs.xml` ;
- deux, sans code de devise (`cii_r18_br05_devise_absente.xml`, `cii_r18_lot1_multi_erreurs.xml`), ont `BR-CO-14`
  et `BR-CO-15` non applicables.

Les exemples officiels CEN qui atteignent les règles (13 fichiers) passent les trente-cinq règles sans aucune
violation. Deux d'entre eux (`CII_example7.xml`, `XRechnung-O.xml`) ne portent aucun total de TVA et ont un montant
total TTC égal au montant total hors TVA : `BR-CO-14` y est non applicable.

## Règles, R18, lot 5 — montant à payer, TVA des ventilations, listes de codes

Dix règles s'ajoutent à la suite (même source). Trois règles du pattern « EN16931-CII-Model » : `BR-CO-16`
(ligne 69 : montant à payer = montant total TTC − montant déjà payé + montant d'arrondi, quatre branches selon
la présence des deux derniers, égalités exactes, sans arrondi), `BR-CO-17` (ligne 339 : montant de TVA d'une
ventilation = base imposable × taux ÷ 100, arrondi au centime, à une unité près, bornes comprises ; taux nul ou
non lu : le montant de TVA s'arrondit à zéro) et `BR-S-09` (ligne 301 : même calcul pour une ventilation dont le
code de catégorie vaut exactement `S`, à moins d'une unité près, bornes exclues). Sept règles du pattern
« EN16931-Codes » : `BR-CL-01` (ligne 993, code de type de document), `BR-CL-03` (ligne 996, attribut de devise
d'un total de TVA), `BR-CL-04` (ligne 999, code de devise de la facture), `BR-CL-14` (ligne 1023, code de pays),
`BR-CL-16` (ligne 1029, code de moyen de paiement), `BR-CL-17` (ligne 1032, code de catégorie de TVA d'une remise
ou d'une charge) et `BR-CL-18` (ligne 1035, code de catégorie de TVA d'une ventilation ou d'une ligne).

Quarante-cinq règles sont exécutées. Aucune des dix n'est arrêtée par le contrôle de structure : le schéma D16B
(variante non couplée) déclare ces codes comme des jetons sans énumération, et laisse facultatifs et répétables
les montants lus.

Listes de codes : les valeurs de chaque liste sont recopiées à l'identique du test de l'assertion (fichier CEN
1.3.16, licence EUPL 1.2), dans l'ordre du test — 62 codes de type de document, 178 codes de devise (deux fois),
251 codes de pays, 84 codes de moyen de paiement, 10 codes de catégorie de TVA (deux fois). L'édition de chaque
liste n'est établie que par ce qu'en recopie ce fichier (réserve maintenue). Ces constantes sont propres à la
facture CII : aucune n'est partagée avec les listes des autres profils. Une valeur est admise si, espaces XML
normalisés, elle ne contient aucune espace et figure dans la liste, au caractère près : un code vide, une autre
casse, une espace insécable violent la règle ; les espaces XML autour d'un code sont normalisés. Une règle de
liste de codes n'est ni une couverture métier ni un complément syntaxique : elle est comptée à part.

Portée : `BR-CO-16` lit la première occurrence de chacun de ses quatre montants ; tous sont gardés — si l'un
figure plusieurs fois dans le bloc, la règle est non évaluable (écart déclaré, comme au lot 4). `BR-CO-17` et
`BR-S-09` sont non évaluables lorsqu'une ventilation porte plusieurs montants de TVA ou plusieurs bases
imposables (l'assertion n'admet qu'une valeur). `BR-CO-17` ne s'applique pas à une ventilation de catégorie `L`,
`M` ou `O` au régime `VAT` : dans le fichier source, cette ventilation est le contexte d'une règle placée avant
celle de `BR-CO-17`, et une règle du même pattern ne s'applique qu'au premier contexte qui convient. `BR-S-09`
multiplie par un taux que l'assertion ne convertit pas en décimal : le calcul est fait ici en décimaux exacts
(écart déclaré). `BR-CL-17` est non applicable à tout document sans remise ni charge portant une catégorie de
TVA — la facture de référence comprise.

Les 40 fixtures du lot (`synthetique/cii_r18_brco16_*.xml`, `cii_r18_brco17_*.xml`, `cii_r18_brs09_*.xml`,
`cii_r18_brcl*.xml`, `cii_r18_lot5_multi_erreurs.xml` ; famille « regles R18 lot 5 » du catalogue) sont dérivées
de `cii_valide_reference.xml`. Leur en-tête indique « R18 - facture CII D16B - lot 5 ». Aucune ne se termine par
une espace : le `.gitattributes` local n'a pas changé.

| Fichiers | Ce qu'on y vérifie |
|---|---|
| `cii_r18_brco16_*.xml` (9) | les quatre branches (ni montant déjà payé ni arrondi, l'un, l'autre, les deux), valides et en écart ; montants présents et nuls ; montant à payer à trois décimales (égalité exacte) |
| `cii_r18_brs09_*.xml` (9) | ventilation de catégorie `S` : écart ; écart d'exactement 1 (violé pour `BR-S-09`, admis par `BR-CO-17`) ; écart de 0.99 ; arrondi du produit et borne ; montants négatifs ; base, taux ou montant de TVA absent ; code `S` suivi d'une espace (`BR-S-09` non applicable) |
| `cii_r18_brco17_*.xml` (9) | taux nul et aucun taux, montant de TVA nul ou non ; ventilation portant deux bases (non évaluable) ; catégories `O` et `L` au régime `VAT` ou `vat` (captées : non applicable) ; catégorie `O` au régime `GST` (non captée) ; deux ventilations dont une captée |
| `cii_r18_brcl01_*.xml`, `cii_r18_brcl03_*.xml`, `cii_r18_brcl04_*.xml` (5) | code de type hors liste ; devise d'un second total de TVA hors liste ; devise de la facture hors liste, avec et sans total de TVA ; devise écrite en minuscules |
| `cii_r18_brcl14_*.xml` (3) | code de pays hors liste, vide ; codes de pays du vendeur (minuscules), de l'acheteur (suivi d'une espace insécable) et de livraison (hors liste) : trois violations |
| `cii_r18_brcl16_*.xml`, `cii_r18_brcl17_*.xml`, `cii_r18_brcl18_*.xml` (3) | deux moyens de paiement, codes hors liste et en minuscules ; catégorie de TVA d'une remise hors liste ; catégories de TVA de la ligne (minuscules) et de la ventilation (hors liste) |
| `cii_r18_brcl_codes_entoures_d_espaces.xml` | codes entourés d'espaces XML : normalisés, aucune violation |
| `cii_r18_lot5_multi_erreurs.xml` | les dix règles du lot en violation, dans l'ordre de la composition |

Fixtures existantes dont l'attendu change (elles ne sont pas modifiées) :

- douze reçoivent une ou deux violations : `cii_r18_br04_type_vide.xml` et `cii_r18_br04_type_espaces.xml`
  (`BR-CL-01` : un code vide ne figure pas dans la liste), `cii_r18_br05_devise_vide.xml` (`BR-CL-04`, même
  constat), `cii_r18_br14_total_ttc_absent.xml`, `cii_r18_br15_montant_a_payer_absent.xml`,
  `cii_r18_totaux_bloc_vide.xml` et `cii_r18_lot4_multi_erreurs.xml` (`BR-CO-16` : le montant à payer ou le
  montant total TTC manque), `cii_r18_brco15_ttc_egal_hors_tva.xml` (`BR-CO-17` et `BR-S-09` : sa ventilation, au
  taux 20, porte un montant de TVA nul), `cii_r18_dt037_regime_absent.xml`, `cii_r18_dt037_regime_autre.xml`,
  `cii_r18_dt037_regime_vide.xml` et `cii_r18_lot1_multi_erreurs.xml` (`BR-CO-17` : sans régime `VAT`, le taux de
  la ventilation n'est pas lu, et son montant de TVA n'est pas nul) ;
- onze ne changent pas de résultat mais ont une règle du lot non évaluable : `BR-CO-16` pour les dix fixtures qui
  répètent le montant à payer, le montant total TTC, le montant déjà payé ou l'arrondi
  (`cii_montants_repetes_ordre_a.xml` et `_b.xml`, `cii_r18_sr481_*.xml`, `cii_r18_sr482_*.xml`,
  `cii_r18_sr484_*.xml`, `cii_r18_sr487_*.xml` (2), `cii_r18_gardes_multi_erreurs.xml`,
  `cii_r18_gardes_lot3_multi_erreurs.xml`, `cii_r18_gardes_dix_huit_erreurs.xml`) ; `BR-CO-17` et `BR-S-09` pour
  `cii_r18_brco14_ventilation_deux_montants.xml` ;
- `BR-CL-17` est non applicable pour toutes les fixtures qui atteignent les règles, sauf les dix-huit qui portent
  une remise ou une charge avec une catégorie de TVA ; d'autres règles du lot sont non applicables faute de nœud
  de contexte (code de type ou de devise absent, aucun total de TVA portant une devise, aucun bloc de totaux,
  aucun élément de taxe).

Les exemples officiels CEN qui atteignent les règles (13 fichiers) passent les quarante-cinq règles sans aucune
violation. Règles non applicables : `BR-CL-17` pour cinq exemples sans remise ni charge portant une catégorie de
TVA (exemples 1, 4, 8, 9 et `huf_example_cii.xml`) ; `BR-CL-16` et `BR-CL-17` pour l'exemple 6 (aucun moyen de
paiement) ; `BR-CO-14`, `BR-CO-17`, `BR-S-09` et `BR-CL-03` pour `CII_example7.xml` (et `BR-CL-17`) et pour
`XRechnung-O.xml`, sans total de TVA, dont l'unique ventilation est de catégorie `O`.

## Règles, R18, lot 6 — parties de la facture, données des ventilations de TVA

Dix règles métier s'ajoutent à la suite (même source, pattern « EN16931-CII-Model »). Six ont pour contexte la
racine (ligne 81) : `BR-06` (ligne 87, nom du vendeur), `BR-07` (ligne 88, nom de l'acheteur), `BR-08` (ligne 89,
adresse postale du vendeur), `BR-09` (ligne 90, code de pays de cette adresse), `BR-10` (ligne 91, adresse postale
de l'acheteur) et `BR-11` (ligne 92, code de pays de cette adresse). Quatre ont pour contexte chaque ventilation de
TVA de niveau document (ligne 333, celui de `BR-CO-17`) : `BR-45` (ligne 334, base imposable), `BR-46` (ligne 335,
montant de TVA), `BR-47` (ligne 336, code de catégorie) et `BR-48` (ligne 337, taux, sauf catégorie `O`).

Cinquante-cinq règles sont exécutées. Aucune des dix n'est arrêtée par le contrôle de structure : le schéma D16B
laisse facultatifs le vendeur, l'acheteur, leur nom, leur adresse, le code de pays, et, dans une ventilation, la
base, le montant, le régime, la catégorie et le taux. Il n'admet en revanche qu'un vendeur, un acheteur, un nom,
une adresse, un code de pays, un régime, une catégorie et un taux : plusieurs occurrences sont refusées avant toute
règle (sept fichiers du lot le montrent) — une règle de ce lot n'est jamais non évaluable sur un document lu.

Sémantique : un nom ou un code de pays vide, fait d'espaces XML ou d'un seul commentaire n'est pas renseigné ; une
espace insécable est du contenu ; un commentaire ne coupe pas la valeur. Une adresse présente, même vide, satisfait
`BR-08` et `BR-10` (le code de pays manque alors : `BR-09` ou `BR-11`) ; une partie absente viole ses trois
règles ; l'adresse d'une autre partie (représentant fiscal, livraison) ne compte pas. `BR-45` et `BR-46` testent
la seule présence d'une base et d'un montant (plusieurs : satisfaites). `BR-47` et `BR-48` ne retiennent une
ventilation que si son régime, mis en majuscules sans retrait d'espaces, vaut `VAT` : `vat` est admis, `VAT`
entouré d'espaces ne l'est pas (`BR-CO-17`, elle, normalise les espaces). La dispense de taux de `BR-48` suppose
un code de catégorie valant exactement `O`. Comme pour `BR-CO-17`, une ventilation de catégorie `L`, `M` ou `O` au
régime `VAT` (en majuscules) est le contexte d'une règle placée avant dans le fichier source : `BR-45` à `BR-48`
ne s'y appliquent pas — dans un document de structure correcte, la dispense de `BR-48` n'est donc jamais celle
qui satisfait l'assertion.

Les 36 fixtures du lot (`synthetique/cii_r18_br06_*.xml` à `cii_r18_br11_*.xml`, `cii_r18_br45_*.xml` à
`cii_r18_br48_*.xml`, `cii_r18_lot6_multi_erreurs.xml`) sont dérivées de `cii_valide_reference.xml` ; 29 atteignent
les règles (famille « regles R18 lot 6 » du catalogue), 7 sont arrêtées par la structure (famille « structure D16B
invalide »). Leur en-tête indique « R18 - facture CII D16B - lot 6 ». Aucune ne se termine par une espace : le
`.gitattributes` local n'a pas changé.

| Fichiers | Ce qu'on y vérifie |
|---|---|
| `cii_r18_br06_*.xml`, `cii_r18_br07_*.xml` (12) | nom absent, vide, fait d'espaces XML, réduit à un commentaire ; espace insécable et nom coupé par un commentaire (aucune violation) ; vendeur ou acheteur absent (trois règles) ; deux noms, deux acheteurs (structure) |
| `cii_r18_br08_*.xml` à `cii_r18_br11_*.xml` (11) | adresse absente, vide, portée par une autre partie (représentant fiscal, livraison) ; code de pays absent, vide, fait d'espaces ; deux adresses, deux codes de pays (structure) |
| `cii_r18_br45_*.xml`, `cii_r18_br46_*.xml` (4) | base absente ; montant de TVA absent (avec `BR-CO-17`, ou seul lorsque la ventilation porte deux bases et que `BR-CO-17` est non évaluable) ; ventilation de catégorie `O` incomplète mais captée (les quatre règles non applicables) |
| `cii_r18_br47_*.xml`, `cii_r18_br48_*.xml` (8) | catégorie absente ; régime écrit `vat` (admis) ; seconde ventilation sans catégorie ni taux ; taux absent pour une catégorie `O ` (suivie d'une espace) et `o` ; deux régimes, taux vide, deux taux (structure) |
| `cii_r18_lot6_multi_erreurs.xml` | les dix règles du lot en violation, avec `BR-CO-17` (montant de TVA absent) |

Fixtures existantes dont l'attendu change (elles ne sont pas modifiées) :

- douze reçoivent une ou deux violations : `cii_r18_brcl14_pays_vide.xml` (`BR-09`) ;
  `cii_r18_brs09_base_absente.xml` (`BR-45`), `cii_r18_brs09_montant_absent.xml` (`BR-46`),
  `cii_r18_brs09_taux_absent.xml`, `cii_r18_brco17_sans_taux.xml` et `cii_r18_brco17_sans_taux_montant_non_nul.xml`
  (`BR-48`) ; `cii_r18_brco17_categorie_o_autre_regime.xml`, `cii_r18_dt037_regime_absent.xml`,
  `cii_r18_dt037_regime_autre.xml`, `cii_r18_dt037_regime_espaces.xml`, `cii_r18_dt037_regime_vide.xml` et
  `cii_r18_lot1_multi_erreurs.xml` (`BR-47` et `BR-48` : la ventilation n'est pas rattachée au régime de la TVA) ;
- `BR-45` à `BR-48` sont non applicables pour `cii_r18_dt037_aucun_element_de_taxe.xml` (aucune ventilation) et
  pour les deux fixtures dont l'unique ventilation est captée (`cii_r18_brco17_categorie_o_captee.xml`,
  `cii_r18_brco17_categorie_l_captee.xml`).

Les exemples officiels CEN qui atteignent les règles (13 fichiers) passent les cinquante-cinq règles sans aucune
violation ; `BR-45` à `BR-48` sont non applicables pour `CII_example7.xml` et `XRechnung-O.xml`, dont l'unique
ventilation, de catégorie `O` au régime `VAT`, est captée.

## Règles, R18, lot 7 — lignes de la facture, TVA au taux normal

Dix règles métier s'ajoutent à la suite (même source, pattern « EN16931-CII-Model »). Deux ont pour contexte la
racine (ligne 81) : `BR-16` (ligne 93, au moins une ligne de facture) et `BR-S-01` (ligne 97, ventilation de
catégorie `S`). Sept ont pour contexte chaque ligne de facture (ligne 109) : `BR-21` (ligne 110, identifiant de
ligne), `BR-22` (ligne 111, quantité facturée), `BR-23` (ligne 112, unité de cette quantité), `BR-24` (ligne 113,
montant net), `BR-25` (ligne 114, nom de l'article), `BR-26` (ligne 115, prix net) et `BR-CO-18` (ligne 120, au
moins une ventilation de TVA). `BR-S-02` (ligne 305) a pour contexte l'indication de TVA d'une ligne de catégorie
`S` au régime `VAT` (ligne 304) : elle exige un identifiant fiscal du vendeur déclaré avec le code de schéma `VA`
ou `FC`, ou un identifiant du représentant fiscal déclaré avec `VA`.

Soixante-cinq règles sont exécutées. Aucune des dix n'est arrêtée par le contrôle de structure : le schéma D16B
laisse facultatifs les lignes, l'identifiant de ligne, la livraison et la quantité de la ligne, l'attribut d'unité,
le bloc de totaux de ligne et son montant net, l'article et son nom, l'accord de ligne et le prix net, les
ventilations de TVA et les identifiants fiscaux. Il refuse en revanche deux identifiants de ligne, une quantité
vide ou répétée, un prix net sans montant, deux régimes ou deux catégories dans une indication de TVA (six
fichiers du lot le montrent). Il admet plusieurs noms d'article : `BR-25` est alors non évaluable (deux fichiers,
dans les deux ordres). La réserve « XSD_REDONDANT » du référentiel sur `BR-26` ne se vérifie pas : le montant est
obligatoire dans un prix net, mais le prix net lui-même est facultatif.

Sémantique : `BR-22`, `BR-23`, `BR-24` et `BR-26` testent une existence (quantité nulle, attribut d'unité vide,
montant net nul : satisfaites ; un attribut voisin, `unitCode` absent : violée ; le prix brut ne remplace pas le prix
net) ; `BR-21` et `BR-25` comparent un contenu, comme au lot 1. `BR-S-01` est suivie à la lettre : elle compte les
indications de ligne, les catégories de remise ou de charge (de niveau document, de ligne ou de prix) et les
ventilations de catégorie `S`, sans filtre de régime, et n'est violée que si aucune ventilation `S` n'existe et que
l'un des deux premiers décomptes vaut exactement un — deux lignes `S` sans ventilation `S` la satisfont ; une
ventilation `S` sans ligne `S` aussi (un seul sens est contrôlé). `BR-S-02` compare le code de schéma au caractère
près (`va`, `VAT` ou un identifiant sans code ne conviennent pas ; un identifiant `VA` présent et vide convient) et
ne retient une ligne que si son régime, mis en majuscules sans retrait d'espaces, vaut `VAT` (`vat` : oui ; `VAT`
entouré d'espaces ou absent : la règle est sans objet). Restitution déclarée : `BR-CO-18` et `BR-S-02` publient une
violation par document, quel que soit le nombre de lignes (le test ne dépend pas de la ligne) ; `BR-S-02` cite les
lignes concernées.

Les 54 fixtures du lot (`synthetique/cii_r18_br16_*.xml` à `cii_r18_br26_*.xml`, `cii_r18_brco18_*.xml`,
`cii_r18_brs01_*.xml`, `cii_r18_brs02_*.xml`, `cii_r18_lot7_multi_erreurs.xml`) sont dérivées de
`cii_valide_reference.xml` ; 48 atteignent les règles (famille « regles R18 lot 7 » du catalogue), 6 sont arrêtées
par la structure (famille « structure D16B invalide »). Leur en-tête indique « R18 - facture CII D16B - lot 7 ».
Aucune ne se termine par une espace : le `.gitattributes` local n'a pas changé.

| Fichiers | Ce qu'on y vérifie |
|---|---|
| `cii_r18_br16_*.xml` (1) | aucune ligne (les règles de ligne, `BR-CO-18` et `BR-S-02` sans objet) |
| `cii_r18_br21_*.xml` (7) | identifiant absent, vide, fait d'espaces XML ; espace insécable et identifiant coupé par un commentaire (aucune violation) ; seconde ligne sans identifiant ; deux identifiants (structure) |
| `cii_r18_br22_*.xml`, `cii_r18_br23_*.xml` (8) | quantité absente, livraison absente (avec `BR-23`) ; quantité nulle (aucune violation) ; unité absente, vide (aucune violation), remplacée par un autre attribut ; quantité vide, deux quantités (structure) |
| `cii_r18_br24_*.xml` (3) | montant net absent, bloc de totaux de ligne absent ; montant net nul (aucune violation) |
| `cii_r18_br25_*.xml` (7) | article absent, sans nom, nom vide, réduit à un commentaire ; espace insécable (aucune violation) ; deux noms dans les deux ordres (non évaluable) |
| `cii_r18_br26_*.xml` (4) | prix net absent, accord de ligne absent, prix brut seul ; prix net sans montant (structure) |
| `cii_r18_brco18_*.xml` (2) | aucune ventilation, pour une ligne puis pour deux (une seule violation) |
| `cii_r18_brs01_*.xml` (7) | ligne `S`, remise `S`, ligne et remise `S` sans ventilation `S` ; deux lignes `S` (satisfaite à la lettre) ; ventilation `S` sans ligne `S` ; ventilation `S` accompagnée d'une ventilation sans catégorie (seule `BR-47` est violée) ; ligne `S` au régime GST (aucun filtre de régime) |
| `cii_r18_brs02_*.xml` (14) | aucun identifiant ; code de schéma `VAT`, absent, `va` ; `FC`, `VA` vide et représentant `VA` (aucune violation) ; représentant `FC` ; deux lignes (une violation) ; régime `vat`, `VAT` entouré d'espaces, absent ; deux régimes, deux catégories (structure) |
| `cii_r18_lot7_multi_erreurs.xml` | neuf règles du lot en violation (`BR-16` suppose l'absence de toute ligne) |

Fixtures existantes dont l'attendu change (elles ne sont pas modifiées) :

- sept reçoivent une violation : `cii_r18_br06_08_09_vendeur_absent.xml` (`BR-S-02`) ;
  `cii_r18_br47_categorie_absente.xml` et `cii_r18_brs09_code_s_suivi_d_une_espace.xml` (`BR-S-01`) ;
  `cii_r18_brco10_aucune_ligne.xml` (`BR-16`) ; `cii_r18_brco10_ecart_montants_multiples.xml` et
  `cii_r18_brco10_ligne_sans_montant_net.xml` (`BR-24`) ; `cii_r18_dt037_aucun_element_de_taxe.xml` (`BR-CO-18`) ;
- `BR-S-02` est sans objet pour toute fixture dont aucune ligne n'est de catégorie `S` au régime `VAT` ;
  `cii_r18_brco10_aucune_ligne.xml` n'a plus de règle de ligne applicable.

Les exemples officiels CEN qui atteignent les règles (13 fichiers) passent les soixante-cinq règles sans aucune
violation ; `BR-S-02` est sans objet pour `CII_example7.xml` et `XRechnung-O.xml` (aucune ligne de catégorie `S`).

## Règles, R18, lot 8 — remises et charges de niveau document, moyens de paiement, base au taux normal

Neuf règles métier s'ajoutent à la suite (même source, pattern « EN16931-CII-Model »), dernier lot de R18. Trois ont
pour contexte l'indicateur d'une remise de niveau document écrit exactement `false` (ligne 41) : `BR-31` (ligne 42,
montant), `BR-32` (ligne 43, code de catégorie d'une catégorie de TVA au régime `VAT`) et `BR-33` (ligne 44, motif ou
code de motif) ; trois, l'indicateur d'une charge écrit exactement `true` (ligne 50) : `BR-36`, `BR-37`, `BR-38`
(lignes 51 à 53, mêmes tests). `BR-49` (ligne 154) a pour contexte chaque moyen de paiement (ligne 153) : il porte un
code. `BR-50` (ligne 35) a pour contexte le compte du bénéficiaire d'un moyen de paiement de code `30` ou `58` (ligne
34) : il porte un IBAN ou un identifiant propre non vide. `BR-S-08` (ligne 300), même contexte que `BR-S-09` (ligne
299) : pour chaque taux d'une ventilation de catégorie `S`, la base imposable égale la somme arrondie des montants nets
des lignes `S` à ce taux, plus celle des charges, moins celle des remises de niveau document `S` à ce taux.

Soixante-quatorze règles sont exécutées. Aucune des neuf n'est arrêtée par le contrôle de structure : le schéma D16B
laisse facultatifs l'indicateur, le montant, le motif, le code de motif et la catégorie de TVA d'une remise ou d'une
charge, le code d'un moyen de paiement, son compte du bénéficiaire, l'IBAN et l'identifiant propre de ce compte, la
base imposable et le taux d'une ventilation. Il refuse en revanche deux indicateurs, un indicateur qui n'est pas un
booléen, deux motifs, deux codes de moyen de paiement, deux IBAN dans un compte et deux taux dans une ventilation (six
fichiers du lot le montrent) ; il admet deux bases imposables dans une ventilation : `BR-S-08` est alors non
évaluable (écart déclaré : à la lettre, la comparaison générale serait vraie si l'une convenait), comme `BR-CO-17` et
`BR-S-09`.

Sémantique : le contexte des remises et des charges compare la **chaîne** de l'indicateur — `0`, `1`, `false` ou
`true` entourés d'espaces (valeurs que le schéma admet pour un booléen) ou `udt:IndicatorString` n'en font pas partie,
alors que `BR-CO-11`, `BR-CO-12` (lot 4) et `BR-S-08` les comptent (comparaison booléenne) ; une remise de ligne n'en
fait pas partie. `BR-31`, `BR-33`, `BR-36`, `BR-38` et `BR-49` testent une existence (montant nul, motif ou code vide :
satisfaites). `BR-32` et `BR-37` mettent le régime en majuscules sans retirer d'espaces (`vat` : satisfaite, alors
que `CII-DT-037` la signale ; `VAT` entouré d'espaces ou absent : violée) ; il suffit d'une catégorie au régime `VAT`
qui porte un code, même vide (son contenu relève de `BR-CL-17`). `BR-50` compare le code au caractère près (`30`
entouré d'espaces, `31` : sans objet) ; un moyen de paiement `30` sans compte du bénéficiaire n'est pas un contexte ;
une espace insécable est du contenu. `BR-S-08` : les taux sont comparés comme décimaux (`20` et `20.00`), les codes au
caractère près ; ligne et remise ou charge retenues par deux prédicats indépendants (une catégorie `S`, une catégorie
au taux) ; premier montant de chaque remise ou charge, désigné par le test ; chaque somme est arrondie à part ;
ventilation sans taux : `every` sur une suite vide, satisfaite ; aucune ligne, remise ni charge à ce taux : la base
doit être nulle.

Les 69 fixtures du lot (`synthetique/cii_r18_br31_*.xml` à `cii_r18_br50_*.xml`, `cii_r18_brs08_*.xml`,
`cii_r18_lot8_multi_erreurs.xml`) sont dérivées de `cii_valide_reference.xml` ; 63 atteignent les règles (famille
« regles R18 lot 8 » du catalogue), 6 sont arrêtées par la structure (famille « structure D16B invalide »). Leur
en-tête indique « R18 - facture CII D16B - lot 8 ». Aucune ne se termine par une espace : le `.gitattributes` local
n'a pas changé.

| Fichiers | Ce qu'on y vérifie |
|---|---|
| `cii_r18_br31_*.xml` (7) | remise complète (aucune violation) ; montant absent ; montant nul (aucune violation) ; indicateur `0`, `false` entouré d'espaces (hors contexte) ; deux indicateurs, indicateur non booléen (structure) |
| `cii_r18_br32_*.xml` (7) | catégorie absente, sans code, sans régime, au régime `VAT` entouré d'espaces (avec `CII-DT-037`) ; régime `vat` (seule `CII-DT-037`) ; code vide (seule `BR-CL-17`) ; deux catégories dont une au régime `VAT` (aucune violation) |
| `cii_r18_br33_*.xml` (5) | motif absent ; motif vide, code de motif seul (aucune violation) ; deux remises et une charge (rang de la remise cité, avec `BR-38`) ; deux motifs (structure) |
| `cii_r18_br36_*.xml`, `cii_r18_br37_*.xml`, `cii_r18_br38_*.xml` (9) | charge complète (aucune violation) ; montant absent ; indicateur `1`, `true` entouré d'espaces (hors contexte) ; catégorie absente, sans régime, au régime GST (avec `CII-DT-037`) ; motif absent ; code de motif vide (aucune violation) |
| `cii_r18_br49_*.xml` (5) | code absent ; code vide (seule `BR-CL-16`) ; second moyen de paiement sans code ; aucun moyen de paiement (sans objet) ; deux codes (structure) |
| `cii_r18_br50_*.xml` (12) | compte sans identifiant, IBAN vide, fait d'espaces ; espace insécable, identifiant propre seul ou à côté d'un IBAN vide (aucune violation) ; code `58` sans identifiant ; code `30` entouré d'espaces, code `31`, virement sans compte (sans objet) ; second moyen de paiement en défaut ; deux IBAN (structure) |
| `cii_r18_brs08_*.xml` (23) | écart ; taux écrits autrement (aucune violation) ; ventilation sans taux (satisfaite ; `BR-CO-17`, `BR-S-09`, `BR-48` violées) ; sans origine ; base nulle sans origine (aucune violation) ; deux taux, écart sur le second ; ligne d'une autre catégorie ; arrondi de chaque somme à part, et son écart ; charge d'indicateur `1` comptée ; remises et charges, et leur écart ; remise à un autre taux ; montants négatifs ; deux bases dans les deux ordres (non évaluable) ; base qui suit les lignes, total des lignes, des remises ou des charges faux (seules `BR-CO-10`, `BR-CO-11`, `BR-CO-12`) ; aucune ligne et base nulle (seule `BR-16`) ; deux taux dans une ventilation (structure) |
| `cii_r18_lot8_multi_erreurs.xml` | les neuf règles du lot en violation |

Fixtures existantes dont l'attendu change (elles ne sont pas modifiées) :

- vingt reçoivent une ou deux violations de `BR-S-08` (base de la ventilation `S` différente de la somme recalculée :
  aucune ligne, ligne sans montant net ou de montant nul, catégorie de ligne écrite autrement que `S`, remise hors de
  la catégorie `S`, base qui ne suit ni la ligne ni les remises ou charges `S` au taux 20 ; deux ventilations `S` au
  même taux, chacune comparée à toute la somme ; base absente) ; `cii_r18_dt037_remises_et_autres_elements.xml` reçoit
  `BR-32` (catégorie de la remise au régime `TVA`) ;
- `BR-31` à `BR-33` (resp. `BR-36` à `BR-38`) sont sans objet pour toute fixture sans remise (resp. charge) de niveau
  document dont l'indicateur est écrit exactement `false` (resp. `true`) ; `BR-S-08`, pour toute fixture sans
  ventilation de catégorie exactement `S` ; `BR-50`, pour trois fixtures sans moyen de paiement `30` ou `58` muni d'un
  compte ; `BR-S-08` est non évaluable pour quatre fixtures (deux bases imposables, ou deux montants nets dans une
  ligne retenue).

Les exemples officiels CEN qui atteignent les règles (13 fichiers) passent les soixante-quatorze règles sans aucune
violation ; `BR-S-08` y est évaluée sauf pour `CII_example7.xml` et `XRechnung-O.xml` (aucune ventilation `S`),
`BR-49` et `BR-50` sont sans objet pour `CII_example6.xml` (aucun moyen de paiement), `BR-50` pour
`huf_example_cii.xml`.

## Composition finale du profil (fin de R18)

Les 77 lignes de la liste fermée du profil sont réparties en 74 règles exécutées (46 métier, 3 compléments
syntaxiques, 7 listes de codes, 18 gardes de cardinalité) et 3 règles arrêtées par la sélection du profil (`BR-01`,
`CII-SR-009`, `CII-SR-010`) ; couvertures métier livrées : 19 sur 20 (`COV-CII-01`, dont la seule règle est `BR-01`,
ne l'est pas). Le test `test_final_composition_matches_the_77_rows_of_the_closed_list` le fige.

## Vecteurs de détection du référentiel

`VECTEURS_DETECTION_REJOUES.csv` reprend les 32 vecteurs de `VECTEURS_DETECTION.csv` (13 sélections
`CII_D16B_INVOICE`, 19 `UNKNOWN_CII_PROFILE`) et indique, pour chacun, la fixture du dépôt qui le rejoue. Trente
vecteurs sont rejoués sur un fichier dont l'empreinte est celle du vecteur. Les deux vecteurs de bordure portent
sur un exemple Factur-X dont la licence de redistribution n'est pas établie : ce fichier n'est pas copié, et les
deux vecteurs sont rejoués sur `synthetique/cii_bordure_d22b_valide_aussi_d16b.xml`, ce que la table déclare.

`UNKNOWN_CII_PROFILE` est le nom de l'issue « aucun profil sélectionné pour un document CII » ; ce n'est pas une
valeur publiée par le rapport, qui indique `UNKNOWN_PROFILE` (sans cible) ou le refus de la cible demandée.

## Ce que le corpus ne contient pas

- Les 18 documents des gardes de cardinalité (`NEG_CII-SR-477` à `494`) : ils se trouvent dans un autre dossier du
  ZIP de preuves que les 148 fichiers dont l'import est autorisé ; les totaux répétés sont couverts par deux
  fixtures synthétiques de R17 et, depuis R18, lot 2, par les fixtures `cii_r18_sr4*.xml` et `cii_r18_gardes_*.xml`.
- Les mutations qui portent sur des règles métier, les sorties SVRL et les tests unitaires CEN : sans objet à R17.
  À R18, lot 1, aucune mutation n'est importée : celles du référentiel dérivent d'un exemple à spécification FERD,
  que la sélection refuse avant tout contrôle ; les règles sont exercées par les fixtures `cii_r18_*.xml`.
- L'exemple Factur-X de bordure et tout fichier D22B ou Factur-X.
