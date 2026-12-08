"""Garde-fous de déploiement (retour TP3, § 9) : chaque condition manquante doit bloquer.

Les contextes imitent les réponses d'Azure (az account show, az rest sur l'abonnement,
az policy assignment list, az role assignment list, az group show) : aucun appel réel.
"""

import copy
import importlib.util
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "azure" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gf = _load("garde_fous", "garde_fous.py")
TODAY = date(2026, 12, 8)
SUB = "00000000-0000-0000-0000-00000000abcd"

GOOD = {
    "compte": {"id": SUB, "state": "Enabled", "name": "Azure for Students"},
    "abonnement": {"subscriptionPolicies": {"quotaId": "AzureForStudents_2018-01-01", "spendingLimit": "On"}},
    "politiques": [{"nom": "Allowed resource deployment regions",
                    "parameters": {"listOfAllowedLocations": {"value": ["francecentral", "swedencentral"]}}}],
    "roles": ["Owner"],
    "groupe": None,
    "prevol_ok": True,
    "garde_fous_financiers": {"budget": "non_pris_en_charge", "destinataire_alertes": "moi@ecole.fr",
                              "message": "Cost Management ne prend pas en charge cette offre"},
    "parametres": {"phase": "avant_calcul", "abonnement_attendu": SUB, "region": "francecentral",
                   "credit_restant_usd": 88.5, "fin_credit": "2027-10-30", "expire_le": "2027-10-30",
                   "email_alertes": "moi@ecole.fr"},
}


def _ctx(**changes):
    ctx = copy.deepcopy(GOOD)
    for path, value in changes.items():
        node = ctx
        keys = path.split("__")
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = value
    return ctx


def test_everything_in_place_is_go():
    res = gf.decide(_ctx(), TODAY)
    assert res["decision"] == "GO" and res["bloquants"] == []


@pytest.mark.parametrize(("change", "blocking"), [
    ({"compte__state": "Disabled"}, "G1"),
    ({"parametres__abonnement_attendu": "11111111-0000-0000-0000-000000000000"}, "G1"),   # mauvais abonnement actif
    ({"parametres__abonnement_attendu": ""}, "G1"),                                       # attendu non renseigné
    ({"abonnement__subscriptionPolicies__quotaId": "PayAsYouGo_2014-09-01"}, "G2"),
    ({"abonnement__subscriptionPolicies__spendingLimit": "Off"}, "G3"),                   # facturation possible
    ({"parametres__region": "westeurope"}, "G4"),
    ({"roles": ["Contributor"]}, "G5"),                                                   # ne peut pas attribuer les rôles
    ({"roles": ["Reader"]}, "G5"),
    ({"groupe": {"name": "rg-auroracast-tp3", "tags": {"projet": "autre"}}}, "G6"),         # groupe d'un autre projet
    ({"parametres__credit_restant_usd": 4.0}, "G7"),
    ({"parametres__credit_restant_usd": None}, "G7"),                                     # relevé non fait
    ({"parametres__fin_credit": "2026-12-01"}, "G7"),                                     # crédit déjà expiré
    ({"parametres__expire_le": "2028-01-01"}, "G7"),                                      # fin prévue après le crédit
    ({"prevol_ok": False}, "G8"),
    ({"garde_fous_financiers__destinataire_alertes": "autre@exemple.fr"}, "G9"),          # mauvais destinataire
    ({"garde_fous_financiers__budget": "echec"}, "G9"),
    ({"garde_fous_financiers": None}, "G9"),
])
def test_each_missing_guard_blocks(change, blocking):
    res = gf.decide(_ctx(**change), TODAY)
    assert res["decision"] == "NO-GO" and blocking in res["bloquants"]


def test_budget_created_or_refused_by_offer_are_both_accepted():
    assert gf.decide(_ctx(garde_fous_financiers__budget="cree"), TODAY)["decision"] == "GO"
    assert gf.decide(_ctx(), TODAY)["decision"] == "GO"                       # refus constaté (Azure for Students)


def test_first_phase_does_not_wait_for_financial_guards():
    """Avant de les déployer, G9 ne peut pas être vert : il ne bloque que la phase de calcul."""
    res = gf.decide(_ctx(garde_fous_financiers=None, parametres__phase="avant_garde_fous"), TODAY)
    assert res["decision"] == "GO" and next(c for c in res["controles"] if c["id"] == "G9")["statut"] == "echec"


def test_allowed_locations_intersection_and_no_policy():
    pol = [{"parameters": {"listOfAllowedLocations": {"value": ["francecentral", "westeurope"]}}},
           {"parameters": {"listOfAllowedLocations": {"value": ["France Central"]}}}]
    assert gf.allowed_locations(pol) == ["francecentral"]
    assert gf.allowed_locations([{"parameters": {}}]) is None
    assert gf.decide(_ctx(politiques=[]), TODAY)["decision"] == "GO"          # aucune restriction


def test_main_exit_codes(tmp_path):
    import json
    ok, bad = tmp_path / "ok.json", tmp_path / "bad.json"
    ctx_ok = _ctx(parametres__fin_credit="2099-01-01")
    ok.write_text(json.dumps(ctx_ok), encoding="utf-8")
    bad.write_text(json.dumps(_ctx(abonnement__subscriptionPolicies__spendingLimit="Off")), encoding="utf-8")
    assert gf.main(["x", str(ok), str(tmp_path / "decision.json")]) == 0
    assert gf.main(["x", str(bad)]) == 1
    assert json.loads((tmp_path / "decision.json").read_text(encoding="utf-8"))["decision"] == "GO"


# ------------------------------------------------------------------ C13 : ordre des étapes du script
pf = _load("preflight_tp3", "preflight_tp3.py")
SCRIPT = (ROOT / "azure" / "deploiement_azure.sh").read_text(encoding="utf-8")


def test_real_script_puts_guards_first():
    ok, detail = pf._c13(SCRIPT)
    assert ok, detail


def test_c13_detects_resource_created_before_the_decision():
    moved = "az group create -n rg-avant\n" + SCRIPT                 # création avant toute décision
    ok, detail = pf._c13(moved)
    assert not ok and detail["decision_avant_toute_creation"] is False


def test_c13_detects_missing_stop_on_no_go():
    ok, detail = pf._c13(SCRIPT.replace('[ "$GO1" = true ] ||', '# (arrêt retiré)'))
    assert not ok and detail["arret_si_no_go"] is False
