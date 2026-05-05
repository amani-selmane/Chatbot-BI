"""
Sentiment Analysis Service
Handles reading and querying sentiment data from Excel files
"""

import pandas as pd
from typing import List, Dict, Any, Optional
from pathlib import Path
import re
from config.logger import get_logger

logger = get_logger(__name__)

class SentimentService:
    """Service for handling sentiment analysis data from Excel files"""

    def __init__(self):
        # File paths from user configuration
        self.sentiment_comments_file = r"C:\Users\DELL\Desktop\llm\dataset_with_sentiment_final (3).xlsx"
        self.customer_segmentation_file = r"C:\Users\DELL\Desktop\llm\Customer_Segmentation_Final.xlsx"

        # Cache for loaded data
        self._comments_df = None
        self._segmentation_df = None

    def _load_comments_data(self) -> pd.DataFrame:
        """Load sentiment comments data"""
        if self._comments_df is None:
            try:
                self._comments_df = pd.read_excel(self.sentiment_comments_file)
                logger.info(f"Loaded {len(self._comments_df)} sentiment comments")
            except Exception as e:
                logger.error(f"Error loading sentiment comments: {e}")
                self._comments_df = pd.DataFrame()
        return self._comments_df

    def _load_segmentation_data(self) -> pd.DataFrame:
        """Load customer segmentation data"""
        if self._segmentation_df is None:
            try:
                self._segmentation_df = pd.read_excel(self.customer_segmentation_file)
                logger.info(f"Loaded {len(self._segmentation_df)} customer segmentation records")
            except Exception as e:
                logger.error(f"Error loading customer segmentation: {e}")
                self._segmentation_df = pd.DataFrame()
        return self._segmentation_df

    def is_sentiment_question(self, question: str) -> bool:
        """Check if question is about sentiment analysis - strict detection to avoid BI conflicts"""
        # Core sentiment patterns that are unambiguous
        strong_sentiment_patterns = [
            'sentiment', 'commentaire', 'avis', 'feedback', 'satisfaction',
            'positif', 'négatif', 'neutre', 'analyse sentiment', 'sentiment analysis',
            'commentaires clients', 'customer feedback', 'reviews',
            'mauvais sentiment', 'bon sentiment', 'sentiment moyen', 'score sentiment',
            'ratio positif', 'ratio négatif', 'distribution sentiment', 'répartition sentiment',
            'segmentation sentiment', 'analyse des sentiments'
        ]
        
        question_lower = question.lower()
        
        # Check for strong sentiment keywords first
        has_strong_sentiment = any(pattern in question_lower for pattern in strong_sentiment_patterns)
        
        # Additional patterns for satisfaction/dissatisfaction
        satisfaction_patterns = [
            'clients satisfaits', 'clients insatisfaits', 'clients mécontents', 'clients contents',
            'clients les plus satisfaits', 'clients les plus mécontents', 'mauvais sentiment',
            'pire sentiment', 'clients positifs', 'clients négatifs'
        ]
        has_satisfaction = any(pattern in question_lower for pattern in satisfaction_patterns)
        
        # Exclude BI questions from sentiment detection
        exclude_patterns = ['ca ', 'vente', 'revenue', 'achat', 'encaissement', 'décaissement', 
                           'chiffre d\'affaires', 'par mois', 'par région', 'par trimestre',
                           'total ', 'somme ', 'montant ', 'progression', 'baisse']
        is_bi_question = any(pattern in question_lower for pattern in exclude_patterns)
        
        return (has_strong_sentiment or has_satisfaction) and not is_bi_question

    def get_sentiment_stats(self) -> Dict[str, Any]:
        """Get overall sentiment statistics"""
        df = self._load_comments_data()
        if df.empty:
            return {"error": "No sentiment data available"}

        total_comments = len(df)
        sentiment_counts = df['Sentiment'].value_counts().to_dict()

        # Calculate percentages
        stats = {
            "total_comments": total_comments,
            "sentiment_distribution": sentiment_counts,
            "positive_percentage": (sentiment_counts.get('positif', 0) / total_comments * 100) if total_comments > 0 else 0,
            "negative_percentage": (sentiment_counts.get('négatif', 0) / total_comments * 100) if total_comments > 0 else 0,
            "neutral_percentage": (sentiment_counts.get('neutre', 0) / total_comments * 100) if total_comments > 0 else 0,
        }

        return stats

    def get_customer_sentiment(self, customer_no: str = None, customer_name: str = None) -> Dict[str, Any]:
        """Get sentiment data for a specific customer"""
        df = self._load_comments_data()
        if df.empty:
            return {"error": "No sentiment data available"}

        # Filter by customer
        if customer_no:
            filtered_df = df[df['No_'].str.contains(customer_no, case=False, na=False)]
        elif customer_name:
            filtered_df = df[df['Name'].str.contains(customer_name, case=False, na=False)]
        else:
            return {"error": "Please specify customer number or name"}

        if filtered_df.empty:
            return {"message": "No sentiment data found for this customer"}

        # Aggregate sentiment for customer
        sentiment_counts = filtered_df['Sentiment'].value_counts().to_dict()
        avg_score = filtered_df['Sentiment_Score'].mean()

        # Get recent comments
        recent_comments = filtered_df.nlargest(5, 'Date')[['Date', 'Comment', 'Sentiment', 'Sentiment_Score']].to_dict('records')

        return {
            "customer_info": {
                "no": customer_no or filtered_df['No_'].iloc[0],
                "name": customer_name or filtered_df['Name'].iloc[0]
            },
            "total_comments": len(filtered_df),
            "sentiment_distribution": sentiment_counts,
            "average_sentiment_score": avg_score,
            "recent_comments": recent_comments
        }

    def get_customer_segmentation(self, customer_no: str = None, customer_name: str = None) -> Dict[str, Any]:
        """Get customer segmentation data"""
        df = self._load_segmentation_data()
        if df.empty:
            return {"error": "No segmentation data available"}

        # Filter by customer
        if customer_no:
            filtered_df = df[df['No_'].str.contains(customer_no, case=False, na=False)]
        elif customer_name:
            filtered_df = df[df['Name'].str.contains(customer_name, case=False, na=False)]
        else:
            return {"error": "Please specify customer number or name"}

        if filtered_df.empty:
            return {"message": "No segmentation data found for this customer"}

        # Return customer profile
        customer = filtered_df.iloc[0]
        return {
            "customer_profile": {
                "no": customer['No_'],
                "name": customer['Name'],
                "cluster": customer.get('Cluster'),
                "cluster_name": customer.get('Cluster_Name'),
                "risk_level": customer.get('Risk_Level'),
                "total_orders": customer.get('Total_Orders'),
                "total_sales": customer.get('Total_Sales_Amount'),
                "avg_order_value": customer.get('Avg_Order_Value'),
                "recency_days": customer.get('Recency_Days'),
                "sentiment_stats": {
                    "total_comments": customer.get('Total_Comments'),
                    "positive_count": customer.get('Positive_Count'),
                    "negative_count": customer.get('Negative_Count'),
                    "neutral_count": customer.get('Neutral_Count'),
                    "avg_sentiment_score": customer.get('Avg_Sentiment_Score'),
                    "positive_ratio": customer.get('Positive_Ratio'),
                    "negative_ratio": customer.get('Negative_Ratio')
                }
            }
        }

    def search_comments(self, keyword: str, sentiment: str = None) -> List[Dict[str, Any]]:
        """Search comments containing a keyword"""
        df = self._load_comments_data()
        if df.empty:
            return []

        # Filter by keyword
        filtered_df = df[df['Comment'].str.contains(keyword, case=False, na=False)]

        # Filter by sentiment if specified
        if sentiment:
            filtered_df = filtered_df[filtered_df['Sentiment'].str.lower() == sentiment.lower()]

        # Return top 10 results
        results = filtered_df.nlargest(10, 'Date')[['Date', 'No_', 'Name', 'Comment', 'Sentiment', 'Sentiment_Score']].to_dict('records')

        return results

    def answer_sentiment_question(self, question: str) -> str:
        """Generate a natural language answer for sentiment questions"""
        question_lower = question.lower()

        # Overall stats
        if any(word in question_lower for word in ['statistiques', 'stats', 'résumé', 'overview', 'global', 'globale', 'globaux']):
            stats = self.get_sentiment_stats()
            if "error" in stats:
                return "Désolé, les données de sentiment ne sont pas disponibles."

            return f"""Voici un résumé des sentiments clients :
- Total des commentaires : {stats['total_comments']}
- Commentaires positifs : {stats['sentiment_distribution'].get('positif', 0)} ({stats['positive_percentage']:.1f}%)
- Commentaires négatifs : {stats['sentiment_distribution'].get('négatif', 0)} ({stats['negative_percentage']:.1f}%)
- Commentaires neutres : {stats['sentiment_distribution'].get('neutre', 0)} ({stats['neutral_percentage']:.1f}%)"""

        # Worst/saddest customers
        worst_patterns = [
            'mauvais sentiment', 'moins satisfaits', 'pire sentiment',
            'clients mécontents', 'clients les plus mécontents', 'moins satisfaits',
            'pire client', 'pire clients', 'clients mécontents', 'mauvais avis'
        ]
        if any(pattern in question_lower for pattern in worst_patterns):
            try:
                df = self._load_segmentation_data()
                if df.empty:
                    return "Désolé, les données de segmentation client ne sont pas disponibles."

                bottom_customers = df.nsmallest(5, 'Avg_Sentiment_Score')[
                    ['No_', 'Name', 'Avg_Sentiment_Score', 'Positive_Ratio', 'Total_Comments']
                ]
                if bottom_customers.empty:
                    return "Aucun client trouvé avec des données de sentiment."

                result = "Top 5 clients avec le pire sentiment :\n"
                for i, (_, customer) in enumerate(bottom_customers.iterrows(), 1):
                    result += f"{i}. {customer['Name']} ({customer['No_']})\n"
                    result += f"   Score moyen: {customer['Avg_Sentiment_Score']:.2f}\n"
                    result += f"   Ratio positif: {customer['Positive_Ratio']:.1f}%\n"
                    result += f"   Total commentaires: {int(customer['Total_Comments'])}\n\n"
                return result
            except Exception as e:
                logger.error(f"Error in worst sentiment query: {e}")
                return f"Erreur lors de l'analyse des clients : {str(e)}"

        # Segmentation-based sentiment questions
        elif any(word in question_lower for word in ['segment', 'segmentation', 'par segment', 'cluster', 'segmente']):
            df = self._load_segmentation_data()
            if df.empty:
                return "Désolé, les données de segmentation client ne sont pas disponibles."

            sentiment_by_cluster = df.groupby('Cluster_Name')['Avg_Sentiment_Score'].mean().sort_values(ascending=False)
            if sentiment_by_cluster.empty:
                return "Aucune donnée de segmentation sentiment disponible."

            top_cluster = sentiment_by_cluster.index[0]
            top_score = sentiment_by_cluster.iloc[0]
            return f"La segmentation sentiment montre que le cluster '{top_cluster}' a le score moyen le plus élevé ({top_score:.2f})."

        # Top satisfied customers
        elif any(word in question_lower for word in ['top', 'meilleurs', 'plus satisfaits', 'satisfaits']) and not any(pattern in question_lower for pattern in worst_patterns):
            try:
                df = self._load_segmentation_data()
                if df.empty:
                    return "Désolé, les données de segmentation client ne sont pas disponibles."
                
                top_customers = df.nlargest(5, 'Avg_Sentiment_Score')[
                    ['No_', 'Name', 'Avg_Sentiment_Score', 'Positive_Ratio', 'Total_Comments']
                ]
                
                if top_customers.empty:
                    return "Aucun client trouvé avec des données de sentiment."
                
                result = "Top 5 clients les plus satisfaits :\n"
                for i, (_, customer) in enumerate(top_customers.iterrows(), 1):
                    result += f"{i}. {customer['Name']} ({customer['No_']})\n"
                    result += f"   Score moyen: {customer['Avg_Sentiment_Score']:.2f}\n"
                    result += f"   Ratio positif: {customer['Positive_Ratio']:.1f}%\n"
                    result += f"   Total commentaires: {int(customer['Total_Comments'])}\n\n"
                
                return result
            except Exception as e:
                logger.error(f"Error in top customers query: {e}")
                return f"Erreur lors de l'analyse des clients : {str(e)}"

        # Customer specific (only if not a top/ranking question)
        elif any(word in question_lower for word in ['client', 'customer']) and not any(word in question_lower for word in ['top', 'meilleurs', 'plus', 'pire', 'moins', 'mauvais']):
            customer_match = re.search(r'client\s+([\w\-\.]+)', question_lower)
            if customer_match:
                customer_id = customer_match.group(1)
                sentiment_data = self.get_customer_sentiment(customer_name=customer_id)
                if "error" in sentiment_data or "message" in sentiment_data:
                    sentiment_data = self.get_customer_sentiment(customer_no=customer_id)

                if "error" in sentiment_data:
                    return sentiment_data["error"]
                if "message" in sentiment_data:
                    return sentiment_data["message"]

                profile = sentiment_data
                return f"""Profil sentiment du client {profile['customer_info']['name']} ({profile['customer_info']['no']}) :
- Total commentaires : {profile['total_comments']}
- Score moyen : {profile['average_sentiment_score']:.2f}
- Distribution : {profile['sentiment_distribution']}"""

        # Search comments
        elif any(word in question_lower for word in ['chercher', 'search', 'contient', 'about']):
            keyword_match = re.search(r'(?:chercher|search|contient|about)\s+["\']?([^"\']+)["\']?', question_lower)
            if keyword_match:
                keyword = keyword_match.group(1)
                results = self.search_comments(keyword)
                if not results:
                    return f"Aucun commentaire trouvé contenant '{keyword}'."

                return f"Commentaires contenant '{keyword}' (top 10) :\n" + "\n".join([
                    f"- {r['Date'].strftime('%Y-%m-%d')}: {r['Name']} - {r['Sentiment']} ({r['Sentiment_Score']:.2f})"
                    for r in results[:5]
                ])

        # Fallback response
        return "Désolé, je n'ai pas trouvé de réponse de sentiment précise pour cette question. Essayez une question plus directe sur les sentiments clients."

# Singleton instance
_sentiment_service = None

def get_sentiment_service() -> SentimentService:
    """Get singleton sentiment service instance"""
    global _sentiment_service
    if _sentiment_service is None:
        _sentiment_service = SentimentService()
    return _sentiment_service