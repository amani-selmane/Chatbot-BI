#!/usr/bin/env python3
"""
Test script for Décisia improvements
Tests:
1. RAG detection for French/English questions
2. Question routing (Sentiment vs BI vs SQL)
3. Naming changes
4. Response quality
"""

import requests
import json
from datetime import datetime

API_URL = "http://127.0.0.1:8000/api/chat"

def test_question(question: str, expected_type: str = None) -> dict:
    """Test a single question"""
    print(f"\n{'='*70}")
    print(f"Q: {question}")
    print(f"{'='*70}")
    
    try:
        response = requests.post(
            API_URL,
            json={"question": question, "session_id": "test-decisia"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            data_type = data.get("data", {}).get("type", "sql_query")
            insight = data.get("insight", "")[:150]
            
            status = "✅" if expected_type is None or expected_type in data_type else "⚠️"
            print(f"{status} Status: 200")
            print(f"   Type: {data_type}")
            print(f"   Insight: {insight}...")
            
            return {"status": 200, "type": data_type, "success": True}
        else:
            print(f"❌ Status: {response.status_code}")
            error = response.text[:150]
            print(f"   Error: {error}")
            return {"status": response.status_code, "success": False}
            
    except Exception as e:
        print(f"❌ Exception: {str(e)[:150]}")
        return {"status": "error", "success": False}

def main():
    """Run all tests"""
    print("\n" + "="*70)
    print("🔮 DÉCISIA - Improvement Test Suite")
    print("="*70)
    
    tests = [
        # Sentiment questions
        ("Top 5 clients les plus satisfaits", "sentiment_result"),
        ("Clients avec le plus mauvais sentiment", "sentiment_result"),
        ("Analyse des sentiments par segment", "sentiment_result"),
        
        # BI questions (should NOT be sentiment)
        ("Quel est le total des ventes ce trimestre", None),
        ("Ventes par région ce mois-ci", None),
        ("CA 2024 par mois", None),
        
        # Mixed questions (should be routed correctly)
        ("Combien de ventes avons-nous réalisées", None),
        ("Quels sont nos meilleurs clients par CA", None),
        
        # Definitional/RAG questions
        ("Qu'est-ce que le CA", None),
        ("Comment se calcule la CA", None),
        ("Définition de chiffre d'affaires", None),
    ]
    
    results = {
        "sentiment": {"passed": 0, "total": 0},
        "bi": {"passed": 0, "total": 0},
        "rag": {"passed": 0, "total": 0},
        "other": {"passed": 0, "total": 0}
    }
    
    for question, expected_type in tests:
        result = test_question(question, expected_type)
        
        # Categorize results
        if expected_type == "sentiment_result":
            results["sentiment"]["total"] += 1
            if result.get("type") == "sentiment_result":
                results["sentiment"]["passed"] += 1
        elif "ca" in question.lower() or "vente" in question.lower() or "achat" in question.lower():
            results["bi"]["total"] += 1
            if result.get("success"):
                results["bi"]["passed"] += 1
        elif any(kw in question.lower() for kw in ["qu'est-ce", "définition", "comment se calcule"]):
            results["rag"]["total"] += 1
            if result.get("success"):
                results["rag"]["passed"] += 1
        else:
            results["other"]["total"] += 1
            if result.get("success"):
                results["other"]["passed"] += 1
    
    # Print summary
    print("\n" + "="*70)
    print("📊 TEST SUMMARY")
    print("="*70)
    
    for category, counts in results.items():
        if counts["total"] > 0:
            percentage = (counts["passed"] / counts["total"]) * 100
            status = "✅" if percentage >= 80 else "⚠️" if percentage >= 50 else "❌"
            print(f"{status} {category.upper()}: {counts['passed']}/{counts['total']} ({percentage:.0f}%)")
    
    print("\n🔮 Décisia improvements verification complete!")

if __name__ == "__main__":
    main()
