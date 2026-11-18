# Fixtures de la facture EN 16931 (UBL Invoice)

Profil : `EN16931_CORE_UBL_INVOICE`. Fixtures **synthétiques** (données fictives), utilisées par
`tests/test_ubl_invoice_en16931.py` (support technique, R15), `tests/test_invoice_rules.py` et
`tests/test_invoice_messages.py` (règles métier, R16-a). Catalogue : `CATALOGUE_FIXTURES_INVOICE_EN16931.csv`
(la colonne `regles_violees` donne, pour chaque fixture, les règles en violation attendues).

Les 22 fichiers `inv_*.xml` de R15 sont la transposition des fixtures techniques de l'avoir
(`tests/fixtures/creditnote/cn_*.xml`, R13) : mêmes scénarios de reconnaissance du profil, de
déclaration de version et de structure, avec les éléments propres à la facture (racine `Invoice`,
`InvoiceTypeCode`, `InvoiceLine`, `InvoicedQuantity`, `DueDate`).

| Famille | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| Documents valides | `inv_en16931_valide*.xml`, `inv_en16931_multi_taux_remises_devises.xml` | profil reconnu, structure correcte, document lu ; depuis R16-a les règles livrées sont exécutées et ne signalent aucune violation (à l'étape R15, aucune règle n'était exécutée) |
| Déclaration de version | `inv_en16931_ubl_*.xml` | version absente ou « 2.1 » acceptée ; « 2.0 » : structure contrôlée, règles non exécutées ; toute autre déclaration : refus avant tout contrôle |
| Identification du profil | `inv_marqueur_*.xml` | la valeur doit être exacte, enfant direct de la racine, sans normalisation ; une valeur Peppol appartient à un autre profil |
| Structure | `inv_en16931_erreur*_xsd_*.xml` | arrêt au contrôle de structure, aucune lecture métier |
| Document illisible | `inv_xml_malforme.xml` | rejet à l'entrée |
| Règles métier, lot 1 (R16-a) | `inv_r16_br02_*.xml` à `inv_r16_br11_*.xml`, `inv_r16_lot1_*.xml` | voir ci-dessous |
| Règles métier, lot 2 (R16-a) | `inv_r16_br12_*.xml` à `inv_r16_br14_*.xml`, `inv_r16_brco10_*.xml`, `inv_r16_brco13_*.xml`, `inv_r16_brco15_*.xml`, `inv_r16_brco16_*.xml`, `inv_r16_lot2_*.xml` | voir ci-dessous |
| Règles métier, lot 3 (R16-a) | `inv_r16_br45_*.xml` à `inv_r16_br48_*.xml`, `inv_r16_brco14_*.xml`, `inv_r16_brco17_*.xml`, `inv_r16_brco18_*.xml`, `inv_r16_brs*.xml`, `inv_r16_lot3_*.xml` | voir ci-dessous |
| Règles métier, lot 4 (R16-a) | `inv_r16_br21_*.xml` à `inv_r16_br26_*.xml`, `inv_r16_brco11_*.xml`, `inv_r16_brco12_*.xml`, `inv_r16_lot4_*.xml` | voir ci-dessous |

## Règles métier — lot 1 (R16-a)

Les 15 fichiers du lot 1 sont dérivés de `inv_en16931_valide.xml` par une seule modification
(sauf la fixture à erreurs multiples). Tous restent conformes au schéma UBL 2.1 Invoice : le
contrôle atteint donc les règles métier. Règles du lot : BR-02, BR-04, BR-05, BR-06, BR-07, BR-08,
BR-09, BR-10 et BR-11.

| Fichier | Modification | Résultat attendu |
|---|---|---|
| `inv_r16_br02_numero_vide.xml` | numéro de la facture vide | BR-02 |
| `inv_r16_br02_numero_espaces_xml.xml` | numéro composé des quatre espaces XML | BR-02 |
| `inv_r16_br02_numero_espace_insecable.xml` | numéro composé d'un espace insécable | aucune violation (un espace insécable est une valeur) |
| `inv_r16_br04_type_absent.xml` | code de type absent | BR-04 |
| `inv_r16_br05_devise_absente.xml` | devise du document absente | BR-05 |
| `inv_r16_br06_nom_vendeur_absent.xml` | entité légale du vendeur absente | BR-06 |
| `inv_r16_br06_deux_entites_un_seul_nom.xml` | deux entités légales du vendeur, un seul nom | aucune violation (BR-06 évaluée et satisfaite) |
| `inv_r16_br06_deux_noms_legaux.xml` | deux noms légaux du vendeur | aucune violation : BR-06 non évaluable, signalée dans `portee_validation` |
| `inv_r16_br07_nom_acheteur_vide.xml` | nom légal de l'acheteur vide | BR-07 |
| `inv_r16_br08_adresse_vendeur_absente.xml` | adresse du vendeur absente | BR-08 (BR-09 non applicable) |
| `inv_r16_br09_pays_vendeur_absent.xml` | adresse du vendeur sans pays | BR-09 |
| `inv_r16_br10_adresse_acheteur_absente.xml` | adresse de l'acheteur absente | BR-10 (BR-11 non applicable) |
| `inv_r16_br11_pays_acheteur_absent.xml` | adresse de l'acheteur sans pays | BR-11 |
| `inv_r16_br11_code_pays_espaces.xml` | code pays de l'acheteur composé d'espaces | BR-11 |
| `inv_r16_lot1_erreurs_multiples.xml` | type et devise absents, nom de l'acheteur vide, adresse du vendeur absente, adresse de l'acheteur sans pays | BR-04, BR-05, BR-07, BR-08, BR-11 |

À la différence de l'avoir (où BR-11 n'est pas livrée), une adresse de l'acheteur sans pays est une
violation pour la facture.

## Règles métier — lot 2 (R16-a)

Règles du lot : BR-12, BR-13, BR-14 (présence des totaux), BR-CO-10 (somme des lignes), BR-CO-13
(total hors TVA), BR-CO-15 (total TTC) et BR-CO-16 (montant à payer). Les 28 fichiers sont dérivés de
`inv_en16931_valide.xml` (une ligne de 200.00, somme des lignes 200.00, total hors TVA 200.00, TVA
40.00, total TTC 240.00, montant à payer 240.00) par une seule modification — deux ou trois éléments
lorsqu'un cas valide ou un cas à plusieurs opérandes l'exige, et sauf la fixture à erreurs multiples.
Tous restent conformes au schéma UBL 2.1 Invoice.

Un total absent est signalé par sa règle de présence **et** par chaque calcul qui en a besoin : la
règle officielle de calcul est alors fausse elle aussi, et son message dit quelle donnée manque.

BR-CO-10 additionne le montant net de **toutes** les lignes de facture du document, y compris une
ligne placée à l'intérieur d'un autre élément (le schéma en autorise sous
`cac:Delivery/cac:Shipment/cac:GoodsItem`). Seule la somme est arrondie au centime, une seule fois.

| Fichier | Modification | Résultat attendu |
|---|---|---|
| `inv_r16_br12_somme_lignes_absente.xml` | somme des montants nets des lignes absente | BR-12, BR-CO-10, BR-CO-13 |
| `inv_r16_brco10_montant_ligne_incoherent.xml` | montant net de la ligne 190.00 au lieu de 200.00 | BR-CO-10 ; depuis le lot 3, BR-S-08 aussi (la base imposable de la ventilation reste 200.00) |
| `inv_r16_brco10_arrondi_accepte.xml` | montant net de la ligne 200.004 | aucune violation (200.004 arrondi au centime = 200.00) |
| `inv_r16_brco10_arrondi_refuse.xml` | montant net de la ligne 200.005 | BR-CO-10 (200.005 arrondi au centime = 200.01) |
| `inv_r16_brco10_plusieurs_lignes.xml` | deux lignes, 120.00 et 80.00 | aucune violation |
| `inv_r16_brco10_plusieurs_lignes_somme_arrondie.xml` | deux lignes de 100.004 | BR-CO-10 (200.008 arrondi au centime = 200.01 ; un arrondi ligne par ligne aurait donné 200.00) |
| `inv_r16_brco10_ligne_imbriquee_comptee.xml` | ligne imbriquée de 50.00 ajoutée, ligne de niveau document ramenée à 150.00 | BR-CO-10 satisfaite : le total n'est juste qu'en comptant la ligne imbriquée ; depuis le lot 3, BR-S-08 (la base imposable de 200.00 est comparée aux seules lignes de niveau document, 150.00) ; depuis le lot 4, BR-22, BR-23 et BR-26 (la ligne imbriquée n'a ni quantité ni prix) |
| `inv_r16_brco10_ligne_imbriquee_non_comptee.xml` | ligne imbriquée de 50.00 ajoutée, rien d'autre | BR-CO-10 : le total n'est juste qu'en ignorant la ligne imbriquée (200.00 + 50.00 = 250.00) ; depuis le lot 4, BR-22, BR-23 et BR-26 aussi (la ligne imbriquée n'a ni quantité ni prix) |
| `inv_r16_br13_total_ht_absent.xml` | montant total hors TVA absent | BR-13, BR-CO-13, BR-CO-15 |
| `inv_r16_br14_total_ttc_absent.xml` | montant total TTC absent | BR-14, BR-CO-15, BR-CO-16 |
| `inv_r16_brco13_remise_non_deduite.xml` | total des remises 10.00 ajouté, non déduit du total hors TVA | BR-CO-13 ; depuis le lot 4, BR-CO-11 aussi (total des remises déclaré sans aucune remise de niveau document) |
| `inv_r16_brco13_arrondi_accepte.xml` | total des charges 0.004 ajouté | BR-CO-13 satisfaite (200.004 arrondi au centime = 200.00) ; depuis le lot 4, BR-CO-12 (total des charges déclaré sans aucune charge de niveau document) |
| `inv_r16_brco13_arrondi_refuse.xml` | total des charges 0.005 ajouté | BR-CO-13 (200.005 arrondi au centime = 200.01) ; depuis le lot 4, BR-CO-12 aussi |
| `inv_r16_brco15_tva_incoherente.xml` | montant total de TVA 50.00 au lieu de 40.00 | BR-CO-15 ; depuis le lot 3, BR-CO-14 aussi (la ventilation porte toujours 40.00) |
| `inv_r16_brco15_arrondi_accepte.xml` | montant total de TVA 40.004 | BR-CO-15 satisfaite (240.004 arrondi au centime = 240.00) ; depuis le lot 3, BR-CO-14 (40.004 est comparé tel quel à la ventilation de 40.00) |
| `inv_r16_brco15_arrondi_refuse.xml` | montant total de TVA 40.005 | BR-CO-15 (240.005 arrondi au centime = 240.01) ; depuis le lot 3, BR-CO-14 aussi |
| `inv_r16_brco15_deux_totaux_tva_meme_devise.xml` | second total de TVA dans la devise du document | BR-CO-15 |
| `inv_r16_brco15_aucun_total_tva_dans_la_devise.xml` | montant total de TVA exprimé en USD (devise du document : EUR) | BR-CO-15 |
| `inv_r16_brco16_montant_a_payer_incoherent.xml` | montant à payer 250.00, sans montant déjà payé ni arrondi | BR-CO-16 |
| `inv_r16_brco16_acompte_non_deduit.xml` | montant déjà payé 100.00 ajouté, montant à payer inchangé | BR-CO-16 |
| `inv_r16_brco16_acompte_deduit.xml` | montant déjà payé 100.00, montant à payer 140.00 | aucune violation |
| `inv_r16_brco16_demi_centime_accepte.xml` | montant déjà payé 0.005 ajouté | aucune violation (239.995 arrondi au centime = 240.00, demi arrondi vers le haut) |
| `inv_r16_brco16_centime_refuse.xml` | montant déjà payé 0.006 ajouté | BR-CO-16 (239.994 arrondi au centime = 239.99) |
| `inv_r16_brco16_arrondi_non_retire.xml` | arrondi 0.05 ajouté, montant à payer inchangé | BR-CO-16 |
| `inv_r16_brco16_arrondi_present.xml` | arrondi 0.05, montant à payer 240.05 | aucune violation |
| `inv_r16_brco16_acompte_et_arrondi.xml` | montant déjà payé 100.00, arrondi 0.05, montant à payer 140.05 | aucune violation |
| `inv_r16_brco16_acompte_et_arrondi_incoherents.xml` | montant déjà payé 100.00, arrondi 0.05, montant à payer 141.05 | BR-CO-16 |
| `inv_r16_lot2_erreurs_multiples.xml` | somme des lignes absente, TVA totale 50.00, montant déjà payé 100.00 non déduit | BR-12, BR-CO-10, BR-CO-13, BR-CO-15, BR-CO-16 ; depuis le lot 3, BR-CO-14 aussi |

Un montant non numérique (ou un montant à payer absent) est rejeté par le contrôle de structure : il
n'atteint jamais ces règles, et aucune fixture métier ne peut le représenter.

Depuis le lot 3, six de ces fichiers — dont le contenu n'a pas changé — violent aussi une règle du
lot 3 (voir la dernière colonne) : en modifiant le montant d'une ligne ou le montant total de TVA sans
toucher à la ventilation de TVA, ils rompent aussi l'égalité que BR-S-08 ou BR-CO-14 vérifie.

## Règles métier — lot 3 (R16-a)

Règles du lot : BR-45, BR-47, BR-48 (données de chaque ventilation de TVA), BR-CO-18 (au moins une
ventilation), BR-CO-14 (montant total de TVA), BR-CO-17 (montant de TVA d'une ventilation), BR-S-01,
BR-S-02, BR-S-08 et BR-S-09 (TVA au taux normal, catégorie S). Les 49 fichiers sont dérivés de
`inv_en16931_valide.xml` (une ligne de 200.00 de catégorie S au taux 20, une ventilation de base 200.00
et de TVA 40.00, montant total de TVA 40.00, total TTC 240.00, vendeur identifié à la TVA). Chaque fichier
modifie ce qu'il faut pour isoler son cas ; les totaux sont ajustés lorsqu'il le faut pour que les
règles des lots 1 et 2 restent satisfaites. Tous restent conformes au schéma UBL 2.1 Invoice. Dans un
même fichier, une règle n'est violée qu'une fois.

Ce que les règles lisent, et où :

- BR-45, BR-47, BR-48 et BR-CO-17 contrôlent **chaque** ventilation de TVA du document, y compris celle
  d'un total de TVA porté par une ligne de facture ; BR-CO-18, BR-CO-14, BR-S-08 et BR-S-09 ne lisent
  que les totaux de TVA de niveau document.
- BR-47 et BR-S-02 vérifient qu'un élément **existe** : un code de catégorie ou un identifiant présent
  mais vide les satisfait. BR-S-01, BR-S-08 et BR-S-09 comparent le **contenu** du code (« S »).
- BR-CO-17, BR-S-08 et BR-S-09 admettent un écart de moins d'une unité (bornes exclues) : cette marge
  est celle de la règle officielle.
- BR-S-08 additionne les lignes, charges et remises de **niveau document** de catégorie S au taux de la
  ventilation. La règle officielle a une seconde branche : dès qu'une remise ou charge de catégorie S à
  ce taux existe, la base peut aussi correspondre aux seules charges diminuées des remises, sans les
  lignes (`inv_r16_brs08_base_sans_les_lignes_acceptee.xml`). Elle calcule « base ± 1 » en virgule
  flottante : un écart d'exactement une unité est accepté ou refusé selon la valeur de la base
  (`inv_r16_brs08_marge_binaire_acceptee.xml`).

| Fichier | Modification | Résultat attendu |
|---|---|---|
| `inv_r16_br45_base_imposable_absente.xml` | seconde ventilation (catégorie E, taux 0, TVA 0.00) sans base imposable | BR-45 (au taux 0, aucun calcul ne lit la base) |
| `inv_r16_br45_base_absente_taux_normal.xml` | base imposable absente de la ventilation de catégorie S | BR-45, BR-CO-17, BR-S-08, BR-S-09 : chaque calcul qui lit la base devient faux lui aussi |
| `inv_r16_br45_ventilation_de_ligne_sans_base.xml` | total de TVA porté par la ligne, ventilation sans base imposable | BR-45 (la ventilation d'une ligne est contrôlée) |
| `inv_r16_br47_code_categorie_absent.xml` | seconde ventilation sans code de catégorie | BR-47 |
| `inv_r16_br47_code_categorie_vide_accepte.xml` | seconde ventilation dont le code de catégorie est présent mais vide | aucune violation : l'élément existe |
| `inv_r16_br47_br48_regime_non_tva.xml` | seconde ventilation rattachée au régime GST | BR-47, BR-48 |
| `inv_r16_br48_taux_absent.xml` | seconde ventilation (catégorie E) sans taux | BR-48 |
| `inv_r16_br48_categorie_o_sans_taux.xml` | seconde ventilation de catégorie O sans taux | aucune violation : la catégorie O dispense de taux |
| `inv_r16_brco18_ventilation_absente.xml` | total de TVA sans ventilation | BR-CO-18, BR-S-01 (l'article de catégorie S n'a plus de ventilation S) |
| `inv_r16_brco18_ventilation_absente_article_exonere.xml` | article de catégorie E, TVA 0.00, total de TVA sans ventilation | BR-CO-18 |
| `inv_r16_brco18_ventilation_de_ligne_seulement.xml` | même cas, avec une ventilation dans le total de TVA de la ligne | BR-CO-18 : la ventilation d'une ligne ne compte pas |
| `inv_r16_brco14_total_tva_incoherent.xml` | montant de TVA de la ventilation 39.50, total 40.00 | BR-CO-14 |
| `inv_r16_brco14_arrondi_accepte.xml` | montant de TVA de la ventilation 40.004 | aucune violation (40.004 arrondi au centime = 40.00) |
| `inv_r16_brco14_arrondi_refuse.xml` | montant de TVA de la ventilation 40.005 | BR-CO-14 (40.005 arrondi au centime = 40.01) |
| `inv_r16_brco14_plusieurs_ventilations.xml` | deux lignes de 100.00 aux taux 20 et 10, deux ventilations (20.00 et 10.00), total 30.00 | aucune violation |
| `inv_r16_brco14_plusieurs_ventilations_somme_arrondie.xml` | même cas, TVA des ventilations 20.003 et 10.002 | BR-CO-14 (30.005 arrondi au centime = 30.01 ; la somme est arrondie une seule fois) |
| `inv_r16_brco14_second_total_tva_incoherent.xml` | second total de TVA de 44.00 USD, ventilation de 40.00 USD | BR-CO-14 : chaque total de TVA de niveau document est contrôlé |
| `inv_r16_brco17_marge_haute_acceptee.xml` | TVA 40.99 (ventilation, total, total TTC ajustés) | aucune violation (40.99 − 1 < 40.00) |
| `inv_r16_brco17_marge_haute_refusee.xml` | TVA 41.00 | BR-CO-17, BR-S-09 (41.00 − 1 n'est pas inférieur à 40.00) |
| `inv_r16_brco17_marge_basse_acceptee.xml` | TVA 39.01 | aucune violation (39.01 + 1 > 40.00) |
| `inv_r16_brco17_marge_basse_refusee.xml` | TVA 39.00 | BR-CO-17, BR-S-09 (39.00 + 1 n'est pas supérieur à 40.00) |
| `inv_r16_brco17_taux_nul_montant_arrondi_a_zero.xml` | article et ventilation au taux 0, TVA 0.49 | aucune violation (0.49 s'arrondit à 0) |
| `inv_r16_brco17_taux_nul_montant_non_nul.xml` | article et ventilation au taux 0, TVA 0.50 | BR-CO-17 (0.50 s'arrondit à 1) |
| `inv_r16_brco17_sans_taux_montant_non_nul.xml` | seconde ventilation de catégorie O sans taux, TVA 5.00 | BR-CO-17 |
| `inv_r16_brco17_ventilation_de_ligne_incoherente.xml` | total de TVA porté par la ligne : base 200.00, taux 20, TVA 50.00 | BR-CO-17 seule : BR-S-09 et BR-CO-14 ne lisent que le niveau document |
| `inv_r16_brs01_categorie_absente_de_la_ventilation.xml` | ventilation de catégorie Z au lieu de S | BR-S-01 |
| `inv_r16_brs01_ventilation_sans_article.xml` | article de catégorie Z au lieu de S | BR-S-01 (dans l'autre sens), BR-S-08 |
| `inv_r16_brs01_charge_sans_ventilation.xml` | article de catégorie Z, charge de niveau document de catégorie S, aucune ventilation S | BR-S-01 |
| `inv_r16_brs01_charge_seule_avec_ventilation.xml` | même cas, avec une ventilation S de base 10.00 | aucune violation |
| `inv_r16_brs02_identifiant_tva_vendeur_absent.xml` | enregistrement fiscal du vendeur retiré | BR-S-02 |
| `inv_r16_brs02_representant_fiscal_seul.xml` | même cas, avec un représentant fiscal identifié à la TVA | aucune violation |
| `inv_r16_brs02_representant_fiscal_hors_regime_tva.xml` | représentant fiscal dont l'identifiant relève d'un autre régime | BR-S-02 |
| `inv_r16_brs02_identifiant_vendeur_vide_accepte.xml` | identifiant de TVA du vendeur présent mais vide | aucune violation : l'élément existe |
| `inv_r16_brs02_regime_fiscal_vendeur_sans_identifiant.xml` | enregistrement fiscal du vendeur sans identifiant | BR-S-02 |
| `inv_r16_brs02_categorie_article_hors_regime_tva.xml` | catégorie S de l'article rattachée au régime GST | BR-S-02 |
| `inv_r16_brs08_base_incoherente.xml` | base imposable 203.00 | BR-S-08 |
| `inv_r16_brs08_marge_haute_acceptee.xml` | base imposable 200.99 | aucune violation (200.99 − 1 < 200.00) |
| `inv_r16_brs08_marge_haute_refusee.xml` | base imposable 201.00 | BR-S-08 (201.00 − 1 n'est pas inférieur à 200.00) |
| `inv_r16_brs08_marge_basse_acceptee.xml` | base imposable 199.01 | aucune violation (199.01 + 1 > 200.00) |
| `inv_r16_brs08_marge_basse_refusee.xml` | base imposable 199.00 | BR-S-08 (199.00 + 1 n'est pas supérieur à 200.00) |
| `inv_r16_brs08_marge_binaire_acceptee.xml` | ligne de 199.70, base imposable 200.70 | aucune violation : « 200.70 − 1 », calculé en virgule flottante, est inférieur à 199.70 |
| `inv_r16_brs08_plusieurs_taux_base_incoherente.xml` | deux lignes de 100.00 aux taux 20 et 10, base 105.00 au taux 20 | BR-S-08 |
| `inv_r16_brs08_taux_sans_ligne.xml` | ventilation au taux 10, ligne au taux 20 | BR-S-08 |
| `inv_r16_brs08_remise_non_deduite.xml` | remise de niveau document de 10.00, base imposable inchangée | BR-S-08 |
| `inv_r16_brs08_base_sans_les_lignes_acceptee.xml` | charge de niveau document de 100.00, base imposable 100.00 | aucune violation (seconde branche de la règle officielle) |
| `inv_r16_brs08_indicateur_de_charge_numerique.xml` | charge (indicateur 1) et remise (indicateur 0), base 205.00 | aucune violation |
| `inv_r16_brs09_montant_tva_incoherent.xml` | TVA 50.00 (ventilation, total, total TTC ajustés) | BR-CO-17, BR-S-09 |
| `inv_r16_brs09_taux_arrondi_a_zero.xml` | ligne de 1000.00 au taux 0.4, TVA 0.40 | BR-S-09 seule (BR-CO-17 n'exige qu'un montant arrondi à 0) |
| `inv_r16_lot3_erreurs_multiples.xml` | vendeur sans enregistrement fiscal, base 203.00 et TVA 50.00, seconde ventilation incomplète, total de TVA inchangé | BR-45, BR-47, BR-48, BR-CO-14, BR-CO-17, BR-S-02, BR-S-08, BR-S-09 |

Un montant ou un taux non numérique, une ventilation sans montant de TVA ou sans catégorie, un total de
TVA sans montant sont rejetés par le contrôle de structure : aucune fixture métier ne peut les représenter.

## Règles métier — lot 4 (R16-a)

Règles du lot : BR-21, BR-22, BR-23, BR-25, BR-26 (données de chaque ligne de facture), BR-CO-11
(total des remises de niveau document) et BR-CO-12 (total des charges de niveau document). Les 33 fichiers
sont dérivés de `inv_en16931_valide.xml` (une ligne de 200.00 : identifiant 1, quantité 2 en unité C62,
article nommé, prix 100.00 ; ni remise ni charge, aucun total de remises ou de charges). Chaque fichier
modifie ce qu'il faut pour isoler son cas ; lorsqu'une remise ou une charge est ajoutée, la ventilation de
TVA et les totaux sont ajustés pour que les règles des lots 1 à 3 restent satisfaites. Tous restent
conformes au schéma UBL 2.1 Invoice. Dans un même fichier, une règle n'est violée qu'une fois.

Ce que les règles lisent, et où :

- BR-21, BR-22, BR-23, BR-25 et BR-26 contrôlent **chaque** ligne de facture du document, y compris une ligne placée à
  l'intérieur d'un autre élément (le schéma en admet dans `cac:Delivery/cac:Shipment/cac:GoodsItem`). Une
  sous-ligne (`cac:SubInvoiceLine`) est un autre élément : elle n'est pas contrôlée. Les lignes imbriquées
  des fichiers de ce lot ont un montant net de 0.00, pour ne changer ni la somme des lignes ni la base
  imposable.
- BR-21 et BR-25 comparent un **contenu** : un identifiant ou un nom vide, ou fait d'espaces, viole la
  règle ; un espace insécable est une valeur. BR-22, BR-23 et BR-26 vérifient qu'un élément ou un
  attribut **existe** : une unité de mesure présente mais vide satisfait BR-23.
- Sans quantité, l'unité de mesure n'existe pas non plus : BR-22 et BR-23 sont alors violées ensemble.
- BR-CO-11 et BR-CO-12 ne lisent que les remises et charges **de niveau document** (enfants directs de la
  racine) : une remise portée par une ligne n'entre pas dans la somme. L'indicateur d'une remise vaut
  « false » ou « 0 », celui d'une charge « true » ou « 1 ». La somme est arrondie au centime, une seule
  fois ; le total déclaré est comparé tel quel. Sans remise de niveau document, un total des remises
  absent ou nul est accepté, un total non nul ne l'est pas ; avec une remise, le total est exigé. De même
  pour les charges.

| Fichier | Ce qui est modifié | Règles en violation attendues |
|---|---|---|
| `inv_r16_br21_identifiant_ligne_vide.xml` | identifiant de la ligne présent mais vide | BR-21 |
| `inv_r16_br21_identifiant_ligne_espaces_xml.xml` | identifiant de la ligne fait d'espaces | BR-21 |
| `inv_r16_br21_identifiant_ligne_espace_insecable.xml` | identifiant de la ligne fait d'un espace insécable | aucune violation (c'est une valeur) |
| `inv_r16_br21_deuxieme_ligne_sans_identifiant.xml` | deux lignes (120.00 et 80.00), identifiant de la seconde vide | BR-21, pour la ligne n° 2 seulement |
| `inv_r16_br21_ligne_imbriquee_sans_identifiant.xml` | ligne imbriquée complète, sauf son identifiant vide | BR-21, pour la ligne imbriquée |
| `inv_r16_br22_quantite_absente.xml` | quantité facturée retirée | BR-22, BR-23 (l'unité de mesure n'existe pas sans la quantité) |
| `inv_r16_br22_deuxieme_ligne_sans_quantite.xml` | deux lignes, la seconde sans quantité | BR-22, BR-23, pour la ligne n° 2 seulement |
| `inv_r16_br23_unite_absente.xml` | quantité sans unité de mesure | BR-23 |
| `inv_r16_br23_unite_vide_acceptee.xml` | unité de mesure présente mais vide | aucune violation (l'attribut existe) |
| `inv_r16_br23_ligne_imbriquee_sans_unite.xml` | ligne imbriquée complète, sauf l'unité de mesure | BR-23, pour la ligne imbriquée |
| `inv_r16_br25_nom_article_absent.xml` | nom de l'article retiré | BR-25 |
| `inv_r16_br25_nom_article_vide.xml` | nom de l'article présent mais vide | BR-25 |
| `inv_r16_br25_premiere_ligne_sans_nom.xml` | deux lignes, article de la première sans nom | BR-25, pour la ligne n° 1 seulement |
| `inv_r16_br25_deux_lignes_imbriquees_une_sans_nom.xml` | deux lignes imbriquées, article de la seconde sans nom | BR-25, pour la seconde ligne imbriquée seulement |
| `inv_r16_br26_prix_absent.xml` | prix de l'article retiré | BR-26 |
| `inv_r16_br26_ligne_imbriquee_sans_prix.xml` | ligne imbriquée complète, sauf le prix | BR-26, pour la ligne imbriquée |
| `inv_r16_brco11_total_remises_incoherent.xml` | remise de 10.00, total des remises 12.00 | BR-CO-11 |
| `inv_r16_brco11_arrondi_accepte.xml` | remise de 10.004, total des remises 10.00 | aucune violation (10.004 arrondi au centime = 10.00) |
| `inv_r16_brco11_arrondi_refuse.xml` | remise de 10.005, total des remises 10.00 | BR-CO-11 (10.005 arrondi au centime = 10.01) |
| `inv_r16_brco11_total_absent_avec_remise.xml` | remise de 10.00, aucun total des remises | BR-CO-11 |
| `inv_r16_brco11_remise_de_ligne_non_comptee.xml` | remise de 10.00 portée par la ligne, aucun total des remises | aucune violation (ni total, ni remise de niveau document) |
| `inv_r16_brco11_total_sans_remise_de_niveau_document.xml` | remise de 10.00 portée par la ligne, total des remises 10.00 | BR-CO-11 (la remise d'une ligne n'entre pas dans la somme) |
| `inv_r16_brco11_plusieurs_remises.xml` | remises de 6.00 et 4.00, total des remises 10.00 | aucune violation |
| `inv_r16_brco11_plusieurs_remises_somme_arrondie.xml` | remises de 5.002 et 5.003, total des remises 10.00 | BR-CO-11 (10.005 arrondi au centime = 10.01) |
| `inv_r16_brco11_indicateur_numerique_total_incoherent.xml` | remise de 10.00 d'indicateur « 0 », total des remises 12.00 | BR-CO-11 (la remise est comptée : somme 10.00) |
| `inv_r16_brco11_total_exact_remise_non_deduite.xml` | remise de 10.00, total des remises 10.00, total hors TVA laissé à 200.00 | BR-CO-13 seule (BR-CO-11 satisfaite) |
| `inv_r16_brco12_total_charges_incoherent.xml` | charge de 15.00, total des charges 17.00 | BR-CO-12 |
| `inv_r16_brco12_arrondi_accepte.xml` | charge de 15.004, total des charges 15.00 | aucune violation (15.004 arrondi au centime = 15.00) |
| `inv_r16_brco12_arrondi_refuse.xml` | charge de 15.005, total des charges 15.00 | BR-CO-12 (15.005 arrondi au centime = 15.01) |
| `inv_r16_brco12_total_absent_avec_charge.xml` | charge de 15.00, aucun total des charges | BR-CO-12 |
| `inv_r16_brco12_indicateur_numerique_total_incoherent.xml` | charge de 15.00 d'indicateur « 1 », total des charges 17.00 | BR-CO-12 (la charge est comptée : somme 15.00) |
| `inv_r16_brco11_brco12_totaux_inverses.xml` | remise de 10.00 et charge de 15.00, totaux déclarés inversés | BR-CO-11, BR-CO-12 |
| `inv_r16_lot4_erreurs_multiples.xml` | ligne sans identifiant, sans quantité, sans nom d'article et sans prix ; remise de 10.00 pour un total de 12.00 ; charge de 15.00 pour un total de 17.00 | BR-21, BR-22, BR-23, BR-25, BR-26, BR-CO-11, BR-CO-12 |

BR-24 (montant net de chaque ligne) n'est pas livrée pour la facture : le schéma impose le montant net de
toute ligne de facture, de niveau document ou imbriquée ; une ligne qui en est privée est rejetée par le
contrôle de structure avant toute règle. La règle reste livrée pour l'avoir. De même, une ligne
sans identifiant ni article, une quantité vide, un prix sans montant, une remise sans montant ou dont
l'indicateur n'est pas un booléen sont rejetés par le contrôle de structure.

Cinq fichiers du lot 2 changent d'attendu avec ce lot (voir leur tableau) : les deux fichiers à ligne
imbriquée, dont la ligne imbriquée n'a ni quantité ni prix, et les trois fichiers qui déclarent un total
de remises ou de charges sans aucune remise ni charge de niveau document.

À savoir : les factures AIFE du projet (`data/`) portent le même identifiant de profil
(`urn:cen.eu:en16931:2017`). Le service historique AIFE BASE continue de les valider selon AIFE ; la
détection automatique les attribue au profil EN 16931.
