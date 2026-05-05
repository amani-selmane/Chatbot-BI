# 🚀 Guide Rapide - Lancer Décisia

## ⚡ Démarrage Express (2 terminaux)

### Terminal 1 - API Backend
```powershell
cd C:\Users\DELL\Desktop\llm
uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```
✅ Attends: `INFO:     Application startup complete`

### Terminal 2 - Interface Streamlit
```powershell
cd C:\Users\DELL\Desktop\llm
streamlit run app/app.py --server.port 8501
```
✅ Attends: Navigateur s'ouvre automatiquement (ou va à `http://localhost:8501`)

---

## 🧪 Test Rapide (Terminal 3)

```powershell
cd C:\Users\DELL\Desktop\llm
python test_decisia_improvements.py
```

Tu verras le résultat de tous les tests en temps réel.

---

## 📱 Accès Streamlit

Une fois lancé, tu devrais voir:
- 🔮 **Décisia** dans le titre
- 🔮 **Décisia** dans le sidebar (à gauche)
- "Assistant BI Intelligent" comme sous-titre

---

## 🎯 Questions à Tester en Priorité

### Questions Sentiment (NOUVELLES - doivent fonctionner)
- ✅ "Top 5 clients les plus satisfaits"
- ✅ "Clients avec le plus mauvais sentiment"
- ✅ "Analyse des sentiments par segment"

### Questions BI (ne doivent PAS être sentiment)
- ✅ "Quel est le total des ventes ce trimestre"
- ✅ "CA par mois"
- ✅ "Ventes par région"

### Questions avec RAG (définitions)
- ✅ "Qu'est-ce que le CA"
- ✅ "Comment se calcule le chiffre d'affaires"

---

## 🆘 Dépannage

**L'API ne démarre pas?**
```powershell
# Tue les processus existants
taskkill /f /im python.exe
taskkill /f /im uvicorn.exe

# Puis relance
uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

**Streamlit ne charge pas?**
```powershell
# Ctrl+C pour arrêter
# Puis relance
streamlit run app/app.py --server.port 8501
```

**Erreur de connection API?**
- Assure-toi que Terminal 1 est bien lancé
- Vérifie: `http://127.0.0.1:8000/` dans le navigateur
- Tu devrais voir: `{"message": "Décisia - Assistant BI Intelligent est actif"}`

---

## 📊 Changements Visibles

| Avant | Après |
|-------|-------|
| "AI BI Chatbot" | "🔮 Décisia" |
| "Mistral LLM - BI conversationnelle" | "Assistant BI Intelligent" |
| 💬 emoji | 🔮 emoji |

---

✅ **C'est tout!** Tu peux maintenant tester Décisia avec les améliorations RAG et routage.

Besoin d'aide? Ouvre `DECISIA_IMPROVEMENTS_SUMMARY.md` pour les détails techniques.
