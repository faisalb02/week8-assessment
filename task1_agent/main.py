from agent import run_agent


def main():

    goals = [
        "What were March sales and what is 12% of that?",
        "What is the sales amount for January?",
        "Search the knowledge base for the leave policy"
    ]

    for goal in goals:
        run_agent(goal, use_real_llm=True)


if __name__ == "__main__":
    main()