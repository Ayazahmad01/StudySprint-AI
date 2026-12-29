"""Offline quiz validation and batch-generation tests with mocked model output."""

import json
import unittest
from unittest.mock import Mock

from quiz_helpers import (
    generate_quiz_batch,
    is_duplicate_question,
    parse_json_response,
    validate_question,
)


def question(stem="Which keyword defines a Python function?", **overrides):
    item = {
        "question": stem,
        "options": {"A": "def", "B": "class", "C": "import", "D": "if"},
        "correct_answer": "a",
        "explanation": "The def keyword defines a function.",
        "topic_tag": "Functions",
    }
    item.update(overrides)
    return item


def reply(*questions):
    return json.dumps({"questions": list(questions)})


def batch(model, count=1, existing=()):
    return generate_quiz_batch(
        client=None, model_id="fake", subject="Python", topic="Basics",
        level="Beginner", count=count, existing_questions=list(existing),
        existing_topics=[], start_number=1, ask_tutor=model,
    )


class TestQuizValidation(unittest.TestCase):
    def test_parse_markdown_fence(self):
        self.assertEqual(parse_json_response("```json\n{\"questions\": []}\n```"), {"questions": []})

    def test_malformed_json(self):
        with self.assertRaises(ValueError):
            parse_json_response("not JSON")

    def test_valid_question_normalized(self):
        result = validate_question(question("  Which keyword defines a Python function?  "), 1)
        self.assertEqual(result["question"], "Which keyword defines a Python function?")
        self.assertEqual(result["correct_answer"], "A")

    def test_duplicate_options_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate answer options"):
            validate_question(question(options={"A": "def", "B": "DEF", "C": "if", "D": "else"}), 1)

    def test_invalid_correct_answer_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid correct answer"):
            validate_question(question(correct_answer="E"), 1)

    def test_non_string_options_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "options must all be strings"):
            validate_question(question(options={"A": "def", "B": None, "C": "if", "D": "else"}), 1)

    def test_duplicate_question_text(self):
        self.assertTrue(is_duplicate_question("  Which KEYWORD defines a Python function?!",
                                              ["Which keyword defines a Python function?"]))
        self.assertFalse(is_duplicate_question("What is the purpose of a list?",
                                               ["Which keyword defines a Python function?"]))

    def test_distinct_inline_code_is_not_a_duplicate(self):
        self.assertFalse(is_duplicate_question(
            "What does `print(2 + 3)` return?",
            ["What does `print(2 * 3)` return?"],
        ))
        self.assertTrue(is_duplicate_question(
            "What does `print(2 + 3)` return?!",
            ["What does `print(2 + 3)` return?"],
        ))

    def test_code_case_and_string_spaces_are_preserved(self):
        self.assertFalse(is_duplicate_question(
            "What is the value of `len('a  b')`?",
            ["What is the value of `len('a b')`?"],
        ))
        self.assertFalse(is_duplicate_question(
            "What is the result of calling `str.isupper()`?",
            ["What is the result of calling `str.islower()`?"],
        ))

    def test_distinct_math_operators_and_numbers_are_not_duplicates(self):
        cases = [
            ("2 + 3", "2 - 3"),
            ("2 * 3", "2 / 3"),
            ("3 + 3", "2 + 3"),
            ("1.2", "12"),
        ]
        for a, b in cases:
            with self.subTest(a=a, b=b):
                self.assertFalse(is_duplicate_question(
                    f"What is the result of the expression {a}?",
                    [f"What is the result of the expression {b}?"],
                ))

    def test_non_latin_questions_preserve_distinctions(self):
        a = "ما هي وظيفة القائمة في بايثون؟"
        b = "ما هي وظيفة القاموس في بايثون؟"
        self.assertFalse(is_duplicate_question(a, [b]))
        self.assertTrue(is_duplicate_question(a, [a]))
        self.assertFalse(is_duplicate_question("如何使用列表？", ["如何使用字典？"]))

    def test_unicode_compatibility_options_are_deduplicated(self):
        with self.assertRaisesRegex(ValueError, "duplicate answer options"):
            validate_question(question(options={"A": "Ａ", "B": "A", "C": "if", "D": "else"}), 1)



class TestQuizBatch(unittest.TestCase):
    def test_malformed_json_retries_and_recovers(self):
        model = Mock(side_effect=["invalid JSON", reply(question())])
        self.assertEqual(len(batch(model)), 1)
        self.assertEqual(model.call_count, 2)

    def test_duplicates_and_invalid_items_rejected(self):
        original = question()
        distinct = question("Which data type stores ordered collections?", topic_tag="Collections")
        model = Mock(side_effect=[
            reply(original, original, question(correct_answer="Z")),
            reply(distinct),
        ])
        result = batch(model, count=2)
        self.assertEqual([q["question"] for q in result],
                         [original["question"], distinct["question"]])
        self.assertEqual(model.call_count, 2)

    def test_exhausted_retries_fail(self):
        model = Mock(return_value="malformed JSON")
        with self.assertRaisesRegex(RuntimeError, "3 attempts"):
            batch(model)
        self.assertEqual(model.call_count, 3)

    def test_existing_question_deduplicated(self):
        original = question()
        distinct = question("How can comments improve code readability?")
        model = Mock(return_value=reply(original, distinct))
        result = batch(model, existing=[original["question"]])
        self.assertEqual(result[0]["question"], distinct["question"])

    def test_batch_accepts_different_code_questions(self):
        a = question("What does `print(2 + 3)` return?")
        b = question("What does `print(2 * 3)` return?")
        model = Mock(return_value=reply(a, b))
        result = batch(model, count=2)
        self.assertEqual(len(result), 2)
        self.assertEqual(model.call_count, 1)

    def test_invalid_count_does_not_call_model(self):
        model = Mock()
        with self.assertRaises(ValueError):
            batch(model, count=0)
        model.assert_not_called()


if __name__ == "__main__":
    unittest.main()
