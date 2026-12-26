from tavily import TavilyClient
from dotenv import load_dotenv
import os
import google.generativeai as genai
import time


load_dotenv()

# Tavily client setup
tavily = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

# Gemini setup (for analyzing search results)
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
model = genai.GenerativeModel("gemini-2.5-flash")


def extract_claims(pitch_text):
    """
    Reads the pitch and extracts specific factual claims
    that can be verified online.
    """
    prompt = f"""
    Read this startup pitch carefully:

    "{pitch_text}"

    Extract up to 3 specific factual claims that can be verified 
    through web search. These should be concrete statements about:
    - Market size or growth
    - Industry trends
    - Consumer behavior
    - Competition landscape

    Do NOT include vague claims like "our product is great."
    Only include claims that have a factual answer online.

    Respond in this exact format, one claim per line:
    CLAIM: <specific factual claim here>
    """

    response = model.generate_content(prompt)
    time.sleep(12)
    result = response.text.strip()

    claims = []
    for line in result.split("\n"):
        if line.startswith("CLAIM:"):
            claim = line.replace("CLAIM:", "").strip()
            claims.append(claim)

    return claims


def verify_claim(claim):
    """
    Searches the web for a claim and checks if it's true or false.
    """
    # Step 1: Search the web
    search_results = tavily.search(
        query=claim,
        max_results=3
    )

    # Step 2: Get the search result content
    search_content = ""
    for result in search_results["results"]:
        search_content += f"Source: {result['url']}\n"
        search_content += f"Content: {result['content']}\n\n"

    # Step 3: Ask AI to analyze if the claim is supported
    prompt = f"""
    Claim to verify: "{claim}"

    Web search results:
    {search_content}

    Based on the search results, is this claim:
    - VERIFIED: clearly supported by evidence
    - UNVERIFIED: not enough evidence found
    - DISPUTED: evidence contradicts the claim

    Respond in this exact format:
    STATUS: <VERIFIED or UNVERIFIED or DISPUTED>
    EXPLANATION: <one sentence explaining why>
    """

    response = model.generate_content(prompt)
    time.sleep(12)
    result = response.text.strip()

    # Parse the response
    status = "UNVERIFIED"
    explanation = ""

    for line in result.split("\n"):
        if line.startswith("STATUS:"):
            status = line.replace("STATUS:", "").strip()
        if line.startswith("EXPLANATION:"):
            explanation = line.replace("EXPLANATION:", "").strip()

    return {
        "claim": claim,
        "status": status,
        "explanation": explanation
    }


def check_competitors(pitch_text):
    """
    Automatically searches for competitors 
    regardless of what founder mentioned.
    """
    # Step 1: Ask AI what industry/product this is
    prompt = f"""
    Read this pitch: "{pitch_text}"
    
    In maximum 10 words, what product or service is this?
    Example: "affordable branded snack food for students in India"
    
    Respond with just the description, nothing else.
    """
    
    response = model.generate_content(prompt)
    time.sleep(12)
    product_description = response.text.strip()
    
    # Step 2: Search for competitors
    search_query = f"competitors of {product_description}"
    search_results = tavily.search(
        query=search_query,
        max_results=3
    )
    
    search_content = ""
    for result in search_results["results"]:
        search_content += f"Source: {result['url']}\n"
        search_content += f"Content: {result['content']}\n\n"
    
    # Step 3: Ask AI to list the competitors found
    prompt = f"""
    A startup is building: "{product_description}"
    
    Based on these search results:
    {search_content}
    
    List the main existing competitors in this space.
    Be specific — name actual companies if found.
    
    Respond in this format:
    COMPETITOR: <company name> - <one line about them>
    
    If no clear competitors found, respond with:
    NO_COMPETITORS_FOUND
    """
    
    response = model.generate_content(prompt)
    time.sleep(12)
    result = response.text.strip()
    
    competitors = []
    for line in result.split("\n"):
        if line.startswith("COMPETITOR:"):
            competitor = line.replace("COMPETITOR:", "").strip()
            competitors.append(competitor)
    
    return {
        "product": product_description,
        "competitors": competitors
    }



def research_pitch(pitch_text):
    print("Extracting claims from pitch...")
    claims = extract_claims(pitch_text)
    print(f"Found {len(claims)} claims to verify\n")
    print("-" * 40)

    results = []
    for claim in claims:
        print(f"Verifying: {claim}")
        result = verify_claim(claim)
        results.append(result)
        print(f"Status: {result['status']}")
        print(f"Explanation: {result['explanation']}")
        print("-" * 40)

    # Competitor check - always runs, regardless of pitch
    print("Checking competitors...")
    competitor_data = check_competitors(pitch_text)
    print(f"Product identified as: {competitor_data['product']}")
    
    if competitor_data["competitors"]:
        print("Competitors found:")
        for c in competitor_data["competitors"]:
            print(f"  - {c}")
    else:
        print("No clear competitors found online.")
    
    print("-" * 40)

    return {
        "claim_results": results,
        "competitor_data": competitor_data
    }





if __name__ == "__main__":
    pitch_text = """
    We sell affordable branded maize pola sticks targeting children 
    and students in India. There is a large gap between expensive branded 
    snacks and cheap unbranded local options. The Indian snack food market 
    is growing rapidly, driven by increasing urbanization and demand for 
    hygienic packaged food among mass-market consumers.
    """

    research_pitch(pitch_text)