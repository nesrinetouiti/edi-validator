# Fixtures de l'avoir Peppol BIS (UBL CreditNote)

Profil : `PEPPOL_BIS_UBL_CREDITNOTE` (Peppol BIS Billing 3.0.21, avoir UBL 2.1). Fixtures **synthétiques**
(données fictives), utilisées par `tests/test_peppol_creditnote.py` (support technique, R19) et
`tests/test_peppol_creditnote_feature_data_availability.py` (données des cinq features). Catalogue :
`CATALOGUE_FIXTURES_CREDITNOTE_PEPPOL.csv` (mêmes colonnes que le catalogue de la facture Peppol BIS ; attendus
écrits à la main, confrontés au vrai pipeline par les tests).

Les 35 fichiers `cnp_*.xml` sont dérivés des avoirs synthétiques du projet — `tests/fixtures/creditnote/cn_en16931_valide.xml`
et, pour le cas multi-taux, `cn_en16931_multi_taux_remises_devises.xml` : la ligne `cbc:CustomizationID` est remplacée par
les éléments d'identification voulus, puis une seule modification est apportée selon le cas. Aucun fichier ne provient de
la release Peppol 3.0.21 (licence de redistribution non établie). L'exemple d'origine OpenPeppol suivi sous
`data/real_cases/peppol/unsupported/base-creditnote-correction.xml` est lu par les tests, jamais copié ni modifié.

À R19, **aucune règle métier n'est exécutée** : un avoir reconnu, de structure correcte et de version acceptée est contrôlé
avec le schéma OASIS UBL 2.1 CreditNote, lu par le parser de l'avoir de R13, puis arrêté au niveau `PARSED` (conformité non
évaluée). Les règles sont l'objet de R20.

## Reconnaissance du profil

L'avoir est reconnu quand les deux conditions sont vraies sur les enfants directs de la racine `CreditNote` (source :
`PEPPOL-EN16931-UBL.sch`, release 3.0.21, lue et jamais exécutée) :

- `cbc:CustomizationID` commence, après retrait des espaces XML de tête, par
  `urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0` et ne contient pas `::`
  (assertion PEPPOL-EN16931-R004, même expression que la facture Peppol) ;
- `cbc:ProfileID` est, après retrait des espaces XML de bord, `urn:fdc:peppol.eu:2017:poacc:billing:01:1.0`
  (processus de facturation Billing 01, seul pris en charge pour l'avoir : contrat WP07, R19-D.3/D.4).

Un `cbc:CustomizationID` présent qui ne satisfait pas R004 exclut positivement le document (`UNKNOWN_PROFILE`).
Les trois autres identifiants de processus de la variable officielle `$profile` (France réglementé, France non
réglementé, processus 02 avec réponse) sont **hors de la capacité locale** : le document n'est pas contrôlé et le
message le dit, sans le déclarer invalide au regard de Peppol.

| Famille | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| Documents reconnus | `cnp_valide_billing_01.xml`, `cnp_donnees_multi_taux_remises_devises.xml` | structure correcte, document lu, arrêt au niveau `PARSED`, aucune règle |
| Marqueur admis par la règle officielle | `cnp_marqueur_suffixe_extension.xml`, `cnp_marqueur_espaces_xml.xml` | suffixe et espaces XML admis ; valeur observée conservée telle quelle |
| Identifiant de spécification refusé par R004 | `cnp_marqueur_double_deux_points.xml`, `cnp_marqueur_prefixe_tronque.xml`, `cnp_marqueur_casse_differente.xml`, `cnp_specification_aunz.xml`, `cnp_self_billing.xml` | document positivement exclu, même avec le processus Billing 01 ; Self-Billing n'est jamais Billing |
| Identifiant de spécification absent, vide, hors espace de noms ou en double | `cnp_marqueur_namespace_faux.xml`, `cnp_marqueur_customization_*.xml` | preuve partielle (`PROFILE_MARKERS_INSUFFICIENT`), aucun contrôle |
| Identifiant de processus | `cnp_processus_absent.xml`, `cnp_processus_vide.xml`, `cnp_processus_duplique.xml`, `cnp_processus_inconnu.xml` | preuve partielle, message « profil non reconnu » |
| Processus hors capacité locale | `cnp_processus_02_reponse.xml`, `cnp_processus_france_regulated.xml`, `cnp_processus_france_non_regulated.xml` | preuve partielle, message « hors capacité locale, pas invalide au regard de Peppol » |
| Racine inconnue | `cnp_self_billing_racine.xml`, `cnp_racine_namespace_faux.xml` | ni syntaxe ni type établis, rien n'est contrôlé |
| Autre profil | `cnp_en16931_strict_processus_billing_01.xml` | la valeur EN 16931 stricte désigne l'avoir EN 16931 (ses règles s'exécutent), jamais l'avoir Peppol |
| Déclaration de version | `cnp_version_ubl_*.xml` | politique de R13 : absente ou « 2.1 » acceptée ; « 2.0 » : structure contrôlée, document lu, règles jamais exécutées ; toute autre déclaration : refus avant tout contrôle |
| Structure | `cnp_structure_*.xml` | arrêt au contrôle de structure, aucune lecture |
| Entrée refusée | `cnp_entree_xml_illisible.xml`, `cnp_entree_doctype_entite_externe.xml` | XML mal formé ; DOCTYPE et entité externe refusés à l'entrée (aucune entité résolue) |

Le code de type d'avoir (BT-3) n'intervient pas dans la reconnaissance. La liste PEPPOL-EN16931-P0101 (381, 396, 81, 83,
532) n'existe que dans l'artefact OpenPeppol (réserve A3) : elle n'est ni copiée ni contrôlée à R19 ; les tests fabriquent
les variantes de code dans un dossier temporaire et vérifient seulement que le code est lu et conservé.
