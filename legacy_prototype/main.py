import google.generativeai as genai
from dotenv import load_dotenv
import os
from extract_text import extract_pitch_text
from google.api_core.exceptions import ResourceExhausted


load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
genai.configure(api_key=api_key)
model = genai.GenerativeModel("gemini-2.5-flash")



def check_pitch_valid(pitch_text):
    if not pitch_text or len(pitch_text.strip()) < 20:
        return False, "Pitch is too short or empty."

    prompt = f"""
You are reviewing a startup pitch submission.

    Pitch: "{pitch_text}"

    Determine if this is a genuine startup pitch attempt, or if it is spam, 
    random text, gibberish, or completely unrelated content.

    A genuine pitch doesn't need to be good - it just needs to describe 
    some kind of real product, service, or business idea.

    Respond with exactly one word: VALID or INVALID"""  # existing prompt as-is

    try:
        response = model.generate_content(prompt)
        result = response.text.strip().upper()
    except ResourceExhausted:
        return False, "AI quota exceeded — please try again in a moment."
    except Exception as e:
        return False, f"Something went wrong: {str(e)}"

    if 'VALID' in result and 'INVALID' not in result:
        return True, "Pitch is valid."
    else:
        return False, "Pitch is invalid. It may be spam, gibberish, or unrelated content."
    



def generate_followup_questions(pitch_text):
    """
    Reads the pitch, decides what's missing, 
    and generates follow-up questions for it.
    """

    prompt = f"""
    You are an investor reviewing this startup pitch:

    "{pitch_text}"

    Check if the pitch clearly covers these 4 areas:
    1. Market size or demand - is there evidence the market is real and big enough?
    2. Team - who is building this, what is their relevant experience?
    3. Traction - any existing users, revenue, or proof people want this?
    4. Uniqueness - how is this different from existing competitors?

    For any area that is missing or unclear, write ONE specific follow-up 
    question to ask the founder. If an area is already covered well, skip it.

    Respond in this exact format, one question per line:
    QUESTION: <your question here>

    If all 4 areas are already covered, respond with just:
    COMPLETE
    """

    response = model.generate_content(prompt)
    result = response.text.strip()

    if result == "COMPLETE":
        return []

    questions = []
    for line in result.split("\n"):
        if line.startswith("QUESTION:"):
            question = line.replace("QUESTION:", "").strip()
            questions.append(question)

    return questions



def collect_answers(questions):
    """
    Asks the founder each question in the terminal and collects answers.
    """
    qa_pairs = []
    for question in questions:
        print(f"\n{question}")
        answer = input("Your answer: ")
        qa_pairs.append({"question": question, "answer": answer})
    return qa_pairs


# def check_answers_complete(qa_pairs):
#     """
#     Checks if the answers are substantive enough, or too vague/empty.
#     Returns a list of questions that still need better answers.
#     """
#     incomplete = []

#     for pair in qa_pairs:
#         question = pair["question"]
#         answer = pair["answer"]

#         # Quick check first - empty or very short answers fail immediately
#         if not answer or len(answer.strip()) < 10:
#             incomplete.append(question)
#             continue

#         # Ask the AI if the answer actually addresses the question
#         prompt = f"""
#         Question asked: "{question}"
#         Founder's answer: "{answer}"

#         Does this answer meaningfully address the question with some 
#         real information? Or is it vague, evasive, or a non-answer 
#         (like "not sure" or "we'll figure it out later")?

#         Respond with exactly one word: COMPLETE or INCOMPLETE
#         """

#         response = model.generate_content(prompt)
#         result = response.text.strip().upper()

#         if "INCOMPLETE" in result:
#             incomplete.append(question)

#     return incomplete


def check_answers_complete(qa_pairs):
    """
    Checks if answers are substantive enough.
    Returns list of dicts with question + specific feedback on what's missing.
    """
    incomplete = []

    for pair in qa_pairs:
        question = pair["question"]
        answer = pair["answer"]

        if not answer or len(answer.strip()) < 10:
            incomplete.append({
                "question": question,
                "feedback": "Answer is too short or empty. Please provide more detail."
            })
            continue

        prompt = f"""
        Question asked: "{question}"
        Founder's answer: "{answer}"

        Does this answer meaningfully address the question with real information?
        Or is it vague, evasive, or a non-answer?

        If the answer is INCOMPLETE, explain in exactly 1-2 sentences what 
        specific information is missing or needs to be added.

        If the answer is COMPLETE, just respond with: COMPLETE

        Format your response as:
        INCOMPLETE: <specific feedback on what is missing>
        or
        COMPLETE
        """

        response = model.generate_content(prompt)
        result = response.text.strip()

        if result.startswith("INCOMPLETE"):
            feedback = result.replace("INCOMPLETE:", "").strip()
            incomplete.append({
                "question": question,
                "feedback": feedback
            })

    return incomplete




if __name__ == "__main__":
    pitch_text = extract_pitch_text("test_pitch.pdf")

    print("Extracted text:")
    print(pitch_text)
    print("-" * 40)

    is_valid, reason = check_pitch_valid(pitch_text)
    print(f"Valid: {is_valid}")
    print(f"Reason: {reason}")
    print("-" * 40)

    if is_valid:
        questions = generate_followup_questions(pitch_text)

        if questions:
            print("Follow-up questions:")
            for q in questions:
                print(f"- {q}")

            # Collect answers
            qa_pairs = collect_answers(questions)

            # Check if they're complete
            incomplete = check_answers_complete(qa_pairs)

            if incomplete:
                print("\nThese answers need more detail:")
                for item in incomplete:
                    print(f"\nQuestion: {item['question']}")
                    print(f"Issue: {item['feedback']}")
            else:
                print("\nAll answers look complete! Ready to move forward.")