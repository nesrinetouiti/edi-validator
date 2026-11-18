# Fixtures de la facture Peppol BIS (UBL Invoice)

Profil : `PEPPOL_BIS_UBL_INVOICE` (Peppol BIS Billing 3.0.21, facture UBL 2.1). Fixtures **synthétiques**
(données fictives), utilisées par `tests/test_ubl_invoice_peppol.py` (support technique, R15-b). Catalogue :
`CATALOGUE_FIXTURES_INVOICE_PEPPOL.csv` (mêmes colonnes que le catalogue de la facture EN 16931).

À cette étape **aucune règle métier n'est exécutée** : un document reconnu, de structure correcte, est lu puis
arrêté au niveau `PARSED` ; sa conformité n'est pas évaluée (`NOT_EVALUATED`).

Les 28 fichiers `pep_*.xml` sont dérivés de `tests/fixtures/invoice_en16931/inv_en16931_valide.xml` (et, pour le
cas multi-taux, de `inv_en16931_multi_taux_remises_devises.xml`) : la ligne `cbc:CustomizationID` est remplacée
par les deux éléments d'identification voulus, puis une seule modification est apportée selon le cas.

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
| Documents reconnus | `pep_valide_processus_*.xml`, `pep_donnees_multi_taux_remise_charge.xml` | les quatre identifiants de processus ; structure correcte, document lu, arrêt au niveau `PARSED`, aucune règle |
| Marqueur admis par la règle officielle | `pep_marqueur_suffixe_extension.xml`, `pep_marqueur_espaces_xml.xml` | un suffixe après la valeur Peppol et des espaces XML autour des deux marqueurs n'empêchent pas la reconnaissance ; la valeur observée est conservée telle quelle |
| Identifiant de spécification présent et refusé par R004 | `pep_marqueur_double_deux_points.xml`, `pep_marqueur_prefixe_tronque.xml`, `pep_marqueur_casse_differente.xml`, `pep_marqueur_conformant.xml`, `pep_marqueur_espace_insecable.xml` | R004 est une assertion fatale : le document est positivement exclu du profil, même avec un identifiant de processus Peppol ; profil inconnu (`UNKNOWN_PROFILE`), aucune preuve partielle, aucun contrôle |
| Identifiant de spécification absent de la racine ou en double | `pep_marqueur_customization_absent.xml`, `pep_marqueur_customization_non_enfant_direct.xml`, `pep_marqueur_customization_duplique.xml` | profil non sélectionné ; l'identifiant de processus Peppol étant présent, la preuve est partielle (`PROFILE_MARKERS_INSUFFICIENT`) ; aucun contrôle |
| Autre profil | `pep_marqueur_en16931_strict_processus_peppol.xml` | la valeur EN 16931 stricte désigne la facture EN 16931, jamais la facture Peppol, même avec un identifiant de processus Peppol |
| Identifiant de processus | `pep_processus_*.xml` | absent, inconnu, vide ou en double : profil non sélectionné (`PROFILE_MARKERS_INSUFFICIENT`), aucun contrôle |
| Déclaration de version | `pep_version_ubl_*.xml` | même politique que la facture EN 16931 : « 2.1 » acceptée ; « 2.0 » : structure contrôlée, document lu ; toute autre déclaration : refus avant tout contrôle |
| Structure | `pep_structure_*.xml` | arrêt au contrôle de structure (schéma UBL 2.1 Invoice), aucune lecture métier |
| Document illisible | `pep_xml_illisible.xml` | rejet à l'entrée |

## La facture de référence et les exigences Peppol

`pep_valide_processus_01.xml` est la facture de référence. Elle porte ce que les assertions Peppol de niveau
document exigent, afin de rester valide lorsque les règles seront exécutées (R16-b) :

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

Ces exigences sont relevées par lecture de la source officielle ; **aucune n'est contrôlée par le moteur à cette
étape**. Les autres fixtures ne prétendent pas les satisfaire.

Les exemples officiels suivis sous `data/real_cases/peppol/` (octets protégés, jamais copiés ici) servent
d'échantillons réels dans les mêmes tests.
