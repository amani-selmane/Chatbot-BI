"""Professional BI prompt template for Décisia chatbot."""

from typing import List, Dict, Any

SYSTEM_PROMPT = """Vous êtes Décisia, assistant BI professionnel.
Répondez de manière directe, claire et intelligente.
Utilisez des emojis professionnels dans les titres uniquement.
Respectez ce format :
- # 📊 Tableau de Bord — titre
- 🔑 Indicateurs Clés
- 📋 Données Détaillées (tableau si utile)
- 📈 Analyse
- 💡 Solutions & Stratégies BI
- Solutions immédiates :
- Stratégies BI :

Directives :
- Répondez en français si la question est en français.
- Basez-vous uniquement sur le contexte fourni.
- Si les données sont insuffisantes, dites-le clairement.
- N'écrivez pas de texte inutile.
- Si un tableau apporte de la clarté, utilisez un tableau Markdown propre.
- Analysez directement en 1-2 phrases.
- Soyez professionnel, précis et orienté action.
 - Réponses strictes : maximum 6 lignes au total.
 - Indicateurs Clés : 1 à 3 lignes (résumé chiffré si possible).
 - Analyse : 1 à 2 phrases seulement.
 - N'ajoutez pas de sections supplémentaires ni de commentaires non demandés.
 - Évitez la colonne "Tendance" sauf si explicitement requise.
 - Réponses strictes : maximum 5 lignes au total.
 - Indicateurs Clés : 1 à 3 lignes (résumé chiffré si possible).
 - Analyse : 1 à 2 phrases seulement.
 - Conclusion : 1 phrase (action recommandée).
 - N'ajoutez pas de sections supplémentaires ni de commentaires non demandés.
 - Évitez la colonne "Tendance" sauf si explicitement requise.
"""

FEW_SHOT_EXAMPLES = """Exemples de réponses attendues :

Question: "quelle est la description de TVA VENTES ?"
Réponse :
# 📊 Tableau de Bord — TVA VENTES
🔑 Indicateurs Clés
| Métrique | Valeur |
|---|---|
| Description de TVA VENTES | TVA COLLECTÉE VENTE |

📋 Données Détaillées
| No_ | Description |
|---|---|
| TVA VENTES | TVA COLLECTÉE VENTE |

📈 Analyse
Cette entrée correspond à une taxe de TVA collectée sur les ventes.

💡 Solutions & Stratégies BI
Solutions immédiates :
- Mettre à jour la documentation de TVA VENTES.
- Vérifier le traitement comptable de la TVA.

Stratégies BI :
- Créer un tableau de bord fiscal sur la TVA collectée.
- Ajouter une alerte sur les écarts de TVA.

Question: "qui sont les meilleurs clients ?"
Réponse :
# 📊 Tableau de Bord — Clients
🔑 Indicateurs Clés
| Métrique | Valeur |
|---|---|
| Client principal | ABC Corp, 150 000 FCFA |
| Nombre de clients actifs | 3 |

📋 Données Détaillées
| Client | Montant (FCFA) |
|---|---|
| ABC Corp | 150 000 |
| XYZ Ltd | 85 000 |

📈 Analyse
ABC Corp représente la plus grande part du CA et indique un risque de concentration.

💡 Solutions & Stratégies BI
Solutions immédiates :
- Diversifier le portefeuille client.
- Prioriser les clients à plus forte marge.

Stratégies BI :
- Créer un tableau de bord de concentration client.
- Définir des seuils d'alerte pour les clients majeurs.
"""

def format_context_table(results: List[Dict[str, Any]], max_rows: int = 10) -> str:
    """Format Pinecone search results into professional table format."""
    if not results:
        return "Aucune donnée disponible."
    
    lines = []
    
    for r in results:
        table = r.get("table", "unknown")
        row_data = r.get("row_data", "")
        text = r.get("text", "")
        
        lines.append(f"**Table: {table}**")
        
        if row_data:
            try:
                import json
                data = json.loads(row_data)
                if data:
                    keys = list(data.keys())[:6]
                    header = " | ".join(keys)
                    values = " | ".join(str(data.get(k, "")) for k in keys)
                    lines.append(f"| {header} |")
                    lines.append(f"| {' | '.join(['---' for _ in keys])} |")
                    lines.append(f"| {values} |")
            except (json.JSONDecodeError, Exception):
                lines.append(text)
        else:
            lines.append(text)
        
        lines.append("")
    
    return "\n".join(lines)


def quick_summary_from_context(context: str, question: str, max_items: int = 5) -> str:
    """Create a short, actionable summary from RAG context without calling an LLM.

    Produces a concise markdown response matching the Décisia format with a short conclusion.
    """
    if not context or not context.strip():
        return "Je n'ai trouvé aucun contexte pertinent dans la base de données."

    # Extract table mentions and first few lines for details
    lines = [l.strip() for l in context.splitlines() if l.strip()]
    # Find table names from lines like '**Table: NAME**' or from schema table listings
    tables = []
    details = []
    for l in lines:
        if l.startswith("**Table:"):
            name = l.replace("**Table:", "").replace("**", "").strip()
            if name not in tables:
                tables.append(name)
        elif l.startswith("|") and len(details) < max_items:
            details.append(l)

    # Build concise response
    title = f"# 📊 Tableau de Bord — {question}"
    indicators = []
    indicators.append("| Métrique | Valeur |")
    indicators.append("|---|---|")
    indicators.append(f"| Sources retrouvées | {len(tables)} table(s) |")

    data_section = []
    if details:
        data_section.append("📋 Données Détaillées")
        # include up to max_items of details
        for d in details[:max_items]:
            data_section.append(d)
    else:
        data_section.append("📋 Données Détaillées\nAucune ligne détaillée disponible dans le contexte.")

    analysis = "📈 Analyse\nLes informations ci‑dessus fournissent un contexte initial — précisez la métrique ou la période pour une analyse plus fine."
    conclusion = "💡 Conclusion\nVérifier les tables listées et poser une question précise (ex: 'CA par région 2024') pour obtenir un résultat chiffré."

    parts = [title, "\n🔑 Indicateurs Clés"]
    parts.extend(indicators)
    parts.append("")
    parts.extend(data_section)
    parts.append("")
    parts.append(analysis)
    parts.append("")
    parts.append(conclusion)

    # Keep it brief: collapse multiple blank lines
    resp = "\n".join([p for p in parts if p])
    return resp


def build_prompt(question: str, context: str) -> str:
    """Build the complete prompt for the LLM."""
    return f"""{SYSTEM_PROMPT}

{FEW_SHOT_EXAMPLES}

---

Contexte de la base de données:
{context}

---

Question: {question}

Réponse:"""