import asyncio
import unittest

from llama_index.core.schema import NodeWithScore

import agent


class DummyResponse:
    def __str__(self) -> str:
        return "final answer"


class DummyRetriever:
    def __init__(self, nodes):
        self._nodes = nodes
        self.queries = []

    def retrieve(self, query):
        self.queries.append(query)
        return self._nodes


class DummySynthesizer:
    def __init__(self):
        self.calls = []

    def synthesize(self, query, nodes):
        self.calls.append((query, nodes))
        return DummyResponse()


class DummyNode:
    def __init__(self, score):
        self.score = score


class AgentWorkflowTests(unittest.TestCase):
    def test_normalize_query_rejects_empty_message(self):
        for message in ["", "   ", None]:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, "Please enter a question"):
                    agent.normalize_query(message)

    def test_context_confidence_uses_highest_score(self):
        nodes = [
            NodeWithScore(node=DummyNode(0.1), score=0.1),
            NodeWithScore(node=DummyNode(0.7), score=0.7),
        ]

        self.assertEqual(agent.context_confidence(nodes), 0.7)

    def test_context_confidence_falls_back_to_zero_when_missing_scores(self):
        nodes = [NodeWithScore(node=DummyNode(None), score=None)]

        self.assertEqual(agent.context_confidence(nodes), 0.0)

    def test_needs_more_context_flags_low_confidence(self):
        self.assertTrue(agent.needs_more_context(0.2, 0.35))
        self.assertFalse(agent.needs_more_context(0.5, 0.35))

    def test_workflow_returns_validation_message_for_empty_input(self):
        workflow = agent.RAGWorkflow(
            retriever=DummyRetriever([]),
            response_synthesizer=DummySynthesizer(),
            timeout=10,
        )

        result = asyncio.run(workflow.run(start_event=agent.UserQueryEvent(message="   ")))

        self.assertEqual(result.response_text, "Please enter a question before sending it.")

    def test_workflow_requests_more_context_when_no_nodes(self):
        workflow = agent.RAGWorkflow(
            retriever=DummyRetriever([]),
            response_synthesizer=DummySynthesizer(),
            timeout=10,
        )

        result = asyncio.run(workflow.run(start_event=agent.UserQueryEvent(message="What is this about?")))

        self.assertEqual(
            result.response_text,
            "No relevant context found. Please add more detail or rephrase your question.",
        )

    def test_workflow_requests_more_context_when_confidence_is_low(self):
        nodes = [NodeWithScore(node=DummyNode(0.2), score=0.2)]
        workflow = agent.RAGWorkflow(
            retriever=DummyRetriever(nodes),
            response_synthesizer=DummySynthesizer(),
            confidence_threshold=0.35,
            timeout=10,
        )

        result = asyncio.run(workflow.run(start_event=agent.UserQueryEvent(message="What is this about?")))

        self.assertEqual(
            result.response_text,
            "I found some context, but the confidence is too low to answer safely. "
            "Please add a bit more detail or narrow the question.",
        )

    def test_workflow_synthesizes_answer_when_confidence_is_high(self):
        nodes = [NodeWithScore(node=DummyNode(0.9), score=0.9)]
        retriever = DummyRetriever(nodes)
        synthesizer = DummySynthesizer()
        workflow = agent.RAGWorkflow(
            retriever=retriever,
            response_synthesizer=synthesizer,
            confidence_threshold=0.35,
            timeout=10,
        )

        result = asyncio.run(workflow.run(start_event=agent.UserQueryEvent(message="What is this about?")))

        self.assertEqual(result.response_text, "final answer")
        self.assertEqual(retriever.queries, ["What is this about?"])
        self.assertEqual(synthesizer.calls, [("What is this about?", nodes)])


if __name__ == "__main__":
    unittest.main()
