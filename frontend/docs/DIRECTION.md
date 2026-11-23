# Direction de conception (contrat de développement)

Document de travail du prototype ; il n'est jamais livré au navigateur.

**THESIS.** Une interface métier qui montre ce qui a réellement été contrôlé. Le mécanisme du produit — fichier,
identification, structure XSD, règles métier, analyse, rapport, avec arrêt à la première étape bloquante — devient la
signature visuelle : la *piste de contrôle*. Elle refuse le tableau de bord générique fait de cartes identiques et de
badges « valide » qui masquent une couverture partielle.

**OWN-WORLD.** Bleu nuit pour la navigation et l'identité, fonds ivoire et gris très clair, teal réservé aux actions
principales. Vert, rouge et gris hachuré pour la seule conformité déterministe ; prune, avec des barres de signal, pour
la seule priorité d'examen. Filets fins, ombres basses, rayons de 8 à 12 px. Manrope pour toute l'interface, chiffres
tabulaires ; JetBrains Mono réservé aux chemins XML, règles et empreintes.

**STORY.** Le visiteur dépose un XML, comprend en une ligne le verdict déterministe et sa portée réelle, voit
séparément la priorité d'examen, trouve chaque écart à son emplacement avec la recommandation du service, puis décide
lui-même d'appliquer une correction, revalidée avant d'être considérée.

**FIRST VIEWPORT.** Tableau de bord : à gauche la promesse « Vos factures électroniques, vérifiées et expliquées. »,
l'action principale « Valider un document » et l'accès discret à l'historique ; à droite le dernier contrôle avec sa
piste complète. Résultat : bandeau de statut, verdict en une phrase, priorité et prochaine action en colonne, piste de
contrôle, puis les quatre actions.

**FORM.** Écrans d'application standard (navigation latérale, onglets, tableaux, formulaires) ; la signature tient dans
la piste de contrôle, déclinée en grand (résultat), en moyen (dernier contrôle) et en compact (listes).
seed: none (pinned) — « bleu nuit pour l'identité, la navigation et les éléments structurants ; ivoire et gris très
clair pour les surfaces du mode jour ; teal pour les actions principales » ; premier écran : « Intègre une présentation
courte et travaillée, par exemple : “Vos factures électroniques, vérifiées et expliquées.” […] Ajoute une action
principale évidente : “Valider un document” et une action secondaire discrète : “Consulter l’historique” » ; navigation :
« Tableau de bord, Nouvelle validation, Historique, Comparer des documents, Sources et référentiels » (cahier des charges
du 23/11/2026, §4 et §5).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
