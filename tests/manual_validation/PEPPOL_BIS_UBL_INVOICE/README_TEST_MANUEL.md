# Validation manuelle — facture Peppol BIS (UBL Invoice)

Profil : `PEPPOL_BIS_UBL_INVOICE` (Peppol BIS Billing 3.0, facture UBL 2.1). Ce dossier sert
à vérifier à la main, dans l'interface Streamlit, ce que le validateur affiche réellement
pour une facture Peppol.

Il ne remplace pas les tests automatisés. Le corpus automatisé reste dans
`tests/fixtures/invoice_peppol/` (265 fichiers, non déplacés, non renommés). Les 115 fichiers
présents ici en sont des **copies identiques**, choisies pour être parlantes ; le test
`tests/test_manual_validation_peppol_invoice.py` vérifie que chaque copie est identique à sa
source et que les résultats attendus du catalogue sont ceux que le moteur produit.

Tous les fichiers sont synthétiques : ils ne contiennent aucune donnée réelle. Les exemples
officiels Peppol utilisés par les tests automatisés ne sont pas copiés ici, leur
redistribution n'étant pas établie ; sur ce poste, ils se trouvent dans
`data/real_cases/peppol/`.

## Contenu

| Dossier | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| `01_valides/` | 9 | Aucun message d'erreur, et la mention de contrôle partiel bien visible : les quatre processus de facturation reconnus, une facture avec remises et charges, une pièce jointe, une facture entre parties allemandes |
| `02_erreurs_simples/` | 42 | Une anomalie principale par fichier : un fichier pour chacune des 39 règles Peppol qui peuvent signaler une anomalie, et trois fichiers pour des règles EN 16931 exécutées sur une facture Peppol |
| `03_multi_erreurs/` | 5 | Plusieurs anomalies dans une même facture (au moins trois règles) : un message par anomalie, dans l'ordre des règles |
| `04_xml_xsd/` | 5 | Document illisible, erreurs de structure, et les deux fichiers « frontière » interceptés par le contrôle de structure |
| `05_profils_versions/` | 15 | Facture non reconnue comme facture Peppol (dont les deux fichiers « frontière » de la reconnaissance du profil), autre profil, identification en double, extension déclarée, version UBL refusée ou non contrôlée |
| `06_cas_limites/` | 39 | Marges et arrondis, espaces et casse, exception prévue pour les parties allemandes, indicateur écrit « 0 » ou « 1 », règles non évaluables, élément placé dans une extension, même donnée signalée par plusieurs règles |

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
2. Cliquer sur **Lancer la validation**. **Aucune case n'est à cocher pour une facture
   Peppol** : dès que le validateur reconnaît une facture Peppol, il la contrôle de
   lui-même selon ce profil.
3. Comparer l'affichage avec la ligne du fichier dans `CATALOGUE.csv`.
4. Cliquer sur **Réinitialiser** avant de passer au fichier suivant.

La case « Identifier automatiquement le profil de la facture » ne sert donc pas ici, sauf
pour les dix fichiers que le validateur **ne reconnaît pas comme facture Peppol** :
`04_xml_xsd/pep_xml_illisible.xml` et neuf fichiers de `05_profils_versions/` (identifiant
absent, refusé ou en double, autre profil). Pour ces fichiers, la colonne
`testable_dans_streamlit` du catalogue indique « oui, case « Identifier automatiquement le
profil de la facture » cochée » : les attendus du catalogue décrivent l'affichage obtenu
case cochée. Pour les 105 autres fichiers, la colonne indique « oui » : la case est sans
effet.

**Si l'un de ces dix fichiers est testé sans cocher la case**, il est contrôlé selon AIFE
BASE (parcours historique), comme toute facture dont le profil n'est pas reconnu. Les
attendus du catalogue ne s'appliquent alors pas. On le reconnaît à trois signes : la
vignette « Profil » affiche `BASE`, l'étape des règles indique `Règles métier (19)` et le
bloc « Portée du contrôle » est absent. Par exemple,
`05_profils_versions/pep_processus_absent.xml` est alors rejetée pour 12 erreurs de
structure du profil AIFE BASE, alors que, case cochée, le validateur indique que le profil
n'a pas pu être reconnu et que rien n'a été contrôlé.

## Ce qu'il faut observer

**Le bandeau de résultat.** Trois cas possibles :

- `AUCUNE ANOMALIE` — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle
  partiel : la conformité complète à Peppol BIS Billing 3.0 n'est pas établie ». Le
  validateur ne contrôle qu'une partie des règles : ce résultat n'est pas une
  certification.
- `REJETÉE` — « Facture non conforme — corrections requises » : au moins une anomalie de
  structure ou de règle métier a été trouvée.
- `NON ÉVALUÉ` — « Contrôle non conclu — la conformité de la facture n'a pas été
  évaluée » : le document, son profil ou sa version n'ont pas permis de mener le contrôle.
  Ce n'est pas une non-conformité démontrée.

**Les vignettes.** « Profil » affiche `Facture Peppol BIS` ; une ligne « Profil appliqué :
Facture Peppol BIS — identifiant technique : PEPPOL_BIS_UBL_INVOICE » donne l'identifiant
complet. Un profil non reconnu affiche `Non reconnu`, un profil reconnu mais non appliqué
(version UBL refusée ou non contrôlée) `Non pris en charge`. Quand le contrôle n'est pas
conclu, la vignette du décompte s'intitule « Nb messages » au lieu de « Nb erreurs ». La
vignette « Facture ID » affiche `Non déterminé` quand le numéro de la facture n'a pas pu
être lu.

**La mention de contrôle partiel.** Le bloc « Portée du contrôle — couverture partielle »
rappelle que le contrôle est partiel, au regard de Peppol BIS Billing 3.0, et donne le
décompte des règles appelées, applicables, évaluées, non évaluées et en violation. Pour la
facture nominale : 78 règles appelées, 60 évaluées, 18 non évaluées, 0 en violation. Sans
erreur, le texte « Aucune erreur détectée. » est suivi de la même mention, qui se termine
par « La conformité complète à Peppol BIS Billing 3.0 n'a pas été établie. » Quand le
profil est reconnu mais que les règles ne sont pas exécutées (erreur de structure, version
UBL refusée ou non contrôlée), le bloc est affiché avec un décompte à zéro ; il est absent
quand le profil n'est pas reconnu ou que le document est illisible.

**Les règles non évaluées.** Le même bloc liste chaque règle non évaluée avec sa raison.
Dans la facture nominale, dix-huit règles n'ont rien à contrôler (pas de remise, de charge,
de virement, de devise de comptabilisation, de pièce jointe… : « l'élément concerné par la
règle est absent du document »). Deux autres raisons existent, illustrées dans
`06_cas_limites/` : « le texte de la donnée est coupé en plusieurs morceaux par un
commentaire placé à l'intérieur : la règle officielle ne peut pas être évaluée »
(`pep_r16_r004_commentaire_au_milieu.xml`, par exemple) et « le résultat du contrôle dépend
du nombre de décimales conservées pour une division qui ne tombe pas juste : la règle
officielle ne peut pas être évaluée sans ambiguïté »
(`pep_r16_r120_precision_de_division.xml`). Une règle non évaluée n'est jamais comptée
comme satisfaite.

**L'étape des règles dans le parcours.** Le parcours affiché indique `Règles métier Peppol
BIS Billing 3.0 (78)` quand les règles ont été exécutées : les 38 règles EN 16931 de la
facture, puis les 40 règles Peppol. Il indique `Règles métier (non exécutées)` sinon.
`Règles métier EN 16931 (38)` signale une facture reconnue comme facture EN 16931
(`05_profils_versions/pep_marqueur_en16931_strict_processus_peppol.xml`, case cochée), et
`Règles métier (19)` le parcours AIFE.

**Chaque message.** Pour une règle métier, le titre de la carte est le nom du champ
concerné (par exemple « Référence de l'acheteur ou du bon de commande »). « Description »
dit ce qui ne va pas, « Action corrective » dit quoi corriger : ce sont les textes des
colonnes `messages_visibles_attendus` et `recommandations_visibles_attendues` du catalogue.
Les éléments techniques (référence de la règle, référence du champ, emplacement XML, ligne)
sont dans les étiquettes de la carte. Pour une erreur de structure, le titre est
« Structure du document ».

**Le rapport JSON.** Il garde ses codes d'origine (`ACCEPTEE`, `250`, `NOT_EVALUATED`…) :
seule la présentation est en français. La colonne `statuts_attendus` du catalogue reprend
ces codes.

## Les 40 règles Peppol livrées

Chaque règle qui peut signaler une anomalie a un fichier dans `02_erreurs_simples/` :

| Règle | Fichier |
|---|---|
| PEPPOL-EN16931-R007 | `pep_r16_r007_texte_apres_commentaire.xml` |
| PEPPOL-EN16931-R003 | `pep_r16_r003_reference_absente.xml` |
| PEPPOL-EN16931-R010 | `pep_r16_r010_acheteur_sans_adresse.xml` |
| PEPPOL-EN16931-R020 | `pep_r16_r020_vendeur_sans_adresse.xml` |
| PEPPOL-EN16931-R051 | `pep_r16_r051_devise_total_differente.xml` |
| PEPPOL-EN16931-R053 | `pep_r16_r053_deux_totaux_ventiles.xml` |
| PEPPOL-EN16931-R054 | `pep_r16_r054_second_total_sans_devise.xml` |
| PEPPOL-EN16931-R055 | `pep_r16_r055_signes_opposes.xml` |
| PEPPOL-EN16931-R005 | `pep_r16_r005_devise_identique.xml` |
| PEPPOL-EN16931-R040 | `pep_r16_r040_montant_incoherent.xml` |
| PEPPOL-EN16931-R041 | `pep_r16_r041_pourcentage_sans_base.xml` |
| PEPPOL-EN16931-R042 | `pep_r16_r042_base_sans_pourcentage.xml` |
| PEPPOL-EN16931-R043 | `pep_r16_r043_indicateur_1.xml` |
| PEPPOL-EN16931-R120 | `pep_r16_r120_montant_net_incoherent.xml` |
| PEPPOL-EN16931-R121 | `pep_r16_r121_quantite_de_base_nulle.xml` |
| PEPPOL-EN16931-R130 | `pep_r16_r130_unite_differente.xml` |
| PEPPOL-EN16931-F001 | `pep_r16_f001_date_fuseau_z.xml` |
| PEPPOL-EN16931-R008 | `pep_r16_r008_note_vide.xml` |
| PEPPOL-EN16931-R002 | `pep_r16_r002_deux_notes.xml` |
| PEPPOL-EN16931-R100 | `pep_r16_r100_deux_references.xml` |
| PEPPOL-EN16931-R101 | `pep_r16_r101_reference_autre_type.xml` |
| UBL-DT-01 | `pep_r16_dt01_trois_decimales.xml` |
| UBL-SR-12 | `pep_r16_sr12_deux_identifiants_tva_vendeur.xml` |
| UBL-SR-18 | `pep_r16_sr18_deux_identifiants_tva_acheteur.xml` |
| UBL-SR-48 | `pep_r16_sr48_ligne_sans_categorie.xml` |
| PEPPOL-EN16931-CL002 | `pep_r16_cl002_code_hors_liste.xml` |
| PEPPOL-EN16931-CL003 | `pep_r16_cl003_code_hors_liste.xml` |
| PEPPOL-EN16931-CL006 | `pep_r16_cl006_code_hors_liste.xml` |
| PEPPOL-EN16931-P0112 | `pep_r16_p0112_type_326_parties_francaises.xml` |
| PEPPOL-EN16931-CL001 | `pep_r16_cl001_type_hors_liste.xml` |
| BR-CL-01 | `pep_r16_brcl01_code_hors_liste.xml` |
| BR-CL-03 | `pep_r16_brcl03_total_de_comptabilisation.xml` |
| BR-CL-04 | `pep_r16_brcl04_devise_hors_liste_partout.xml` |
| BR-CL-14 | `pep_r16_brcl14_code_hors_liste.xml` |
| BR-CL-16 | `pep_r16_brcl16_code_hors_liste.xml` |
| BR-CL-17 | `pep_r16_brcl17_remise_de_ligne.xml` |
| BR-CL-18 | `pep_r16_brcl18_deux_lignes_une_fautive.xml` |
| BR-CL-22 | `pep_r16_brcl22_code_hors_liste.xml` |
| BR-CL-23 | `pep_r16_brcl23_code_hors_liste.xml` |

La quarantième règle, PEPPOL-EN16931-R004 (identifiant de spécification Peppol), n'a pas de
fichier dans `02_erreurs_simples/` : elle ne signale jamais d'anomalie. Une facture dont
l'identifiant de spécification est refusé n'est pas reconnue comme facture Peppol
(`05_profils_versions/pep_marqueur_double_deux_points.xml`) ; pour une facture reconnue, la
règle est satisfaite, ou bien non évaluable lorsqu'un commentaire coupe l'identifiant
(`06_cas_limites/pep_r16_r004_commentaire_au_milieu.xml`).

Trente-cinq de ces fichiers ne déclenchent que leur règle. Quatre en déclenchent une autre,
parce que la même donnée est lue par deux règles :

- `pep_r16_r053_deux_totaux_ventiles.xml` : BR-CO-15, puis PEPPOL-EN16931-R053. Avec deux
  totaux de TVA dans la devise de la facture, la règle EN 16931 ne peut plus vérifier le
  total TTC ;
- `pep_r16_r005_devise_identique.xml` : PEPPOL-EN16931-R054, puis PEPPOL-EN16931-R005. Dès
  qu'une devise de comptabilisation est indiquée, un total de TVA dans cette devise est
  attendu ; il manque ici ;
- `pep_r16_brcl04_devise_hors_liste_partout.xml` : BR-CL-03 pour chacun des neuf montants,
  puis BR-CL-04. Chaque montant doit porter la devise de la facture ; si cette devise est
  hors liste, celle des montants l'est aussi. La règle seule se voit avec
  `06_cas_limites/pep_r16_brcl04_extension_code_hors_liste.xml` ;
- `pep_r16_brcl18_deux_lignes_une_fautive.xml` : BR-S-08, puis BR-CL-18. La ligne dont la
  catégorie de TVA est hors liste n'est plus comptée au taux normal : la base imposable de
  la ventilation ne correspond plus. La règle seule se voit avec
  `06_cas_limites/pep_r16_brcl18_ligne_dans_extension.xml`.

Trois autres fichiers de `02_erreurs_simples/` montrent des règles EN 16931 exécutées sur
une facture Peppol, avant les règles Peppol :

- `pep_r16_r120_prix_absent.xml` : BR-26 ;
- `pep_r16_r051_devise_document_absente.xml` : BR-05, puis PEPPOL-EN16931-R051 pour chacun
  des neuf montants ;
- `pep_r16_r120_quantite_absente.xml` : BR-22 et BR-23, puis PEPPOL-EN16931-R120.

Le détail des 38 règles EN 16931, avec un fichier par règle, est dans
`tests/manual_validation/EN16931_CORE_UBL_INVOICE/`.

## Les 4 règles interceptées avant les règles métier

Ces règles ne sont pas exécutées comme règles métier : le défaut qu'elles visent est
arrêté plus tôt, par la reconnaissance du profil ou par le contrôle de structure. Le
message affiché est donc celui de cette étape, jamais celui de la règle, et la règle
n'est pas comptée comme évaluée.

| Règle | Fichier frontière | Étape qui intercepte |
|---|---|---|
| PEPPOL-EN16931-R001 | `05_profils_versions/pep_processus_absent.xml` | Reconnaissance du profil |
| BR-01 | `05_profils_versions/pep_marqueur_customization_absent.xml` | Reconnaissance du profil |
| BR-03 | `04_xml_xsd/pep_frontiere_br03_date_emission_absente.xml` | Contrôle de structure |
| BR-15 | `04_xml_xsd/pep_frontiere_br15_montant_a_payer_absent.xml` | Contrôle de structure |

Les deux premiers fichiers se testent case cochée : sans identifiant de processus ou sans
identifiant de spécification, le document n'est reconnu comme facture d'aucun profil, et
rien n'est contrôlé. Les deux autres sont reconnus comme factures Peppol et rejetés par le
contrôle de structure.

## Les 3 règles retenues sans livraison

Ces règles de listes de codes figurent dans la liste du profil, mais ne sont pas livrées :
elles ne sont ni exécutées ni comptées, et n'ont aucun fichier.

| Règle | Donnée concernée | Motif |
|---|---|---|
| PEPPOL-EN16931-CL007 | Devise des montants | Liste propre à l'artefact Peppol, dont la licence de redistribution n'est pas établie |
| PEPPOL-EN16931-CL008 | Schéma de l'adresse électronique | Liste propre à l'artefact Peppol, dont la licence de redistribution n'est pas établie |
| PEPPOL-EN16931-P0100 | Code de type de facture | Liste propre à l'artefact Peppol, dont la licence de redistribution n'est pas établie |

## Limites connues

- **Contrôle partiel** : la liste du profil compte 65 règles. 58 sont exécutées (18 règles
  EN 16931 et 40 règles Peppol), 4 sont interceptées avant les règles métier et 3 sont
  retenues sans livraison. Les 20 autres règles EN 16931 de la facture sont exécutées
  aussi, soit 78 règles appelées. Un résultat `AUCUNE ANOMALIE` vaut pour ces règles
  seulement ; il n'établit aucune conformité complète à Peppol BIS Billing 3.0 ni à
  EN 16931.
- **Listes de codes** : une règle de liste vérifie seulement que le code figure dans la
  liste de l'assertion correspondante des artefacts de validation CEN EN 16931
  (version 1.3.16). Aucune liste n'est reprise de l'artefact Peppol.
- **Fichiers de validation officiels** : les fichiers Schematron de Peppol et du CEN sont
  lus comme sources ; ils ne sont jamais exécutés. Les règles sont réécrites et testées
  dans le validateur.
- **PEPPOL-EN16931-R001 et R004** : elles portent sur le document lui-même. Un second
  document de facture placé dans une extension
  (`06_cas_limites/pep_r16_r003_document_dans_extension.xml`) n'est contrôlé par aucune des
  deux.
- **Valeurs multiples** : aucun fichier du corpus Peppol n'illustre une règle non évaluable
  parce qu'une donnée est déclarée plusieurs fois ; ce cas est illustré dans la zone de la
  facture EN 16931.
- **Fichiers non reconnus comme facture Peppol** : sans la case, ils sont contrôlés selon
  AIFE BASE (voir « Tester un fichier »).
- **Document XML illisible** (`04_xml_xsd/pep_xml_illisible.xml`) : case cochée, le bandeau
  affiche `NON ÉVALUÉ` et la vignette « Profil » `Non reconnu`. Le titre de la carte est
  « Document XML illisible » ; le code du rejet (`IRR_XML_MALFORMED`) figure dans la
  référence technique.
- **Messages de structure** : ils viennent du contrôle de structure et citent le nom des
  balises et leur chemin.
- **Attendus du catalogue** : ils servent à détecter une dérive du validateur. Ils ne
  prouvent pas à eux seuls la conformité à la norme.
- **Empreintes** : la colonne `sha256_lf` est calculée sur le contenu avec des fins de
  ligne LF, forme sous laquelle Git conserve ces fichiers ; une copie de travail Windows
  peut les présenter avec des fins de ligne CRLF sans que le contenu change.
