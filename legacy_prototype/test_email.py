from email_service import send_decision_to_founder

send_decision_to_founder(
    founder_email="anuradharaghuwanshi033@gmail.com", 
    founder_name="Test Founder",
    decision="REJECT",
    scores={
        "final_score": 3.4,
        "market_score": 3,
        "team_score": 4,
        "traction_score": 3,
        "uniqueness_score": 4
    },
    feedback=[
        "Please provide specific market size data.",
        "Please detail your team's experience."
    ]
)