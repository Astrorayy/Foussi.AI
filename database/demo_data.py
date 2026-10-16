"""Données de démonstration.

Ces données sont FICTIVES. Elles n'appartiennent à aucune personne réelle et sont
réservées aux comptes de démonstration, clairement identifiés dans l'interface.
La génération est déterministe (graine fixe) pour des captures et tests reproductibles.
"""

from __future__ import annotations

import calendar
import random
from datetime import date, timedelta

from database import repositories as repo
from services.categories import BUSINESS, INDIVIDUAL, STUDENT
from services.finance_engine import EXPENSE, INCOME, shift_months

HISTORY_MONTHS = 3
UPCOMING_DAYS = 45

# Récurrences : (catégorie, montant MAD, jour du mois, description)
# Variables : (catégorie, probabilité par jour, montant min MAD, montant max MAD, description)
PROFILE_SCENARIOS = {
    STUDENT: {
        "recurring": [
            (INCOME, "Bourse", 1200, 1, "Bourse mensuelle (démo)"),
            (INCOME, "Aide familiale", 500, 5, "Aide familiale (démo)"),
            (EXPENSE, "Logement", 1500, 5, "Loyer chambre (démo)"),
            (EXPENSE, "Téléphone & internet", 150, 10, "Forfait mobile et internet (démo)"),
        ],
        "variable": [
            (INCOME, "Job étudiant", 0.12, 250, 400, "Vacation (démo)"),
            (EXPENSE, "Alimentation", 0.45, 25, 90, "Courses (démo)"),
            (EXPENSE, "Transport", 0.30, 10, 30, "Transport (démo)"),
            (EXPENSE, "Loisirs", 0.12, 30, 150, "Sorties (démo)"),
            (EXPENSE, "Études", 0.05, 40, 200, "Fournitures (démo)"),
        ],
        "budgets": {"Alimentation": 1200, "Loisirs": 350, "Transport": 300},
        "goals": [("Voyage de fin d'année", 4000, 1600, 180), ("Ordinateur portable", 6000, 2500, 300)],
        "planned": [],
        "seed": 11,
    },
    INDIVIDUAL: {
        "recurring": [
            (INCOME, "Salaire", 8000, 28, "Salaire (démo)"),
            (EXPENSE, "Logement", 3500, 5, "Loyer (démo)"),
            (EXPENSE, "Factures & abonnements", 450, 12, "Électricité et eau (démo)"),
            (EXPENSE, "Factures & abonnements", 250, 15, "Internet (démo)"),
        ],
        "variable": [
            (INCOME, "Revenus variables", 0.05, 500, 1500, "Prime ponctuelle (démo)"),
            (EXPENSE, "Alimentation", 0.40, 60, 250, "Courses (démo)"),
            (EXPENSE, "Transport", 0.35, 20, 80, "Carburant et transport (démo)"),
            (EXPENSE, "Loisirs", 0.15, 50, 300, "Sorties (démo)"),
            (EXPENSE, "Shopping", 0.06, 100, 600, "Achats (démo)"),
            (EXPENSE, "Santé", 0.04, 80, 300, "Pharmacie (démo)"),
        ],
        "budgets": {"Alimentation": 2500, "Loisirs": 800, "Shopping": 500},
        "goals": [("Fonds d'urgence", 30000, 12000, 365), ("Apport véhicule", 60000, 18000, 540)],
        "planned": [(EXPENSE, "Factures & abonnements", 900, 12, "Assurance auto (démo)")],
        "seed": 22,
    },
    BUSINESS: {
        "recurring": [
            (EXPENSE, "Loyer", 2000, 1, "Loyer bureau (démo)"),
            (EXPENSE, "Logiciels & abonnements", 350, 3, "Abonnements logiciels (démo)"),
            (EXPENSE, "Salaires", 3000, 25, "Salaire assistant (démo)"),
        ],
        "variable": [
            (INCOME, "Ventes", 0.30, 300, 1500, "Vente de produits (démo)"),
            (INCOME, "Encaissements clients", 0.10, 2000, 8000, "Facture client payée (démo)"),
            (EXPENSE, "Fournisseurs", 0.25, 200, 1500, "Achat fournisseur (démo)"),
            (EXPENSE, "Transport", 0.20, 50, 200, "Déplacements (démo)"),
            (EXPENSE, "Marketing", 0.08, 100, 800, "Publicité (démo)"),
        ],
        "budgets": {"Fournisseurs": 8000, "Marketing": 1000, "Logiciels & abonnements": 500},
        "goals": [("Réserve de trésorerie", 50000, 18000, 240)],
        "planned": [
            (INCOME, "Encaissements clients", 4500, 10, "Facture client à encaisser (démo)"),
            (EXPENSE, "Fournisseurs", 1800, 6, "Paiement fournisseur (démo)"),
        ],
        "seed": 33,
    },
}

DEMO_EMAILS = {
    STUDENT: "demo.etudiant@smartbudget.local",
    INDIVIDUAL: "demo.particulier@smartbudget.local",
    BUSINESS: "demo.entreprise@smartbudget.local",
}
DEMO_NAMES = {
    STUDENT: "Compte démo · Étudiant",
    INDIVIDUAL: "Compte démo · Particulier",
    BUSINESS: "Compte démo · Entreprise",
}


def _day_in_month(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def seed_demo_account(user_id: int, profile: str, today: date | None = None) -> None:
    """Remplit un compte de démonstration. Les opérations futures sont planifiées, pas enregistrées."""
    today = today or date.today()
    scenario = PROFILE_SCENARIOS[profile]
    rng = random.Random(scenario["seed"])
    start = shift_months(today, -HISTORY_MONTHS)

    day = start
    while day <= today:
        for tx_type, category, amount, dom, description in scenario["recurring"]:
            if day == _day_in_month(day.year, day.month, dom):
                repo.add_transaction(user_id, tx_type, int(amount * 100), category, day, description)
        for tx_type, category, probability, low, high, description in scenario["variable"]:
            if rng.random() < probability:
                cents = rng.randrange(low * 2, high * 2 + 1) * 50
                repo.add_transaction(user_id, tx_type, cents, category, day, description)
        day += timedelta(days=1)

    for offset in range(1, UPCOMING_DAYS + 1):
        upcoming = today + timedelta(days=offset)
        for tx_type, category, amount, dom, description in scenario["recurring"]:
            if upcoming == _day_in_month(upcoming.year, upcoming.month, dom):
                repo.add_planned(user_id, tx_type, int(amount * 100), category, upcoming, description)

    for tx_type, category, amount, days_ahead, description in scenario["planned"]:
        repo.add_planned(user_id, tx_type, int(amount * 100), category, today + timedelta(days=days_ahead), description)

    month_key = today.strftime("%Y-%m")
    for category, amount in scenario["budgets"].items():
        repo.upsert_budget(user_id, category, month_key, int(amount * 100))

    for name, target, saved, days in scenario["goals"]:
        repo.add_goal(user_id, name, int(target * 100), int(saved * 100), today + timedelta(days=days))


def reset_demo_account(user_id: int, profile: str, today: date | None = None) -> None:
    repo.delete_user_data(user_id)
    seed_demo_account(user_id, profile, today)
