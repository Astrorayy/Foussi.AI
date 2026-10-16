# SmartBudget AI

Plateforme de gestion financière intelligente pour étudiants, particuliers et petites entreprises ou freelances.
Elle transforme vos opérations en indicateurs clairs, prévisions, alertes, simulations de scénarios et
recommandations, avec un assistant IA. **Tous les montants sont en dirhams (MAD).**

## Fonctionnalités

- **Vue d'ensemble** : revenus, dépenses, solde actuel, solde prévisionnel, alertes et recommandations.
- **Transactions** : ajout, modification, suppression (avec confirmation), recherche, filtres par période, type et catégorie.
- **Budgets** : limite mensuelle par catégorie, taux de consommation, dépassements, suggestions.
- **Prévisions** : projection du solde à 30, 60 ou 90 jours, opérations planifiées, trésorerie professionnelle.
- **Simulateur** : achat, revenu, réduction de dépenses, décalage d'encaissement, paiement fournisseur. Lecture seule.
- **Objectifs** : montant cible, épargne déjà réalisée, échéance, épargne mensuelle nécessaire.
- **Assistant IA** : questions en français, réponses fondées sur des calculs Python. Mode démonstration sans clé API.
- **Paramètres** : profil, mot de passe, export CSV, suppression des données.

## Installation

Prérequis : Python 3.10 ou plus récent.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

## Configuration

```bash
copy .env.example .env            # Windows
# cp .env.example .env            # macOS / Linux
```

Renseignez `ANTHROPIC_API_KEY` dans `.env` pour activer l'assistant IA. Sans clé, l'application fonctionne
entièrement ; l'assistant passe en **mode démonstration** (réponses calculées localement, clairement signalées).

| Variable | Rôle | Défaut |
|---|---|---|
| `ANTHROPIC_API_KEY` | Clé API (facultative) | vide |
| `ANTHROPIC_MODEL` | Modèle utilisé | `claude-sonnet-4-5` |
| `AI_TIMEOUT_SECONDS` | Délai maximal d'attente de l'API | `30` |
| `SMARTBUDGET_DB_PATH` | Emplacement de la base SQLite | `data/smartbudget.db` |

## Lancement

```bash
streamlit run app.py
```

L'application s'ouvre sur `http://localhost:8501`. La base SQLite et ses tables sont créées automatiquement.

Pour essayer l'application sans rien saisir, ouvrez l'onglet **Démonstration** et choisissez un profil.
Les données de démonstration sont **fictives** et signalées dans l'interface.

## Tests

```bash
pytest
```

Les tests couvrent : montants et formats MAD, soldes, périodes, catégories, budgets, objectifs, prévisions,
trésorerie professionnelle, simulations sans modification des données, isolation entre utilisateurs,
contraintes SQL, hachage des mots de passe et comportement de l'assistant (outils autorisés, erreurs API).

## Structure du projet

```
app.py                  Point d'entrée : connexion, navigation
pages/                  Une page par section (dashboard, transactions, budgets, forecasts, goals, ai_assistant, settings)
services/
  money.py              Montants en centimes, parsing et formatage MAD
  finance_engine.py     Calculs purs : soldes, périodes, catégories, budgets, objectifs, validations
  forecasting.py        Prévisions, trésorerie, simulations (lecture seule)
  analytics.py          Alertes et recommandations
  ai_agent.py           Assistant : outils Python autorisés, boucle d'appels, mode démonstration
  llm_client.py         Client HTTP minimal de l'API IA, erreurs traduites
  auth.py               Comptes, hachage PBKDF2, comptes de démonstration
  categories.py         Catégories par profil
  models.py, config.py, formatting.py
database/
  schema.sql            Tables, contraintes, index
  connection.py         Connexion SQLite, initialisation automatique
  repositories.py       Requêtes paramétrées, filtrées par user_id
  demo_data.py          Génération déterministe des données de démonstration
components/             Thème, barre latérale, cartes, graphiques Plotly, formulaires
tests/                  Tests automatisés (pytest)
docs/hypotheses_previsions.md   Hypothèses des prévisions et des simulations
```

## Sécurité et limites du prototype

- Les mots de passe sont hachés (PBKDF2-HMAC-SHA256, 310 000 itérations, sel aléatoire). Ils ne sont jamais stockés en clair.
- Chaque requête sur des données utilisateur filtre par `user_id`. Des tests vérifient l'isolation.
- Les requêtes SQL sont paramétrées. Les contraintes `CHECK` empêchent les montants nuls ou négatifs.
- La clé API n'est jamais affichée ni journalisée.
- L'assistant ne peut ni virer, ni payer, ni modifier de données. Ses outils sont en lecture seule.

**Avant tout déploiement public**, il faudra au minimum :
- ajouter une limitation des tentatives de connexion et une gestion des sessions côté serveur ;
- servir l'application en HTTPS et protéger la base (ou migrer vers PostgreSQL) ;
- remplacer les comptes de démonstration accessibles sans mot de passe par un environnement séparé ;
- ajouter une politique de sauvegarde, de journalisation et de conformité aux règles de protection des données personnelles ;
- faire relire les calculs et les textes juridiques (ce logiciel n'est pas un conseil financier).

## Documentation

Les hypothèses des prévisions et des simulations sont détaillées dans [docs/hypotheses_previsions.md](docs/hypotheses_previsions.md).
