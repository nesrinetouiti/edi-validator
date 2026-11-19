# Fixtures de la facture Peppol BIS (UBL Invoice)

Profil : `PEPPOL_BIS_UBL_INVOICE` (Peppol BIS Billing 3.0.21, facture UBL 2.1). Fixtures **synthétiques**
(données fictives), utilisées par `tests/test_ubl_invoice_peppol.py` (support technique, R15-b),
`tests/test_peppol_invoice_rules.py` et `tests/test_peppol_invoice_messages.py` (règles, R16-b). Catalogue :
`CATALOGUE_FIXTURES_INVOICE_PEPPOL.csv` (mêmes colonnes que le catalogue de la facture EN 16931).

Depuis R16-b, un document reconnu, de structure correcte et de version acceptée reçoit la composition du
profil : les 38 règles EN 16931 de la facture (`EN16931_CORE_INVOICE`), puis quarante règles Peppol
(`PEPPOL_BIS_INVOICE` : dix au lot 1, sept au lot 2, neuf compléments syntaxiques au lot 3, cinq règles de listes
de codes au lot 4, neuf règles de listes de codes du noyau CEN au lot 5). Le résultat ne porte
que sur ces règles : la couverture est partielle, et le rapport le dit (`portee_validation`). À R15-b, aucune règle n'était exécutée (arrêt au niveau
`PARSED`).

Les 28 fichiers de R15-b sont dérivés de `tests/fixtures/invoice_en16931/inv_en16931_valide.xml` (et, pour le
cas multi-taux, de `inv_en16931_multi_taux_remises_devises.xml`) : la ligne `cbc:CustomizationID` est remplacée
par les deux éléments d'identification voulus, puis une seule modification est apportée selon le cas. Les 235
fichiers `pep_r16_*.xml` (règles : 34 au lot 1, 37 au lot 2, 44 au lot 3, 41 au lot 4, 79 au lot 5) sont dérivés de la facture de référence
`pep_valide_processus_01.xml`.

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
| Documents reconnus | `pep_valide_processus_*.xml`, `pep_donnees_multi_taux_remise_charge.xml` | les quatre identifiants de processus ; structure correcte, document lu ; depuis R16-b : les 38 + 31 règles s'exécutent, aucune violation |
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
comptabilisation) ; depuis le lot 2, R040, R041, R042 et R043 (remises et charges), R120, R121 et R130 (lignes) ;
depuis le lot 3, F001 (dates), R008 (éléments vides), R002 (notes), R100 et R101 (références de document d'une
ligne), ainsi que quatre règles du noyau CEN que Peppol applique (UBL-DT-01, UBL-SR-12, UBL-SR-18, UBL-SR-48) ;
depuis le lot 4, cinq règles de listes de codes (CL002, CL003, CL006, P0112, CL001) ;
depuis le lot 5, neuf règles de listes de codes du noyau CEN (BR-CL-01, 03, 04, 14, 16, 17, 18, 22 et 23).
R001 est arrêtée en amont par la reconnaissance du profil : un document reconnu a toujours un
`cbc:ProfileID`. **Les autres ne sont pas contrôlées** (CL007, CL008, P0100…). Les autres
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
| PEPPOL-EN16931-R003 | référence de l'acheteur ou référence de commande présente | `pep_r16_r003_reference_absente.xml` | `…_commande_seule.xml` (référence de commande seule), `…_reference_vide.xml` (un élément vide existe : R003 satisfaite ; depuis le lot 3, cet élément vide viole R008) |
| PEPPOL-EN16931-R010 | adresse électronique de l'acheteur présente | `pep_r16_r010_acheteur_sans_adresse.xml` | `…_adresse_vide.xml` (un élément vide existe : R010 satisfaite ; depuis le lot 3, cet élément vide viole R008), `…_acheteur_sans_partie.xml` (contexte absent : règle non applicable) |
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

## Fixtures des règles (R16-b, lot 2) : remises, charges et lignes

Mêmes principes. La fin de la facture de référence (remises et charges, total de TVA, totaux, lignes) est réécrite
selon le cas, et les totaux sont tenus cohérents pour que les règles EN 16931 restent satisfaites : seule la
règle visée est violée, sauf mention.

| Règle | Assertion officielle (résumé) | Fixtures en violation | Cas valides ou limites |
|---|---|---|---|
| PEPPOL-EN16931-R040 | montant d'une remise ou d'une charge = montant de base × pourcentage ÷ 100, à 0.02 près | `pep_r16_r040_montant_incoherent.xml`, `…_ecart_juste_au_dela.xml` (écart de 0.021), `…_charge_ligne_incoherente.xml` | `…_remise_document_coherente.xml`, `…_ecart_limite_admis.xml` (écart de 0.02 exactement : borne incluse), `…_ni_base_ni_pourcentage.xml` |
| PEPPOL-EN16931-R041 | pourcentage sans montant de base | `pep_r16_r041_pourcentage_sans_base.xml`, `…_remise_ligne_pourcentage_sans_base.xml` | — |
| PEPPOL-EN16931-R042 | montant de base sans pourcentage | `pep_r16_r042_base_sans_pourcentage.xml`, `…_capte_indicateur_non_controle.xml` | — |
| PEPPOL-EN16931-R043 | indicateur de remise ou de charge écrit `true` ou `false` | `pep_r16_r043_indicateur_1.xml`, `…_indicateur_0.xml` (valeurs admises par le schéma, pas par Peppol) | `…_indicateur_commentaire.xml` (deux nœuds texte : règle non évaluable) |
| PEPPOL-EN16931-R120 | montant net de ligne = quantité × (prix ÷ quantité de base) + charges − remises, à 0.02 près | `pep_r16_r120_montant_net_incoherent.xml`, `…_ecart_juste_au_dela.xml`, `…_quantite_absente.xml` (quantité comptée pour 1), `…_indicateur_1_non_compte.xml` (charge écrite `1`, non comptée) | `…_ecart_limite_admis.xml`, `…_prix_absent.xml` (prix compté pour 0), `…_quantite_de_base.xml`, `…_remise_et_charge_de_ligne.xml`, `…_arrondi_demi_centime.xml` (somme des remises arrondie au centime, demi vers le haut : R120 satisfaite ; depuis le lot 3, ses deux remises à trois décimales violent UBL-DT-01), `…_division_sans_ecriture_finie.xml`, `…_precision_de_division.xml` (règle non évaluable) |
| PEPPOL-EN16931-R121 | quantité de base du prix supérieure à zéro | `pep_r16_r121_quantite_de_base_nulle.xml`, `…_quantite_de_base_negative.xml` | `pep_r16_r120_quantite_de_base.xml` |
| PEPPOL-EN16931-R130 | unité de la quantité de base du prix = unité de la quantité facturée, au caractère près | `pep_r16_r130_unite_differente.xml`, `…_quantite_sans_unite.xml`, `…_unite_avec_espace.xml` | `…_base_sans_unite.xml` (sans attribut d'unité : hors du contexte de la règle) |

Trois règles de contexte successives visent les remises et les charges ; un élément n'est traité que par la
première qui lui correspond. Un pourcentage sans montant de base est capté par la règle de R041, un montant de
base sans pourcentage par celle de R042 : R040 et R043 ne sont alors **pas évaluées** pour cet élément
(`pep_r16_r042_capte_indicateur_non_controle.xml` : indicateur `0` non signalé ;
`pep_r16_r043_element_capte_non_evalue.xml` : deux éléments, un seul contrôlé par R043).

Contextes : ceux des remises et des charges sont des chemins à deux niveaux (élément de document, ou ligne enfant
direct de cet élément) — `pep_r16_r040_remise_de_prix_non_visee.xml` (remise d'un prix) et la remise de la ligne
imbriquée de `pep_r16_r120_ligne_imbriquee.xml` ne sont pas visées ; un élément `Invoice` placé dans une extension
l'est, comme au lot 1 (`pep_r16_r040_document_dans_extension.xml`). Ceux des lignes et de la quantité de base sont
relatifs : `pep_r16_r120_ligne_imbriquee.xml`, `pep_r16_r120_ligne_dans_extension.xml` et
`pep_r16_r120_ligne_avoir_dans_extension.xml` (la quantité lue est toujours la quantité facturée).

Division : lorsque le prix divisé par la quantité de base ne tombe pas juste, le nombre de décimales conservées
dépend du processeur XPath. La règle R120 ne conclut que si la réponse est la même quel que soit ce nombre ; à la
limite exacte de la marge (`pep_r16_r120_precision_de_division.xml`), elle est publiée non évaluable.

Plusieurs erreurs du lot : `pep_r16_lot2_multi_erreurs.xml` (les sept règles, dans l'ordre de la composition).

## Fixtures des règles (R16-b, lot 3) : compléments syntaxiques

Neuf compléments syntaxiques, comptés à part des couvertures métier : cinq règles du fichier de validation Peppol
(F001, R008, R002, R100, R101) et quatre règles du noyau CEN que Peppol applique (UBL-DT-01, UBL-SR-12, UBL-SR-18,
UBL-SR-48 ; source : `EN16931-UBL-validation-preprocessed.sch`, artefacts CEN 1.3.16, lue et jamais exécutée). Un
complément n'est livré que s'il contrôle ce que le schéma UBL 2.1 ne garantit pas : chaque fixture en violation
passe le contrôle de structure. Aucune des neuf règles n'est interceptée par le schéma.

| Règle | Assertion officielle (résumé) | Fixtures en violation | Cas valides ou limites |
|---|---|---|---|
| PEPPOL-EN16931-F001 | une date est écrite en dix caractères, AAAA-MM-JJ | `pep_r16_f001_date_fuseau_z.xml`, `…_date_fuseau_decalage.xml` (fuseau horaire admis par le schéma), `…_date_espaces.xml`, `…_date_espace_insecable.xml` (les espaces comptent), `…_annee_negative.xml`, `…_annee_cinq_chiffres.xml`, `…_periodes_et_livraison.xml` (quatre dates, où qu'elles soient), `…_date_hors_libelle.xml` | `…_dates_valides_partout.xml`, `…_commentaire_en_fin.xml` (un seul nœud texte de dix caractères), `…_commentaire_dans_date.xml` (deux nœuds texte : règle non évaluable) |
| PEPPOL-EN16931-R008 | aucun élément sans enfant élément et sans contenu | `pep_r16_r008_note_vide.xml`, `…_element_vide_avec_attribut.xml` (les attributs ne sont pas lus), `…_element_espaces.xml` (espaces et retours à la ligne seulement), `…_commentaire_seul.xml`, `…_agregats_vides.xml`, `…_elements_de_ligne_vides.xml`, `…_element_dans_extension.xml` (tout espace de noms) | `…_espace_insecable.xml` (une espace insécable n'est pas un espace XML : l'élément a un contenu) |
| PEPPOL-EN16931-R002 | une seule note de niveau document, sauf si le vendeur et l'acheteur sont tous deux établis en Allemagne | `pep_r16_r002_deux_notes.xml`, `…_vendeur_seul_allemand.xml` | `…_deux_notes_parties_allemandes.xml`, `…_pays_ecrit_en_minuscules.xml` (casse et espaces du code de pays indifférents), `…_aucune_note.xml` (les notes d'une ligne ne sont pas visées) |
| PEPPOL-EN16931-R100 | au plus une référence de document par ligne | `pep_r16_r100_deux_references.xml`, `pep_r16_r101_deux_references_autres_types.xml` | `pep_r16_r100_reference_objet_facture.xml` |
| PEPPOL-EN16931-R101 | la référence de document d'une ligne désigne l'objet facturé (code de type `130`, au caractère près) | `pep_r16_r101_reference_autre_type.xml`, `…_reference_sans_type.xml`, `…_type_avec_espace.xml`, `…_deux_references_autres_types.xml` | `pep_r16_r100_reference_objet_facture.xml`, `pep_r16_r100_deux_references.xml` (une référence de type 130 suffit) |
| UBL-DT-01 | au plus deux caractères après le point, dans la valeur d'un montant telle qu'écrite | `pep_r16_dt01_trois_decimales.xml`, `…_espace_apres_montant.xml` (une espace après la valeur compte), `…_commentaire_dans_montant.xml` (la valeur entière est lue), `…_montant_hors_liste.xml` (tout élément dont le nom se termine par `Amount`) | `…_zero_decimale.xml`, `…_prix_et_remise_de_prix_non_vises.xml` (prix unitaire et remise de prix : hors du contexte) |
| UBL-SR-12 | au plus un identifiant de TVA du vendeur | `pep_r16_sr12_deux_identifiants_tva_vendeur.xml` | `…_second_regime_non_tva.xml`, `…_regime_avec_espace.xml` (régime `VAT` précédé d'une espace : non compté) |
| UBL-SR-18 | au plus un identifiant de TVA de l'acheteur | `pep_r16_sr18_deux_identifiants_tva_acheteur.xml` | `pep_r16_sr12_deux_identifiants_tva_vendeur.xml` (l'acheteur n'en a qu'un) |
| UBL-SR-48 | une catégorie de TVA, et une seule, pour l'article de chaque ligne | `pep_r16_sr48_ligne_sans_categorie.xml`, `…_ligne_deux_categories.xml`, `…_seule_ligne_sans_categorie.xml` (la ventilation de TVA reste en outre sans origine : BR-S-01 et BR-S-08) | toute autre fixture |

Ce que le schéma arrête avant ces règles n'est pas une fixture du lot (toutes sont conformes au schéma) : une date
impossible (30 février), une date dans un autre format ou avec une heure, un montant vide ou en notation
scientifique. Ces cas sont vérifiés par les tests sur des variantes temporaires de la facture de référence.

Plusieurs erreurs du lot : `pep_r16_lot3_multi_erreurs.xml` (les neuf règles, dans l'ordre de la composition).

### Fixtures des lots 1 et 2 dont le rapport change au lot 3

Sept fixtures des lots 1 et 2 portaient déjà, volontairement, un élément vide ou un montant à trois décimales. Leur
contenu XML n'est pas modifié ; elles reçoivent en plus, à la fin de leur rapport, la violation de la règle du lot 3
qui vise ce contenu. Trois d'entre elles étaient des cas limites sans violation : elles restent le cas limite de
leur règle (toujours satisfaite), mais ne sont plus « sans violation ».

| Fixture | Règles violées avant le lot 3 | Règles violées depuis le lot 3 |
|---|---|---|
| `pep_r16_r003_reference_vide.xml` | aucune | R008 |
| `pep_r16_r010_adresse_vide.xml` | aucune | R008 |
| `pep_r16_r120_arrondi_demi_centime.xml` | aucune | UBL-DT-01 (deux fois) |
| `pep_r16_r003_document_dans_extension.xml` | R003, R053 | R003, R053, R008 (deux fois) |
| `pep_r16_r010_acheteur_sans_partie.xml` | BR-07, BR-10 | BR-07, BR-10, R008 |
| `pep_r16_r005_devises_vides.xml` | BR-05, BR-CO-15, R051 (neuf fois), R054, R055, R005 | les mêmes, puis R008 (deux fois) |
| `pep_r16_r040_document_dans_extension.xml` | R041, R042 | R041, R042, R008 (deux fois) |

## Fixtures des règles (R16-b, lot 4) : listes de codes

Cinq règles du fichier de validation Peppol, à la suite des précédentes. **Aucune liste de codes n'est recopiée
depuis l'artefact Peppol** (sa licence de redistribution n'est pas établie) : chacune des quatre règles de liste
livrées lit, dans le code, la liste d'une assertion des artefacts CEN EN 16931 1.3.16 (licence EUPL 1.2) dont
l'ensemble de codes est exactement celui de la variable Peppol — égalité prouvée par les tests (empreinte de
l'ensemble ; relecture du fichier CEN et du fichier Peppol lorsqu'ils sont présents sur le poste). Les codes
écrits dans les fixtures sont des codes isolés, choisis à la main.

| Règle | Assertion officielle (résumé) | Liste exécutée (source CEN) | Fixtures en violation | Cas valides ou limites |
|---|---|---|---|---|
| PEPPOL-EN16931-CL002 | le code de motif d'une remise (indicateur écrit `false`) appartient à la liste des motifs de remise | liste de BR-CL-19 (UNCL 5189) | `pep_r16_cl002_code_hors_liste.xml`, `…_espace_insecable.xml` (ce n'est pas un espace XML), `…_remise_de_ligne.xml`, `…_remise_de_prix.xml`, `…_remise_dans_conditions_de_livraison.xml`, `…_code_dans_extension.xml`, `…_indicateur_commentaire_vise.xml` | `…_code_valide.xml`, `…_espaces_xml_autour.xml`, `…_commentaire_dans_code.xml` (deux nœuds texte : règle non évaluable), `…_indicateur_0_non_vise.xml` et `…_indicateur_espaces_non_vise.xml` (indicateur qui n'est pas exactement `false` : code hors du contexte) |
| PEPPOL-EN16931-CL003 | le code de motif d'une charge (indicateur écrit `true`) appartient à la liste des motifs de charge | liste de BR-CL-20 (UNCL 7161) | `pep_r16_cl003_code_hors_liste.xml`, `…_casse_differente.xml`, `…_charge_de_ligne.xml` | `…_code_valide.xml`, `…_indicateur_1_non_vise.xml` |
| PEPPOL-EN16931-CL006 | le code de description d'une période de facturation appartient à la liste des codes de date d'exigibilité de la TVA | liste de BR-CL-06 (UNCL 2005) | `pep_r16_cl006_code_hors_liste.xml`, `…_espace_insecable.xml`, `…_code_vide.xml` (avec R008), `…_periode_de_ligne.xml`, `…_deux_codes.xml` | `…_code_valide.xml`, `…_espaces_xml_autour.xml`, `…_commentaire_dans_code.xml` (règle non évaluable), `…_code_hors_periode_de_facturation.xml` (autre période : hors du contexte) |
| PEPPOL-EN16931-P0112 | les codes de type 326 et 384 ne sont admis que si le vendeur et l'acheteur sont tous deux établis en Allemagne | aucune (les deux codes sont écrits dans l'assertion) | `pep_r16_p0112_type_326_parties_francaises.xml`, `…_type_384_parties_francaises.xml`, `…_type_384_vendeur_seul_allemand.xml`, `…_type_326_espaces.xml`, `…_type_dans_extension.xml` | `…_type_326_parties_allemandes.xml`, `…_type_384_parties_allemandes.xml` (casse et espaces du code de pays indifférents), `…_type_326_espace_insecable.xml` (la valeur n'est ni 326 ni 384) |
| PEPPOL-EN16931-CL001 | le type de fichier d'une pièce jointe (attribut `mimeCode`, comparé tel quel) appartient à la liste des types admis | liste de BR-CL-24 | `pep_r16_cl001_type_hors_liste.xml`, `…_casse_differente.xml`, `…_espace_apres_le_type.xml`, `…_type_vide.xml`, `…_piece_d_un_contrat.xml` | `…_type_valide.xml` |

Contextes relatifs : le code de motif est visé où que soit la remise ou la charge — niveau document, ligne, prix
(`pep_r16_cl002_remise_de_prix.xml`, que R040 à R043 ne visent pas), conditions de livraison, extension — pourvu
que son parent soit un `cac:AllowanceCharge` (`pep_r16_cl002_code_dans_extension.xml` : un code placé hors de toute
remise n'est pas visé). De même, le code de description n'est visé que dans un `cac:InvoicePeriod`
(`pep_r16_cl006_code_hors_periode_de_facturation.xml`).

Le prédicat du contexte de CL002 et de CL003 compare l'indicateur à une chaîne, sans normalisation : écrit `0`,
`1` ou entouré d'espaces, l'indicateur ne désigne ni une remise ni une charge pour ces deux règles, et le code de
motif n'est alors contrôlé par aucune des deux (R043 signale l'indicateur `0` ou `1`).

Un code de motif vide placé dans une remise n'avait pas de fixture au lot 4 (R008 le signalait par le nom de ses
balises, que le critère de lisibilité des messages des fixtures n'admet pas). Depuis le lot 5, R008 le nomme par
son libellé métier, et le cas a sa fixture : `pep_r16_lot5_code_de_motif_vide.xml` (voir la section du lot 5).

Plusieurs erreurs du lot : `pep_r16_lot4_multi_erreurs.xml` (les cinq règles, dans l'ordre de la composition).
Aucune fixture des lots précédents ne reçoit de violation nouvelle au lot 4.

Règles de listes de codes retenues **sans livraison** : PEPPOL-EN16931-CL007 (devise des montants), CL008 (schéma
d'adresse électronique) et P0100 (code de type de facture). Leur liste n'existe que dans l'artefact Peppol ; elles
restent non implémentées, sans fixture, en attente d'une décision.

## Fixtures des règles (R16-b, lot 5) : listes de codes du noyau CEN

Neuf règles du noyau CEN que Peppol applique, à la suite des précédentes : BR-CL-01, BR-CL-03, BR-CL-04, BR-CL-14,
BR-CL-16, BR-CL-17, BR-CL-18, BR-CL-22 et BR-CL-23 (source : `EN16931-UBL-validation-preprocessed.sch`, artefacts
CEN 1.3.16, licence EUPL 1.2, pattern « Codesmodel » ; lue, jamais exécutée). Elles ne figurent pas dans la
composition `EN16931_CORE_INVOICE` : elles sont livrées pour le seul profil Peppol. Chaque liste est celle de son
assertion CEN (figée par son nombre de codes et son empreinte ; relue dans le fichier CEN lorsqu'il est présent) ;
celles de BR-CL-16 et de BR-CL-18 sont les listes déjà déclarées pour l'avoir. **Rien ne vient de l'artefact
Peppol.** Les codes écrits dans les fixtures sont des codes isolés, choisis à la main.

Le test est le même pour les neuf règles : espaces XML normalisés ; un code qui contient encore un espace est
refusé ; casse stricte (sauf BR-CL-22, qui compare le code mis en majuscules) ; une espace insécable n'est pas un
espace XML ; une valeur vide est hors liste. Il lit la valeur entière de l'élément : un commentaire placé dans le
code ne le coupe pas (aucun cas « non évaluable » dans ce lot).

| Règle | Donnée contrôlée (contexte) | Liste | Fixtures en violation | Cas valides ou limites |
|---|---|---|---|---|
| BR-CL-01 | chaque `cbc:InvoiceTypeCode` | types de facture, UNCL 1001 (50 codes) | `pep_r16_brcl01_code_hors_liste.xml`, `…_code_avec_espace.xml`, `…_espace_insecable.xml`, `…_code_d_avoir.xml` (381 : type d'avoir), `…_code_vide.xml` (avec BR-04 et R008), `…_type_dans_extension.xml` | `…_code_valide.xml`, `…_espaces_xml_autour.xml`, `…_commentaire_dans_code.xml` |
| BR-CL-03 | l'attribut `currencyID` de chaque montant (treize noms) | devises, ISO 4217 (178 codes) | `pep_r16_brcl03_devise_hors_liste.xml`, `…_casse_differente.xml`, `…_code_avec_espace.xml`, `…_espace_insecable.xml`, `…_prix_de_ligne.xml` (toutes avec R051), `…_total_de_comptabilisation.xml` (montant que R051 ne vise pas) | `…_espaces_xml_autour.xml` (BR-CL-03 satisfaite ; R051 violée) |
| BR-CL-04 | chaque `cbc:DocumentCurrencyCode` | devises, ISO 4217 (178 codes) | `pep_r16_brcl04_devise_hors_liste_partout.xml`, `…_casse_differente_partout.xml` (avec BR-CL-03 pour chacun des neuf montants), `…_extension_code_hors_liste.xml`, `…_extension_code_avec_espace.xml`, `…_extension_espace_insecable.xml` | `…_extension_espaces_xml_autour.xml` |
| BR-CL-14 | chaque `cac:Country/cbc:IdentificationCode` | pays, ISO 3166-1 (251 codes) | `pep_r16_brcl14_code_hors_liste.xml`, `…_casse_differente.xml`, `…_code_avec_espace.xml`, `…_espace_insecable.xml`, `…_adresse_de_livraison.xml`, `…_autres_adresses.xml` (deux violations), `…_code_vide.xml` (avec BR-09 et R008) | `…_code_valide.xml`, `…_espaces_xml_autour.xml`, `…_pays_d_origine_non_vise.xml` (`cac:OriginCountry` : hors du contexte) |
| BR-CL-16 | chaque `cac:PaymentMeans/cbc:PaymentMeansCode` | moyens de paiement, UNCL 4461 (84 codes ; liste de l'avoir) | `pep_r16_brcl16_code_hors_liste.xml`, `…_casse_differente.xml`, `…_code_avec_espace.xml`, `…_espace_insecable.xml`, `…_deux_moyens_un_seul_fautif.xml`, `…_moyen_dans_une_remise.xml`, `…_code_vide.xml` (avec R008) | `…_code_valide.xml`, `…_espaces_xml_autour.xml` |
| BR-CL-17 | chaque `cac:TaxCategory/cbc:ID` (ventilation de TVA, remise, charge) | catégories de TVA, UNCL 5305 (10 codes) | `pep_r16_brcl17_code_hors_liste.xml`, `…_casse_differente.xml`, `…_code_avec_espace.xml`, `…_espace_insecable.xml` (toutes avec BR-S-01), `…_remise_document.xml` (avec BR-S-08), `…_remise_de_ligne.xml`, `…_code_vide.xml` (avec BR-S-01 et R008), `pep_r16_brcl17_brcl18_code_hors_liste_partout.xml` | `…_espaces_xml_autour.xml` |
| BR-CL-18 | chaque `cac:ClassifiedTaxCategory/cbc:ID` (article d'une ligne) | catégories de TVA, UNCL 5305 (10 codes ; liste de l'avoir) | `pep_r16_brcl18_code_hors_liste.xml`, `…_casse_differente.xml`, `…_code_avec_espace.xml`, `…_espace_insecable.xml` (toutes avec BR-S-01 et BR-S-08), `…_deux_lignes_une_fautive.xml` (avec BR-S-08), `…_ligne_dans_extension.xml`, `…_code_vide.xml` (avec BR-S-01, BR-S-08 et R008) | `…_espaces_xml_autour.xml` |
| BR-CL-22 | chaque `cbc:TaxExemptionReasonCode` | motifs d'exonération, VATEX (88 codes) | `pep_r16_brcl22_code_hors_liste.xml`, `…_code_avec_espace.xml`, `…_espace_insecable.xml`, `…_code_de_l_article.xml`, `…_code_vide.xml` (avec R008), `…_code_dans_extension.xml` | `…_code_valide.xml`, `…_casse_indifferente.xml`, `…_espaces_xml_autour.xml`, `…_commentaire_dans_code.xml` |
| BR-CL-23 | l'attribut `unitCode` de chaque `cbc:InvoicedQuantity`, `cbc:BaseQuantity`, `cbc:CreditedQuantity` qui le porte | unités de mesure, UN/ECE Recommandations 20 et 21 (2 162 codes) | `pep_r16_brcl23_code_hors_liste.xml`, `…_casse_differente.xml`, `…_code_avec_espace.xml`, `…_espace_insecable.xml`, `…_quantite_de_base.xml` (avec R130), `…_unite_vide.xml`, `…_ligne_d_avoir_dans_extension.xml` | `…_code_valide.xml`, `…_espaces_xml_autour.xml` |

Recouvrements : une même donnée fautive peut déclencher plusieurs règles, dont les phrases diffèrent — R051 compare
la devise d'un montant à celle du document, BR-CL-03 la cherche dans la liste ; BR-04, BR-09 et R008 signalent un
code non renseigné ou un élément vide, la règle de liste un code hors liste ; BR-S-01 et BR-S-08 signalent la
ventilation de TVA restée sans article (ou l'inverse) lorsque le code fautif n'est plus « S ».

Limite déclarée : la seconde branche de BR-CL-01 (`cbc:CreditNoteTypeCode`, avec la liste des types d'avoir) n'est
pas livrée ; un tel élément ne peut figurer dans une facture qu'à l'intérieur d'une extension.

Code de motif vide dans une remise (complément du lot 4) : `pep_r16_lot5_code_de_motif_vide.xml` — R008 (« Le code
de motif d'une remise ou d'une charge appliquée à l'ensemble de la facture est présent mais vide. »), puis CL002.
R008 nomme désormais par leur libellé métier les éléments de code que le projet sait nommer sans ambiguïté (code de
motif d'une remise ou d'une charge de niveau document ou de ligne, code de moyen de paiement, code de catégorie de
TVA d'une ventilation ou de l'article d'une ligne, code de motif d'exonération d'une ventilation).

Plusieurs erreurs du lot : `pep_r16_lot5_multi_erreurs.xml` (les neuf règles, dans l'ordre de la composition ;
BR-CL-03 pour chacun des neuf montants).

Cinq fixtures des lots précédents, volontairement écrites avec un code vide ou un code écrit autrement que dans sa
liste, reçoivent une violation du lot 5 (leur XML n'est pas modifié) :

| Fixture | Avant le lot 5 | Depuis le lot 5 |
|---|---|---|
| `pep_r16_r051_devise_montant_vide.xml` | R051 | R051, BR-CL-03 |
| `pep_r16_r005_devises_vides.xml` | BR-05, BR-CO-15, R051 (neuf fois), R054, R055, R005, R008 (deux fois) | les mêmes, puis BR-CL-04 |
| `pep_r16_r002_pays_ecrit_en_minuscules.xml` | aucune | BR-CL-14 (pays du vendeur écrit `de`) |
| `pep_r16_p0112_type_384_parties_allemandes.xml` | aucune | BR-CL-14 (pays du vendeur écrit `de`) |
| `pep_r16_p0112_type_326_espace_insecable.xml` | aucune | BR-CL-01 (`326` suivi d'une espace insécable) |

Les exemples officiels suivis sous `data/real_cases/peppol/` (octets protégés, jamais copiés ici) servent
d'échantillons réels dans les mêmes tests.

## Frontières — règles interceptées avant les règles métier (R16-b, clôture)

La liste fermée du profil compte 65 règles. 58 sont exécutées : 18 par le ruleset `EN16931_CORE_INVOICE` et 40
par le ruleset `PEPPOL_BIS_INVOICE` (les 20 autres règles EN 16931 de la facture s'exécutent aussi, sans être des
lignes de cette liste). 3 règles de listes de codes sont retenues sans livraison (CL007, CL008, P0100). Les 4
autres ne sont jamais exécutées comme règles métier : le défaut qu'elles visent est arrêté plus tôt, par la
reconnaissance du profil ou par le contrôle de structure (schéma UBL 2.1 Invoice). Une règle interceptée n'est
jamais comptée comme évaluée, et son identifiant n'apparaît dans aucun message.

| Règle | Fichier | Modification de la facture de référence | Dans le schéma | Étape qui intercepte | Résultat |
|---|---|---|---|---|---|
| PEPPOL-EN16931-R001 | `pep_processus_absent.xml` (R15-b, réutilisé) | `cbc:ProfileID` retiré | facultatif | reconnaissance du profil | document reconnu comme facture d'aucun profil (`PROFILE_MARKERS_INSUFFICIENT`) ; ni structure, ni lecture métier, ni règle ; conformité non évaluée |
| BR-01 | `pep_marqueur_customization_absent.xml` (R15-b, réutilisé) | `cbc:CustomizationID` retiré | facultatif | reconnaissance du profil | même résultat |
| BR-03 | `pep_frontiere_br03_date_emission_absente.xml` | `cbc:IssueDate` retiré | obligatoire dans `Invoice` | contrôle de structure | document reconnu comme facture Peppol ; arrêt à la structure (`XSD_ONLY`), aucune lecture métier, aucune règle, `ruleset_used` vide |
| BR-15 | `pep_frontiere_br15_montant_a_payer_absent.xml` | `cbc:PayableAmount` retiré | obligatoire dans `cac:LegalMonetaryTotal` | contrôle de structure | même résultat |

Les deux fichiers `pep_frontiere_*.xml` sont dérivés de `pep_valide_processus_01.xml` par une seule modification ;
les deux fixtures de R15-b réutilisées en diffèrent, elles aussi, par une seule ligne. `pep_structure_une_erreur.xml`
(R15-b) porte la même modification que la frontière BR-15 : il reste la fixture de l'arrêt à la structure, la
frontière est celle de la règle.

Limite déclarée depuis le lot 1 : R001 est interceptée pour la racine du fichier, qui est le document reconnu. Un
élément `Invoice` placé dans une extension, autre contexte de la même règle officielle, n'est pas contrôlé par R001
(`pep_r16_r003_document_dans_extension.xml` : il n'a pas d'identifiant de processus, le document atteint les règles,
R001 n'est ni publiée ni comptée).

Ces fichiers sont repris dans la zone de validation manuelle (`tests/manual_validation/PEPPOL_BIS_UBL_INVOICE/`,
dossiers `04_xml_xsd/` et `05_profils_versions/`). Tests : `tests/test_ubl_invoice_peppol.py` (frontières et
répartition des 65 règles) et `tests/test_manual_validation_peppol_invoice.py`.
