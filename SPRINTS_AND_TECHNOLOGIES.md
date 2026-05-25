# Décisia BI Chatbot — Sprints & Technologies

---

## Tools & Technologies

### Backend
| Technologie | Usage |
|-------------|-------|
| **Python 3.14** | Langage principal |
| **FastAPI** | Framework API REST |
| **Uvicorn** | Serveur ASGI |
| **Pydantic v2** | Validation des schémas de données |
| **Pinecone** | Vector database cloud (index: decisia-vectors, 384d, cosine) |
| **sentence-transformers** | Embeddings locaux (all-MiniLM-L6-v2) |
| **pyodbc** | Connexion SQL Server (DW_DEMARRAGE) |
| **Groq API** | LLM inference (llama-3.3-70b-versatile → fallback 8b-instant) |
| **SQL Server** | Base de données source (18 tables) |

### Frontend
| Technologie | Usage |
|-------------|-------|
| **Streamlit** | Framework UI (app/app.py) |
| **Pandas** | Manupulation des données pour les graphiques |
| **Streamlit Charts** | Graphiques barres natifs (st.bar_chart) |
| **HTML/CSS** | Bulles de chat, cartes KPI, styles personnalisés |

### Infrastructure
| Technologie | Usage |
|-------------|-------|
| **Pinecone (Serverless)** | Stockage et recherche vectorielle (~58K vecteurs) |
| **Sentence Transformers** | Génération d'embeddings en local |
| **Cache mémoire LRU** | Cache des réponses LLM |
| **Sessions JSON** | Persistance des conversations (data/sessions/) |
| **Logging** | Logs horodatés dans logs/ |
| **dotenv** | Configuration via .env |

### Architecture
```
Client (Streamlit) → API (FastAPI) → Pinecone (Vector DB)
                  ↘                   ↘
                   →  Groq API (LLM)   → SQL Server (source)
```

---

## Sprints

### Sprint 1 — Fondation & Connexion aux Données
**Objectif:** Backend opérationnel avec API FastAPI + connexion SQL Server + Pinecone

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 1.1 | Setup FastAPI + Uvicorn + routes de base | |
| 1.2 | Connexion SQL Server (pyodbc, pool de connexions) | |
| 1.3 | Découverte des 18 tables via INFORMATION_SCHEMA | |
| 1.4 | Setup Pinecone (index 384d, serverless us-east-1) | |
| 1.5 | Script d'embedding + upload des 18 tables dans Pinecone | |
| 1.6 | Cache LRU (TTL 300s, max 256 entrées) | |

**Livrable:** API fonctionnelle, Pinecone alimenté avec ~58K vecteurs

---

### Sprint 2 — Chat de Base
**Objectif:** Interface de chat fonctionnelle question → réponse

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 2.1 | Endpoint POST /chat avec requête/réponse Pydantic | |
| 2.2 | Service RAG: recherche Pinecone → contexte | |
| 2.3 | Service de prompt: template BI (conclusion / données / recommandation) | |
| 2.4 | Service Model Router: Groq 70B (20s timeout) → fallback 8B | |
| 2.5 | | Setup Streamlit, page config, sidebar |
| 2.6 | | Composant UserBubble + AssistantBubble |
| 2.7 | | Envoi requête → réception réponse → affichage |
| 2.8 | Gestion des sessions: création, historique, renommage | |

**Livrable:** Chat fonctionnel — l'utilisateur pose une question, reoit une réponse BI structurée

---

### Sprint 3 — Analyse de Sentiment
**Objectif:** Détection et réponse aux questions de sentiment client

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 3.1 | Analyseur de sentiment (keyword-based + LLM) | |
| 3.2 | Détection des questions de sentiment + routage | |
| 3.3 | Réponses structurées pour les analyses de sentiment | |

**Livrable:** Les questions comme "quel est le sentiment des clients?" obtiennent une réponse dédiée

---

### Sprint 4 — BI Assistant & Power BI
**Objectif:** KPIs financiers avec liens Power BI dynamiques

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 4.1 | Parseur de requêtes BI (extraction année/mois/société/KPI) | |
| 4.2 | Générateur de liens Power BI avec filtres dynamiques | |
| 4.3 | Requêtes KPI vers SQL Server (CA, Achats, Encaissements) | |
| 4.4 | Détection des questions BI vs générales | |
| 4.5 | | Bouton "Ouvrir Power BI Dashboard" |
| 4.6 | | Carte KPI avec valeur formatée |

**Livrable:** Les questions BI ("quel est le CA de PEM en 2025?") retournent KPIs + lien Power BI filtré

---

### Sprint 5 — Dashboard BI Généré par l'IA
**Objectif:** Chaque réponse est un tableau de bord structuré (KPIs, tableau, analyse, recommandations)

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 5.1 | Prompt template: structure 4 sections (KPIs / Données / Analyse / Stratégies) | |
| 5.2 | Query expansion pour les questions vagues (→ ventes montant client chiffre) | |
| 5.3 | Formatage du contexte Pinecone en markdown tables | |
| 5.4 | Inclusion du SYSTEM_PROMPT dans le prompt final | |
| 5.5 | | Affichage du dashboard formaté (markdown enrichi) |
| 5.6 | | Graphiques barres via st.bar_chart() |
| 5.7 | Extraction des données de chart depuis Pinecone | |

**Livrable:** Chaque réponse est un dashboard BI professionnel avec KPIs, tableaux, analyse, stratégies + graphiques

---

### Sprint 6 — Recherche & Catalogue des Tables
**Objectif:** Découverte dynamique des tables disponibles

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 6.1 | Détection des questions de schéma ("quelles tables?") | |
| 6.2 | Découverte dynamique via 12 recherches Pinecone larges | |
| 6.3 | Extraction des noms de colonnes depuis les vecteurs | |
| 6.4 | Formatage catalogue en markdown | |

**Livrable:** "Quelles sont les tables disponibles?" → liste complète des 18 tables avec leurs colonnes

---

### Sprint 7 — Migration Pinecone (Supression SQL)
**Objectif:** Zéro dépendance SQL dans le chat — tout passe par Pinecone

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 7.1 | Supression de tous les imports/code SQL (sql_generator, fallback, execute_query) | |
| 7.2 | Pipeline Pinecone → LLM (plus de génération SQL) | |
| 7.3 | Cache-hit simplifié (retour direct, pas de regénération) | |
| 7.4 | Mise à jour des messages d'erreur | |

**Livrable:** Le chatbot ne dépend plus d'aucun générateur SQL — uniquement Pinecone + LLM

---

### Sprint 8 — Upload Complet des Tables
**Objectif:** Toutes les tables SQL Server sont dans Pinecone

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 8.1 | Découverte dynamique des 18 tables via INFORMATION_SCHEMA | |
| 8.2 | Routage: ≤25K lignes → tout, >25K → TOP 3000 | |
| 8.3 | Détection auto des colonnes date pour ORDER BY DESC | |
| 8.4 | Vérification d'existence avant upload (pas de doublons) | |
| 8.5 | Upload des 3 tables manquantes (Vendor_DW, Vendor_ledg_entry_DW, Value_Entry_DW) | |

**Livrable:** 18 tables présentes dans Pinecone, ~58K vecteurs

---

### Sprint 9 — Amélioration des Inférences
**Objectif:** Meilleure qualité des réponses (chart, stratégies BI, solutions)

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 9.1 | Prompt: structure "Solutions & Stratégies BI" au lieu de simples recommandations | |
| 9.2 | Prompt: exemples enrichis avec stratégies data-driven | |
| 9.3 | Supression du texte ██ (remplacé par les vrais graphiques frontend) | |
| 9.4 | Passage de top_k=5 à top_k=20 pour plus de contexte | |
| 9.5 | | Graphiques barres natifs Streamlit (st.bar_chart) |

**Livrable:** Réponses professionnelles avec KPIs, stratégies, et vrais graphiques

---

### Sprint 10 — Finalisation & Déploiement
**Objectif:** Tests, performance, déploiement

| Tâche | Backend | Frontend |
|-------|---------|----------|
| 10.1 | Tests d'intégration (chat, sessions, cache) | |
| 10.2 | Optimisation timeout Groq (70B: 20s, 8B: 10s) | |
| 10.3 | Vérification budget Pinecone (<100K vecteurs) | |
| 10.4 | | Tests UX sur Streamlit |
| 10.5 | Documentation (README, ARCHITECTURE_DIAGRAM) | |
| 10.6 | start.bat pour lancement rapide | |

**Livrable:** Application prête pour production

---

## Endpoints API

| Méthode | Route | Description |
|---------|-------|-------------|
| POST | /chat | Question → réponse BI dashboard + graphique |
| POST | /session | Créer une nouvelle session |
| GET | /sessions | Lister les sessions |
| POST | /sessions/{id}/rename | Renommer une session |
| GET | /history/{id} | Historique d'une session |
| GET | /schema | Schéma de la base de données |
| GET | /analytics | Statistiques d'utilisation |
| GET | /bi/query | Requête BI directe (KPI + lien Power BI) |
| GET | /bi/is-bi-question | Vérifier si une question est BI |
| POST | /embeddings/rebuild-all | Upload dynamique des tables manquantes |
| GET | /embeddings/stats | Statistiques Pinecone |
| GET | /embeddings/search | Rechercher dans Pinecone |

## Commandes de Lancement

```bash
# Backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Frontend
streamlit run app/app.py --server.port 8501

# Rebuild Pinecone (tables manquantes uniquement)
curl -X POST http://localhost:8000/embeddings/rebuild-all
```
