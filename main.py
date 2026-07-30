# main.py
# Point d'entrée en ligne de commande
# Usage : python main.py chemin/vers/facture.xml

import sys
import json
from pipeline.validator import validate_invoice


def main():
    if len(sys.argv) < 2:
        print("Usage : python main.py <chemin_vers_facture.xml>")
        print("Exemple : python main.py data/valid/ubl_valide_complet.xml")
        sys.exit(1)

    filepath = sys.argv[1]
    print(f"\nValidation de : {filepath}")
    print("-" * 50)

    rapport = validate_invoice(filepath)

    # Affichage du résultat
    statut = rapport["statut"]
    code = rapport["code_statut"]
    nb_erreurs = rapport["nb_erreurs"]

    if code == 250:
        print(f"STATUT : {statut} (code {code})")
        print("Aucune erreur détectée.")
    else:
        print(f"STATUT : {statut} (code {code})")
        print(f"{nb_erreurs} erreur(s) détectée(s) :\n")
        for err in rapport["erreurs"]:
            regle = err.get("regle", "")
            message = err.get("message", "")
            recommandation = err.get("recommandation", "")
            print(f"  [{regle}] {message}")
            print(f"  -> {recommandation}\n")

    if rapport.get("score_anomalie") is not None:
        score = rapport["score_anomalie"]
        interpretation = rapport["interpretation_anomalie"]
        print(f"Score anomalie : {score}")
        print(f"Interprétation : {interpretation}")

    filepath_rapport = rapport.get("_filepath", "")
    if filepath_rapport:
        print(f"\nRapport JSON sauvegardé : {filepath_rapport}")


if __name__ == "__main__":
    main()