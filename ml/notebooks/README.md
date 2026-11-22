# Notebook CRISP-DM — détection d'anomalies sur des factures électroniques

Notebook scientifique principal : [`edi_anomaly_detection_crispdm.ipynb`](edi_anomaly_detection_crispdm.ipynb).
Il n'existe pas d'autre notebook actif ; les versions antérieures sont dans l'historique Git.

## Objectif, périmètre et limites

L'étude retient un **Random Forest supervisé à sept caractéristiques** qui signale des factures et avoirs
électroniques (UBL et CII, six profils) appartenant à des familles d'anomalies définies, en complément des
contrôles normatifs déterministes. Le score est indicatif : il ne modifie jamais la conformité, le code du
rapport ni le document, et ne déclenche aucune correction.

Limites, détaillées dans le notebook :

- **Données synthétiques.** Pour ne pas exposer de données de facturation confidentielles, l'évaluation repose
  sur des documents générés ; les fixtures et exemples officiels du corpus sont distingués et non étiquetés.
  Les distributions et étiquettes sont des hypothèses expérimentales, sans preuve de représentativité de
  factures réelles. Une validation sur un corpus réel autorisé et anonymisé reste à faire.
- Les anomalies générées sortent toutes de la plage des documents normaux sur au moins une caractéristique : la
  tâche est presque séparable par construction.
- Une règle de bornes sans apprentissage (sortie de [min, max] des normaux d'entraînement) atteint des performances
  du même ordre que le Random Forest (rappel 1,000, précision 0,980, faux positifs 0,15 %) : l'apport du classifieur
  sur une règle triviale n'est pas démontré par ces données.
- Le modèle ne détecte pas de façon fiable une famille d'anomalies absente de son entraînement.
- La caractéristique `ecart_tva_ventilations_ht` reproduit la règle BR-CO-14 sous conditions (un seul total de
  TVA dans la devise du document, ventilations dans cette devise et au centime).

## Organisation (six phases CRISP-DM)

| Phase | Contenu |
|---|---|
| 1. Compréhension métier | usage, coût des erreurs, critères de réussite |
| 2. Compréhension des données | provenance, effectifs, dictionnaire des sept caractéristiques, qualité, exploration |
| 3. Préparation | domaine, étiquettes, familles, plis groupés, prévention des fuites, liens de la confirmation |
| 4. Modélisation | Isolation Forest, LOF novelty, Random Forest ; sélection, seuil θ / τ, estimation imbriquée, diagnostic de surapprentissage |
| 5. Évaluation | équations des métriques, comparaisons, matrices de confusion, profils, familles, erreurs, z-score, SHAP |
| 6. Déploiement et suivi | artefacts, chargement contrôlé, contrat d'inférence, indisponibilité, surveillance |

## Chemins

| Élément | Chemin |
|---|---|
| Jeu de données et manifeste | `ml/data/dataset.csv`, `ml/data/dataset_manifest.json`, `ml/data/non_extractibles.csv` |
| Confirmation (consommée, ne plus relire) | `ml/data/confirmation_v2/` |
| Modèle livré et manifeste | `ml/artifacts/model.joblib`, `ml/artifacts/model_manifest.json` |
| Statistiques z-score (référence `etiquette_0`) | `ml/artifacts/feature_stats.json` |
| Fond SHAP (300 documents du développement) | `ml/artifacts/shap_background.csv` |
| Comparaison des méthodes et candidat figé | `ml/evaluation/v6/` (protocole, expériences, prédictions, `candidate/`) |
| Diagnostic de surapprentissage et de fuite | `ml/evaluation/v6_diagnostic/` |
| Campagnes antérieures (non qualifiées) | `ml/evaluation/v2/` à `ml/evaluation/v5/` ; modèle Isolation Forest précédent : `ml/evaluation/v5/delivered_model/` |
| Figures | `ml/figures/` (`fig01` à `fig18` produites par le notebook ; `fig06_selection_v5.png` et `fig08_familles.png` sont des figures historiques de la campagne v5, non régénérées) |
| Code | `ml/models.py`, `ml/feature_extractor.py`, `ml/trainer.py`, `ml/method_comparison.py`, `ml/diagnostics.py`, `ml/detector.py`, `ml/promotion.py`, `ml/feature_analyzer.py`, `ml/explainer.py` |

## Prérequis et installation

Python 3.12 (environnement testé : Windows 11, Python 3.12.10). Depuis la racine du dépôt :

```bash
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
```

Versions épinglées dans `requirements.txt`, notamment scikit-learn 1.6.1, numpy 2.4.4, pandas 2.3.3,
matplotlib 3.11.2, shap 0.54.1, nbformat 5.11.1, nbclient 0.11.0, ipykernel 6.29.5. Le modèle livré n'est
chargé qu'avec la version de scikit-learn déclarée dans son manifeste. Jupyter n'est pas une dépendance du
projet : pour l'inspection dans un navigateur, l'installer dans un environnement séparé.

## Usage des partitions

- **Développement** (train + validation) : toutes les décisions (sélection, seuil, diagnostic, référence z-score,
  taille et contenu du fond SHAP).
- **Partition test historique** (déjà consultée par des campagnes antérieures) : aucune décision. Elle sert
  seulement d'illustration des explications SHAP (figures 17 et 18). Une première mesure de la taille du fond y avait
  été faite ; elle est tracée et remplacée par une mesure sur le développement seul (`ml/evaluation/v6_diagnostic/bornes/`),
  qui conduit à la même taille (300).
- **Confirmation** : lue une seule fois pour le modèle figé ; seules ses prédictions sauvegardées et ses métadonnées
  sont relues pour recalculer les métriques publiées et documenter ses liens avec l'historique.

## Exécution

**Consulter les résultats figés** (usage par défaut) : exécuter le notebook depuis la racine du projet, noyau
propre, cellules dans l'ordre. Sans interface :

```bash
venv\Scripts\python.exe -c "import nbformat, nbclient; p = 'ml/notebooks/edi_anomaly_detection_crispdm.ipynb'; nb = nbformat.read(p, 4); nbclient.NotebookClient(nb, timeout=1800, kernel_name='python3', resources={'metadata': {'path': 'ml/notebooks'}}).execute(); nbformat.write(nb, p)"
```

Le notebook vérifie la chaîne d'intégrité (empreintes du jeu,
des protocoles, des plis, du modèle, du seuil, des statistiques et du fond SHAP) et échoue explicitement en cas
d'incohérence. Il ne relance aucune sélection, aucune calibration et ne lit pas la confirmation ; il recalcule
seulement des métriques depuis les prédictions sauvegardées et les explications du modèle livré (environ deux
minutes).

**Reproduire une campagne close** : uniquement vers des dossiers neufs ; les commandes refusent d'écrire dans
les dossiers livrés ou historiques.

```bash
venv\Scripts\python.exe -m ml.method_comparison select <dossier_neuf>
venv\Scripts\python.exe -m ml.trainer reproduce <dossier_artefacts_neuf> <dossier_evaluation_neuf>
```

`python -m ml.method_comparison confirm` est refusé : la confirmation a déjà été lue une fois. Le diagnostic
(`python -m ml.diagnostics run`) est déterministe ; il réécrit ses propres résultats à l'identique et n'utilise
ni les étiquettes ni les prédictions de la confirmation.

**Nouvelle recherche** : nouveau protocole versionné, figé (et commité) avant toute mesure, avec budget et
critères d'arrêt ; nouvelle évaluation non consultée. La confirmation consommée ne doit jamais servir à choisir,
calibrer ou comparer.

## Métriques et score

Classe positive : « anomalie » (étiquette 1). Accuracy = (TP + TN) / N ; précision = TP / (TP + FP) ;
rappel = TP / (TP + FN) ; F1 = 2TP / (2TP + FP + FN) ; FPR = FP / (FP + TN) ; accuracy équilibrée =
½ [rappel + TN / (TN + FP)]. Critères simultanés : accuracy ≥ 0,90, précision ≥ 0,90, rappel ≥ 0,80,
FPR ≤ 1 % ; objectif 0,95 pour l'accuracy et la précision. AP, PR-AUC trapézoïdale et ROC-AUC sont calculées
sur des scores continus, jamais sur des décisions binaires.

Score : p_anomalie = `predict_proba` de la classe 1 (ni score de conformité, ni probabilité étalonnée sur des
factures réelles) ; θ = seuil du score brut −p_anomalie, lu dans le manifeste ; τ = −θ ; score publié
s = τ − p_anomalie, < 0 alerte, = 0 frontière à revoir, > 0 normal.

Explications : z-score `z_j = (x_j − μ_j) / σ_j` sur les normaux du développement (σ = 0 : non défini) ; SHAP
interventionnel exact sur p_anomalie, fond fixe de 300 documents, contrôlé contre une référence par permutations,
des cas analytiques et `shap.ExactExplainer`.

Références méthodologiques : voir la bibliographie du notebook (CRISP-DM, Breiman 2001, Liu et al. 2008,
Breunig et al. 2000, Varma et Simon 2006, Cawley et Talbot 2010, Lundberg et Lee 2017, Lundberg et al. 2020).

## Reproductibilité et statut d'intégration

Résultats reproductibles à l'identique sur l'environnement épinglé (graines fixées, `n_jobs = 1`). Les
empreintes de fichiers texte sont protégées contre les conversions de fin de ligne par des `.gitattributes`.
Une autre version de scikit-learn rend le modèle incompatible (chargement refusé, IA indisponible, résultat
déterministe inchangé).

Statut : le détecteur Random Forest, le z-score et les explications SHAP sont intégrés aux modules `ml/` et
qualifiés par leurs tests. Le croisement avec le verdict déterministe et l'exposition par l'API sont des étapes
suivantes, qualifiées séparément ; l'interface Streamlit existante n'expose pas le score statistique.
