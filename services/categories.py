"""Catégories et libellés selon le profil utilisateur.

Les trois profils partagent le même moteur financier ; seules les catégories
proposées et les libellés changent.
"""

from __future__ import annotations

STUDENT = "student"
INDIVIDUAL = "individual"
BUSINESS = "business"

PROFILE_LABELS = {
    STUDENT: "Étudiant",
    INDIVIDUAL: "Particulier",
    BUSINESS: "Entreprise / freelance",
}

INCOME_CATEGORIES = {
    STUDENT: ["Bourse", "Aide familiale", "Job étudiant", "Autres revenus"],
    INDIVIDUAL: ["Salaire", "Revenus variables", "Remboursement", "Autres revenus"],
    BUSINESS: ["Ventes", "Encaissements clients", "Autres revenus"],
}

EXPENSE_CATEGORIES = {
    STUDENT: ["Logement", "Alimentation", "Transport", "Études",
              "Loisirs", "Santé", "Téléphone & internet", "Autres dépenses"],
    INDIVIDUAL: ["Logement", "Factures & abonnements", "Alimentation", "Transport",
                 "Loisirs", "Santé", "Shopping", "Autres dépenses"],
    BUSINESS: ["Fournisseurs", "Salaires", "Loyer", "Logiciels & abonnements",
               "Marketing", "Transport", "Impôts & taxes", "Autres charges"],
}

# Catégories de revenus considérées comme chiffre d'affaires pour une activité professionnelle.
SALES_CATEGORIES = frozenset({"Ventes", "Encaissements clients"})


def profile_label(profile: str) -> str:
    return PROFILE_LABELS.get(profile, profile)


def income_categories(profile: str, extra: list[str] | tuple[str, ...] = ()) -> list[str]:
    base = INCOME_CATEGORIES.get(profile, INCOME_CATEGORIES[STUDENT])
    return list(dict.fromkeys([*base, *extra]))


def expense_categories(profile: str, extra: list[str] | tuple[str, ...] = ()) -> list[str]:
    base = EXPENSE_CATEGORIES.get(profile, EXPENSE_CATEGORIES[STUDENT])
    return list(dict.fromkeys([*base, *extra]))


def category_options(profile: str, extra: list[str] | tuple[str, ...] = ()) -> list[str]:
    """Liste sans doublon : revenus puis dépenses, dans l'ordre du profil, puis catégories personnalisées."""
    seen: list[str] = []
    for name in income_categories(profile) + expense_categories(profile) + list(extra):
        if name not in seen:
            seen.append(name)
    return seen
