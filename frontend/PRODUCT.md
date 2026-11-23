# Product

<!-- impeccable:product-schema 1 -->

> Fiche déduite du cahier des charges de la responsable (mission « Conception UI/UX et prototype visuel avant
> intégration », 23/11/2026) et des contrats réels du dépôt. Aucune interview séparée : la responsable a demandé
> un travail autonome sur les choix ordinaires. Les points marqués *(déduit)* restent à confirmer.

## Platform

web

## Users

- Visiteur métier (comptable, gestionnaire de facturation, développeur d'intégration) qui doit vérifier une facture
  électronique XML avant envoi ou à réception, et comprendre ce qui bloque. *(déduit du Guide V1, R32)*
- Jury et encadrants du projet de fin d'études, qui évaluent la fidélité des résultats et la séparation entre
  contrôle déterministe et analyse statistique.

## Product Purpose

Valider des factures et avoirs XML (UBL 2.1, CII D16B) selon six profils V1, expliquer chaque écart avec son
emplacement et une recommandation, proposer des corrections de structure contrôlées et revalidées, signaler une
priorité d'examen statistique distincte de la conformité, conserver un historique privé et comparer deux rapports.

## Positioning

Le serveur est la seule autorité : l'interface affiche ce qui a réellement été contrôlé (structure XSD, règles
exécutées, couverture partielle) et ne fait jamais passer une non-évaluation pour une conformité.

## Operating Context

Poste de travail (mode local, sans session) ou service public à sessions anonymes (cookie de session, jeton CSRF,
30 min d'inactivité, 8 h au total, 10 Mio par fichier, 200 validations conservées). Fichiers XML uniquement ; le
PDF n'existe qu'en sortie (rapport). Aucun compte, aucune connexion.

## Capabilities and Constraints

- Six profils, tous « partiellement pris en charge » : AIFE BASE UBL Invoice (choix explicite nécessaire),
  EN 16931 UBL Invoice et CreditNote, Peppol BIS UBL Invoice et CreditNote, CII D16B Invoice.
- Validation XSD avancée, correction assistée, application groupée et analyse des anomalies sont réglées par la
  configuration du service (désactivées par défaut), pas par l'utilisateur.
- Cinq actions de correction imposées : « Voir extrait XML », « Appliquer cette correction », « Appliquer toutes les
  corrections sûres », « Télécharger XML corrigé », « Ignorer les corrections ».
- Pas d'OCR, pas d'import PDF ou image, pas de Factur-X en V1.

## Brand Commitments

Nom « EDI Validator ». Palette imposée : bleu nuit (identité, navigation), ivoire et gris très clair (surfaces),
teal (actions principales), couleurs sémantiques distinctes. Aucun badge évoquant une certification officielle,
aucun logo institutionnel utilisé comme caution.

## Evidence on Hand

Rapports réels du service (échantillons de `tests/manual_validation/`), OpenAPI, documentation de sécurité. Pas de
clients, de chiffres d'usage ni de témoignages : toute donnée du prototype est synthétique et marquée comme telle.

## Product Principles

1. Ce qui est affiché a été exécuté ; ce qui ne l'a pas été est dit.
2. La conformité déterministe et la priorité d'examen ne se mélangent jamais.
3. Aucune correction sans consentement explicite, aucune correction présentée comme valide avant revalidation.
4. Le langage du visiteur d'abord, les codes techniques ensuite.

## Accessibility & Inclusion

Cible WCAG 2.2 AA sur les éléments réalisés (contraste, clavier, focus visible, états annoncés, information jamais
portée par la seule couleur, mouvement réduit respecté), sans déclaration de conformité complète sans audit.
