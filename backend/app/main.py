
from app.llm_config import get_llm


# ==========================================
# 1. REUSABLE AI FUNCTION
# ==========================================

def ask_ai(question: str):
    """
    Send a question to Sarvam and return its response.

    The Sarvam client is initialized only when this
    function is called.
    """

    if not isinstance(question, str) or not question.strip():
        return "Please enter a valid question."

    try:
        llm = get_llm()
        response = llm.invoke(question)

        answer = response.content

        if isinstance(answer, list):
            answer = "".join(
                item.get("text", "")
                if isinstance(item, dict)
                else str(item)
                for item in answer
            )

        return str(answer).strip()

    except Exception as error:
        print("\nSarvam AI request failed:")
        print(error)
        return "Unable to generate a response. Please check the error above."


# ==========================================
# 2. COMMAND LINE INTERFACE
# ==========================================

def main():

    print("\n===== RESEARCHAI COMMAND LINE =====")
    print("AI Provider: Sarvam")

    question = input("\nEnter your question: ")

    answer = ask_ai(question)

    print("\n===== AI RESPONSE =====")
    print(answer)


if __name__ == "__main__":
    main()
