def make_decision(scores, research_results, competitors):
    """
    Score ke basis pe accept ya reject decide karta hai.
    Aur founder ke liye specific improvement feedback banata hai.
    """

    final_score = scores["final_score"]
    THRESHOLD = 6.5

    if final_score >= THRESHOLD:
        decision = "ACCEPT"
        message = "This pitch meets our evaluation threshold and is recommended for a meeting."
    else:
        decision = "REJECT"
        message = "This pitch does not meet our threshold at this stage."

    # Founder ke liye specific feedback banao
    feedback = build_feedback(scores, research_results, competitors)

    return {
        "decision": decision,
        "final_score": final_score,
        "threshold": THRESHOLD,
        "message": message,
        "feedback": feedback
    }


def build_feedback(scores, research_results, competitors):
    """
    Har weak area ke liye specific, actionable feedback banata hai.
    """
    feedback_points = []

    # Market feedback
    if scores["market_score"] < 6:
        feedback_points.append(
            f"Market: {scores['market_reasoning']} "
            f"— Please provide specific market size data with sources."
        )

    # Team feedback
    if scores["team_score"] < 6:
        feedback_points.append(
            f"Team: {scores['team_reasoning']} "
            f"— Please detail each founder's relevant industry experience."
        )

    # Traction feedback
    if scores["traction_score"] < 6:
        feedback_points.append(
            f"Traction: {scores['traction_reasoning']} "
            f"— Please share concrete numbers: sales, users, or LOIs."
        )

    # Uniqueness feedback
    if scores["uniqueness_score"] < 6:
        competitor_names = [c.split("-")[0].strip() for c in competitors]
        feedback_points.append(
            f"Uniqueness: {scores['uniqueness_reasoning']} "
            f"— Known competitors include: {', '.join(competitor_names[:3])}. "
            f"Please explain your specific differentiation from these."
        )

    # Disputed claims feedback
    disputed = [r for r in research_results if r["status"] == "DISPUTED"]
    if disputed:
        for d in disputed:
            feedback_points.append(
                f"Disputed claim: '{d['claim']}' — {d['explanation']}"
            )

    return feedback_points


def print_decision(result):
    """Nicely prints the final decision."""

    print("\n" + "=" * 40)
    print(f"FINAL DECISION: {result['decision']}")
    print("=" * 40)
    print(f"Score: {result['final_score']}/10 (threshold: {result['threshold']})")
    print(f"\n{result['message']}")

    if result["decision"] == "REJECT" and result["feedback"]:
        print("\n--- Feedback for Founder ---")
        for i, point in enumerate(result["feedback"], 1):
            print(f"\n{i}. {point}")

    print("=" * 40)


# Test
if __name__ == "__main__":

    # Same scores from scoring.py output
    scores = {
        "market_score": 3,
        "market_reasoning": "Market size of 2.5 million is extremely small for a mass-market product.",
        "team_score": 4,
        "team_reasoning": "No relevant industry experience mentioned.",
        "traction_score": 3,
        "traction_reasoning": "Instagram trends and surveys are not concrete traction.",
        "uniqueness_score": 4,
        "uniqueness_reasoning": "Directly competes with Bikaji and Haldiram's without clear differentiation.",
        "final_score": 3.4
    }

    research_results = [
        {
            "claim": "Large gap between branded and unbranded snacks in India",
            "status": "VERIFIED",
            "explanation": "Multiple sources confirm price gap."
        }
    ]

    competitors = [
        "Haldiram's - large established branded snack company",
        "Bikaji - affordable branded snacks targeting mass market",
        "local unbranded manufacturers - cheap but no branding"
    ]

    result = make_decision(scores, research_results, competitors)
    print_decision(result)