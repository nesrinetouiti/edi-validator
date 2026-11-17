# Validation manuelle — avoir EN 16931 (UBL CreditNote)

Profil : `EN16931_CORE_UBL_CREDITNOTE`. Ce dossier sert à vérifier à la main, dans
l'interface Streamlit, ce que le validateur affiche réellement pour un avoir.

Il ne remplace pas les tests automatisés. Le corpus automatisé reste dans
`tests/fixtures/creditnote/` (92 fichiers, non déplacés, non renommés). Les 83 fichiers
présents ici en sont des **copies identiques**, choisies pour être parlantes ; le test
`tests/test_manual_validation_creditnote.py` vérifie que chaque copie est identique à sa
source et que les résultats attendus du catalogue sont ceux que le moteur produit.

Tous les fichiers sont synthétiques : ils ne contiennent aucune donnée réelle.

## Contenu

| Dossier | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| `01_valides/` | 5 | Aucun message d'erreur, et la mention de contrôle partiel bien visible |
| `02_erreurs_simples/` | 30 | Une anomalie principale par fichier : un fichier pour chacune des 30 règles livrées |
| `03_multi_erreurs/` | 6 | Plusieurs anomalies dans un même avoir : un message par anomalie, sans doublon |
| `04_xml_xsd/` | 12 | Document illisible, erreurs de structure, et les neuf fichiers « frontière » interceptés par le contrôle de structure |
| `05_profils_versions/` | 9 | Profil non reconnu, autre profil, version UBL refusée ou non contrôlée |
| `06_cas_limites/` | 21 | Cas admis, cas non évaluables, occurrences répétées, donnée ressemblant à du balisage, numéro à caractères spéciaux |

`CATALOGUE.csv` décrit chaque fichier : objectif, règles attendues en violation, bandeau
attendu, messages et recommandations visibles attendus (mot pour mot), règles non
évaluées, empreinte SHA-256 et fichier source.

## Lancer l'interface

Depuis la racine du projet, dans PowerShell :

```powershell
.\venv\Scripts\python.exe -m streamlit run a10_prototype.py
```

L'interface s'ouvre sur http://localhost:8501/.

## Tester un fichier

1. Dans la zone de dépôt, choisir un fichier de ce dossier (un seul à la fois).
2. Cliquer sur **Lancer la validation**.
3. Comparer l'affichage avec la ligne du fichier dans `CATALOGUE.csv`.
4. Cliquer sur **Réinitialiser** avant de passer au fichier suivant.

## Ce qu'il faut observer

**Le bandeau de résultat.** Trois cas possibles pour un avoir :

- `AUCUNE ANOMALIE` — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle
  partiel : la conformité complète à EN 16931 n'est pas établie ». Le validateur ne
  contrôle qu'une partie des règles de la norme : ce résultat n'est pas une certification.
- `REJETÉE` — « Avoir non conforme — corrections requises » : au moins une anomalie de
  structure ou de règle métier a été trouvée.
- `NON ÉVALUÉ` — « Contrôle non conclu — la conformité de l'avoir n'a pas été évaluée » :
  le profil ou la version n'ont pas permis de mener le contrôle. Ce n'est pas une
  non-conformité démontrée.

**Les vignettes.** « Profil » affiche `Avoir EN 16931` ; l'identifiant technique complet
figure sur la ligne placée juste dessous (et dans l'infobulle de la vignette). Un profil
non reconnu affiche `Non reconnu`, un profil non appliqué `Non pris en charge`.

**Le bloc « Portée du contrôle — couverture partielle ».** Il rappelle que le contrôle est
partiel et donne le décompte des règles appelées, applicables, évaluées, non évaluées et
en violation, avec la raison de chaque règle non évaluée.

**Le bandeau du parcours (en haut de page).** Pour un avoir, l'étape des règles indique
`Règles métier EN 16931 (30)` quand les règles ont été exécutées, `Règles métier (non
exécutées)` sinon. `Règles métier (19)` ne concerne que les factures AIFE.

**Chaque message.** Le titre de la carte est le nom du champ concerné (par exemple « Code
pays du vendeur »). « Description » dit ce qui ne va pas, « Action corrective » dit quoi
corriger. Les deux sont des phrases en français courant, sans code de règle ni chemin
XML. Les éléments techniques (référence de la règle, référence du champ, emplacement XML,
ligne, valeur reçue) sont dans les étiquettes de la carte.

**Les valeurs du document.** Une valeur du document est toujours affichée telle quelle,
comme du texte. Avec `06_cas_limites/cn_r14_affichage_texte_balise.xml`, le code de
catégorie doit apparaître en toutes lettres, chevrons compris
(`<strong>Exemple</strong> & "guillemets" 'apostrophe' é`), sans mot en gras.

**Le rapport JSON.** Il garde ses codes d'origine (`ACCEPTEE`, `250`, `UNSUPPORTED`…) :
seule la présentation est en français.

## Les 30 règles livrées

Chaque règle a au moins un fichier dans `02_erreurs_simples/` :

| Règle | Fichier |
|---|---|
| BR-02 | `cn_r14_br02_numero_vide.xml` |
| BR-04 | `cn_r14_br04_type_absent.xml` |
| BR-05 | `cn_r14_br05_devise_absente.xml` |
| BR-06 | `cn_r14_br06_nom_vendeur_absent.xml` |
| BR-07 | `cn_r14_br07_nom_acheteur_vide.xml` |
| BR-08 | `cn_r14_br08_adresse_vendeur_absente.xml` |
| BR-09 | `cn_r14_br09_pays_vendeur_absent.xml` |
| BR-10 | `cn_r14_br10_adresse_acheteur_absente.xml` |
| BR-12 | `cn_r14_br12_somme_lignes_absente.xml` |
| BR-13 | `cn_r14_br13_total_ht_absent.xml` |
| BR-14 | `cn_r14_br14_total_ttc_absent.xml` |
| BR-21 | `cn_r14_br21_identifiant_ligne_blanc.xml` |
| BR-22 | `cn_r14_br22_quantite_absente.xml` |
| BR-24 | `cn_r14_br24_montant_ligne_absent.xml` |
| BR-25 | `cn_r14_br25_nom_article_vide.xml` |
| BR-26 | `cn_r14_br26_prix_absent.xml` |
| BR-29 | `cn_r14_br29_periode_document_incoherente.xml` |
| BR-45 | `cn_r14_br45_base_imposable_absente.xml` |
| BR-47 | `cn_r14_br47_code_categorie_absent.xml` |
| BR-48 | `cn_r14_br48_taux_absent.xml` |
| BR-50 | `cn_r14_br50_compte_sans_identifiant.xml` |
| BR-53 | `cn_r14_br53_devise_tva_sans_total.xml` |
| BR-CO-13 | `cn_r14_brco13_total_ht_incoherent.xml` |
| BR-CO-15 | `cn_r14_brco15_total_ttc_incoherent.xml` |
| BR-S-09 | `cn_r14_brs09_montant_tva_incoherent.xml` |
| BR-E-01 | `cn_r14_bre01_article_exonere_sans_ventilation.xml` |
| BR-CL-16 | `cn_r14_brcl16_code_paiement_hors_liste.xml` |
| BR-CL-18 | `cn_r14_brcl18_categorie_article_hors_liste.xml` |
| UBL-SR-44 | `cn_r14_ublsr44_references_paiement_differentes.xml` |
| UBL-SR-47 | `cn_r14_ublsr47_codes_paiement_differents.xml` |

Un fichier peut déclencher une seconde règle qui dépend de la même donnée (par exemple un
total absent empêche aussi la vérification d'un calcul) : le catalogue l'indique.

## Les 10 règles interceptées avant les règles métier

Ces règles ne sont pas exécutées comme règles métier : le défaut qu'elles visent est
arrêté plus tôt, par la reconnaissance du profil ou par le contrôle de structure. Le
message affiché est donc celui de cette étape, jamais celui de la règle.

| Règle | Fichier frontière | Étape qui intercepte |
|---|---|---|
| BR-01 | `05_profils_versions/cn_marqueur_absent.xml` | Reconnaissance du profil |
| BR-03 | `04_xml_xsd/cn_frontiere_br03_date_emission_absente.xml` | Contrôle de structure |
| BR-15 | `04_xml_xsd/cn_frontiere_br15_montant_a_payer_absent.xml` | Contrôle de structure |
| BR-16 | `04_xml_xsd/cn_frontiere_br16_aucune_ligne.xml` | Contrôle de structure |
| BR-31 | `04_xml_xsd/cn_frontiere_br31_remise_document_sans_montant.xml` | Contrôle de structure |
| BR-36 | `04_xml_xsd/cn_frontiere_br36_charge_document_sans_montant.xml` | Contrôle de structure |
| BR-41 | `04_xml_xsd/cn_frontiere_br41_remise_ligne_sans_montant.xml` | Contrôle de structure |
| BR-46 | `04_xml_xsd/cn_frontiere_br46_ventilation_sans_montant_tva.xml` | Contrôle de structure |
| BR-49 | `04_xml_xsd/cn_frontiere_br49_moyen_paiement_sans_code.xml` | Contrôle de structure |
| BR-55 | `04_xml_xsd/cn_frontiere_br55_reference_facture_sans_identifiant.xml` | Contrôle de structure |

## Limites connues de l'affichage

- **Document XML illisible** (`04_xml_xsd/cn_xml_malforme.xml`) : un fichier illisible ne
  peut être reconnu ni comme facture ni comme avoir. Il suit le parcours historique des
  factures et le bandeau affiche « Facture non conforme — corrections requises ».
- **Messages de structure** : ils viennent du contrôle de structure historique et citent
  le nom des balises et leur chemin.
- **Nom du fichier de rapport** : le numéro du document y est repris après remplacement
  des caractères interdits dans un nom de fichier ; le rapport lui-même garde le numéro
  d'origine. Avec `06_cas_limites/cn_r14_numero_caracteres_speciaux.xml`, le contrôle
  aboutit, la vignette « Avoir ID » affiche le numéro tel quel et le rapport est enregistré
  dans le dossier habituel. Un incident technique du moteur, s'il survenait, afficherait
  « Contrôle interrompu » et `NON ÉVALUÉ`, sans trace technique.
- **Attendus du catalogue** : ils servent à détecter une dérive du validateur. Ils ne
  prouvent pas à eux seuls la conformité à la norme.
- **Empreintes** : la colonne `sha256_lf` est calculée sur le contenu avec des fins de
  ligne LF, forme sous laquelle Git conserve ces fichiers ; une copie de travail Windows
  peut les présenter avec des fins de ligne CRLF sans que le contenu change.

## Pour les profils suivants

Même convention : un dossier `tests/manual_validation/<IDENTIFIANT_DU_PROFIL>/` avec les six
sous-dossiers, `README_TEST_MANUEL.md`, `CATALOGUE.csv` (mêmes colonnes) et un test de
synchronisation.
