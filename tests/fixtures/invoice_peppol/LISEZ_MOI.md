# Fixtures de la facture Peppol BIS (UBL Invoice)

Profil : `PEPPOL_BIS_UBL_INVOICE` (Peppol BIS Billing 3.0.21, facture UBL 2.1). Fixtures **synthétiques**
(données fictives), utilisées par `tests/test_ubl_invoice_peppol.py` (support technique, R15-b),
`tests/test_peppol_invoice_rules.py` et `tests/test_peppol_invoice_messages.py` (règles, R16-b). Catalogue :
`CATALOGUE_FIXTURES_INVOICE_PEPPOL.csv` (mêmes colonnes que le catalogue de la facture EN 16931).

Depuis R16-b (lot 1), un document reconnu, de structure correcte et de version acceptée reçoit la composition du
profil : les 38 règles EN 16931 de la facture (`EN16931_CORE_INVOICE`), puis dix règles Peppol
(`PEPPOL_BIS_INVOICE`). Le résultat ne porte que sur ces règles : la couverture est partielle, et le rapport le dit
(`portee_validation`). À R15-b, aucune règle n'était exécutée (arrêt au niveau `PARSED`).

Les 28 fichiers de R15-b sont dérivés de `tests/fixtures/invoice_en16931/inv_en16931_valide.xml` (et, pour le
cas multi-taux, de `inv_en16931_multi_taux_remises_devises.xml`) : la ligne `cbc:CustomizationID` est remplacée
par les deux éléments d'identification voulus, puis une seule modification est apportée selon le cas. Les 34
fichiers `pep_r16_*.xml` (règles) sont dérivés de la facture de référence `pep_valide_processus_01.xml`.

## Reconnaissance du profil

Le profil est reconnu quand les deux conditions officielles sont vraies sur les enfants directs de la racine
`Invoice` (source : `PEPPOL-EN16931-UBL.sch`, release 3.0.21, lue et jamais exécutée) :

- `cbc:CustomizationID` commence, après retrait des espaces XML de tête, par
  `urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0` et ne contient pas `::`
  (assertion PEPPOL-EN16931-R004) ;
- `cbc:ProfileID` est, après retrait des espaces XML de bord, l'un des quatre identifiants de processus de la
  variable officielle `$profile` (PEPPOL-EN16931-R001 et R007).

Un `cbc:CustomizationID` présent qui ne satisfait pas R004 exclut positivement le document du profil (marqueur
interdit du registre : la négation exacte de la même assertion) ; le résultat est alors `UNKNOWN_PROFILE`.

| Famille | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| Documents reconnus | `pep_valide_processus_*.xml`, `pep_donnees_multi_taux_remise_charge.xml` | les quatre identifiants de processus ; structure correcte, document lu ; depuis R16-b : les 38 + 10 règles s'exécutent, aucune violation |
| Marqueur admis par la règle officielle | `pep_marqueur_suffixe_extension.xml`, `pep_marqueur_espaces_xml.xml` | un suffixe après la valeur Peppol et des espaces XML autour des deux marqueurs n'empêchent pas la reconnaissance ; la valeur observée est conservée telle quelle |
| Identifiant de spécification présent et refusé par R004 | `pep_marqueur_double_deux_points.xml`, `pep_marqueur_prefixe_tronque.xml`, `pep_marqueur_casse_differente.xml`, `pep_marqueur_conformant.xml`, `pep_marqueur_espace_insecable.xml` | R004 est une assertion fatale : le document est positivement exclu du profil, même avec un identifiant de processus Peppol ; profil inconnu (`UNKNOWN_PROFILE`), aucune preuve partielle, aucun contrôle |
| Identifiant de spécification absent de la racine ou en double | `pep_marqueur_customization_absent.xml`, `pep_marqueur_customization_non_enfant_direct.xml`, `pep_marqueur_customization_duplique.xml` | profil non sélectionné ; l'identifiant de processus Peppol étant présent, la preuve est partielle (`PROFILE_MARKERS_INSUFFICIENT`) ; aucun contrôle |
| Autre profil | `pep_marqueur_en16931_strict_processus_peppol.xml` | la valeur EN 16931 stricte désigne la facture EN 16931, jamais la facture Peppol, même avec un identifiant de processus Peppol |
| Identifiant de processus | `pep_processus_*.xml` | absent, inconnu, vide ou en double : profil non sélectionné (`PROFILE_MARKERS_INSUFFICIENT`), aucun contrôle |
| Déclaration de version | `pep_version_ubl_*.xml` | même politique que la facture EN 16931 : « 2.1 » acceptée (règles exécutées) ; « 2.0 » : structure contrôlée, document lu, règles non exécutées ; toute autre déclaration : refus avant tout contrôle |
| Structure | `pep_structure_*.xml` | arrêt au contrôle de structure (schéma UBL 2.1 Invoice), aucune lecture métier |
| Document illisible | `pep_xml_illisible.xml` | rejet à l'entrée |

## La facture de référence et les exigences Peppol

`pep_valide_processus_01.xml` est la facture de référence. Elle porte ce que les assertions Peppol de niveau
document exigent ; elle reste sans violation maintenant que les règles s'exécutent (R16-b, lot 1) :

| Assertion officielle | Exigence | Dans la facture de référence |
|---|---|---|
| PEPPOL-EN16931-R001, R007 | identifiant de processus présent et approuvé | `cbc:ProfileID` = `urn:fdc:peppol.eu:2017:poacc:billing:01:1.0` |
| PEPPOL-EN16931-R004 | identifiant de spécification Peppol, sans `::` | `cbc:CustomizationID` = valeur Peppol BIS 3.0 exacte |
| PEPPOL-EN16931-R003 | référence de l'acheteur ou référence de commande | `cbc:BuyerReference` |
| PEPPOL-EN16931-R010, R020 | adresse électronique de l'acheteur et du vendeur | `cbc:EndpointID` des deux parties |
| PEPPOL-EN16931-CL008 | schéma d'adresse électronique de la liste officielle | `schemeID="0009"` |
| PEPPOL-EN16931-R002 | une seule note de niveau document | un seul `cbc:Note` |
| PEPPOL-EN16931-R053, R054 | un seul total de TVA avec ventilation, aucun autre sans devise de TVA | un seul `cac:TaxTotal` |
| PEPPOL-EN16931-R051 | toutes les devises égales à la devise du document | `currencyID="EUR"` partout |
| PEPPOL-EN16931-R120 | montant net de ligne = quantité × prix | 2 × 100.00 = 200.00 |
| PEPPOL-EN16931-P0100 | code de type de facture admis | `380` |
| PEPPOL-EN16931-F001 | dates au format AAAA-MM-JJ | `2026-03-15`, `2026-04-14` |
| PEPPOL-EN16931-R008 | aucun élément vide | aucun |

Ces exigences sont relevées par lecture de la source officielle. Depuis R16-b (lot 1), le moteur contrôle
PEPPOL-EN16931-R007, R004, R003, R010, R020, R051, R053, R054, ainsi que R055 et R005 (devise de
comptabilisation). R001 est arrêtée en amont par la reconnaissance du profil : un document reconnu a toujours un
`cbc:ProfileID`. **Les autres ne sont pas contrôlées** (CL008, R002, R120, P0100, F001, R008…). Les autres
fixtures de R15-b ne prétendent pas les satisfaire.

R007 et R004 sont livrées comme règles parce que la reconnaissance du profil lit un identifiant jusqu'au premier
commentaire XML placé dans l'élément, alors que les assertions officielles lisent tout l'élément. Un document
reconnu peut donc encore violer R007 (identifiant de processus approuvé suivi d'un commentaire puis d'un autre
texte). R004, elle, n'émet jamais de violation : pour un document reconnu elle est soit vraie, soit — lorsqu'un
commentaire coupe l'identifiant de spécification — non évaluable ; elle est alors publiée comme telle dans la
portée, et jamais comptée comme évaluée. Ces deux règles et R001 portent sur la racine du fichier ; un élément
`Invoice` placé dans une extension n'est pas contrôlé par R004 ni par R001.

## Fixtures des règles (R16-b, lot 1)

Les fichiers `pep_r16_<règle>_<cas>.xml` sont la facture de référence avec une seule modification (sauf mention),
conforme au schéma UBL 2.1 Invoice : chaque règle est atteinte après une validation XSD réussie. Les attendus du
catalogue sont écrits à la main (colonne `regles_violees` : règles en violation, dans l'ordre du rapport) et
confrontés au vrai pipeline par les tests ; ils ne sont jamais régénérés.

| Règle | Assertion officielle (résumé) | Fixtures en violation | Cas valides ou limites |
|---|---|---|---|
| PEPPOL-EN16931-R007 | la valeur entière de l'identifiant de processus est un identifiant approuvé | `pep_r16_r007_texte_apres_commentaire.xml` | `…_commentaire_en_fin.xml` (commentaire sans texte après : valeur inchangée) |
| PEPPOL-EN16931-R004 | identifiant de spécification Peppol, sans `::` | aucune (la règle n'émet jamais de violation) | `pep_r16_r004_commentaire_puis_deux_points.xml`, `…_commentaire_au_milieu.xml` (deux nœuds texte : règle non évaluable) |
| PEPPOL-EN16931-R003 | référence de l'acheteur ou référence de commande présente | `pep_r16_r003_reference_absente.xml` | `…_commande_seule.xml` (référence de commande seule), `…_reference_vide.xml` (un élément vide existe) |
| PEPPOL-EN16931-R010 | adresse électronique de l'acheteur présente | `pep_r16_r010_acheteur_sans_adresse.xml` | `…_adresse_vide.xml` (un élément vide existe), `…_acheteur_sans_partie.xml` (contexte absent : règle non applicable) |
| PEPPOL-EN16931-R020 | adresse électronique du vendeur présente | `pep_r16_r020_vendeur_sans_adresse.xml` | — |
| PEPPOL-EN16931-R051 | devise de chaque montant = devise de la facture, au caractère près | `…_devise_total_differente.xml`, `…_devise_imbriquee_differente.xml`, `…_base_imposable_devise_differente.xml`, `…_code_devise_espace.xml`, `…_devise_montant_vide.xml`, `…_devise_document_absente.xml` (neuf montants) | `…_total_comptabilisation_non_vise.xml` (le total de TVA en devise de comptabilisation n'est pas visé) |
| PEPPOL-EN16931-R053 | un seul total de TVA portant des ventilations | `pep_r16_r053_aucun_total_ventile.xml`, `…_deux_totaux_ventiles.xml` | — |
| PEPPOL-EN16931-R054 | un total de TVA sans ventilation si, et seulement si, une devise de comptabilisation est déclarée | `…_devise_sans_second_total.xml`, `…_second_total_sans_devise.xml`, `…_deux_totaux_sans_ventilation.xml`, `…_deux_totaux_sans_devise.xml` | `pep_r16_r051_total_comptabilisation_non_vise.xml` |
| PEPPOL-EN16931-R055 | même signe pour le total de TVA et le total en devise de comptabilisation | `pep_r16_r055_signes_opposes.xml`, `…_total_dans_autre_devise.xml` (aucun montant dans la devise de comptabilisation) | `…_montant_nul.xml` (zéro satisfait les deux comparaisons) |
| PEPPOL-EN16931-R005 | devise de comptabilisation différente de la devise de la facture | `pep_r16_r005_devise_identique.xml`, `…_devise_espaces.xml` (identique après normalisation), `…_devises_vides.xml` (deux valeurs vides sont égales) | `…_commentaire_dans_code.xml` (deux nœuds texte : règle non évaluable) |

Contextes relatifs (« où qu'il soit dans le document ») : `pep_r16_r003_document_dans_extension.xml` (un second
élément `Invoice` placé dans une extension est contrôlé à son tour par R003 et R053) et
`pep_r16_r010_partie_dans_extension.xml` (un `cac:AccountingCustomerParty/cac:Party` placé dans une extension est
contrôlé par R010). Plusieurs erreurs : `pep_r16_multi_erreurs.xml` (une règle EN 16931, puis six règles Peppol,
dans l'ordre de la composition).

Certaines fixtures violent aussi, inévitablement, une règle EN 16931 ou une autre règle Peppol (par exemple une
devise de comptabilisation sans second total de TVA viole R054 et R055) : le catalogue les nomme toutes.

Les exemples officiels suivis sous `data/real_cases/peppol/` (octets protégés, jamais copiés ici) servent
d'échantillons réels dans les mêmes tests.
