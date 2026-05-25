# services/fallback_sql_templates.py
# Rule-based SQL template system for common BI questions.
# Uses regex pattern matching and keyword detection (FR + EN) to select appropriate templates.

import re
import unicodedata
from typing import Optional


class FallbackSQLTemplates:
    """Rule-based SQL template system with core templates for common BI questions."""

    def __init__(self):
        """Initialize template patterns."""
        self.patterns = [
            {
                'name': 'overdue_customers',
                'keywords_en': ['overdue', 'late', 'past due', 'unpaid', 'arrears'],
                'keywords_fr': ['retard', 'en retard', 'impaye', 'impaye'],
                'pattern': r'(client|customer).*?(retard|impaye|overdue|late)',
                'template': self._template_overdue_customers
            },
            {
                'name': 'loyalty_customers',
                'keywords_en': ['loyal', 'best', 'top', 'major', 'key', 'high-value'],
                'keywords_fr': ['fidele', 'loyal', 'meilleur', 'principal', 'majeur', 'valeur'],
                'pattern': r'(fidele|loyal|meilleur|top).{0,40}(client|customer)',
                'template': self._template_loyalty_customers
            },
            {
                'name': 'year_comparison',
                'keywords_en': ['vs', 'versus', 'compare', 'year', 'ca', 'revenue', '2023', '2024', '2025'],
                'keywords_fr': ['vs', 'versus', 'comparer', 'an', 'ca', 'annee', 'revenu'],
                'pattern': r'(vs|versus|ca|revenu).*?(20\d{2}|an|anne|year)',
                'template': self._template_year_comparison
            },
            {
                'name': 'top_customers',
                'keywords_en': ['top', 'best', 'leading'],
                'keywords_fr': ['top', 'meilleur', 'principal'],
                'pattern': r'top\s*(\d+)?\s*(client|customer|vente|sale)',
                'template': self._template_loyalty_customers
            },
            {
                'name': 'monthly_amounts',
                'keywords_en': ['monthly', 'month', 'per month', 'amount', 'total'],
                'keywords_fr': ['mois', 'montant', 'somme', 'total', 'par mois'],
                'pattern': r'(montant|amount|somme|total).*?(par.*mois|monthly|month)',
                'template': self._template_last_n_months
            },
            {
                'name': 'last_n_months',
                'keywords_en': ['last', 'months', 'recent', 'past'],
                'keywords_fr': ['dernier', 'mois', 'recent', 'pass'],
                'pattern': r'(last|dernier|past|recent)\s*(\d+)?\s*(month|mois)',
                'template': self._template_last_n_months
            },
        ]

    def _normalize_question(self, question: str) -> str:
        question = question.lower()
        question = question.replace('"', ' ').replace("'", ' ')
        nfd = unicodedata.normalize('NFD', question)
        without_accents = ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')
        without_accents = re.sub(r'\s+', ' ', without_accents).strip()
        return without_accents

    def _extract_top_n(self, question: str) -> int:
        match = re.search(r'top\s*(\d+)', question, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return 10

    def _extract_month_count(self, question: str) -> int:
        match = re.search(r'(\d+)\s*(month|mois)', question, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return 12

    def _extract_year(self, question: str) -> Optional[str]:
        match = re.search(r'20\d{2}', question)
        return match.group() if match else None

    def _template_overdue_customers(self, question: str) -> str:
        sql = """
SELECT TOP 50
    c.[No_],
    c.[Name] AS [Customer Name],
    SUM(fs.[Sales Amount (Actual)]) AS [Total Sales],
    COUNT(*) AS [Number of Sales]
FROM [dbo].[Customer_DW] c
LEFT JOIN [dbo].[Fact_Sales] fs
    ON c.[No_] = fs.[Customer_Key]
GROUP BY c.[No_], c.[Name]
ORDER BY [Total Sales] DESC
        """.strip()
        return sql

    def _template_loyalty_customers(self, question: str) -> str:
        top_n = self._extract_top_n(question)
        sql = f"""
SELECT TOP {top_n}
    [Customer No_],
    [Customer Name],
    SUM([Sales (LCY)]) AS [Total Ventes FCFA]
FROM [dbo].[Fact_Customer_Payment_Detail]
GROUP BY [Customer No_], [Customer Name]
ORDER BY [Total Ventes FCFA] DESC
        """.strip()
        return sql

    def _template_top_vendors(self, question: str) -> str:
        top_n = self._extract_top_n(question)
        sql = f"""
SELECT TOP {top_n}
    v.[No_] AS [Vendor No_],
    v.[Name] AS [Vendor Name],
    SUM(f.[Purchase (LCY)]) AS [Total Achats FCFA]
FROM [dbo].[Fact_Vendor_Payment_Detail] f
JOIN [dbo].[Vendor_DW] v ON f.[Vendor_Key] = v.[Vendor_Key]
WHERE f.[Purchase (LCY)] > 0
GROUP BY v.[No_], v.[Name]
ORDER BY [Total Achats FCFA] DESC
        """.strip()
        return sql

    def _template_purchase_by_year(self, question: str) -> str:
        year = self._extract_year(question)
        if year:
            sql = f"""
SELECT
    YEAR([Posting Date]) AS [Annee],
    SUM([Purchase Amount (Actual)]) AS [Total Achats FCFA],
    COUNT(DISTINCT [Item No_]) AS [Nb Articles]
FROM [dbo].[Fact_Purchase]
WHERE YEAR([Posting Date]) = {year}
GROUP BY YEAR([Posting Date])
            """.strip()
        else:
            sql = """
SELECT
    YEAR([Posting Date]) AS [Annee],
    SUM([Purchase Amount (Actual)]) AS [Total Achats FCFA],
    COUNT(DISTINCT [Item No_]) AS [Nb Articles]
FROM [dbo].[Fact_Purchase]
GROUP BY YEAR([Posting Date])
ORDER BY [Annee] DESC
            """.strip()
        return sql

    def _template_purchase_by_month(self, question: str) -> str:
        months = self._extract_month_count(question)
        sql = f"""
SELECT
    DATEFROMPARTS(YEAR([Posting Date]), MONTH([Posting Date]), 1) AS [Mois],
    SUM([Purchase Amount (Actual)]) AS [Total Achats FCFA],
    COUNT(DISTINCT [Item No_]) AS [Nb Articles]
FROM [dbo].[Fact_Purchase]
WHERE [Posting Date] >= DATEADD(MONTH, -{months}, GETDATE())
GROUP BY DATEFROMPARTS(YEAR([Posting Date]), MONTH([Posting Date]), 1)
ORDER BY [Mois] DESC
        """.strip()
        return sql

    def _template_purchase_by_item(self, question: str) -> str:
        top_n = self._extract_top_n(question)
        sql = f"""
SELECT TOP {top_n}
    i.[No_] AS [Item No_],
    i.[Description] AS [Article],
    i.[Item Category Level 1] AS [Categorie],
    SUM(f.[Purchase Amount (Actual)]) AS [Total Achats FCFA],
    SUM(f.[Quantity]) AS [Quantite Totale]
FROM [dbo].[Fact_Purchase] f
JOIN [dbo].[Item_DW] i ON f.[Item_Key] = i.[Item_Key]
WHERE f.[Purchase Amount (Actual)] > 0
GROUP BY i.[No_], i.[Description], i.[Item Category Level 1]
ORDER BY [Total Achats FCFA] DESC
        """.strip()
        return sql

    def _template_stock_by_category(self, question: str) -> str:
        sql = """
SELECT
    [Item Category Code] AS [Categorie],
    SUM([Remaining Quantity]) AS [Stock Restant],
    COUNT(DISTINCT [Item No_]) AS [Nb Articles],
    SUM([Quantity]) AS [Quantite Totale Entree]
FROM [dbo].[Fact_of_Stock_Management]
WHERE [Remaining Quantity] > 0
GROUP BY [Item Category Code]
ORDER BY [Stock Restant] DESC
        """.strip()
        return sql

    def _template_stock_by_item(self, question: str) -> str:
        top_n = self._extract_top_n(question)
        sql = f"""
SELECT TOP {top_n}
    s.[Item No_],
    s.[Description],
    s.[Item Category Code] AS [Categorie],
    s.[Location Code] AS [Depot],
    SUM(s.[Remaining Quantity]) AS [Stock Restant],
    SUM(s.[Quantity]) AS [Quantite Totale]
FROM [dbo].[Fact_of_Stock_Management] s
WHERE s.[Remaining Quantity] > 0
GROUP BY s.[Item No_], s.[Description], s.[Item Category Code], s.[Location Code]
ORDER BY [Stock Restant] DESC
        """.strip()
        return sql

    def _template_stock_rupture(self, question: str) -> str:
        by_cat = any(t in question for t in ['categorie', 'category', 'famille', 'type'])
        if by_cat:
            sql = """
SELECT
    [Item Category Code]          AS [Catégorie],
    COUNT(DISTINCT [Item No_])    AS [Nb Articles en Rupture],
    SUM([Remaining Quantity])     AS [Stock Total]
FROM [dbo].[Fact_of_Stock_Management]
GROUP BY [Item Category Code]
HAVING SUM([Remaining Quantity]) <= 0
ORDER BY [Nb Articles en Rupture] DESC
            """.strip()
        else:
            sql = """
SELECT TOP 30
    s.[Item No_]                          AS [Référence],
    s.[Description]                       AS [Article],
    s.[Item Category Code]                AS [Catégorie],
    s.[Location Code]                     AS [Dépôt],
    SUM(s.[Remaining Quantity])           AS [Stock Restant]
FROM [dbo].[Fact_of_Stock_Management] s
GROUP BY s.[Item No_], s.[Description], s.[Item Category Code], s.[Location Code]
HAVING SUM(s.[Remaining Quantity]) <= 0
ORDER BY s.[Description]
            """.strip()
        return sql

    def _template_stock_total(self, question: str) -> str:
        year = self._extract_year(question)
        where = f"WHERE YEAR([Posting Date]) = {year}" if year else "WHERE [Remaining Quantity] > 0"
        sql = f"""
SELECT
    COUNT(DISTINCT [Item No_]) AS [Nb Articles en Stock],
    SUM([Remaining Quantity]) AS [Quantite Totale en Stock],
    SUM([Quantity]) AS [Quantite Totale Mouvements],
    COUNT(DISTINCT [Location Code]) AS [Nb Depots]
FROM [dbo].[Fact_of_Stock_Management]
{where}
        """.strip()
        return sql

    def _template_customer_payments_by_year(self, question: str) -> str:
        year = self._extract_year(question)
        if year:
            sql = f"""
SELECT
    YEAR([Posting Date]) AS [Annee],
    SUM([Amount (LCY)]) AS [Total Encaissements FCFA],
    COUNT(DISTINCT [Customer No_]) AS [Nb Clients],
    COUNT(*) AS [Nb Transactions]
FROM [dbo].[Fact_Customer_Payment_Detail]
WHERE [Amount (LCY)] > 0 AND YEAR([Posting Date]) = {year}
GROUP BY YEAR([Posting Date])
            """.strip()
        else:
            sql = """
SELECT
    YEAR([Posting Date]) AS [Annee],
    SUM([Amount (LCY)]) AS [Total Encaissements FCFA],
    COUNT(DISTINCT [Customer No_]) AS [Nb Clients],
    COUNT(*) AS [Nb Transactions]
FROM [dbo].[Fact_Customer_Payment_Detail]
WHERE [Amount (LCY)] > 0
GROUP BY YEAR([Posting Date])
ORDER BY [Annee] DESC
            """.strip()
        return sql

    def _template_customer_payments_by_month(self, question: str) -> str:
        months = self._extract_month_count(question)
        sql = f"""
SELECT
    DATEFROMPARTS(YEAR([Posting Date]), MONTH([Posting Date]), 1) AS [Mois],
    SUM([Amount (LCY)]) AS [Encaissements FCFA],
    COUNT(DISTINCT [Customer No_]) AS [Nb Clients]
FROM [dbo].[Fact_Customer_Payment_Detail]
WHERE [Amount (LCY)] > 0
  AND [Posting Date] >= DATEADD(MONTH, -{months}, GETDATE())
GROUP BY DATEFROMPARTS(YEAR([Posting Date]), MONTH([Posting Date]), 1)
ORDER BY [Mois] DESC
        """.strip()
        return sql

    def _template_year_comparison(self, question: str) -> str:
        import re
        year_match = re.search(r'20\d{2}', question)
        if year_match:
            year = year_match.group()
            sql = f"""
SELECT
    {year} AS [Année],
    SUM([Sales Amount (Actual)]) AS [Chiffre d'Affaires FCFA]
FROM [dbo].[Fact_Sales]
WHERE YEAR([Posting Date]) = {year}
            """.strip()
        else:
            sql = """
SELECT
    YEAR([Posting Date]) AS [Année],
    SUM([Sales Amount (Actual)]) AS [Chiffre d'Affaires FCFA]
FROM [dbo].[Fact_Sales]
WHERE YEAR([Posting Date]) >= 2023
GROUP BY YEAR([Posting Date])
ORDER BY [Année] DESC
            """.strip()
        return sql

    def _template_last_n_months(self, question: str) -> str:
        months = self._extract_month_count(question)
        sql = f"""
SELECT
    DATEFROMPARTS(YEAR([Posting Date]), MONTH([Posting Date]), 1) AS [Month],
    SUM([Sales Amount (Actual)]) AS [Total Amount]
FROM [dbo].[Fact_Sales]
WHERE [Posting Date] >= DATEADD(MONTH, -{months}, GETDATE())
GROUP BY DATEFROMPARTS(YEAR([Posting Date]), MONTH([Posting Date]), 1)
        """.strip()
        return sql

    def _template_item_categories(self, question: str) -> str:
        return """
SELECT TOP 50
    [Code]            AS [Code Categorie],
    [Description]     AS [Description],
    [Company_Name]    AS [Societe],
    [Parent Category] AS [Categorie Parent]
FROM [dbo].[Item_Category_DW]
WHERE [Indentation] = 0
ORDER BY [Company_Name], [Presentation Order]
        """.strip()

    def _template_companies(self, question: str) -> str:
        return """
SELECT DISTINCT
    [Company_Name]  AS [Société]
FROM [dbo].[Company_Name]
ORDER BY [Company_Name]
        """.strip()

    # ── Fact_Sales : CA par catégorie d'article ──────────────────────────────
    def _template_ca_by_category(self, question: str) -> str:
        year = self._extract_year(question)
        where = f"AND YEAR(f.[Posting Date]) = {year}" if year else ""
        sql = f"""
SELECT TOP 10
    i.[Item Category Level 1]          AS [Catégorie],
    SUM(f.[Sales Amount (Actual)])     AS [CA FCFA],
    COUNT(DISTINCT f.[Customer_Key])   AS [Nb Clients]
FROM [dbo].[Fact_Sales] f
JOIN [dbo].[Item_DW] i ON f.[Item_Key] = i.[Item_Key]
WHERE f.[Sales Amount (Actual)] > 0
  AND i.[Item Category Level 1] IS NOT NULL
  AND i.[Item Category Level 1] <> '' {where}
GROUP BY i.[Item Category Level 1]
ORDER BY [CA FCFA] DESC
        """.strip()
        return sql

    # ── Fact_Sales : top articles vendus ──────────────────────────────────────
    def _template_top_items_sold(self, question: str) -> str:
        top_n = self._extract_top_n(question)
        year  = self._extract_year(question)
        where = f"AND YEAR(f.[Posting Date]) = {year}" if year else ""
        sql = f"""
SELECT TOP {top_n}
    i.[No_]                            AS [Référence],
    i.[Description]                    AS [Article],
    i.[Item Category Level 1]          AS [Catégorie],
    SUM(f.[Sales Amount (Actual)])     AS [CA FCFA],
    SUM(f.[Quantity])                  AS [Quantité Vendue]
FROM [dbo].[Fact_Sales] f
JOIN [dbo].[Item_DW] i ON f.[Item_Key] = i.[Item_Key]
WHERE f.[Sales Amount (Actual)] > 0 {where}
GROUP BY i.[No_], i.[Description], i.[Item Category Level 1]
ORDER BY [CA FCFA] DESC
        """.strip()
        return sql

    # ── Fact_Sales : CA par société (PEM vs SAPEC) ────────────────────────────
    def _template_ca_by_company(self, question: str) -> str:
        year  = self._extract_year(question)
        where = f"AND YEAR(f.[Posting Date]) = {year}" if year else ""
        sql = f"""
SELECT
    c.[Company_Name]                     AS [Société],
    SUM(f.[Sales (LCY)])                 AS [CA FCFA],
    COUNT(DISTINCT f.[Customer No_])     AS [Nb Clients]
FROM [dbo].[Fact_Customer_Payment_Detail] f
JOIN [dbo].[Customer_DW] c ON f.[Customer No_] = c.[No_]
WHERE f.[Sales (LCY)] > 0 {where}
GROUP BY c.[Company_Name]
ORDER BY [CA FCFA] DESC
        """.strip()
        return sql

    # ── Fact_Purchase : achats par catégorie ──────────────────────────────────
    def _template_purchases_by_category(self, question: str) -> str:
        year  = self._extract_year(question)
        where = f"AND YEAR(f.[Posting Date]) = {year}" if year else ""
        sql = f"""
SELECT TOP 10
    i.[Item Category Level 1]              AS [Catégorie],
    SUM(f.[Purchase Amount (Actual)])      AS [Total Achats FCFA],
    COUNT(DISTINCT i.[No_])                AS [Nb Articles],
    SUM(f.[Quantity])                      AS [Quantité Achetée]
FROM [dbo].[Fact_Purchase] f
JOIN [dbo].[Item_DW] i ON f.[Item_Key] = i.[Item_Key]
WHERE f.[Purchase Amount (Actual)] > 0
  AND i.[Item Category Level 1] IS NOT NULL
  AND i.[Item Category Level 1] <> '' {where}
GROUP BY i.[Item Category Level 1]
ORDER BY [Total Achats FCFA] DESC
        """.strip()
        return sql

    # ── Fact_Vendor_Payment_Detail : paiements fournisseurs par année ─────────
    def _template_vendor_payments_by_year(self, question: str) -> str:
        year  = self._extract_year(question)
        if year:
            sql = f"""
SELECT
    YEAR([Posting Date])           AS [Année],
    SUM([Purchase (LCY)])          AS [Total Paiements FCFA],
    COUNT(DISTINCT [Vendor_Key])   AS [Nb Fournisseurs],
    COUNT(*)                       AS [Nb Transactions]
FROM [dbo].[Fact_Vendor_Payment_Detail]
WHERE [Purchase (LCY)] > 0 AND YEAR([Posting Date]) = {year}
GROUP BY YEAR([Posting Date])
            """.strip()
        else:
            sql = """
SELECT
    YEAR([Posting Date])           AS [Année],
    SUM([Purchase (LCY)])          AS [Total Paiements FCFA],
    COUNT(DISTINCT [Vendor_Key])   AS [Nb Fournisseurs],
    COUNT(*)                       AS [Nb Transactions]
FROM [dbo].[Fact_Vendor_Payment_Detail]
WHERE [Purchase (LCY)] > 0
GROUP BY YEAR([Posting Date])
ORDER BY [Année] DESC
            """.strip()
        return sql

    # ── Fact_Vendor_Payment_Detail : paiements fournisseurs par mois ──────────
    def _template_vendor_payments_by_month(self, question: str) -> str:
        months = self._extract_month_count(question)
        sql = f"""
SELECT
    DATEFROMPARTS(YEAR([Posting Date]), MONTH([Posting Date]), 1) AS [Mois],
    SUM([Purchase (LCY)])          AS [Paiements FCFA],
    COUNT(DISTINCT [Vendor_Key])   AS [Nb Fournisseurs]
FROM [dbo].[Fact_Vendor_Payment_Detail]
WHERE [Purchase (LCY)] > 0
  AND [Posting Date] >= DATEADD(MONTH, -{months}, GETDATE())
GROUP BY DATEFROMPARTS(YEAR([Posting Date]), MONTH([Posting Date]), 1)
ORDER BY [Mois] DESC
        """.strip()
        return sql

    # ── Fact_of_Stock_Management : stock par dépôt ────────────────────────────
    def _template_stock_by_depot(self, question: str) -> str:
        sql = """
SELECT
    [Location Code]                    AS [Dépôt],
    COUNT(DISTINCT [Item No_])         AS [Nb Articles],
    SUM([Remaining Quantity])          AS [Stock Total],
    SUM([Quantity])                    AS [Quantité Totale Entrée]
FROM [dbo].[Fact_of_Stock_Management]
WHERE [Remaining Quantity] > 0
GROUP BY [Location Code]
ORDER BY [Stock Total] DESC
        """.strip()
        return sql

    # ── Fact_of_Stock_Management : articles à stock critique ─────────────────
    def _template_stock_low(self, question: str) -> str:
        sql = """
SELECT TOP 20
    [Item No_]              AS [Référence],
    [Description]           AS [Article],
    [Item Category Code]    AS [Catégorie],
    [Location Code]         AS [Dépôt],
    SUM([Remaining Quantity]) AS [Stock Restant]
FROM [dbo].[Fact_of_Stock_Management]
GROUP BY [Item No_], [Description], [Item Category Code], [Location Code]
HAVING SUM([Remaining Quantity]) BETWEEN 1 AND 50
ORDER BY [Stock Restant] ASC
        """.strip()
        return sql

    # ── Customer_DW : clients par société ─────────────────────────────────────
    def _template_customers_by_company(self, question: str) -> str:
        sql = """
SELECT
    [Company_Name]        AS [Société],
    COUNT(*)              AS [Nb Clients],
    COUNT(DISTINCT [No_]) AS [Nb Comptes]
FROM [dbo].[Customer_DW]
WHERE [Name] IS NOT NULL AND [Name] <> ''
GROUP BY [Company_Name]
ORDER BY [Nb Clients] DESC
        """.strip()
        return sql

    # ── Vendor_DW : fournisseurs par société ──────────────────────────────────
    def _template_vendors_by_company(self, question: str) -> str:
        sql = """
SELECT
    [Company_Name]        AS [Société],
    COUNT(*)              AS [Nb Fournisseurs]
FROM [dbo].[Vendor_DW]
WHERE [Name] IS NOT NULL AND [Name] <> ''
GROUP BY [Company_Name]
ORDER BY [Nb Fournisseurs] DESC
        """.strip()
        return sql

    # ── Fact_Customer_Payment_Detail : clients non payés / impayés ───────────
    def _template_unpaid_customers(self, question: str) -> str:
        sql = """
SELECT TOP 20
    [Customer No_]                                        AS [N° Client],
    [Customer Name]                                       AS [Client],
    SUM([Sales (LCY)])                                    AS [Ventes FCFA],
    SUM([Amount (LCY)])                                   AS [Encaissé FCFA],
    SUM([Sales (LCY)]) - SUM([Amount (LCY)])              AS [Solde Impayé FCFA]
FROM [dbo].[Fact_Customer_Payment_Detail]
GROUP BY [Customer No_], [Customer Name]
HAVING SUM([Sales (LCY)]) > SUM([Amount (LCY)])
   AND SUM([Sales (LCY)]) > 0
ORDER BY [Solde Impayé FCFA] DESC
        """.strip()
        return sql

    # ── Fact_Vendor_Payment_Detail : fournisseurs non payés / en retard ───────
    def _template_unpaid_vendors(self, question: str) -> str:
        sql = """
SELECT TOP 20
    v.[No_]                          AS [N° Fournisseur],
    v.[Name]                         AS [Fournisseur],
    v.[Company_Name]                 AS [Société],
    SUM(f.[Purchase (LCY)])          AS [Montant Facturé FCFA],
    COUNT(*)                         AS [Nb Factures]
FROM [dbo].[Fact_Vendor_Payment_Detail] f
JOIN [dbo].[Vendor_DW] v ON f.[Vendor_Key] = v.[Vendor_Key]
WHERE f.[Purchase (LCY)] > 0
GROUP BY v.[No_], v.[Name], v.[Company_Name]
ORDER BY [Montant Facturé FCFA] DESC
        """.strip()
        return sql

    # ── Item_DW : catalogue articles ──────────────────────────────────────────
    def _template_items_catalog(self, question: str) -> str:
        sql = """
SELECT TOP 50
    [No_]                      AS [Référence],
    [Description]              AS [Article],
    [Item Category Level 1]    AS [Catégorie]
FROM [dbo].[Item_DW]
WHERE [Description] IS NOT NULL AND [Description] <> ''
ORDER BY [Item Category Level 1], [Description]
        """.strip()
        return sql

    def _template_date_coverage(self, question: str) -> str:
        return """
SELECT
    MIN([Posting Date])                              AS [Date Debut],
    MAX([Posting Date])                              AS [Date Fin],
    COUNT(DISTINCT YEAR([Posting Date]))             AS [Nb Annees],
    COUNT(*)                                         AS [Nb Jours Calendrier]
FROM [dbo].[Date_DW]
WHERE YEAR([Posting Date]) >= 2023
        """.strip()

    def _template_date_years(self, question: str) -> str:
        return """
SELECT DISTINCT
    YEAR([Posting Date]) AS [Annee],
    COUNT(*)             AS [Nb Jours]
FROM [dbo].[Date_DW]
WHERE YEAR([Posting Date]) >= 2023
GROUP BY YEAR([Posting Date])
ORDER BY [Annee] DESC
        """.strip()

    def generate_fallback_sql(self, question: str) -> Optional[str]:
        if not question or not isinstance(question, str):
            return None

        normalized = self._normalize_question(question)

        # --- Fact_Sales : CA ---
        _is_ca = (
            'ca' in normalized
            or ('chiffre' in normalized and 'affaire' in normalized)
            or ('chiffres' in normalized and 'affaire' in normalized)
            or 'revenue' in normalized
            or ('vente' in normalized and any(t in normalized for t in ['total', 'montant', 'global']))
        )

        # CA par société (PEM vs SAPEC)
        if _is_ca and any(t in normalized for t in ['societe', 'pem', 'sapec', 'filiale', 'repartition']):
            return self._template_ca_by_company(normalized)

        # CA par catégorie d'article
        if _is_ca and any(t in normalized for t in ['categorie', 'category', 'famille', 'type', 'produit']):
            return self._template_ca_by_category(normalized)

        if _is_ca and any(t in normalized for t in ['2023', '2024', '2025', 'an', 'total', 'global']):
            return self._template_year_comparison(normalized)

        if 'top' in normalized and ('client' in normalized or 'customer' in normalized):
            return self._template_loyalty_customers(normalized)

        # --- Fact_Sales : top articles vendus ---
        if any(t in normalized for t in ['article', 'item', 'produit']) and \
           any(t in normalized for t in ['vendu', 'vente', 'top', 'meilleur']) and \
           not any(t in normalized for t in ['achat', 'achete', 'stock', 'rupture']):
            return self._template_top_items_sold(normalized)

        # --- Item_DW : catalogue articles ---
        if any(t in normalized for t in ['catalogue']) or \
           (any(t in normalized for t in ['article', 'item']) and
            any(t in normalized for t in ['liste', 'tous', 'all', 'repertoire']) and
            not any(t in normalized for t in ['achat', 'stock', 'vente'])):
            return self._template_items_catalog(normalized)

        # --- Clients non payés / impayés ---
        if any(t in normalized for t in ['client', 'customer']) and \
           any(t in normalized for t in ['non paye', 'impaye', 'impayee', 'impayees',
                                          'non payee', 'retard', 'solde', 'encours', 'outstanding', 'unpaid']):
            return self._template_unpaid_customers(normalized)

        # --- Fournisseurs non payés / en retard ---
        if any(t in normalized for t in ['fournisseur', 'vendor', 'supplier']) and \
           any(t in normalized for t in ['non paye', 'impaye', 'retard', 'en retard',
                                          'du', 'du', 'outstanding', 'unpaid', 'solde']):
            return self._template_unpaid_vendors(normalized)

        # --- Vendor_DW : fournisseurs ---
        if any(t in normalized for t in ['fournisseur', 'vendor', 'supplier', 'fournisseurs']):
            if any(t in normalized for t in ['top', 'meilleur', 'principal', 'best', 'leading']):
                return self._template_top_vendors(normalized)
            if any(t in normalized for t in ['societe', 'pem', 'sapec', 'repartition']):
                return self._template_vendors_by_company(normalized)
            if any(t in normalized for t in ['liste', 'list', 'tous', 'all', 'repertoire', 'enregistre']):
                return """SELECT TOP 30 [No_] AS [Vendor No_], [Name] AS [Vendor Name], [Company_Name] FROM [dbo].[Vendor_DW] ORDER BY [Name]"""

        # --- Customer_DW : clients ---
        if any(t in normalized for t in ['client', 'customer']):
            if any(t in normalized for t in ['societe', 'pem', 'sapec', 'repartition']):
                return self._template_customers_by_company(normalized)
            if any(t in normalized for t in ['liste', 'list', 'tous', 'all', 'repertoire', 'enregistre']):
                return """SELECT TOP 30 [No_] AS [Customer No_], [Name] AS [Customer Name], [Company_Name] FROM [dbo].[Customer_DW] ORDER BY [Name]"""

        # --- Fact_Vendor_Payment_Detail : paiements fournisseurs ---
        if any(t in normalized for t in ['paiement fournisseur', 'paiements fournisseurs',
                                          'decaissement', 'reglement fournisseur']):
            if any(t in normalized for t in ['mois', 'month', 'mensuel', 'monthly']):
                return self._template_vendor_payments_by_month(normalized)
            return self._template_vendor_payments_by_year(normalized)

        # --- Fact_Purchase : achats ---
        if any(t in normalized for t in ['achat', 'achats', 'achete', 'achetes', 'purchase', 'purchases', 'commande']):
            if any(t in normalized for t in ['categorie', 'category', 'famille', 'type']):
                return self._template_purchases_by_category(normalized)
            if any(t in normalized for t in ['article', 'item', 'produit', 'top', 'plus']):
                return self._template_purchase_by_item(normalized)
            if any(t in normalized for t in ['mois', 'month', 'mensuel', 'monthly']):
                return self._template_purchase_by_month(normalized)
            return self._template_purchase_by_year(normalized)

        # --- Fact_of_Stock_Management : rupture de stock ---
        if any(t in normalized for t in ['rupture', 'epuise', 'epuises', 'manque', 'zero stock', 'sans stock', 'out of stock']):
            return self._template_stock_rupture(normalized)

        # --- Fact_of_Stock_Management : stock critique / faible ---
        if any(t in normalized for t in ['faible', 'critique', 'alerte', 'proche rupture', 'bas stock']):
            return self._template_stock_low(normalized)

        # --- Fact_of_Stock_Management : stock ---
        if any(t in normalized for t in ['stock', 'inventaire', 'stockage', 'entrepot', 'remaining']):
            if any(t in normalized for t in ['article', 'item', 'produit', 'top']):
                return self._template_stock_by_item(normalized)
            if any(t in normalized for t in ['categorie', 'category', 'famille', 'type']):
                return self._template_stock_by_category(normalized)
            if any(t in normalized for t in ['depot', 'location', 'magasin', 'site']):
                return self._template_stock_by_depot(normalized)
            return self._template_stock_total(normalized)

        # --- Fact_Customer_Payment_Detail : encaissements ---
        if any(t in normalized for t in ['encaissement', 'encaissements', 'paiement client',
                                          'recouvrement', 'cash in', 'inflow', 'reglement']):
            if any(t in normalized for t in ['mois', 'month', 'mensuel', 'monthly']):
                return self._template_customer_payments_by_month(normalized)
            return self._template_customer_payments_by_year(normalized)

        # --- Fact_Sales : CA par mois ---
        if any(t in normalized for t in ['par mois', 'monthly', 'month', 'mois']):
            return self._template_last_n_months(normalized)

        if any(t in normalized for t in ['dernier', 'last']) and any(t in normalized for t in ['mois', 'month']):
            return self._template_last_n_months(normalized)

        # --- Fact_Sales : CA total (fallback sans année explicite) ---
        if _is_ca:
            return self._template_year_comparison(normalized)

        # --- Item_Category_DW : categories articles ---
        if any(t in normalized for t in ['categorie', 'categories', 'category', 'famille', 'familles', 'type article', 'types articles']):
            return self._template_item_categories(normalized)

        # --- Company_Name : societes ---
        if any(t in normalized for t in ['societe', 'societes', 'company', 'companies', 'groupe', 'filiale', 'pem', 'sapec', 'entite']):
            return self._template_companies(normalized)

        # --- Date_DW : periode / calendrier ---
        if any(t in normalized for t in ['periode', 'calendrier', 'annees disponibles', 'annee disponible', 'couverture', 'date debut', 'date fin']):
            return self._template_date_coverage(normalized)
        if any(t in normalized for t in ['annees', 'annee']) and any(t in normalized for t in ['disponible', 'presente', 'couverte', 'donnee']):
            return self._template_date_years(normalized)

        # Try regex patterns
        for pattern_config in self.patterns:
            pattern = pattern_config['pattern']
            if re.search(pattern, normalized, re.IGNORECASE):
                template_func = pattern_config['template']
                return template_func(normalized)

        return None


# Global instance
_templates = FallbackSQLTemplates()


def generate_fallback_sql(question: str) -> Optional[str]:
    """Generate fallback SQL from question using rule-based templates."""
    return _templates.generate_fallback_sql(question)
