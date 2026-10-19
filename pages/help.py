"""Guide d'utilisation intégré : fonctionnement, exemples et questions fréquentes."""

from __future__ import annotations

import streamlit as st

from components import layout
from components.session import require_user
from components.theme import resolve_theme
from services.categories import profile_label

user = require_user()
resolve_theme(user)

layout.section(
    "Guide d'utilisation",
    "Comprendre chaque écran, interpréter les indicateurs et résoudre les blocages courants.",
)
st.markdown(
    f'<span class="sb-profile-pill">Profil {profile_label(user.profile)}</span>',
    unsafe_allow_html=True,
)
st.write("")

tabs = st.tabs([
    "Démarrage", "Transactions", "Budgets", "Objectifs", "Prévisions",
    "Analyses", "Assistant IA", "Paramètres", "Questions fréquentes",
])

with tabs[0]:
    st.markdown(
        """
**À quoi sert SmartBudget AI ?**
Suivre vos revenus et dépenses, comparer votre budget prévu aux dépenses réelles,
prévoir votre solde à venir et préparer vos objectifs d'épargne.

**Ordre conseillé pour commencer**

1. **Profil financier** : il détermine les catégories, les indicateurs et les couleurs.
   Modifiable à tout moment dans *Paramètres → Profil*.
2. **Comptes** : un compte « Compte principal » est créé automatiquement. Ajoutez vos
   autres comptes (épargne, espèces, carte) dans *Paramètres → Comptes*.
3. **Premières transactions** : enregistrez un revenu et quelques dépenses réelles.
4. **Budgets** : fixez une limite mensuelle par catégorie pour être alerté avant dépassement.
5. **Objectifs** : définissez un montant cible et une échéance.

**Comprendre les chiffres**

- Un **fait** est calculé uniquement sur vos opérations enregistrées.
- Une **estimation** provient du moteur de prévision ; elle est toujours signalée comme telle.
- Les montants sont stockés en centimes et affichés dans la devise choisie.
  Le prototype n'effectue **aucune conversion de change** entre devises.
        """
    )

with tabs[1]:
    st.markdown(
        """
**Ajouter une transaction**

Bouton *Nouvelle transaction*. Choisissez le type (revenu, dépense, transfert), le
montant, la date, la catégorie et le compte. Dans *Détails*, précisez le mode de paiement,
le statut, des tags et des notes. Pour un profil Entreprise, le champ *Client / fournisseur*
permet de rattacher l'opération à un tiers.

**Exemples**

- *Dépense* : `2026-10-05 · 450,00 · Alimentation · Courses de la semaine · Carte bancaire`.
- *Revenu* : `2026-10-01 · 6 500,00 · Salaire · Virement`.
- *Transfert* : `300,00` du *Compte principal* vers *Épargne* : neutre pour le solde global,
  mais visible sur chaque compte.

**Filtres** : période, type, catégorie, compte, mode de paiement, statut, tag, montant
minimum/maximum, recherche libre et tri. Les quatre cartes de synthèse se recalculent sur
les résultats filtrés, et l'export porte sur ces mêmes résultats.

**Import / export** : l'import CSV attend au minimum les colonnes `date` et `montant`
(séparateur `;` ou `,`). L'export est disponible en CSV et en Excel si `openpyxl` est installé.

**Suppression** : une confirmation explicite est toujours demandée. La duplication crée une
copie à la même date, à modifier ensuite si nécessaire.
        """
    )

with tabs[2]:
    st.markdown(
        """
**À quoi sert un budget ?** À fixer une limite mensuelle par catégorie de dépense et à
être alerté avant le dépassement.

**Créer un budget** : *Budgets → Définir un budget*, choisissez la catégorie et le montant
mensuel. Le même couple catégorie/mois est mis à jour si vous enregistrez à nouveau.

**Lecture des indicateurs**

- *Budget total prévu* : somme des limites du mois.
- *Déjà dépensé* : dépenses réelles enregistrées dans ces catégories.
- *Reste à dépenser* : différence ; un dépassement s'affiche en rouge.
- *Statuts* : chaque catégorie est *Maîtrisée*, *Proche* de la limite (seuil configurable
  dans les paramètres, 80 % par défaut) ou *Dépassée*.

**Historique** : le tableau et le graphique comparent les budgets prévus aux dépenses
réelles des six derniers mois.

**Problème fréquent** : un budget paraît faux ? Vérifiez la date des opérations et la
catégorie choisie : seules les dépenses de la catégorie et du mois comptent.
        """
    )

with tabs[3]:
    st.markdown(
        """
**Créer un objectif** : nom, montant cible, épargne déjà réalisée et échéance future.

**Exemples** : *Fonds d'urgence · 10 000 MAD · échéance dans 12 mois* ; *Voyage · 4 000 MAD ·
échéance dans 6 mois*.

**Progression** : la barre indique l'épargne réalisée sur le montant cible. Le montant
mensuel nécessaire est calculé à partir du reste à épargner et des mois restants.

**Mettre à jour** : ouvrez *Mettre à jour ou supprimer* sur la carte, saisissez le nouveau
montant épargné puis enregistrez. Un objectif atteint est signalé ; un objectif dont
l'échéance est passée apparaît en alerte.
        """
    )

with tabs[4]:
    st.markdown(
        """
**Ce que fait la projection** : elle part du solde actuel, retire la dépense moyenne
quotidienne estimée sur votre historique, puis applique les opérations planifiées.

**Indicateurs**

- *Prévu à J+30 / 60 / 90* : solde estimé à l'horizon choisi.
- *Point le plus bas* : position la plus basse estimée sur la période.
- *Risque de solde négatif* : première date estimée où le solde passerait sous zéro.
- *Fiabilité* : dépend du nombre de jours d'historique disponible.

**Opérations planifiées** : factures, échéances et encaissements à venir. Une opération
planifiée peut être marquée comme payée ou encaissée : elle devient alors une transaction
réelle et sort de la planification.

**Simulateur** : testez un achat, un revenu, une réduction de catégorie, un décalage
d'encaissement ou un paiement fournisseur. La simulation est temporaire et ne modifie
aucune donnée.
        """
    )

with tabs[5]:
    st.markdown(
        """
**Analyses** regroupe les tendances sur douze mois : revenus et dépenses par mois,
répartition des dépenses, épargne cumulée, comparaison avec la période précédente et
tendance quotidienne avec moyenne glissante sur sept jours.

**Interpréter**

- Un taux d'épargne négatif signifie que les dépenses dépassent les revenus sur la période.
- Une catégorie concentrant plus de 40 % des dépenses est le premier levier d'économie.
- La moyenne glissante lisse les gros achats ponctuels pour révéler la tendance réelle.

La dernière section reprend la prévision à 30 jours avec ses hypothèses détaillées.
        """
    )

with tabs[6]:
    st.markdown(
        """
**À quoi sert l'assistant ?** À expliquer votre situation financière à partir de vos
données et à suggérer des pistes pour réduire les dépenses ou atteindre un objectif.

**Questions utiles**

- Où est-ce que je dépense le plus ?
- Pourquoi mes dépenses ont-elles augmenté ce mois-ci ?
- Combien puis-je économiser ?
- Est-ce que je respecte mon budget ?
- Comment atteindre mon objectif d'épargne ?

**Fonctionnement** : les montants et calculs sont produits par le moteur financier
(local), jamais inventés par le modèle de langage. L'assistant est en lecture seule : il
ne peut ni créer, ni modifier, ni supprimer une opération.

**Sans clé API** : un mode démonstration local répond aux questions courantes. Il est
indiqué dans l'interface et ne transmet aucune donnée.
        """
    )

with tabs[7]:
    st.markdown(
        """
**Profil** : change les catégories, les indicateurs et les couleurs. Aucune donnée n'est
supprimée ; une confirmation est demandée.

**Apparence** : mode clair ou sombre, palette prédéfinie ou couleur principale personnalisée.
Le thème est appliqué à toutes les pages et restauré à la prochaine connexion.

**Devise** : modifie le libellé d'affichage uniquement (MAD par défaut). Aucune conversion
de change n'est effectuée : les montants numériques restent identiques.

**Comptes** : créez, renommez ou archivez vos comptes. Le solde de chaque compte tient
compte du solde initial et des transferts.

**Catégories** : ajoutez vos propres catégories de revenus ou de dépenses. Une catégorie
utilisée par une opération, un budget ou une opération planifiée ne peut pas être supprimée.

**Alertes et assistant** : réglez le seuil d'alerte budgétaire, le seuil de variation des
dépenses et le style de réponse de l'assistant.

**Données** : export CSV/Excel, réinitialisation du jeu de démonstration ou suppression
définitive de vos données financières (avec confirmation).
        """
    )

with tabs[8]:
    st.markdown(
        """
**Mes montants ne s'affichent pas dans la bonne devise.**
Vérifiez *Paramètres → Profil*. La devise ne convertit pas les montants : elle change
uniquement le libellé. Revenez en MAD pour retrouver l'affichage d'origine.

**Le changement de profil n'a rien modifié.**
Enregistrez la modification dans *Paramètres → Profil*, puis rechargez la page. Les
catégories et couleurs sont appliquées immédiatement après enregistrement.

**Je ne vois pas mes anciennes transactions.**
Vérifiez la période et les filtres actifs sur la page *Transactions*, puis cliquez sur
*Réinitialiser tous les filtres*.

**L'assistant répond en mode démonstration.**
Aucune clé API Anthropic n'est configurée. Ajoutez `ANTHROPIC_API_KEY` dans le fichier
`.env` (ou dans les secrets de déploiement) puis redémarrez l'application.

**L'export Excel est indisponible.**
Installez la dépendance : `pip install openpyxl`, puis rechargez l'application.

**Une transaction future est refusée.**
Les transactions enregistrées ne peuvent pas être datées dans le futur : utilisez les
opérations planifiées dans *Prévisions*.
        """
    )

layout.notice(
    "info", "Aide contextuelle",
    "Chaque page propose un bouton « Aide » dans son en-tête pour un rappel rapide.",
)
