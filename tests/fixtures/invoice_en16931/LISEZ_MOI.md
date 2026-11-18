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
| Règles métier, lot 2 (R16-a) | `inv_r16_br12_*.xml` à `inv_r16_br14_*.xml`, `inv_r16_brco*.xml`, `inv_r16_lot2_*.xml` | voir ci-dessous |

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
| `inv_r16_brco10_montant_ligne_incoherent.xml` | montant net de la ligne 190.00 au lieu de 200.00 | BR-CO-10 |
| `inv_r16_brco10_arrondi_accepte.xml` | montant net de la ligne 200.004 | aucune violation (200.004 arrondi au centime = 200.00) |
| `inv_r16_brco10_arrondi_refuse.xml` | montant net de la ligne 200.005 | BR-CO-10 (200.005 arrondi au centime = 200.01) |
| `inv_r16_brco10_plusieurs_lignes.xml` | deux lignes, 120.00 et 80.00 | aucune violation |
| `inv_r16_brco10_plusieurs_lignes_somme_arrondie.xml` | deux lignes de 100.004 | BR-CO-10 (200.008 arrondi au centime = 200.01 ; un arrondi ligne par ligne aurait donné 200.00) |
| `inv_r16_brco10_ligne_imbriquee_comptee.xml` | ligne imbriquée de 50.00 ajoutée, ligne de niveau document ramenée à 150.00 | aucune violation : le total n'est juste qu'en comptant la ligne imbriquée |
| `inv_r16_brco10_ligne_imbriquee_non_comptee.xml` | ligne imbriquée de 50.00 ajoutée, rien d'autre | BR-CO-10 : le total n'est juste qu'en ignorant la ligne imbriquée (200.00 + 50.00 = 250.00) |
| `inv_r16_br13_total_ht_absent.xml` | montant total hors TVA absent | BR-13, BR-CO-13, BR-CO-15 |
| `inv_r16_br14_total_ttc_absent.xml` | montant total TTC absent | BR-14, BR-CO-15, BR-CO-16 |
| `inv_r16_brco13_remise_non_deduite.xml` | total des remises 10.00 ajouté, non déduit du total hors TVA | BR-CO-13 |
| `inv_r16_brco13_arrondi_accepte.xml` | total des charges 0.004 ajouté | aucune violation (200.004 arrondi au centime = 200.00) |
| `inv_r16_brco13_arrondi_refuse.xml` | total des charges 0.005 ajouté | BR-CO-13 (200.005 arrondi au centime = 200.01) |
| `inv_r16_brco15_tva_incoherente.xml` | montant total de TVA 50.00 au lieu de 40.00 | BR-CO-15 |
| `inv_r16_brco15_arrondi_accepte.xml` | montant total de TVA 40.004 | aucune violation (240.004 arrondi au centime = 240.00) |
| `inv_r16_brco15_arrondi_refuse.xml` | montant total de TVA 40.005 | BR-CO-15 (240.005 arrondi au centime = 240.01) |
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
| `inv_r16_lot2_erreurs_multiples.xml` | somme des lignes absente, TVA totale 50.00, montant déjà payé 100.00 non déduit | BR-12, BR-CO-10, BR-CO-13, BR-CO-15, BR-CO-16 |

Un montant non numérique (ou un montant à payer absent) est rejeté par le contrôle de structure : il
n'atteint jamais ces règles, et aucune fixture métier ne peut le représenter.

À savoir : les factures AIFE du projet (`data/`) portent le même identifiant de profil
(`urn:cen.eu:en16931:2017`). Le service historique AIFE BASE continue de les valider selon AIFE ; la
détection automatique les attribue au profil EN 16931.
