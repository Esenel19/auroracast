"""Bilan des 4 expériences : lit les JSON sauvegardés et écrit un tableau comparatif.

    python3 tp4a/experiences/bilan.py experiences          # dossier des résultats
"""

import json
import sys
from pathlib import Path


def _load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _v(m, key):
    v = m["modele"]["validation"].get(key) if m else None
    return "—" if v is None else f"{v:.4f}"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0] if argv else "experiences")
    rows, summary = [], {}

    ref = _load(root / "reference" / "metrics.json")
    for name, label in [("A_taux_0.05", "A — taux 0,05"), ("reference", "A — taux 0,5 (référence)"),
                        ("A_taux_5", "A — taux 5")]:
        m = _load(root / name / "metrics.json")
        if m:
            conv = m["convergence"]
            rows.append((label, _v(m, "pr_auc"), _v(m, "brier"), _v(m, "log_loss"), _v(m, "f1"),
                         f"{conv['historique'][-1]['cout']:.4f}", f"{conv['historique'][-1]['norme_gradient']:.2e}"))
            summary[name] = {"pr_auc": m["modele"]["validation"]["pr_auc"], "brier": m["modele"]["validation"]["brier"],
                             "cout_final": conv["historique"][-1]["cout"],
                             "norme_gradient_finale": conv["historique"][-1]["norme_gradient"],
                             "iterations": conv["iterations_faites"], "arret": conv["arret"]}
    m = _load(root / "B_sans_f107" / "metrics.json")
    if m:
        rows.append(("B — sans f107", _v(m, "pr_auc"), _v(m, "brier"), _v(m, "log_loss"), _v(m, "f1"), "", ""))
        model = _load(root / "B_sans_f107" / "model.json")
        summary["B_sans_f107"] = {"pr_auc": m["modele"]["validation"]["pr_auc"],
                                  "brier": m["modele"]["validation"]["brier"],
                                  "nombre_de_poids": len(model["poids"]) + 1 if model else None}
    d = _load(root / "D_baseline_kp.json")
    if d:
        v = d["validation"]
        rows.append(("D — fréquence sachant le Kp actuel", f"{v['pr_auc']:.4f}", f"{v['brier']:.4f}",
                     f"{v['log_loss']:.4f}", f"{v['f1']:.4f}", "", ""))
        summary["D_baseline_kp"] = {"pr_auc": v["pr_auc"], "brier": v["brier"], "f1": v["f1"]}
    if ref:
        for k, label in [("frequence_historique", "Réf. fréquence historique"),
                         ("climatologie_mensuelle", "Réf. climatologie mensuelle")]:
            b = ref["references"]["validation"][k]
            rows.append((label, f"{b['pr_auc']:.4f}", f"{b['brier']:.4f}", f"{b['log_loss']:.4f}",
                         f"{b['f1']:.4f}", "", ""))
    c = root / "C_erreur.txt"
    summary["C_donnee_invalide"] = {
        "message": c.read_text(encoding="utf-8", errors="replace").strip() if c.exists() else None,
        "aucun_fichier_ecrit": not (root / "C_invalide").exists(),
    }

    head = "| Expérience | PR AUC | Brier | log-loss | F1 | coût final | norme du gradient |"
    lines = ["# Bilan des expériences (validation 2022-2023, horizon 24 h)", "", head,
             "| --- | --- | --- | --- | --- | --- | --- |"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    lines += ["", f"C — donnée invalide : {summary['C_donnee_invalide']['message']}",
              f"Aucun fichier écrit pour le CSV invalide : {summary['C_donnee_invalide']['aucun_fichier_ecrit']}"]
    (root / "bilan.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (root / "bilan.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
