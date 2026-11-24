# EDI Validator — interface web

Une page unique, pensée pour un visiteur non spécialiste, qui s'appuie sur le service FastAPI d'EDI Validator.
Le visiteur dépose une facture ou un avoir XML et obtient, dans des sections successives :

| Section | Ce que voit le visiteur |
|---|---|
| **Valider** | Dépôt d'un fichier XML, format détecté automatiquement ou choisi |
| **Résultat** | Verdict en clair (conforme, nombre d'erreurs à corriger), prochaine étape, avis sur les montants, points à corriger avec leur recommandation ; rapports **PDF** et **JSON** affichés dans une fenêtre, téléchargeables depuis celle-ci |
| **Correction assistée** | Correction automatique proposée pour certaines erreurs de format, appliquée seulement avec l'accord du visiteur, puis comparaison **avant / après** |
| **Analyse des montants** | Avis rédigé en langage courant : les montants ressemblent-ils à ceux d'une facture habituelle ? Le détail chiffré reste accessible, replié |
| **Sources** | Les normes officielles sur lesquelles s'appuie le service |

L'interface ne calcule ni conformité, ni score, ni correction : tout ce qu'elle affiche vient du service.

## Prérequis

- Node.js 20 ou plus récent, et npm.
- Le service EDI Validator (Python), lancé depuis la racine du dépôt. Les fonctions avancées (correction assistée,
  analyse des montants) s'activent dans la configuration du service ; l'interface lit leur état dans `GET /health`
  et indique simplement au visiteur lorsqu'une fonction n'est pas disponible.

## Installation et lancement

```bash
npm ci
```

```bash
python -m api.serve
```

```bash
npm run build
```

```bash
npm run preview
```

L'interface est alors servie sur `http://localhost:4173` ; elle relaie `/api/*` vers le service sur
`http://127.0.0.1:8000`. Pour un service situé ailleurs, définir `EDI_API_TARGET` (par exemple
`EDI_API_TARGET=http://serveur-interne:8000`) avant `npm run preview` ou `npm run dev`.

## Mise en ligne

`npm run build` produit des fichiers statiques dans `dist/`. Les servir derrière un serveur web qui relaie aussi
`/api/` vers le service, sur **la même origine** : le cookie de session et le contrôle d'origine du service
fonctionnent alors sans configuration CORS. Exemple (nginx) :

```nginx
location /api/ { proxy_pass http://127.0.0.1:8000/; }
location /     { root /var/www/edi-validator; try_files $uri /index.html; }
```

Si le service est publié sous une autre adresse, construire avec `VITE_API_BASE_URL=https://adresse-du-service`
et autoriser cette origine côté service.

## Contrôles qualité

```bash
npm run typecheck
```

```bash
npm run lint
```

```bash
npm test
```
