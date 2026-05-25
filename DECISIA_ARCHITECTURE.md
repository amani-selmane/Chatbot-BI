# DECISIA — DECision Intelligence Assistant
## Documentation Architecture & Conception · Mémoire PFE Ingénierie BI

> **Groupe B2M · PEM & SAPEC · 2026**
> Système d'assistance décisionnelle conversationnelle multilingue sur entrepôt de données SQL Server

---

## I. Présentation Métier

### Ce que DECISIA apporte aux décideurs

DECISIA permet à tout manager de PEM ou SAPEC d'interroger l'ensemble des données du groupe en langage naturel — sans écrire une seule ligne de SQL, sans ouvrir un rapport, sans attendre le service IT.

| Besoin métier | Sans DECISIA | Avec DECISIA |
|---------------|-------------|--------------|
| Connaître le CA du mois | Attendre un rapport Excel 24h | Réponse en 2–5 secondes |
| Identifier les clients en retard | Demander à l'analyste BI | "Quels clients ont des impayés ?" |
| Comparer PEM vs SAPEC | Croiser plusieurs fichiers | "Quel est le CA par société ?" |
| Suivre les ruptures de stock | Ouvrir Power BI manuellement | "Articles en rupture de stock ?" |
| Contrôler les paiements fournisseurs | Tableau croisé dynamique | "Paiements fournisseurs 2025 ?" |

**Valeur ajoutée principale :** autonomie décisionnelle immédiate, disponible 24h/24, sans formation technique.

---

## II. Acteurs du Système

```
┌─────────────────────────────────────────────────────────────────┐
│                        ACTEURS DECISIA                          │
├──────────────────┬──────────────────────────────────────────────┤
│  Administrateur  │  Configure le système, gère les accès,       │
│                  │  supervise les logs et les performances       │
├──────────────────┼──────────────────────────────────────────────┤
│  Utilisateur     │  Manager PEM ou SAPEC authentifié (login),   │
│  Métier          │  pose des questions en FR/EN/AR,             │
│                  │  consulte les résultats et exports           │
├──────────────────┼──────────────────────────────────────────────┤
│  Système DECISIA │  Interprète la question, génère le SQL,      │
│                  │  interroge le DW, retourne la réponse        │
│                  │  enrichie avec analyse et visualisation      │
└──────────────────┴──────────────────────────────────────────────┘
```

**Authentification :** login/mot de passe par société (PEM ou SAPEC), session persistante avec historique des conversations.

---

## III. Architecture Technique — 3 Couches BI

```
╔══════════════════════════════════════════════════════════════════╗
║           COUCHE 1 — INTERFACE UTILISATEUR (Port 8501)          ║
║                     Streamlit · Python                          ║
║                                                                  ║
║  • Interface conversationnelle web responsive                   ║
║  • Historique des sessions par utilisateur                      ║
║  • Visualisation automatique (tableau / graphe / métrique)      ║
║  • Multilingue : Français · Anglais · Arabe                    ║
╠══════════════════════════════════════════════════════════════════╣
║                     HTTP REST /api/chat                         ║
║                    JSON  ↕  { question, session_id }            ║
╠══════════════════════════════════════════════════════════════════╣
║         COUCHE 2 — MOTEUR DÉCISIONNEL (Port 8000)               ║
║                   FastAPI · Python                              ║
║                                                                  ║
║  • Cache LRU 7 min (réponses < 100 ms sur requêtes répétées)    ║
║  • Génération SQL via LLM Llama 3.3 70B (Groq Cloud)           ║
║  • Templates SQL pré-certifiés (20+ patterns métier)            ║
║  • Validation sécurité 5 couches avant exécution                ║
║  • Mémoire conversationnelle (contexte multi-tours)             ║
║  • RAG Pinecone (~2 768 vecteurs documentaires)                 ║
╠══════════════════════════════════════════════════════════════════╣
║               pyodbc · ODBC Driver 17 · Pool ×5                 ║
╠══════════════════════════════════════════════════════════════════╣
║         COUCHE 3 — SOURCE DE DONNÉES (DW SQL Server)            ║
║               Base : DW_DEMARRAGE · 12 Tables                   ║
║                                                                  ║
║  • 5 tables de faits  (transactions métier)                     ║
║  • 7 tables de dimensions (référentiels)                        ║
║  • Données PEM + SAPEC consolidées                              ║
╚══════════════════════════════════════════════════════════════════╝
```

### Stack Technique Complète

| Composant | Technologie | Rôle |
|-----------|------------|------|
| Frontend | Streamlit 1.56 | Interface chat & visualisation |
| Backend | FastAPI + Uvicorn | API REST décisionnelle |
| LLM | Llama 3.3 70B via Groq | Génération SQL & analyse |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 | Vectorisation RAG |
| Vector Store | Pinecone (2 768 vecteurs) | Recherche sémantique |
| Base de données | SQL Server (pyodbc) | Entrepôt de données |
| Cache | LRU in-memory | Performance (TTL 7 min) |
| Langage | Python 3.14 | Tout le système |

---

## IV. Pipeline de Traitement — 9 Étapes

```
Question utilisateur : "Quel est le CA par société ?"
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 0 · AUTHENTIFICATION                    < 1 ms  │
│  Vérification session · login PEM/SAPEC                 │
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 1 · CACHE LRU                       < 10 ms     │
│  Clé MD5(question normalisée)                           │
│  HIT  → Réponse immédiate ⚡ (< 100 ms)                │
│  MISS → Suite du pipeline                               │
└─────────────────────────────────────────────────────────┘
         │ (cache miss)
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 2 · RÉÉCRITURE DE QUESTION          ~200 ms     │
│  Normalisation FR/EN/AR                                 │
│  Détection d'intention (CA / stock / achats…)           │
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 3 · TEMPLATE SQL CERTIFIÉ           ~50 ms      │
│  20+ patterns pré-validés (règles métier)               │
│  Match → SQL garanti correct                            │
│  No match → Étape 4                                     │
└─────────────────────────────────────────────────────────┘
         │ (no template match)
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 4 · GÉNÉRATION SQL par LLM          ~1 500 ms   │
│  Llama 3.3 70B (Groq Cloud)                            │
│  Prompt enrichi avec schéma DW + few-shot examples     │
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 5 · VALIDATION SÉCURITÉ             < 5 ms      │
│  5 couches de contrôle (cf. section VI)                 │
│  Rejet si requête non conforme                          │
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 6 · EXÉCUTION DW SQL Server         100–2 000 ms│
│  Pool de connexions ×5 (pyodbc)                        │
│  Conversion Decimal → float (JSON-safe)                 │
│  Log du temps d'exécution                               │
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 7 · ANALYSE & INSIGHT               ~800 ms     │
│  LLM génère une analyse métier en français              │
│  Fallback déterministe si LLM indisponible              │
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 8 · MISE EN CACHE                   < 5 ms      │
│  Stockage réponse (TTL = 420 s = 7 min)                │
│  Prochaine question identique → < 100 ms               │
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  ÉTAPE 9 · RENDU FRONTEND                  < 50 ms     │
│  Tableau · Graphique · Phrase intelligente · KPI        │
└─────────────────────────────────────────────────────────┘

Temps total première question  :  2 – 5 secondes
Temps total question répétée   :  < 100 ms  ⚡ (50× plus rapide)
```

---

## V. Les 12 Tables du Datawarehouse

### Tables de Faits (transactions)

| Table | Contenu métier | Questions types |
|-------|---------------|-----------------|
| `Fact_Sales` | Ventes réalisées (CA, quantités, clients, articles) | CA total, CA par mois, top articles vendus |
| `Fact_Purchase` | Achats matières premières et produits | Total achats, achats par fournisseur, achats par catégorie |
| `Fact_Customer_Payment_Detail` | Encaissements clients (paiements reçus) | Encaissements par mois, top clients payeurs |
| `Fact_Vendor_Payment_Detail` | Paiements fournisseurs (décaissements) | Paiements fournisseurs par année/mois |
| `Fact_of_Stock_Management` | Mouvements et niveaux de stock | Stock par dépôt, ruptures, articles critiques |

### Tables de Dimensions (référentiels)

| Table | Contenu métier | Usage |
|-------|---------------|-------|
| `Customer_DW` | Référentiel clients (nom, code, société) | Filtrer par client, par société |
| `Vendor_DW` | Référentiel fournisseurs (nom, code, société) | Identifier les fournisseurs |
| `Item_DW` | Catalogue articles (référence, description, catégorie) | Détails produits, catégorisation |
| `Item_Category_DW` | Hiérarchie des catégories d'articles | Analyse par famille de produits |
| `Location_DW` | Dépôts et sites de stockage | Localisation des stocks |
| `Date_DW` | Calendrier décisionnel (jours, mois, années) | Filtres temporels |
| `Company_Name` | Référentiel des sociétés du groupe (PEM, SAPEC) | Répartition inter-sociétés |

> **Périmètre couvert :** Ventes · Achats · Stocks · Encaissements · Paiements · Référentiels

---

## VI. Sécurité — 5 Couches de Protection

```
┌──────────────────────────────────────────────────────────────┐
│                   ARCHITECTURE SÉCURITÉ                      │
│                   (Défense en Profondeur)                    │
└──────────────────────────────────────────────────────────────┘

Couche 1 — Authentification utilisateur
  └─ Login/mot de passe obligatoire avant tout accès
     Chaque session est tracée et identifiée

Couche 2 — SELECT uniquement (lecture seule)
  └─ Toute requête doit commencer par SELECT ou WITH
     Aucune modification de données possible

Couche 3 — Blocage des mots-clés dangereux (14 mots)
  └─ Bloqués : DROP · DELETE · UPDATE · INSERT · ALTER
               EXEC · EXECUTE · CREATE · TRUNCATE · MERGE
               RENAME · GRANT · REVOKE · DENY
     → Empêche toute destruction ou altération de données

Couche 4 — Syntaxe brackets obligatoire
  └─ Toutes les tables doivent être entre crochets : [dbo].[Fact_Sales]
     Empêche les injections SQL par manipulation de noms

Couche 5 — Pool de connexions sécurisé
  └─ Connexion dédiée par requête via pool ×5
     Credentials chiffrés dans .env (non exposés)
     Timeout connexion : 5 secondes
```

---

## VII. Templates de Requêtes Certifiées

DECISIA embarque **20+ templates SQL pré-validés** organisés par domaine métier. Chaque template est garanti correct sur le schéma DW de PEM/SAPEC.

### Exemples de templates par domaine

| Domaine | Question détectée | SQL généré (résumé) |
|---------|-----------------|---------------------|
| **CA annuel** | "Quel est le CA 2024 ?" | `SUM(Sales Amount) WHERE YEAR = 2024` |
| **CA par société** | "CA par société ?" | `GROUP BY Company_Name` (PEM / SAPEC) |
| **CA par catégorie** | "CA par catégorie ?" | `JOIN Item_DW GROUP BY Category` |
| **Top clients** | "Top 10 clients ?" | `TOP 10 ORDER BY Total_Ventes DESC` |
| **Achats par article** | "Top 5 articles achetés ?" | `TOP 5 JOIN Item_DW ORDER BY Achats DESC` |
| **Stock par dépôt** | "Stock par dépôt ?" | `GROUP BY Location_Code` |
| **Rupture de stock** | "Articles en rupture ?" | `HAVING SUM(Remaining_Qty) <= 0` |
| **Stock critique** | "Articles à stock faible ?" | `HAVING Qty BETWEEN 1 AND 50` |
| **Encaissements** | "Encaissements 2025 ?" | `SUM(Amount_LCY) WHERE YEAR = 2025` |
| **Paiements fournisseurs** | "Paiements fournisseurs ?" | `SUM(Purchase_LCY) GROUP BY YEAR` |
| **Fournisseurs par société** | "Fournisseurs par société ?" | `GROUP BY Company_Name` (Vendor_DW) |
| **Catalogue articles** | "Liste des articles ?" | `SELECT TOP 50 FROM Item_DW` |

**Mots-clés déclencheurs (FR + EN) :** `ca · chiffre d'affaires · revenue · vente · achat · stock · rupture · encaissement · fournisseur · client · article · société · dépôt · catalogue`

---

## VIII. Détection Automatique de Visualisation

DECISIA choisit automatiquement la meilleure représentation selon les données retournées :

```
Données retournées
       │
       ├─── 1 seule ligne ──────→  💬 PHRASE INTELLIGENTE
       │                            "Le CA 2024 s'élève à 69,1 milliards FCFA
       │                             (≈ 105 M€)"
       │
       ├─── Colonne date + valeur → 📈 GRAPHE LINÉAIRE (évolution)
       │                            Idéal : CA par mois, achats par mois
       │
       ├─── Catégorie + valeur ──→  📊 GRAPHE BARRES (comparaison)
       │                            Idéal : CA par société, stock par dépôt
       │
       └─── Tableau multi-col ───→  📋 TABLEAU INTERACTIF
                                    Idéal : top clients, catalogue articles
```

**Formatage intelligent FCFA :**
- < 1 million → `148 000 FCFA`
- ≥ 1 million → `**14,5 millions FCFA** *(≈ 22 K€)*`
- ≥ 1 milliard → `**69,1 milliards FCFA** *(≈ 105 M€)*`

> Taux de référence : **1 EUR = 656 FCFA** (taux fixe Franc CFA XOF)

---

## IX. Performance

### Temps de réponse

| Scénario | Temps | Explication |
|----------|-------|-------------|
| 1ère question (template) | 2–3 s | Template SQL + exécution DW |
| 1ère question (LLM) | 3–5 s | Génération LLM + exécution DW |
| Question répétée (cache) | < 100 ms | Réponse en mémoire ⚡ |
| Cache hit ratio cible | > 60 % | Sur usage quotidien normal |

### Configuration du cache

```
TTL (durée de vie)    : 420 secondes  (7 minutes)
Capacité maximale     : 100 entrées
Stratégie d'éviction  : LRU (Least Recently Used)
Clé de cache          : MD5(question normalisée)
Accélération          : 50× plus rapide qu'une requête fraîche
```

### Pool de connexions

```
Connexions maintenues : 5 simultanées
Timeout de connexion  : 5 secondes
Conversion automatique: Decimal → float (compatibilité JSON)
Logging               : Temps d'exécution SQL en millisecondes
```

---

## X. Cas d'Utilisation Métier

### Domaine 1 — Analyse des Ventes (Fact_Sales)

| Français | English | عربي |
|----------|---------|------|
| Quel est le CA total 2024 ? | What is the total revenue 2024? | ما هو رقم الأعمال الإجمالي 2024؟ |
| CA par société PEM vs SAPEC ? | Revenue by company PEM vs SAPEC? | رقم الأعمال حسب الشركة؟ |
| Quels sont les top 10 clients ? | Who are the top 10 customers? | من هم أفضل 10 عملاء؟ |
| CA par catégorie d'article ? | Revenue by product category? | رقم الأعمال حسب فئة المنتج؟ |

### Domaine 2 — Gestion des Achats (Fact_Purchase)

| Français | English | عربي |
|----------|---------|------|
| Total des achats 2024 ? | Total purchases 2024? | ما هو إجمالي المشتريات 2024؟ |
| Top 5 articles les plus achetés ? | Top 5 most purchased items? | أكثر 5 مواد شراءً؟ |
| Achats par catégorie ? | Purchases by category? | المشتريات حسب الفئة؟ |
| Top 5 fournisseurs ? | Top 5 suppliers? | أهم 5 موردين؟ |

### Domaine 3 — Gestion des Stocks (Fact_of_Stock_Management)

| Français | English | عربي |
|----------|---------|------|
| Stock par catégorie ? | Stock by category? | المخزون حسب الفئة؟ |
| Articles en rupture de stock ? | Items out of stock? | البضائع المنتهية من المخزون؟ |
| Stock par dépôt ? | Stock by warehouse? | المخزون حسب المستودع؟ |
| Articles à stock critique ? | Items with critical stock? | مواد بمخزون حرج؟ |

### Domaine 4 — Encaissements Clients (Fact_Customer_Payment_Detail)

| Français | English | عربي |
|----------|---------|------|
| Encaissements par mois ? | Monthly collections? | التحصيلات الشهرية؟ |
| Encaissements 2025 ? | Collections 2025? | تحصيلات 2025؟ |
| Top clients par encaissements ? | Top customers by collections? | أفضل العملاء حسب التحصيلات؟ |

### Domaine 5 — Paiements Fournisseurs (Fact_Vendor_Payment_Detail)

| Français | English | عربي |
|----------|---------|------|
| Paiements fournisseurs 2025 ? | Vendor payments 2025? | مدفوعات الموردين 2025؟ |
| Paiements fournisseurs par mois ? | Monthly vendor payments? | المدفوعات الشهرية للموردين؟ |
| Top fournisseurs payés ? | Top paid suppliers? | أكثر الموردين دفعاً؟ |

---

## XI. Structure de la Réponse

Chaque réponse DECISIA retourne **3 éléments** :

```json
{
  "sql_query": "SELECT ... FROM [dbo].[Fact_Sales] WHERE ...",
  "data":      [{"Société": "PEM", "CA FCFA": 1588091400027},
                {"Société": "SAPEC", "CA FCFA": 858136017191}],
  "insight":   "## 📊 Résultats — CA par société\n\n| Société | CA FCFA |..."
}
```

| Champ | Description | Utilité |
|-------|-------------|---------|
| `sql_query` | La requête SQL exécutée | Transparence · auditabilité |
| `data` | Les données brutes en JSON | Visualisation · export |
| `insight` | Analyse en langage naturel (FR) | Compréhension immédiate |

**Exemple de phrase intelligente (ligne unique) :**
> *"Le Chiffre d'Affaires pour l'année **2024** s'élève à **69,14 milliards FCFA** *(≈ 105 M€)*."*
> *(FCFA = Franc CFA — monnaie commune de l'Afrique de l'Ouest, 1 € ≈ 656 FCFA)*

---

## XII. Comparatif Avant / Après DECISIA

| Indicateur | Avant DECISIA | Avec DECISIA | Gain |
|-----------|--------------|-------------|------|
| Temps de réponse (première question) | 24–48 h (rapport manuel) | 2–5 secondes | **×17 280** |
| Temps de réponse (question répétée) | 24–48 h | < 100 ms | **×864 000** |
| Compétences requises | SQL + Power BI + Excel | Aucune | **Zéro barrière** |
| Langues supportées | Français uniquement | FR / EN / AR | **3 langues** |
| Disponibilité | Heures ouvrables | 24h/24 · 7j/7 | **Continu** |
| Couches sécurité | 1 (connexion DB) | 5 couches | **+400%** |
| Tables DW accessibles | Sur demande IT | 12 tables en direct | **Autonomie totale** |
| Domaines couverts | 2–3 (selon rapport dispo) | 5 domaines métier | **+150%** |
| Performance sur répétition | Identique à 1ère fois | 50× plus rapide | **Cache LRU** |

---

## XIII. Intégration Pipeline Airflow

DECISIA s'intègre dans le pipeline ETL quotidien du groupe :

```
06:00 ── ETL Airflow ──────────────────────────────────────────►
         │
         ├─ 06:00  Extraction ERP (Dynamics NAV / BC)
         ├─ 06:15  Transformation & chargement DW SQL Server
         ├─ 06:45  Mise à jour des 12 tables DW
         │
         ▼
07:00 ── DECISIA prêt avec données J-1 ────────────────────────►
         │
         ├─ Cache préchauffé sur questions fréquentes
         ├─ Sessions utilisateurs disponibles
         └─ Tableaux Power BI synchronisés
```

**Fréquence de rafraîchissement :** quotidienne à 06h00
**Latence données :** J-1 (données de la veille disponibles le matin)
**Compatibilité :** Apache Airflow 2.x · DAG Python

---

## XIV. Résumé Architecture

```
Utilisateur (FR/EN/AR)
      │  Question naturelle
      ▼
[Streamlit :8501]  ←──────────────────── Interface web
      │  POST /api/chat
      ▼
[FastAPI :8000]    ←──────────────────── Moteur décisionnel
   ├── Cache LRU (7 min, 100 entrées)
   ├── Templates SQL (20+ patterns)
   ├── LLM Llama 3.3 70B (Groq)
   ├── RAG Pinecone (2 768 vecteurs)
   ├── Validateur SQL (5 couches)
   └── Mémoire conversationnelle
      │  pyodbc · Pool ×5
      ▼
[SQL Server DW]    ←──────────────────── Données PEM + SAPEC
   ├── 5 Tables de Faits
   └── 7 Tables de Dimensions
      │
      ▼
Réponse : SQL + Données + Analyse + Visualisation
```

---

*Document généré pour le mémoire PFE — Ingénierie Business Intelligence*
*Groupe B2M · PEM & SAPEC · 2026*
