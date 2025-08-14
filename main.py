import os
import streamlit as st
from dotenv import load_dotenv
from langchain.document_loaders import PyPDFLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.vectorstores import FAISS
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
# import numpy as np  # Pas utilisé pour l'instant
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Essayer d'importer HuggingFace, sinon utiliser scikit-learn
try:
    from langchain.embeddings import HuggingFaceEmbeddings
    from langchain.llms import HuggingFacePipeline
    HUGGINGFACE_AVAILABLE = True
except ImportError:
    HUGGINGFACE_AVAILABLE = False
    print("HuggingFace non disponible, utilisation de scikit-learn")

# Charger les variables d'environnement
load_dotenv()

class RAGChatbot:
    def __init__(self, use_huggingface=True):
        self.use_huggingface = use_huggingface and HUGGINGFACE_AVAILABLE
        
        if self.use_huggingface:
            try:
                # Utiliser HuggingFace
                self.embeddings = HuggingFaceEmbeddings(
                    model_name="sentence-transformers/all-MiniLM-L6-v2",
                    model_kwargs={'device': 'cpu'}
                )
                self.llm = HuggingFacePipeline.from_model_id(
                    model_id="google/flan-t5-small",
                    task="text2text-generation",
                    model_kwargs={"temperature": 0.1, "max_length": 512}
                )
                st.success("🤗 Utilisation de HuggingFace (gratuit)")
            except Exception as e:
                st.warning(f"Erreur HuggingFace: {e}. Basculement vers scikit-learn.")
                self.use_huggingface = False
        
        if not self.use_huggingface:
            # Utiliser scikit-learn comme fallback
            self.vectorizer = TfidfVectorizer(
                max_features=1000,
                stop_words='english',
                lowercase=True,
                ngram_range=(1, 2)
            )
            self.chunks = []
            self.vectors = None
            st.info("🔬 Utilisation de scikit-learn (léger et rapide)")
        
        self.vectorstore = None
        self.qa_chain = None
        
    def load_documents(self, file_path):
        """Étape 1: Document Ingestion"""
        if file_path.endswith('.txt'):
            loader = TextLoader(file_path, encoding='utf-8')
        elif file_path.endswith('.pdf'):
            loader = PyPDFLoader(file_path)
        else:
            raise ValueError("Format de fichier non supporté. Utilisez .pdf ou .txt")
        
        documents = loader.load()
        
        # Chunking strategy
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100
        )
        
        chunks = text_splitter.split_documents(documents)
        
        if not self.use_huggingface:
            # Pour scikit-learn, stocker les chunks
            self.chunks = [chunk.page_content for chunk in chunks]
        
        return chunks
    
    def create_vectorstore(self, chunks):
        """Étape 2: Indexing and Storage"""
        if self.use_huggingface:
            self.vectorstore = FAISS.from_documents(chunks, self.embeddings)
        else:
            # Utiliser scikit-learn TF-IDF
            self.vectors = self.vectorizer.fit_transform(self.chunks)
            st.success(f"Vecteurs TF-IDF créés: {self.vectors.shape}")
        return True
    
    def setup_retrieval_chain(self):
        """Étape 3: Retrieval + Étape 4: Generation"""
        
        if self.use_huggingface:
            # Template de prompt personnalisé
            prompt_template = """Use the following context to answer the question. 
            If you don't find the answer in the context, just say you don't know.

            Context: {context}

            Question: {question}
            
            Answer:"""
            
            PROMPT = PromptTemplate(
                template=prompt_template, 
                input_variables=["context", "question"]
            )
            
            # Créer la chaîne de Retrieval QA
            self.qa_chain = RetrievalQA.from_chain_type(
                llm=self.llm,
                chain_type="stuff",
                retriever=self.vectorstore.as_retriever(search_kwargs={"k": 3}),
                chain_type_kwargs={"prompt": PROMPT}
            )
        else:
            # Pour scikit-learn, pas de chaîne complexe
            self.qa_chain = "sklearn_mode"
        
        return True
    
    def query(self, question):
        """Répondre à une question"""
        if self.qa_chain is None:
            return "Veuillez d'abord charger un document."
        
        if self.use_huggingface:
            response = self.qa_chain.run(question)
            return response
        else:
            # Mode scikit-learn
            return self._sklearn_query(question)
    
    def _sklearn_query(self, question):
        """Réponse avec scikit-learn"""
        if self.vectors is None:
            return "Vectorstore non initialisé."
        
        # Recherche de similarité
        query_vector = self.vectorizer.transform([question])
        similarities = cosine_similarity(query_vector, self.vectors).flatten()
        
        # Trouver les 3 meilleurs chunks
        top_indices = similarities.argsort()[-3:][::-1]
        
        # Réponse simple basée sur le contenu
        context_chunks = [self.chunks[idx] for idx in top_indices if similarities[idx] > 0.1]
        
        if not context_chunks:
            return "Je n'ai pas trouvé d'information pertinente dans le document."
        
        # Réponse basée sur les mots-clés
        question_lower = question.lower()
        
        if any(word in question_lower for word in ['résumé', 'summary', 'principal', 'main']):
            return f"Résumé basé sur le document: {context_chunks[0][:300]}..."
        elif any(word in question_lower for word in ['points', 'key', 'important']):
            return f"Points importants: {context_chunks[0][:250]}..."
        else:
            return f"D'après le document: {context_chunks[0][:200]}..."

# Interface Streamlit
def main():
    st.title("🤖 Naive RAG Chatbot - Phase 1")
    st.write("Posez des questions sur vos documents PDF !")
    
    # Initialiser le chatbot
    if 'chatbot' not in st.session_state:
        st.session_state.chatbot = RAGChatbot()
        st.session_state.document_loaded = False
        st.session_state.current_file = None
    
    # Sidebar pour upload de fichier
    with st.sidebar:
        st.header("📄 Charger un Document")
        uploaded_file = st.file_uploader("Choisir un fichier", type=["pdf", "txt"])
        
        # Bouton pour réinitialiser
        if st.session_state.document_loaded:
            st.info(f"📄 Document actuel: {st.session_state.current_file}")
            if st.button("🔄 Charger un nouveau document"):
                st.session_state.document_loaded = False
                st.session_state.current_file = None
                st.session_state.chatbot = RAGChatbot()  # Réinitialiser le chatbot
                st.rerun()
        
        # Vérifier si c'est un nouveau fichier ou si aucun document n'est chargé
        should_process = (uploaded_file is not None and 
                         (not st.session_state.document_loaded or 
                          st.session_state.current_file != uploaded_file.name))
        
        if should_process:
            # Sauvegarder le fichier temporairement
            file_extension = uploaded_file.name.split('.')[-1].lower()
            temp_filename = f"temp.{file_extension}"
            
            if file_extension == 'txt':
                # Pour les fichiers texte, sauvegarder en mode texte
                with open(temp_filename, "w", encoding='utf-8') as f:
                    f.write(uploaded_file.getvalue().decode('utf-8'))
            else:
                # Pour les fichiers PDF, sauvegarder en mode binaire
                with open(temp_filename, "wb") as f:
                    f.write(uploaded_file.getbuffer())
            
            with st.spinner("Traitement du document..."):
                try:
                    # Charger et traiter le document
                    chunks = st.session_state.chatbot.load_documents(temp_filename)
                    st.session_state.chatbot.create_vectorstore(chunks)
                    st.session_state.chatbot.setup_retrieval_chain()
                    st.session_state.document_loaded = True
                    st.session_state.current_file = uploaded_file.name
                    st.success(f"✅ Document chargé ! {len(chunks)} chunks créés.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erreur lors du chargement: {e}")
                finally:
                    # Nettoyer le fichier temporaire
                    if os.path.exists(temp_filename):
                        os.remove(temp_filename)
    
    # Interface principale de chat
    if st.session_state.document_loaded:
        st.header("💬 Posez vos questions")
        
        question = st.text_input("Votre question:")
        
        if st.button("Demander") and question:
            with st.spinner("Recherche de la réponse..."):
                response = st.session_state.chatbot.query(question)
                st.write("**Réponse:**")
                st.write(response)
    else:
        st.info("👈 Veuillez charger un document PDF ou TXT dans la barre latérale pour commencer.")
        
        # Afficher des exemples
        st.subheader("📝 Exemples de questions")
        st.write("- Quel est le sujet principal de ce document ?")
        st.write("- Résumez les points importants")
        st.write("- Que dit le document à propos de... ?")
        
        # Instructions pour changer de document
        st.subheader("🔄 Changer de document")
        st.write("Pour analyser un nouveau document, uploadez-le simplement dans la barre latérale. L'ancien document sera automatiquement remplacé.")

if __name__ == "__main__":
    main()