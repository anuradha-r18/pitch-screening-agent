import chromadb
import google.generativeai as genai
from dotenv import load_dotenv
import os

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
genai.configure(api_key=api_key)

# ChromaDB client - ye locally data save karta hai
client = chromadb.PersistentClient(path="./chroma_db")

# Collection = ek folder jisme saare pitch embeddings store honge
collection = client.get_or_create_collection(name="pitches")


def get_embedding(text):
    """
    Text ko numbers (embedding) mein convert karta hai
    using Google's embedding model.
    """
    result = genai.embed_content(
        model="models/gemini-embedding-001",
        content=text
    )
    return result["embedding"]


def add_pitch_to_db(pitch_id, pitch_text, metadata={}):
    """
    Ek pitch ko ChromaDB mein store karta hai.
    metadata mein score, industry, etc. daal sakte ho.
    """
    embedding = get_embedding(pitch_text)

    collection.add(
        ids=[pitch_id],
        embeddings=[embedding],
        documents=[pitch_text],
        metadatas=[metadata]
    )
    print(f"Pitch '{pitch_id}' added to database.")


def find_similar_pitches(pitch_text, top_k=3):
    """
    Naye pitch ke liye similar purane pitches dhundhta hai.
    top_k = kitne results chahiye (default 3)
    """
    embedding = get_embedding(pitch_text)

    results = collection.query(
        query_embeddings=[embedding],
        n_results=top_k
    )

    similar = []
    for i in range(len(results["ids"][0])):
        similar.append({
            "id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "similarity": round(1 - results["distances"][0][i], 2),
            "metadata": results["metadatas"][0][i]
        })

    return similar


# ===== TEST: Pehle kuch sample pitches add karo =====
if __name__ == "__main__":

    # Step 1: Kuch purane pitches database mein daalo
    sample_pitches = [
        {
            "id": "pitch_001",
            "text": "We are building an affordable branded snack food company targeting students and young consumers in India. Our product fills the gap between expensive branded snacks and unbranded local options.",
            "metadata": {"industry": "food", "score": 6.5}
        },
        {
            "id": "pitch_002",
            "text": "Our startup creates AI-powered personalized fitness plans for busy professionals. We use machine learning to adapt workouts based on user schedule and fitness level.",
            "metadata": {"industry": "healthtech", "score": 7.2}
        },
        {
            "id": "pitch_003",
            "text": "We manufacture and distribute organic packaged foods targeting health-conscious urban consumers in tier 1 and tier 2 cities across India.",
            "metadata": {"industry": "food", "score": 5.8}
        },
        {
            "id": "pitch_004",
            "text": "A B2B SaaS platform helping small retail shops manage inventory, track sales, and automate reordering using WhatsApp as the interface.",
            "metadata": {"industry": "saas", "score": 7.8}
        },
    ]

    print("Adding sample pitches to database...")
    for p in sample_pitches:
        add_pitch_to_db(p["id"], p["text"], p["metadata"])

    print("\n" + "-" * 40)

    # Step 2: Naye pitch ke liye similar pitches dhundho
    new_pitch = "We sell affordable branded maize pola sticks targeting children and students in India, filling the gap between expensive branded snacks and cheap unbranded local options."

    print("Finding similar pitches for new pitch...")
    print(f"New pitch: {new_pitch}")
    print("-" * 40)

    similar = find_similar_pitches(new_pitch)

    print("Most similar pitches found:")
    for s in similar:
        print(f"\nID: {s['id']}")
        print(f"Similarity: {s['similarity']}")
        print(f"Industry: {s['metadata'].get('industry', 'N/A')}")
        print(f"Previous Score: {s['metadata'].get('score', 'N/A')}")
        print(f"Text: {s['text'][:100]}...")