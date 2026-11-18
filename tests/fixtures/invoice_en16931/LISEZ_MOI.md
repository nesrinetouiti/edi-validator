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
| Règles métier, lot 1 (R16-a) | `inv_r16_*.xml` | voir ci-dessous |

## Règles métier — lot 1 (R16-a)

Les 15 fichiers `inv_r16_*.xml` sont dérivés de `inv_en16931_valide.xml` par une seule modification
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

À savoir : les factures AIFE du projet (`data/`) portent le même identifiant de profil
(`urn:cen.eu:en16931:2017`). Le service historique AIFE BASE continue de les valider selon AIFE ; la
détection automatique les attribue au profil EN 16931.
