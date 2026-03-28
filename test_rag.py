from rag_engine import rag_engine # type: ignore

query = "What do I need for a theft complaint?"
results = rag_engine.retrieve(query)
print(f"Query: {query}")
for i, res in enumerate(results):
    print(f"{i+1}: {res}")

query = "Is there a 24 hour rule for missing persons?"
results = rag_engine.retrieve(query)
print(f"\nQuery: {query}")
for i, res in enumerate(results):
    print(f"{i+1}: {res}")
