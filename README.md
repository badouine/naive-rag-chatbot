# Naive RAG Chatbot - Phase 1

## Description
Système RAG simple permettant de poser des questions sur des documents PDF.

## Tech Stack
- **Framework**: Langchain + Python
- **Embeddings**: OpenAI Ada-002
- **Vector Store**: FAISS
- **LLM**: OpenAI GPT-3.5-turbo
- **Interface**: Streamlit

## Installation
1. Cloner le repo
2. `pip install -r requirements.txt`
3. Créer `.env` avec `OPENAI_API_KEY=votre_clé`
4. `streamlit run main.py`

## Utilisation
1. Charger un PDF dans la barre latérale
2. Poser des questions dans l'interface principale

## Exemples de Questions
- "Quel est le sujet principal ?"
- "Résumez les points clés"
- "Que dit le document sur [sujet] ?"

## Limitations
- Supporte seulement les PDFs
- Dépend de la qualité du document source
- Limitée par la taille du contexte OpenAI