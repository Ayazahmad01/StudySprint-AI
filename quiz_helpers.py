"""Offline helpers for parsing, validating, and generating quiz batches."""

import json
import re
import unicodedata
from difflib import SequenceMatcher


def parse_json_response(text):
    """Parse JSON, including a response wrapped in Markdown fences."""
    if not isinstance(text, str):
        raise ValueError("The AI response must be text.")

    cleaned = text.strip()

    # Remove opening and closing Markdown code fences.
    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s*```\s*$", "", cleaned)

    try:
        return json.loads(cleaned)

    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")

        if start >= 0 and end > start:
            try:
                return json.loads(cleaned[start:end + 1])
            except json.JSONDecodeError as error:
                raise ValueError(
                    "The AI returned malformed JSON. Please try again."
                ) from error

        raise ValueError(
            "The AI did not return valid quiz JSON. Please try again."
        )


def normalize_question(text):
    """Normalize question text for duplicate detection."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"`[^`]*`", " code ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)

    return " ".join(text.split())


def is_duplicate_question(question, existing_questions):
    """Detect exact and near-duplicate questions."""
    normalized = normalize_question(question)

    if not normalized:
        return True

    for old_question in existing_questions:
        old_normalized = normalize_question(old_question)

        if normalized == old_normalized:
            return True

        if min(len(normalized), len(old_normalized)) >= 30:
            similarity = SequenceMatcher(
                None,
                normalized,
                old_normalized,
            ).ratio()

            if similarity >= 0.86:
                return True

    return False


def validate_question(question, number):
    """Validate quiz structure and basic answer-key consistency."""
    if not isinstance(question, dict):
        raise ValueError(
            f"Question {number} must be a JSON object."
        )

    required = {
        "question",
        "options",
        "correct_answer",
        "explanation",
    }

    missing = required - set(question)

    if missing:
        raise ValueError(
            f"Question {number} is missing: "
            + ", ".join(sorted(missing))
        )

    # Validate field types before processing them.
    if not isinstance(question["question"], str):
        raise ValueError(
            f"Question {number} text must be a string."
        )

    if not isinstance(question["explanation"], str):
        raise ValueError(
            f"Question {number} explanation must be a string."
        )

    if not isinstance(question["options"], dict):
        raise ValueError(
            f"Question {number} options must be an object."
        )

    stem = question["question"].strip()
    explanation = question["explanation"].strip()
    options = question["options"]

    if not stem or len(stem) < 8:
        raise ValueError(
            f"Question {number} has insufficient question text."
        )

    if not explanation:
        raise ValueError(
            f"Question {number} has no explanation."
        )

    if set(options.keys()) != {"A", "B", "C", "D"}:
        raise ValueError(
            f"Question {number} must contain options A, B, C, and D."
        )

    # Require actual text values instead of silently converting
    # nulls, lists, or other invalid values into strings.
    if any(
        not isinstance(options[letter], str)
        for letter in "ABCD"
    ):
        raise ValueError(
            f"Question {number} options must all be strings."
        )

    options = {
        letter: options[letter].strip()
        for letter in "ABCD"
    }

    if any(not value for value in options.values()):
        raise ValueError(
            f"Question {number} has an empty option."
        )

    unique_options = {
        value.casefold()
        for value in options.values()
    }

    if len(unique_options) != 4:
        raise ValueError(
            f"Question {number} has duplicate answer options."
        )

    correct = question["correct_answer"]

    if not isinstance(correct, str):
        raise ValueError(
            f"Question {number} correct_answer must be a letter."
        )

    correct = correct.strip().upper()

    if correct not in {"A", "B", "C", "D"}:
        raise ValueError(
            f"Question {number} has an invalid correct answer."
        )

    topic_tag = question.get("topic_tag", "General")

    if not isinstance(topic_tag, str):
        topic_tag = "General"

    question["question"] = stem
    question["options"] = options
    question["correct_answer"] = correct
    question["explanation"] = explanation
    question["topic_tag"] = topic_tag.strip() or "General"

    return question


def generate_quiz_batch(
    client,
    model_id,
    subject,
    topic,
    level,
    count,
    existing_questions,
    existing_topics,
    start_number,
    *,
    ask_tutor,
):
    """Generate and validate a batch, retrying invalid responses."""

    if not isinstance(count, int) or count < 1:
        raise ValueError("Question count must be a positive integer.")

    accepted = []
    seen_questions = list(existing_questions)
    seen_topics = list(existing_topics)

    for attempt in range(3):
        needed = count - len(accepted)

        if needed <= 0:
            break

        avoid_questions = "\n".join(
            f"- {question}"
            for question in seen_questions[-40:]
        ) or "- None"

        avoid_topics = ", ".join(
            seen_topics[-40:]
        ) or "None"

        prompt = f"""
Create exactly {needed} NEW multiple-choice quiz questions.

Subject: {subject}
Topic: {topic}
Difficulty: {level}

Return a valid JSON object only, using this structure:
{{
  "questions": [
    {{
      "question": "Question text?",
      "options": {{
        "A": "First option",
        "B": "Second option",
        "C": "Third option",
        "D": "Fourth option"
      }},
      "correct_answer": "A",
      "explanation": "Why this answer is correct.",
      "topic_tag": "Short concept name"
    }}
  ]
}}

Rules:
- Return exactly {needed} questions.
- Return JSON only, without Markdown fences or extra text.
- Each question must have four non-empty string options: A, B, C, D.
- All four options must be different.
- Exactly one option must be correct.
- correct_answer must be the correct option letter.
- Explanation must support the selected correct answer.
- Use plausible but clearly incorrect distractors.
- Avoid ambiguous or trick questions.
- Do not repeat or paraphrase existing questions.
- Prefer different concepts or reasoning tasks.
- Avoid repeating these existing questions:
{avoid_questions}
- Existing concept labels to vary where possible:
{avoid_topics}
- Review the correctness of every question and answer key before returning.
"""

        raw = ask_tutor(
            client,
            model_id,
            prompt,
            max_tokens=max(1800, needed * 500),
            temperature=0.2,
        )

        # Invalid JSON should use the next retry instead of
        # immediately stopping the entire quiz generation.
        try:
            data = parse_json_response(raw)
        except ValueError:
            if attempt == 2:
                raise RuntimeError(
                    "The AI returned invalid quiz JSON after "
                    "3 attempts. Please try again."
                )
            continue

        if not isinstance(data, dict):
            if attempt == 2:
                raise RuntimeError(
                    "The AI quiz response must be a JSON object."
                )
            continue

        items = data.get("questions")

        if not isinstance(items, list):
            if attempt == 2:
                raise RuntimeError(
                    "The AI quiz JSON must contain a questions list."
                )
            continue

        for item in items:
            if len(accepted) >= count:
                break

            try:
                candidate = validate_question(
                    item,
                    start_number + len(accepted),
                )
            except (ValueError, TypeError, KeyError):
                continue

            if is_duplicate_question(
                candidate["question"],
                seen_questions,
            ):
                continue

            accepted.append(candidate)
            seen_questions.append(candidate["question"])
            seen_topics.append(candidate["topic_tag"])

    if len(accepted) != count:
        raise RuntimeError(
            f"Only {len(accepted)} of {count} valid, "
            "non-duplicate questions could be generated after "
            "3 attempts. Try fewer questions or a broader topic."
        )

    return accepted
