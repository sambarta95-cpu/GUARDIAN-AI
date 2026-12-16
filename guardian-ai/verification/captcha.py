from dataclasses import dataclass
import hashlib
import random


@dataclass(frozen=True)
class CaptchaChallenge:
    question: str
    answer_hash: str
    options: list[str]


def hash_answer(value: str) -> str:
    return hashlib.sha256(value.strip().encode("utf-8")).hexdigest()


def generate_captcha(difficulty: str = "easy") -> CaptchaChallenge:
    if difficulty == "hard":
        a, b, c = random.randint(10, 25), random.randint(5, 15), random.randint(1, 9)
        answer = a + b - c
        question = f"What is {a} + {b} - {c}?"
    elif difficulty == "medium":
        a, b = random.randint(6, 15), random.randint(2, 9)
        answer = a * b
        question = f"What is {a} × {b}?"
    else:
        a, b = random.randint(2, 12), random.randint(2, 12)
        answer = a + b
        question = f"What is {a} + {b}?"

    options = {str(answer)}
    while len(options) < 4:
        offset = random.choice([-4, -3, -2, -1, 1, 2, 3, 4, 5])
        options.add(str(max(0, answer + offset)))

    shuffled = list(options)
    random.shuffle(shuffled)
    return CaptchaChallenge(question=question, answer_hash=hash_answer(str(answer)), options=shuffled)
