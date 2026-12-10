import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.answer_generation import service
from app.answer_generation.provider_client import ProviderResponse
from app.rag.config import SubjectScope

RN_QUESTION = (
    'Describe Recursive Neural Network and types of Recursive Neural Network. '
    'Explain its advantages. [9]'
)
SETTINGS = SimpleNamespace(
    answer_context_top_k=4,
    answer_context_max_chars=600,
    answer_context_max_total_chars=5000,
)


def question(text: str = RN_QUESTION, marks: int = 9) -> dict:
    return {'text': text, 'marks': marks, 'section': 'A'}


def chunk(chunk_id: str, text: str) -> dict:
    return {
        'chunk_id': chunk_id,
        'source_type': 'book',
        'source_filename': 'Deep Learning Book.pdf',
        'source_path': (
            'RAG/Knowledge_Base/IT/BE/Sem-7/Deep Learning/Books/Deep Learning Book.pdf'
        ),
        'topic': 'Deep Learning',
        'page_number': 10,
        'chunk_text': text,
        'similarity': 0.8,
        'image_assets': [],
        'rank': 1,
    }


def incomplete_rnn_answer() -> dict:
    return {
        'intro': (
            'A Recursive Neural Network applies the same weights recursively over '
            'a structured input [S1].'
        ),
        'sections': [
            {
                'heading': 'Architecture',
                'points': [
                    'It composes child representations into a parent representation [S1].'
                ],
            }
        ],
        'diagram': None,
        'usedSourceIds': ['S1'],
        'insufficientContext': True,
    }


def complete_rnn_answer() -> dict:
    return {
        'intro': (
            'A Recursive Neural Network (RNN) applies the same weights recursively '
            'over a structured input [S1].'
        ),
        'sections': [
            {
                'heading': 'Architecture',
                'points': [
                    'It composes child representations into a parent representation [S1].'
                ],
            },
            {
                'heading': 'Types of Recursive Neural Networks',
                'points': [
                    'Spatial RNNs build recursive representations for images.',
                    'Tree-structured RNNs parse syntactic trees.',
                ],
            },
            {
                'heading': 'Advantages of Recursive Neural Networks',
                'points': [
                    'They share parameters and reduce the number of weights.',
                    'They capture hierarchical and variable-length structure.',
                ],
            },
            {
                'heading': 'Example',
                'points': [
                    'For the sentence "The cat sat on the mat", a tree-structured '
                    'RNN combines the words bottom-up into a sentence representation.'
                ],
            },
        ],
        'diagram': {
            'type': 'mermaid',
            'title': 'Recursive Neural Network',
            'code': 'flowchart TD\n  A[Child] --> B[Parent]',
        },
        'usedSourceIds': ['S1'],
        'insufficientContext': False,
    }


class QuestionUnderstandingTests(unittest.TestCase):
    def test_compound_rnn_question_is_split_into_all_required_parts(self) -> None:
        analysis = service._analyze_question(question())
        kinds = [requirement['kind'] for requirement in analysis['requirements']]
        self.assertEqual(analysis['main_topic'], 'Recursive Neural Network')
        self.assertIn('definition', kinds)
        self.assertIn('types', kinds)
        self.assertIn('advantages', kinds)
        self.assertIn('example', kinds)
        queries = ' | '.join(
            service._build_retrieval_queries(analysis, 'Deep Learning')
        ).lower()
        self.assertIn('types', queries)
        self.assertIn('advantages', queries)

    def test_architecture_question_uses_topic_not_requirement_word(self) -> None:
        analysis = service._analyze_question(
            question('Explain the architecture, working, and applications of CNN. [10]', 10)
        )
        self.assertEqual(analysis['main_topic'], 'CNN')
        topics = {
            requirement['topic']
            for requirement in analysis['requirements']
            if requirement['kind'] != 'example'
        }
        self.assertEqual(topics, {'CNN'})


class AnswerCompletenessTests(unittest.TestCase):
    def test_validation_flags_missing_types_advantages_and_example(self) -> None:
        analysis = service._analyze_question(question())
        issues = service._answer_issues(incomplete_rnn_answer(), analysis)
        self.assertIn('Types', issues)
        self.assertIn('Advantages', issues)
        self.assertTrue(any('example' in issue.lower() for issue in issues))

    def test_validation_accepts_complete_answer_with_example_at_end(self) -> None:
        analysis = service._analyze_question(question())
        self.assertEqual(service._answer_issues(complete_rnn_answer(), analysis), [])

    def test_validation_rejects_example_that_is_not_last(self) -> None:
        analysis = service._analyze_question(question())
        answer = complete_rnn_answer()
        answer['sections'] = answer['sections'][:-1] + [
            {
                'heading': 'Example',
                'points': ['A tree RNN combines words into a sentence representation.'],
            },
            {'heading': 'Conclusion', 'points': ['This concludes the answer.']},
        ]
        issues = service._answer_issues(answer, analysis)
        self.assertTrue(any('example' in issue.lower() for issue in issues))

    def test_invalid_citations_and_insufficiency_notes_are_removed(self) -> None:
        answer = complete_rnn_answer()
        answer['intro'] += ' The retrieved source context was insufficient for some parts.'
        answer['sections'][0]['points'].append('This is not in the source [S9].')
        service._sanitize_answer(answer, 1)
        answer_text = ' '.join(
            [answer['intro']]
            + [
                point
                for section in answer['sections']
                for point in section['points']
            ]
        )
        self.assertNotIn('insufficient', answer_text.lower())
        self.assertNotIn('S9', answer_text)
        self.assertIn('[S1]', answer_text)
        self.assertFalse(answer['insufficientContext'])


class RetrievalAndRepairTests(unittest.TestCase):
    def test_retrieval_uses_main_and_subquestion_queries_and_merges_chunks(self) -> None:
        analysis = service._analyze_question(question())
        calls: list[str] = []

        def fake_retrieve(scope, query, top_k=5):
            calls.append(query.lower())
            if 'types' in query.lower():
                return {
                    'status': 'ok',
                    'results': [
                        chunk(
                            'c-types',
                            'Recursive Neural Networks include spatial and tree-structured types.',
                        )
                    ],
                }
            if 'advantages' in query.lower():
                return {
                    'status': 'ok',
                    'results': [
                        chunk(
                            'c-adv',
                            'Parameter sharing is an advantage of recursive neural networks.',
                        )
                    ],
                }
            if 'definition' in query.lower():
                return {
                    'status': 'ok',
                    'results': [
                        chunk(
                            'c-def',
                            'A recursive neural network applies weights recursively over structured input.',
                        )
                    ],
                }
            return {
                'status': 'ok',
                'results': [
                    chunk(
                        'c-main',
                        'Recursive neural networks learn hierarchical representations.',
                    )
                ],
            }

        with patch.object(service, 'retrieve', side_effect=fake_retrieve):
            results = service._retrieve_for_question(
                SubjectScope(), analysis, question(), SETTINGS
            )

        ids = {result['chunk_id'] for result in results}
        self.assertTrue({'c-def', 'c-types', 'c-adv'}.issubset(ids))
        joined = ' | '.join(calls)
        self.assertIn('types', joined)
        self.assertIn('advantages', joined)

    def test_repair_prompt_requests_missing_parts_with_knowledge_gap_rules(self) -> None:
        analysis = service._analyze_question(question())
        responses = [json.dumps(incomplete_rnn_answer()), json.dumps(complete_rnn_answer())]
        prompts: list[str] = []

        def fake_generate(prompt, question_arg, settings, repair=False):
            prompts.append(prompt)
            return ProviderResponse(
                responses.pop(0), 'Gemini Flash', 'gemini-test'
            )

        with patch.object(service, '_generate_raw_answer', side_effect=fake_generate):
            answer, provider, model = service._generate_validated_answer(
                question(), analysis, '[S1] definition context', None, 1
            )

        self.assertEqual(provider, 'Gemini Flash')
        self.assertEqual(model, 'gemini-test')

        self.assertEqual(len(prompts), 2)
        self.assertIn('MISSING OR WEAK PARTS', prompts[1])
        self.assertIn('Types', prompts[1])
        self.assertIn('Advantages', prompts[1])
        self.assertIn('Example', prompts[1])
        self.assertIn('own accurate, standard Deep Learning knowledge', prompts[1])
        self.assertIn('Example', answer['sections'][-1]['heading'])

    def test_generation_supplements_incomplete_rag_and_returns_complete_answer(self) -> None:
        definition_only = {
            'status': 'ok',
            'results': [
                chunk(
                    'c-def',
                    'A recursive neural network applies weights recursively over structured input.',
                )
            ],
        }
        responses = [json.dumps(incomplete_rnn_answer()), json.dumps(complete_rnn_answer())]
        prompts: list[str] = []

        def fake_generate(prompt, question_arg, settings, repair=False):
            prompts.append(prompt)
            return ProviderResponse(
                responses.pop(0), 'Gemini Flash', 'gemini-test'
            )

        with patch.object(service, 'retrieve', return_value=definition_only), patch.object(
            service, '_generate_raw_answer', side_effect=fake_generate
        ):
            answer, sources, provider, model = service._generate_answer(
                question(), SETTINGS
            )

        self.assertEqual(provider, 'Gemini Flash')
        self.assertEqual(model, 'gemini-test')

        self.assertEqual(len(prompts), 2)
        self.assertIn('own reliable, standard Deep Learning knowledge', prompts[0])
        self.assertIn('own accurate, standard Deep Learning knowledge', prompts[1])
        headings = [section['heading'] for section in answer['sections']]
        self.assertTrue(any('Types' in heading for heading in headings))
        self.assertTrue(any('Advantages' in heading for heading in headings))
        self.assertEqual(headings[-1], 'Example')
        self.assertTrue(sources[0]['used'])
        self.assertFalse(answer['insufficientContext'])

    def test_no_retrieval_still_preserves_existing_failure_behavior(self) -> None:
        with patch.object(
            service, 'retrieve', return_value={'status': 'no_results', 'results': []}
        ):
            with self.assertRaises(service.AnswerGenerationError) as raised:
                service._generate_answer(question(), SETTINGS)
        self.assertIn('source context', str(raised.exception).lower())


if __name__ == '__main__':
    unittest.main(verbosity=2)
