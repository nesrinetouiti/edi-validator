# Fixtures de la facture EN 16931 (UBL Invoice)

Profil : `EN16931_CORE_UBL_INVOICE`. Fixtures **synthétiques** (données fictives), utilisées par
`tests/test_ubl_invoice_en16931.py`. Catalogue : `CATALOGUE_FIXTURES_INVOICE_EN16931.csv`.

Les 22 fichiers `inv_*.xml` de R15 sont la transposition des fixtures techniques de l'avoir
(`tests/fixtures/creditnote/cn_*.xml`, R13) : mêmes scénarios de reconnaissance du profil, de
déclaration de version et de structure, avec les éléments propres à la facture (racine `Invoice`,
`InvoiceTypeCode`, `InvoiceLine`, `InvoicedQuantity`, `DueDate`).

| Famille | Fichiers | Ce qu'on y vérifie |
|---|---|---|
| Documents valides | `inv_en16931_valide*.xml`, `inv_en16931_multi_taux_remises_devises.xml` | profil reconnu, structure correcte, document lu ; à l'étape R15 aucune règle métier n'est exécutée : la conformité n'est pas évaluée |
| Déclaration de version | `inv_en16931_ubl_*.xml` | version absente ou « 2.1 » acceptée ; « 2.0 » : structure contrôlée, règles non exécutées ; toute autre déclaration : refus avant tout contrôle |
| Identification du profil | `inv_marqueur_*.xml` | la valeur doit être exacte, enfant direct de la racine, sans normalisation ; une valeur Peppol appartient à un autre profil |
| Structure | `inv_en16931_erreur*_xsd_*.xml` | arrêt au contrôle de structure, aucune lecture métier |
| Document illisible | `inv_xml_malforme.xml` | rejet à l'entrée |

À savoir : les factures AIFE du projet (`data/`) portent le même identifiant de profil
(`urn:cen.eu:en16931:2017`). Le service historique AIFE BASE continue de les valider selon AIFE ; la
détection automatique les attribue au profil EN 16931.
