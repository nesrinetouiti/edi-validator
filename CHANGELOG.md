# Changelog

## refactor(quality): amélioration messages, codes d'erreur et rapport JSON

Étape 0 — Améliorations qualité sans impact fonctionnel.

### Codes d'erreur

* IRR\_EMPTY\_FILE : fichier vide ou inexistant
* IRR\_NOT\_XML : contenu non XML avec extension .xml
* IRR\_XML\_MALFORMED : XML syntaxiquement invalide
* IRR\_XML\_INVALID\_CHAR : caractère interdit ou null byte

### Messages XSD

* Suppression de xsd:sequence des messages visibles
* Distinction ordre incorrect / balise absente / balise inconnue
* Recommandations spécifiques par type d'erreur XSD

### Rapport JSON

* profil conditionnel : INCONNU / BASE / UNSUPPORTED
* sources\_validation vide si aucune validation exécutée

### Tests

* 126 tests passed

















\## v0.2-xsd-messages-v2



Stabilisation V2 des messages XSD.



\- Extraction fiable des balises attendues/trouvées.

\- Messages XSD plus clairs et orientés correction.

\- Ajout du bloc métier concerné.

\- Ajout de recommandations contextuelles par zone XML.

\- Suppression des messages bruts xmlschema côté utilisateur.

\- Conservation du pipeline, parser, règles métier, frontend, déduplication, occurrences et structure JSON.

\- Suite complète de tests validée : 126/126.

