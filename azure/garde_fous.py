"""AuroraCast · garde-fous avant tout déploiement réel sur Azure (GO / NO-GO).

    python3 azure/garde_fous.py contexte.json [decision.json]

Le script de déploiement collecte, en lecture seule, les réponses d'Azure (abonnement, politiques,
rôles, groupe de ressources, garde-fous financiers) et les relevés saisis à la main (crédit restant,
date de fin), puis appelle ce programme. Il n'appelle jamais Azure lui-même : la décision est donc
testable sans compte (tests/test_garde_fous.py).

Code de sortie : 0 = GO, 1 = NO-GO. Une variable DRY_RUN=0 ne suffit jamais : sans GO, le script
s'arrête avant de créer quoi que ce soit.

Garde-fous :
  G1  abonnement actif, et celui attendu (identifiant donné par EXPECTED_SUBSCRIPTION)
  G2  offre Azure for Students (quotaId de l'abonnement)
  G3  limite de dépense active (spendingLimit = On) : crédit épuisé = arrêt, jamais de facturation
  G4  région autorisée par les politiques de l'abonnement
  G5  droits suffisants pour créer les ressources ET attribuer les rôles (sans plus)
  G6  groupe de ressources absent ou déjà marqué comme celui du projet
  G7  crédit restant et date de fin relevés sur le portail, suffisants pour la période prévue
  G8  prévol local au vert (rapport de azure/preflight_tp3.py)
  G9  garde-fous financiers en place AVANT les ressources de calcul : destinataire des alertes
      vérifié, et budget créé ou refus de l'offre constaté (Azure for Students)
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

MIN_CREDIT_USD = 10.0
STUDENT_QUOTA_PREFIX = "AzureForStudents"
# Rôles qui permettent de créer les ressources et d'attribuer les rôles du modèle Bicep
CREATE_ROLES = {"Owner", "Contributor"}
ASSIGN_ROLES = {"Owner", "User Access Administrator", "Role Based Access Control Administrator"}


def _g(id_, libelle, ok, detail):
    return {"id": id_, "controle": libelle, "statut": "ok" if ok else "echec", "detail": detail}


def allowed_locations(policies: list[dict]) -> list[str] | None:
    """Régions autorisées par les politiques affectées ; None = aucune restriction trouvée."""
    found = None
    for p in policies or []:
        params = p.get("parameters") or {}
        for key, val in params.items():
            if "location" in key.lower() and isinstance(val, dict) and isinstance(val.get("value"), list):
                regions = {str(r).lower().replace(" ", "") for r in val["value"]}
                found = regions if found is None else found & regions      # plusieurs politiques : intersection
    return sorted(found) if found is not None else None


def decide(ctx: dict, today: date | None = None) -> dict:
    today = today or date.today()
    p = ctx.get("parametres", {})
    acc, sub = ctx.get("compte") or {}, ctx.get("abonnement") or {}
    pol = sub.get("subscriptionPolicies") or {}
    checks = []

    expected = (p.get("abonnement_attendu") or "").lower()
    sub_id = (acc.get("id") or "").lower()
    checks.append(_g("G1", "Abonnement actif et attendu", acc.get("state") == "Enabled" and bool(expected)
                     and sub_id == expected,
                     {"etat": acc.get("state"), "attendu_renseigne": bool(expected),
                      "correspond": bool(expected) and sub_id == expected}))
    quota = pol.get("quotaId") or ""
    checks.append(_g("G2", "Offre Azure for Students", quota.startswith(STUDENT_QUOTA_PREFIX), {"quotaId": quota}))
    checks.append(_g("G3", "Limite de dépense active (pas de facturation au-delà du crédit)",
                     pol.get("spendingLimit") == "On", {"spendingLimit": pol.get("spendingLimit")}))

    region = (p.get("region") or "").lower()
    allowed = allowed_locations(ctx.get("politiques"))
    checks.append(_g("G4", "Région autorisée par les politiques", bool(region) and (allowed is None or region in allowed),
                     {"region": region, "autorisees": allowed if allowed is not None else "aucune restriction"}))

    roles = set(ctx.get("roles") or [])
    checks.append(_g("G5", "Droits suffisants (créer et attribuer les rôles)",
                     bool(roles & CREATE_ROLES) and bool(roles & ASSIGN_ROLES), {"roles": sorted(roles)}))

    grp = ctx.get("groupe")
    tags = (grp or {}).get("tags") or {}
    checks.append(_g("G6", "Groupe de ressources absent ou celui du projet",
                     grp is None or tags.get("projet") == "auroracast",
                     {"existe": grp is not None, "etiquette_projet": tags.get("projet")}))

    credit, fin = p.get("credit_restant_usd"), p.get("fin_credit")
    expire = p.get("expire_le")
    try:
        fin_d = date.fromisoformat(fin) if fin else None
        exp_d = date.fromisoformat(expire) if expire else None
    except ValueError:
        fin_d = exp_d = None
    credit_ok = isinstance(credit, (int, float)) and credit >= MIN_CREDIT_USD
    dates_ok = fin_d is not None and fin_d > today and (exp_d is None or exp_d <= fin_d)
    checks.append(_g("G7", f"Crédit relevé ≥ {MIN_CREDIT_USD:.0f} $ et fin prévue avant la fin du crédit",
                     credit_ok and dates_ok, {"credit_restant_usd": credit, "fin_credit": fin, "expire_le": expire}))

    checks.append(_g("G8", "Prévol local au vert", ctx.get("prevol_ok") is True, {"prevol_ok": ctx.get("prevol_ok")}))

    fin_guard = ctx.get("garde_fous_financiers")
    if fin_guard is None:
        g9 = _g("G9", "Garde-fous financiers en place avant le calcul", False, "pas encore déployés")
    else:
        dest_ok = (fin_guard.get("destinataire_alertes") or "").lower() == (p.get("email_alertes") or "").lower() != ""
        budget = fin_guard.get("budget")                  # "cree" | "non_pris_en_charge" | "echec"
        g9 = _g("G9", "Garde-fous financiers en place avant le calcul",
                dest_ok and budget in ("cree", "non_pris_en_charge"),
                {"destinataire_verifie": dest_ok, "budget": budget, "message": fin_guard.get("message")})
    checks.append(g9)

    blocking = [c["id"] for c in checks if c["statut"] != "ok"]
    phase = p.get("phase", "avant_garde_fous")
    # Avant le déploiement des garde-fous financiers, G9 est attendu en échec : il ne bloque que la
    # phase suivante (ressources de calcul).
    if phase == "avant_garde_fous":
        blocking = [b for b in blocking if b != "G9"]
    return {"phase": phase, "decision": "GO" if not blocking else "NO-GO", "bloquants": blocking, "controles": checks}


def main(argv: list[str]) -> int:
    ctx = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    res = decide(ctx)
    if len(argv) > 2:
        Path(argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in res["controles"]:
        print(f"[{c['statut']:5}] {c['id']} {c['controle']}")
    print(f"\nPhase {res['phase']} : {res['decision']}" + (f" (bloquants : {', '.join(res['bloquants'])})"
                                                          if res["bloquants"] else ""))
    return 0 if res["decision"] == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
