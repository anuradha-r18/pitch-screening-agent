import google.generativeai as genai
from dotenv import load_dotenv
import os
import json
import time

load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
model = genai.GenerativeModel("gemini-2.5-flash")


def score_pitch(pitch_text, qa_pairs, similar_pitches, research_results, competitors):
    """
    Takes everything we know about a pitch and produces a structured score.
    
    pitch_text: original pitch
    qa_pairs: list of {question, answer} dicts
    similar_pitches: list from RAG (similar old pitches with their scores)
    research_results: list of {claim, status, explanation} dicts
    competitors: list of competitor strings
    """

    # Format Q&A for the prompt
    qa_text = ""
    for pair in qa_pairs:
        qa_text += f"Q: {pair['question']}\nA: {pair['answer']}\n\n"

    # Format RAG results
    rag_text = ""
    for p in similar_pitches:
        rag_text += f"- Similar pitch (score was {p['metadata'].get('score', 'N/A')}/10): {p['text'][:150]}...\n"

    # Format research results
    research_text = ""
    for r in research_results:
        research_text += f"- Claim: {r['claim']}\n"
        research_text += f"  Status: {r['status']} — {r['explanation']}\n\n"

    # Format competitors
    competitor_text = "\n".join(competitors) if competitors else "No competitors found"

    prompt = f"""
    You are an experienced startup investor scoring a pitch.

    === ORIGINAL PITCH ===
    {pitch_text}

    === FOUNDER'S ANSWERS TO FOLLOW-UP QUESTIONS ===
    {qa_text}

    === SIMILAR PITCHES FROM OUR DATABASE (for reference) ===
    {rag_text}

    === FACT-CHECKED CLAIMS ===
    {research_text}

    === COMPETITORS IN THIS SPACE ===
    {competitor_text}

    Based on ALL of the above, score this pitch on these 4 dimensions (1-10 each):

    1. market_score: Is the market real, large enough, and growing?
    2. team_score: Does the team have relevant experience to execute this?
    3. traction_score: Is there real evidence people want this product?
    4. uniqueness_score: Is this meaningfully different from competitors?

    Then calculate:
    - final_score: weighted average (market 30%, team 20%, traction 30%, uniqueness 20%)

    For each score, give a specific 1-2 sentence reason based on what you actually read above.

    Respond in this EXACT format (valid JSON only, nothing else):
    {{
        "market_score": <number>,
        "market_reasoning": "<reason>",
        "team_score": <number>,
        "team_reasoning": "<reason>",
        "traction_score": <number>,
        "traction_reasoning": "<reason>",
        "uniqueness_score": <number>,
        "uniqueness_reasoning": "<reason>",
        "final_score": <number>,
        "overall_reasoning": "<2-3 sentence summary of the pitch>"
    }}
    """

    response = model.generate_content(prompt)
    time.sleep(12)
    raw = response.text.strip()

    # Clean up if AI added markdown code blocks
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    result = json.loads(raw)
    return result


def print_scores(scores):
    """Nicely prints the score results."""
    print("\n" + "=" * 40)
    print("PITCH EVALUATION RESULTS")
    print("=" * 40)

    print(f"\nMarket Score:     {scores['market_score']}/10")
    print(f"Reason: {scores['market_reasoning']}")

    print(f"\nTeam Score:       {scores['team_score']}/10")
    print(f"Reason: {scores['team_reasoning']}")

    print(f"\nTraction Score:   {scores['traction_score']}/10")
    print(f"Reason: {scores['traction_reasoning']}")

    print(f"\nUniqueness Score: {scores['uniqueness_score']}/10")
    print(f"Reason: {scores['uniqueness_reasoning']}")

    print(f"\n{'=' * 40}")
    print(f"FINAL SCORE: {scores['final_score']}/10")
    print(f"{'=' * 40}")
    print(f"\nSummary: {scores['overall_reasoning']}")


# Test
if __name__ == "__main__":

    # Sample data (same as what our pipeline would produce)
    pitch_text = """
    We sell affordable branded maize pola sticks targeting children 
    and students in India. There is a large gap between expensive branded 
    snacks and cheap unbranded local options.
    """

    qa_pairs = [
        {
            "question": "What is the market size?",
            "answer": "We estimate the market at 2.5 million, growing at 15% annually based on industry reports."
        },
        {
            "question": "Who is the team?",
            "answer": "Two founders — one handles marketing and design, the other handles sales, logistics and finance."
        },
        {
            "question": "What is your traction?",
            "answer": "We conducted market surveys and the product is trending on Instagram reels."
        }
    ]

    similar_pitches = [
        {
            "text": "Affordable branded snack food company targeting students in India.",
            "metadata": {"score": 6.5, "industry": "food"}
        }
    ]

    research_results = [
        {
            "claim": "Large gap between branded and unbranded snacks in India",
            "status": "VERIFIED",
            "explanation": "Multiple sources confirm price gap between branded and local snacks."
        },
        {
            "claim": "Indian snack food market is growing rapidly",
            "status": "VERIFIED",
            "explanation": "Market reports show strong CAGR for Indian snack food industry."
        }
    ]

    competitors = [
        "Haldiram's - large established branded snack company",
        "Bikaji - affordable branded snacks targeting mass market",
        "local unbranded manufacturers - cheap but no branding"
    ]

    scores = score_pitch(
        pitch_text,
        qa_pairs,
        similar_pitches,
        research_results,
        competitors
    )

    print_scores(scores)