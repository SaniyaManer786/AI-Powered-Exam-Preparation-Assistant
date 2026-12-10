import unittest

from app.rag.ranking import (
    LEAD_PHRASE_BOOST,
    SECTION_TITLE_BOOST,
    SHORT_CHUNK_PENALTY,
    candidate_count,
    rerank_results,
)


def result(rank, similarity, text, source="book.pdf", page=1):
    return {
        "rank": rank,
        "similarity": similarity,
        "chunk_text": text,
        "source_filename": source,
        "page_number": page,
    }


class RagRankingTests(unittest.TestCase):
    def test_candidate_count_fetches_a_wider_pool(self) -> None:
        self.assertEqual(candidate_count(5), 20)
        self.assertEqual(candidate_count(1), 11)

    def test_lead_phrase_boost_promotes_matching_chunk(self) -> None:
        query = "Explain stochastic gradient descent and its variants."
        rows = [
            result(1, 0.70, "Gradient descent is an optimization method used in deep learning."),
            result(
                2,
                0.60,
                "Stochastic gradient descent (SGD) reduces computational cost at each iteration.",
                page=2,
            ),
        ]

        ranked = rerank_results(query, rows, top_k=2)

        self.assertEqual(ranked[0]["page_number"], 2)
        self.assertEqual(ranked[0]["ranking_adjustments"]["exact_phrase_boost"], 0.06)
        self.assertEqual(ranked[0]["ranking_adjustments"]["lead_phrase_boost"], LEAD_PHRASE_BOOST)

    def test_section_title_boost_promotes_heading_over_generic_match(self) -> None:
        query = "How are feature maps produced in a CNN?"
        rows = [
            result(
                1,
                0.53,
                "We assume that the ci feature maps are the intermediate output of the CNN based on the input image.",
                page=584,
            ),
            result(
                2,
                0.51,
                "6.2.6 Feature Map and Receptive Field\nAs described in Section 6.1.4, the convolutional layer output is a feature map.",
                page=256,
            ),
        ]

        ranked = rerank_results(query, rows, top_k=2)

        self.assertEqual(ranked[0]["page_number"], 256)
        self.assertEqual(
            ranked[0]["ranking_adjustments"]["section_title_boost"],
            SECTION_TITLE_BOOST,
        )

    def test_overqualified_heading_does_not_receive_section_title_boost(self) -> None:
        query = "How do recurrent neural networks process sequential data?"
        rows = [
            result(
                1,
                0.65,
                "Chapter 10 Sequence Modeling: Recurrent and Recursive Nets\nRecurrent neural networks process sequential data.",
                page=389,
            ),
            result(
                2,
                0.58,
                "## Working of Bidirectional Recurrent Neural Networks (BRNNs)\nBRNNs process sequential data in both directions.",
            ),
        ]

        ranked = rerank_results(query, rows, top_k=2)
        brnn = next(row for row in ranked if "Bidirectional" in row["chunk_text"])

        self.assertEqual(ranked[0]["page_number"], 389)
        self.assertEqual(brnn["ranking_adjustments"]["section_title_boost"], 0.0)

    def test_short_chunk_penalty_ranks_longer_chunk_first(self) -> None:
        query = "What is an autoencoder?"
        rows = [
            result(1, 0.50, "Autoencoder"),
            result(2, 0.48, "An autoencoder learns a compressed representation of its input data and reconstructs the original input."),
        ]

        ranked = rerank_results(query, rows, top_k=2)

        self.assertEqual(ranked[0]["ranking_score"], 0.48)
        self.assertEqual(ranked[1]["ranking_adjustments"]["short_chunk_penalty"], -SHORT_CHUNK_PENALTY)

    def test_same_page_cap_fills_from_another_source(self) -> None:
        query = "What is backpropagation?"
        rows = [
            result(1, 0.90, "Backpropagation computes gradients.", page=1),
            result(2, 0.80, "Backpropagation uses the chain rule.", page=1),
            result(3, 0.70, "Backpropagation updates network weights.", page=1),
            result(4, 0.60, "Backpropagation is used in training.", page=1),
            result(5, 0.50, "Backpropagation is covered in this note.", source="notes.md", page=None),
        ]

        ranked = rerank_results(query, rows, top_k=3)
        first_page = [row for row in ranked if row["source_filename"] == "book.pdf"]

        self.assertEqual(len(ranked), 3)
        self.assertEqual(len(first_page), 2)
        self.assertEqual(ranked[2]["source_filename"], "notes.md")
        self.assertEqual([row["rank"] for row in ranked], [1, 2, 3])
        for row in ranked:
            for key in (
                "_chunk_tokens",
                "_phrase_match_length",
                "_lead_match_length",
                "_title_match_length",
                "_title_extra_count",
            ):
                self.assertNotIn(key, row)

    def test_empty_results_are_returned_unchanged(self) -> None:
        self.assertEqual(rerank_results("query", [], top_k=5), [])


if __name__ == "__main__":
    unittest.main()
