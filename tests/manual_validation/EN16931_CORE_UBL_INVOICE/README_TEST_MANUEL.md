# Validation manuelle — facture EN 16931 (UBL Invoice)

Profil : `EN16931_CORE_UBL_INVOICE`. Ce dossier sert à vérifier à la main, dans
l'interface Streamlit, ce que le validateur affiche réellement pour une facture EN 16931.

Il ne remplace pas les tests automatisés. Le corpus automatisé reste dans
`tests/fixtures/invoice_en16931/` (193 fichiers, non déplacés, non renommés). Les 104 fichiers
présents ici en sont des **copies identiques**, choisies pour être parlantes ; le test
`tests/test_manual_validation_invoice.py` vérifie que chaque copie est identique à sa
source et que les résultats attendus du catalogue sont ceux que le moteur produit.

Tous les fichiers sont synthétiques : ils ne contiennent aucune donnée réelle.

## Contenu

| Dossier | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| `01_valides/` | 6 | Aucun message d'erreur, et la mention de contrôle partiel bien visible |
| `02_erreurs_simples/` | 38 | Une anomalie principale par fichier : un fichier pour chacune des 38 règles livrées |
| `03_multi_erreurs/` | 6 | Plusieurs anomalies dans une même facture (au moins trois règles) : un message par anomalie, sans doublon |
| `04_xml_xsd/` | 11 | Document illisible, erreurs de structure, et les huit fichiers « frontière » interceptés par le contrôle de structure |
| `05_profils_versions/` | 10 | Profil non reconnu, autre profil, identification du profil en double ou mal placée, version UBL refusée ou non contrôlée |
| `06_cas_limites/` | 33 | Arrondis et marges, élément présent mais vide, indicateur « 0 » ou « 1 », espace insécable, règle non évaluable, lignes imbriquées, occurrences répétées |

`CATALOGUE.csv` décrit chaque fichier : objectif, règles attendues en violation, bandeau
attendu, messages et recommandations visibles attendus (mot pour mot), règles non
évaluées, empreinte SHA-256 et fichier source.

## Lancer l'interface

Depuis la racine du projet, dans PowerShell :

```powershell
.\venv\Scripts\python.exe -m streamlit run a10_prototype.py
```

Streamlit indique dans la console l'adresse à ouvrir (http://localhost:8501/ par défaut).

## Tester un fichier

1. Dans la zone de dépôt, choisir un fichier de ce dossier (un seul à la fois).
2. **Cocher la case « Identifier automatiquement le profil de la facture ».** Elle apparaît
   une fois le fichier choisi et elle est décochée par défaut.
3. Cliquer sur **Lancer la validation**.
4. Comparer l'affichage avec la ligne du fichier dans `CATALOGUE.csv`.
5. Cliquer sur **Réinitialiser** avant de passer au fichier suivant. La case est alors de
   nouveau décochée : il faut la recocher pour chaque fichier.

**Si la case n'est pas cochée**, la facture est contrôlée selon AIFE BASE (parcours
historique), et non selon le profil EN 16931. Les attendus du catalogue ne s'appliquent
alors pas. On le reconnaît à trois signes : la vignette « Profil » affiche `BASE`, l'étape
des règles indique `Règles métier (19)` et le bloc « Portée du contrôle » est absent. Par
exemple, `01_valides/inv_en16931_valide.xml` est rejetée dans ce cas pour 12 erreurs de
structure, alors qu'elle ne présente aucune anomalie case cochée.

## Ce qu'il faut observer

Tout ce qui suit décrit l'affichage **case cochée**.

**Le bandeau de résultat.** Trois cas possibles :

- `AUCUNE ANOMALIE` — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle
  partiel : la conformité complète à EN 16931 n'est pas établie ». Le validateur ne
  contrôle qu'une partie des règles de la norme : ce résultat n'est pas une certification.
- `REJETÉE` — « Facture non conforme — corrections requises » : au moins une anomalie de
  structure ou de règle métier a été trouvée.
- `NON ÉVALUÉ` — « Contrôle non conclu — la conformité de la facture n'a pas été
  évaluée » : le document, son profil ou sa version n'ont pas permis de mener le contrôle.
  Ce n'est pas une non-conformité démontrée.

**Les vignettes.** « Profil » affiche `Facture EN 16931` ; une ligne « Profil appliqué :
Facture EN 16931 — identifiant technique : EN16931_CORE_UBL_INVOICE » donne l'identifiant
complet. Un profil non reconnu affiche `Non reconnu`, un profil reconnu mais non appliqué
(version UBL refusée ou non contrôlée) `Non pris en charge`. Quand le contrôle n'est pas
conclu, la vignette du décompte s'intitule « Nb messages » au lieu de « Nb erreurs ». La
vignette « Facture ID » affiche `Non déterminé` quand le numéro de la facture n'a pas pu
être lu (numéro vide, profil non reconnu).

**La mention de contrôle partiel.** Le bloc « Portée du contrôle — couverture partielle »
rappelle que le contrôle est partiel et donne le décompte des règles appelées,
applicables, évaluées, non évaluées et en violation. Pour la facture nominale : 38 règles
appelées, 33 évaluées, 5 non évaluées, 0 en violation. Sans erreur, le texte « Aucune
erreur détectée. » est suivi de la même mention, qui se termine par « La conformité
complète à EN 16931 n'a pas été établie. » Quand le profil est reconnu mais que les règles
ne sont pas exécutées (erreur de structure, version UBL refusée ou non contrôlée), le bloc
est affiché avec un décompte à zéro ; il est absent quand le profil n'est pas reconnu ou
que le document est illisible.

**Les règles non évaluées.** Le même bloc liste chaque règle non évaluée avec sa raison.
Dans une facture sans remise, sans charge et sans virement, cinq règles n'ont rien à
contrôler (BR-32, BR-33, BR-37, BR-38, BR-50 : « l'élément concerné par la règle est absent
du document »). Avec `06_cas_limites/inv_r16_br06_deux_noms_legaux.xml`, BR-06 s'y ajoute :
« plusieurs valeurs sont déclarées : la règle officielle ne peut pas être évaluée sans
ambiguïté ». Une règle non évaluée n'est jamais comptée comme satisfaite.

**L'étape des règles dans le parcours.** Le parcours affiché indique `Règles métier
EN 16931 (38)` quand les règles ont été exécutées, `Règles métier (non exécutées)` sinon.
`Règles métier (19)` signale le parcours AIFE : la case n'était pas cochée.

**Chaque message.** Pour une règle métier, le titre de la carte est le nom du champ
concerné (par exemple « Numéro de la facture »). « Description » dit ce qui ne va pas,
« Action corrective » dit quoi corriger : ce sont les textes des colonnes
`messages_visibles_attendus` et `recommandations_visibles_attendues` du catalogue. Les
éléments techniques (référence de la règle, référence du champ, emplacement XML, ligne)
sont dans les étiquettes de la carte. Pour une erreur de structure, le titre est
« Structure du document ».

**Le rapport JSON.** Il garde ses codes d'origine (`ACCEPTEE`, `250`, `NOT_EVALUATED`…) :
seule la présentation est en français. La colonne `statuts_attendus` du catalogue reprend
ces codes.

## Les 38 règles livrées

Chaque règle a un fichier dans `02_erreurs_simples/` :

| Règle | Fichier |
|---|---|
| BR-02 | `inv_r16_br02_numero_vide.xml` |
| BR-04 | `inv_r16_br04_type_absent.xml` |
| BR-05 | `inv_r16_br05_devise_absente.xml` |
| BR-06 | `inv_r16_br06_nom_vendeur_absent.xml` |
| BR-07 | `inv_r16_br07_nom_acheteur_vide.xml` |
| BR-08 | `inv_r16_br08_adresse_vendeur_absente.xml` |
| BR-09 | `inv_r16_br09_pays_vendeur_absent.xml` |
| BR-10 | `inv_r16_br10_adresse_acheteur_absente.xml` |
| BR-11 | `inv_r16_br11_pays_acheteur_absent.xml` |
| BR-12 | `inv_r16_br12_somme_lignes_absente.xml` |
| BR-13 | `inv_r16_br13_total_ht_absent.xml` |
| BR-14 | `inv_r16_br14_total_ttc_absent.xml` |
| BR-CO-10 | `inv_r16_brco10_arrondi_refuse.xml` |
| BR-CO-13 | `inv_r16_brco11_total_exact_remise_non_deduite.xml` |
| BR-CO-15 | `inv_r16_brco15_aucun_total_tva_dans_la_devise.xml` |
| BR-CO-16 | `inv_r16_brco16_montant_a_payer_incoherent.xml` |
| BR-45 | `inv_r16_br45_base_imposable_absente.xml` |
| BR-47 | `inv_r16_br47_code_categorie_absent.xml` |
| BR-48 | `inv_r16_br48_taux_absent.xml` |
| BR-CO-18 | `inv_r16_brco18_ventilation_absente_article_exonere.xml` |
| BR-CO-14 | `inv_r16_brco14_total_tva_incoherent.xml` |
| BR-CO-17 | `inv_r16_brco17_taux_nul_montant_non_nul.xml` |
| BR-S-01 | `inv_r16_brs01_categorie_absente_de_la_ventilation.xml` |
| BR-S-02 | `inv_r16_brs02_identifiant_tva_vendeur_absent.xml` |
| BR-S-08 | `inv_r16_brs08_base_incoherente.xml` |
| BR-S-09 | `inv_r16_brs09_taux_arrondi_a_zero.xml` |
| BR-21 | `inv_r16_br21_identifiant_ligne_vide.xml` |
| BR-22 | `inv_r16_br22_quantite_absente.xml` |
| BR-23 | `inv_r16_br23_unite_absente.xml` |
| BR-25 | `inv_r16_br25_nom_article_absent.xml` |
| BR-26 | `inv_r16_br26_prix_absent.xml` |
| BR-CO-11 | `inv_r16_brco11_total_remises_incoherent.xml` |
| BR-CO-12 | `inv_r16_brco12_total_charges_incoherent.xml` |
| BR-32 | `inv_r16_br32_categorie_tva_absente.xml` |
| BR-33 | `inv_r16_br33_motif_absent.xml` |
| BR-37 | `inv_r16_br37_categorie_tva_absente.xml` |
| BR-38 | `inv_r16_br38_motif_absent.xml` |
| BR-50 | `inv_r16_br50_compte_sans_identifiant.xml` |

Trente-quatre de ces fichiers ne déclenchent que leur règle. Quatre en déclenchent d'autres,
parce que la donnée manquante est lue par plusieurs règles :

- `inv_r16_br12_somme_lignes_absente.xml` : BR-12, puis BR-CO-10 et BR-CO-13, qui ne
  peuvent plus vérifier leur calcul sans la somme des lignes ;
- `inv_r16_br13_total_ht_absent.xml` : BR-13, puis BR-CO-13 et BR-CO-15, pour la même
  raison avec le total hors TVA ;
- `inv_r16_br14_total_ttc_absent.xml` : BR-14, puis BR-CO-15 et BR-CO-16, pour la même
  raison avec le total TTC ;
- `inv_r16_br22_quantite_absente.xml` : BR-22, puis BR-23, l'unité de mesure étant portée
  par la quantité.

## Les 9 règles interceptées avant les règles métier

Ces règles ne sont pas exécutées comme règles métier : le défaut qu'elles visent est
arrêté plus tôt, par la reconnaissance du profil ou par le contrôle de structure. Le
message affiché est donc celui de cette étape, jamais celui de la règle, et la règle
n'est pas comptée comme évaluée.

| Règle | Fichier frontière | Étape qui intercepte |
|---|---|---|
| BR-01 | `05_profils_versions/inv_marqueur_absent.xml` | Reconnaissance du profil |
| BR-03 | `04_xml_xsd/inv_frontiere_br03_date_emission_absente.xml` | Contrôle de structure |
| BR-15 | `04_xml_xsd/inv_frontiere_br15_montant_a_payer_absent.xml` | Contrôle de structure |
| BR-16 | `04_xml_xsd/inv_frontiere_br16_aucune_ligne.xml` | Contrôle de structure |
| BR-24 | `04_xml_xsd/inv_frontiere_br24_ligne_sans_montant_net.xml` | Contrôle de structure |
| BR-31 | `04_xml_xsd/inv_frontiere_br31_remise_document_sans_montant.xml` | Contrôle de structure |
| BR-36 | `04_xml_xsd/inv_frontiere_br36_charge_document_sans_montant.xml` | Contrôle de structure |
| BR-46 | `04_xml_xsd/inv_frontiere_br46_ventilation_sans_montant_tva.xml` | Contrôle de structure |
| BR-49 | `04_xml_xsd/inv_frontiere_br49_moyen_paiement_sans_code.xml` | Contrôle de structure |

## Limites connues

- **Contrôle partiel** : 38 règles sont livrées, pour 19 couvertures métier. Un résultat
  `AUCUNE ANOMALIE` vaut pour ces règles seulement ; il n'établit aucune certification
  EN 16931.
- **Case à cocher** : sans elle, une facture est toujours contrôlée selon AIFE BASE, même
  si elle indique le profil EN 16931. Les factures AIFE du projet (`data/`) indiquent ce
  même profil : case cochée, elles sont contrôlées comme des factures EN 16931.
- **Document XML illisible** (`04_xml_xsd/inv_xml_malforme.xml`) : le bandeau affiche
  `NON ÉVALUÉ` et la vignette « Profil » `Non reconnu`. Le titre de la carte est « Document
  XML illisible » ; le code du rejet (`IRR_XML_MALFORMED`) figure dans la référence technique.
- **Messages de structure** : ils viennent du contrôle de structure et citent le nom des
  balises et leur chemin.
- **Attendus du catalogue** : ils servent à détecter une dérive du validateur. Ils ne
  prouvent pas à eux seuls la conformité à la norme.
- **Empreintes** : la colonne `sha256_lf` est calculée sur le contenu avec des fins de
  ligne LF, forme sous laquelle Git conserve ces fichiers ; une copie de travail Windows
  peut les présenter avec des fins de ligne CRLF sans que le contenu change.
