# test_real_peppol.py
# Test du pipeline EDI Validator sur des exemples Peppol réels.
# Usage : python test_real_peppol.py

import os
import json
from pipeline.validator import validate_invoice

# ------------------------------------------------------------------ #
#  Configuration
# ------------------------------------------------------------------ #

DOSSIERS = {
    "valid":       "data/real_cases/peppol/valid",
    "edge":        "data/real_cases/peppol/edge",
    "unsupported": "data/real_cases/peppol/unsupported",
}

OUTPUT_DIR = "reports/json/real_cases"

# Résultats attendus par catégorie de dossier
EXPECTED = {
    "valid":       [250],
    "edge":        [251],
    "unsupported": [251],
}

# ------------------------------------------------------------------ #
#  Interprétation du résultat
# ------------------------------------------------------------------ #

def interpret(rapport: dict, categorie: str) -> str:
    code      = rapport.get("code_statut")
    erreurs   = rapport.get("erreurs", [])
    codes_err = [e.get("code", "") for e in erreurs]

    if code == 250:
        return "PASS"
    if "UNSUPPORTED_DOCUMENT_TYPE" in codes_err:
        return "UNSUPPORTED"
    if any(c == "IRR_SYNTAX" for c in codes_err):
        return "REJECT_XSD"
    if any(c.startswith("REJ_") or c.startswith("G") or c.startswith("BR") for c in codes_err):
        return "REJECT_RULES"
    if any(c.startswith("IRR_") for c in codes_err):
        return "REJECT_INPUT"
    return "ERROR"


# ------------------------------------------------------------------ #
#  Affichage d'un rapport
# ------------------------------------------------------------------ #

def afficher_rapport(filepath: str, rapport: dict, categorie: str) -> None:
    nom        = os.path.basename(filepath)
    code       = rapport.get("code_statut", "?")
    statut     = rapport.get("statut", "?")
    fmt        = rapport.get("format_detecte", "?")
    doc_type   = rapport.get("document_type", "?")
    xsd_used   = rapport.get("xsd_used", "null")
    nb_err     = rapport.get("nb_erreurs", 0)
    erreurs    = rapport.get("erreurs", [])
    resultat   = interpret(rapport, categorie)

    # Couleur terminal simple via symboles
    symbole = {
        "PASS":          "✅",
        "REJECT_XSD":    "❌",
        "REJECT_RULES":  "⚠️ ",
        "REJECT_INPUT":  "🔶",
        "UNSUPPORTED":   "🔵",
        "ERROR":         "💥",
    }.get(resultat, "?")

    print(f"\n{'='*70}")
    print(f"{symbole}  {nom}")
    print(f"{'='*70}")
    print(f"  Résultat      : {resultat}")
    print(f"  Statut        : {statut} (code {code})")
    print(f"  Format        : {fmt}")
    print(f"  Document type : {doc_type}")
    print(f"  XSD utilisé   : {xsd_used}")
    print(f"  Nb erreurs    : {nb_err}")

    if erreurs:
        print(f"\n  --- Erreurs (max 3) ---")
        for i, err in enumerate(erreurs[:3], 1):
            print(f"\n  [{i}] {err.get('code', '?')} — {err.get('regle', '?')}")
            print(f"       Niveau      : {err.get('niveau', '?')}")
            print(f"       Message     : {err.get('message', '?')[:120]}")
            chemin = err.get('chemin') or err.get('path', '')
            if chemin:
                print(f"       Chemin      : {chemin}")
            occ = err.get('occurrences', 1)
            if occ > 1:
                print(f"       Occurrences : {occ}")
            ligne = err.get('ligne')
            if ligne:
                print(f"       Ligne       : {ligne}")


# ------------------------------------------------------------------ #
#  Vérification cohérence pipeline
# ------------------------------------------------------------------ #

def verifier_coherence(rapport: dict, filepath: str) -> list[str]:
    """
    Vérifie que le pipeline respecte les règles fondamentales.
    Retourne une liste de problèmes détectés.
    """
    problemes = []
    erreurs   = rapport.get("erreurs", [])
    codes_err = [e.get("code", "") for e in erreurs]
    niveaux   = [e.get("niveau", "") for e in erreurs]

    # Règle 1 — Si IRR_SYNTAX présent, pas de règles métier
    if "IRR_SYNTAX" in codes_err:
        for e in erreurs:
            if e.get("niveau") == "REGLE METIER":
                problemes.append(
                    "PIPELINE BROKEN — règles métier exécutées malgré erreur XSD"
                )
                break

    # Règle 2 — CreditNote ne doit pas retourner IRR_TYPE
    doc_type = rapport.get("document_type", "")
    if doc_type == "CreditNote" and "IRR_TYPE" in codes_err:
        problemes.append(
            "PIPELINE BROKEN — CreditNote retourne IRR_TYPE au lieu de UNSUPPORTED_DOCUMENT_TYPE"
        )

    # Règle 3 — CreditNote ne doit pas retourner IRR_SYNTAX
    if doc_type == "CreditNote" and "IRR_SYNTAX" in codes_err:
        problemes.append(
            "PIPELINE BROKEN — CreditNote validé contre XSD Invoice (IRR_SYNTAX retourné)"
        )

    # Règle 4 — xsd_used doit être renseigné si Invoice rejetée par XSD
    if "IRR_SYNTAX" in codes_err and rapport.get("xsd_used") is None:
        problemes.append(
            "PIPELINE WARNING — xsd_used est null alors que IRR_SYNTAX présent"
        )

    return problemes


# ------------------------------------------------------------------ #
#  Runner principal
# ------------------------------------------------------------------ #

def run_tous_les_tests() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    resultats_globaux = {
        "PASS":          [],
        "REJECT_XSD":    [],
        "REJECT_RULES":  [],
        "REJECT_INPUT":  [],
        "UNSUPPORTED":   [],
        "ERROR":         [],
    }
    problemes_pipeline = []

    for categorie, dossier in DOSSIERS.items():
        if not os.path.exists(dossier):
            print(f"\n⚠️  Dossier manquant : {dossier}")
            continue

        fichiers = [
            f for f in os.listdir(dossier)
            if f.endswith(".xml")
        ]

        if not fichiers:
            print(f"\n⚠️  Aucun fichier XML dans : {dossier}")
            continue

        print(f"\n\n{'#'*70}")
        print(f"# CATEGORIE : {categorie.upper()}")
        print(f"# Dossier   : {dossier}")
        print(f"# Fichiers  : {len(fichiers)}")
        print(f"{'#'*70}")

        for nom in sorted(fichiers):
            filepath = os.path.join(dossier, nom)
            try:
                rapport = validate_invoice(
                    filepath,
                    output_dir=OUTPUT_DIR
                )
                afficher_rapport(filepath, rapport, categorie)

                # Vérification cohérence pipeline
                pbs = verifier_coherence(rapport, filepath)
                if pbs:
                    print(f"\n  ⚠️  PROBLÈMES PIPELINE DÉTECTÉS :")
                    for pb in pbs:
                        print(f"     → {pb}")
                    problemes_pipeline.append({
                        "fichier": nom,
                        "problemes": pbs
                    })

                resultat = interpret(rapport, categorie)
                resultats_globaux[resultat].append(nom)

            except Exception as ex:
                print(f"\n💥 EXCEPTION sur {nom} : {ex}")
                resultats_globaux["ERROR"].append(nom)
                problemes_pipeline.append({
                    "fichier": nom,
                    "problemes": [f"Exception Python : {str(ex)}"]
                })

    # ----------------------------------------------------------------
    #  Résumé final
    # ----------------------------------------------------------------
    print(f"\n\n{'='*70}")
    print("RÉSUMÉ FINAL")
    print(f"{'='*70}")

    total = sum(len(v) for v in resultats_globaux.values())
    print(f"\nTotal fichiers testés : {total}")
    print()

    labels = {
        "PASS":         "✅  Acceptés (250)",
        "REJECT_XSD":   "❌  Rejetés XSD",
        "REJECT_RULES": "⚠️   Rejetés règles métier",
        "REJECT_INPUT": "🔶  Rejetés entrée",
        "UNSUPPORTED":  "🔵  Non supportés",
        "ERROR":        "💥  Erreurs / exceptions",
    }
    for key, label in labels.items():
        noms = resultats_globaux[key]
        if noms:
            print(f"  {label} : {len(noms)}")
            for n in noms:
                print(f"      - {n}")

    if problemes_pipeline:
        print(f"\n\n{'!'*70}")
        print("⚠️  PROBLÈMES PIPELINE DÉTECTÉS")
        print(f"{'!'*70}")
        for pb in problemes_pipeline:
            print(f"\n  Fichier : {pb['fichier']}")
            for p in pb["problemes"]:
                print(f"    → {p}")
        print(f"\n  ❌ Pipeline NON stable — voir les problèmes ci-dessus.")
    else:
        print(f"\n  ✅ Pipeline stable — aucun problème de cohérence détecté.")

    print(f"\nRapports JSON sauvegardés dans : {OUTPUT_DIR}")
    print()


# ------------------------------------------------------------------ #
#  Entrée
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    run_tous_les_tests()