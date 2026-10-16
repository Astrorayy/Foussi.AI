# Instructions pour les agents de développement

Ce fichier guide toute personne ou tout agent qui modifie SmartBudget AI.

## Principes non négociables

1. **Les calculs sont en Python, jamais dans le modèle de langage.** Tout montant affiché ou cité par l'assistant
   provient d'un outil de `services/ai_agent.py` qui appelle le moteur financier.
2. **Montants en centimes entiers** (`int`). Pas de `float` pour les montants. Devise : **MAD**, formatée par `services/money.format_mad`.
3. **Séparation des couches** :
   - `services/` n'importe jamais Streamlit. Seuls `services/auth.py` et `services/ai_agent.py` accèdent à la base
     (via `database/repositories.py`). Le moteur de calcul `finance_engine.py` et `forecasting.py` restent purs.
   - `database/` ne contient que de l'accès aux données.
   - `pages/` et `components/` contiennent l'interface et n'effectuent aucun calcul financier.
4. **Isolation des données** : toute requête sur des données utilisateur filtre par `user_id`.
5. **Requêtes SQL paramétrées uniquement.** Aucune saisie utilisateur n'est concaténée dans une requête.
6. **Les simulations et l'assistant sont en lecture seule.** Aucune écriture sans action explicite d'un utilisateur.
7. **Aucun secret dans le code, les journaux ou l'interface.** La clé API vient de `.env`.
8. **Données de démonstration toujours étiquetées** comme fictives dans l'interface.

## Conventions

- Identifiants de code en anglais ; textes destinés à l'utilisateur en français.
- Les règles financières sont documentées dans `docs/hypotheses_previsions.md`. Toute modification d'une règle doit mettre cette page à jour.
- Ajouter un test pour toute règle de calcul, toute validation et toute contrainte de sécurité modifiée.
- Ne pas utiliser `use_container_width` : utiliser `width="stretch"` (API Streamlit actuelle).

## Vérifications avant de terminer une tâche

```bash
pytest
streamlit run app.py     # vérifier la page modifiée en mode démonstration
```

## Structure

Voir la section « Structure du projet » du README.
