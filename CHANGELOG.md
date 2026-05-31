# Changelog

## refactor(quality): amélioration messages, codes d'erreur et rapport JSON

Étape 0 — Améliorations qualité sans impact fonctionnel.

### Codes d'erreur
- IRR_EMPTY_FILE : fichier vide ou inexistant
- IRR_NOT_XML : contenu non XML avec extension .xml
- IRR_XML_MALFORMED : XML syntaxiquement invalide
- IRR_XML_INVALID_CHAR : caractère interdit ou null byte

### Messages XSD
- Suppression de xsd:sequence des messages visibles
- Distinction ordre incorrect / balise absente / balise inconnue
- Recommandations spécifiques par type d'erreur XSD

### Rapport JSON
- profil conditionnel : INCONNU / BASE / UNSUPPORTED
- sources_validation vide si aucune validation exécutée

### Tests
- 126 tests passed