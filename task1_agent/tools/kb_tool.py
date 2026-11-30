KNOWLEDGE_BASE = [
    {
        "title": "Leave Policy",
        "content": "Employees can apply for annual leave through the HR system."
    },
    {
        "title": "Work From Home Policy",
        "content": "Employees can request work from home with manager approval."
    },
    {
        "title": "Sales Policy",
        "content": "Monthly sales reports are available from the sales database."
    }
]


def search_kb(query: str) -> str:
    """
    Search the mock knowledge base using keywords.
    """

    if not isinstance(query, str):
        raise ValueError("Query must be a string")

    query = query.strip().lower()

    if not query:
        raise ValueError("Query cannot be empty")

    results = []

    for document in KNOWLEDGE_BASE:
        title = document["title"].lower()
        content = document["content"].lower()

        if query in title or query in content:
            results.append(document)

    if not results:
        return "No relevant documents found."

    output = []

    for document in results:
        output.append(
            f"Title: {document['title']}\n"
            f"Content: {document['content']}"
        )

    return "\n\n".join(output)