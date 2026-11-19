# Fixtures de la facture CII D16B

Profil : `CII_D16B_INVOICE` (UN/CEFACT Cross Industry Invoice D16B, binding CEN EN 16931, sous-ensemble SCRDM
distribué par CEN/TC 434, variante non couplée). Corpus utilisé par `tests/test_cii_invoice_d16b.py` (support
technique, R17). Catalogue : `CATALOGUE_FIXTURES_INVOICE_CII_D16B.csv` (une ligne par fichier : famille, origine,
licence, empreinte SHA-256, résultat attendu sans cible et sous la cible `CII_D16B_INVOICE`).

À R17, aucune règle métier n'est exécutée : un document reconnu, de structure correcte, est lu puis le contrôle
s'arrête (niveau `PARSED`, conformité non évaluée). Les règles viennent en R18.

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

## Trois dossiers

| Dossier | Fichiers | Origine | Licence |
|---|---|---|---|
| `officiel_cen/` | 16 | exemples officiels de la validation CEN EN 16931 1.3.16, copiés à l'octet | EUPL 1.2 (`LICENSE.txt`) |
| `mutations_referentiel/` | 7 | mutations du référentiel V1.2.5 (13/11/2026), dérivées d'un exemple officiel CEN, copiées à l'octet du ZIP de preuves | EUPL 1.2 (œuvres dérivées ; la mention de licence est conservée dans chaque fichier) |
| `synthetique/` | 34 | fixtures écrites pour le projet, données fictives, dérivées de `cii_valide_reference.xml` | projet |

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
  fixtures synthétiques.
- Les mutations qui portent sur des règles métier, les sorties SVRL et les tests unitaires CEN : sans objet à R17.
- L'exemple Factur-X de bordure et tout fichier D22B ou Factur-X.
