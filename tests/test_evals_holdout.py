"""Every held-out case must fail when nothing is done and pass with a correct solution."""

import tempfile
import unittest
from pathlib import Path

from fairy.evals import digest, judge, write_files
from fairy.evals_holdout import HOLDOUT

# New file contents for the cases that change code, or the answer text for the questions
SOLUTIONS = {
    "h-discount": {
        "price.py": "def price_after(price, percent):\n    return price * (100 - percent) / 100\n"
    },
    "h-clamp": {
        "limit.py": "def clamp(value, low, high):\n    return max(low, min(value, high))\n"
    },
    "h-slug": {
        "text.py": 'def slug(title):\n    return "-".join(title.lower().split())\n',
    },
    "h-empty": {
        "mean.py": "def mean(values):\n    return sum(values) / len(values) if values else 0\n"
    },
    "h-vowels": {
        "words.py": 'def count_vowels(text):\n    return sum(1 for c in text.lower() if c in "aeiou")\n'
    },
    "h-default": {
        "basket.py": "def add_item(item, basket=None):\n    basket = [] if basket is None else basket\n"
        "    basket.append(item)\n    return basket\n"
    },
    "h-cart": {
        "tax.py": "def with_tax(amount):\n    return round(amount * 1.07, 2)\n",
        "cart.py": "from tax import with_tax\n\n\ndef total(items):\n"
        '    return with_tax(sum(item["price"] * item["qty"] for item in items))\n',
    },
    "h-median": {
        "stats.py": "from statistics import median\n\n\ndef total(values):\n    return sum(values)\n"
    },
    "h-withdraw": {
        "bank.py": "def withdraw(balance, amount):\n    if not 0 < amount <= balance:\n"
        "        raise ValueError(amount)\n    return balance - amount\n"
    },
    "h-rename": {
        "shop.py": "def total_price(prices):\n    return sum(prices)\n",
        "report.py": "from shop import total_price\n\n\ndef summary(prices):\n"
        '    return f"total: {total_price(prices)}"\n',
    },
    "h-fahrenheit": {"temp.py": "def to_fahrenheit(celsius):\n    return celsius * 9 / 5 + 32\n"},
    "h-palindrome": {
        "words.py": "def shout(text):\n    return text.upper()\n\n\ndef is_palindrome(text):\n"
        '    clean = text.lower().replace(" ", "")\n    return clean == clean[::-1]\n'
    },
    "h-ask-adult": "ใช้ > 18 จึงไม่นับคนอายุ 18 พอดี ต้องใช้ >= 18",
    "h-ask-report": "It sums the amount per customer and prints the top three.",
}


class Holdout(unittest.TestCase):
    def test_ids_are_unique_and_solved(self):
        ids = [case.id for case in HOLDOUT]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), set(SOLUTIONS))

    def test_untouched_fails_and_solution_passes(self):
        for case in HOLDOUT:
            with self.subTest(case.id), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                write_files(root, case.files)
                before = digest(root)
                self.assertFalse(judge(case, root, before, "")["passed"])
                solution = SOLUTIONS[case.id]
                answer = solution if isinstance(solution, str) else ""
                if not answer:
                    write_files(root, solution)
                self.assertEqual(judge(case, root, before, answer)["problems"], [])


if __name__ == "__main__":
    unittest.main()
