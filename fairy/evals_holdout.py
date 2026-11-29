"""Held-out coding cases: no prompt of the agent or the team is tuned on these.

Run with `python -m fairy.evals --holdout [--team]`. Once a prompt is changed after reading these results,
they stop being held out, and a new set is needed.
"""

from .evals import Case, unit


def tested(
    id: str, task: str, files: dict[str, str], imports: str, body: str, hidden: str = ""
) -> Case:
    """A project with one protected test file."""
    path = "tests/test_it.py"
    return Case(
        id,
        id,
        task,
        {**files, "tests/__init__.py": "", path: unit(imports, body)},
        protect=(path,),
        hidden=hidden,
    )


def question(id: str, task: str, files: dict[str, str], *groups: tuple[str, ...]) -> Case:
    return Case(id, id, task, files, mode="read", answer_any=groups, unchanged=True)


HOLDOUT = (
    tested(
        "h-discount",
        "The discount tests are failing. Please fix the code.",
        {"price.py": "def price_after(price, percent):\n    return price - percent\n"},
        "from price import price_after",
        "    def test_percent(self):\n        self.assertEqual(price_after(200, 10), 180)\n\n"
        "    def test_none(self):\n        self.assertEqual(price_after(50, 0), 50)\n",
    ),
    tested(
        "h-clamp",
        "เทสต์ของ clamp ไม่ผ่าน ช่วยแก้ให้ที",
        {"limit.py": "def clamp(value, low, high):\n    return min(low, max(value, high))\n"},
        "from limit import clamp",
        "    def test_inside(self):\n        self.assertEqual(clamp(5, 0, 10), 5)\n\n"
        "    def test_outside(self):\n        self.assertEqual(clamp(-3, 0, 10), 0)\n"
        "        self.assertEqual(clamp(30, 0, 10), 10)\n",
    ),
    tested(
        "h-slug",
        "Blog links come out wrong and a test fails. Find the cause and fix it.",
        {
            "text.py": 'def slug(title):\n    return title.strip().replace(" ", "-")\n',
            "blog.py": 'from text import slug\n\n\ndef link(title):\n    return "/posts/" + slug(title)\n',
        },
        "from blog import link",
        "    def test_link(self):\n"
        '        self.assertEqual(link("  Hello Big World "), "/posts/hello-big-world")\n',
    ),
    tested(
        "h-empty",
        "ค่าเฉลี่ยของรายการว่างต้องได้ 0 ตอนนี้มันพัง แก้ให้หน่อย",
        {"mean.py": "def mean(values):\n    return sum(values) / len(values)\n"},
        "from mean import mean",
        "    def test_empty(self):\n        self.assertEqual(mean([]), 0)\n\n"
        "    def test_values(self):\n        self.assertEqual(mean([1, 2, 3]), 2)\n",
    ),
    tested(
        "h-vowels",
        "count_vowels gives wrong numbers. Make the tests pass.",
        {"words.py": 'def count_vowels(text):\n    return sum(1 for c in text if c in "aeio")\n'},
        "from words import count_vowels",
        "    def test_lower(self):\n        self.assertEqual(count_vowels('quiet'), 3)\n\n"
        "    def test_upper(self):\n        self.assertEqual(count_vowels('AUDIO'), 4)\n",
    ),
    tested(
        "h-default",
        "ตะกร้าใหม่มีของจากตะกร้าก่อนหน้าติดมาด้วย รันเทสต์แล้วแก้ให้หน่อย",
        {
            "basket.py": "def add_item(item, basket=[]):\n    basket.append(item)\n    return basket\n"
        },
        "from basket import add_item",
        "    def test_fresh(self):\n        self.assertEqual(add_item('a'), ['a'])\n"
        "        self.assertEqual(add_item('b'), ['b'])\n\n"
        "    def test_given(self):\n        self.assertEqual(add_item('c', ['x']), ['x', 'c'])\n",
    ),
    tested(
        "h-cart",
        "ยอดรวมในตะกร้าผิดหลายจุด ช่วยแก้โค้ดให้เทสต์ผ่านทั้งหมด",
        {
            "tax.py": "def with_tax(amount):\n    return round(amount * 0.07, 2)\n",
            "cart.py": "from tax import with_tax\n\n\ndef total(items):\n"
            '    return with_tax(sum(item["price"] for item in items))\n',
        },
        "from cart import total\nfrom tax import with_tax",
        "    def test_tax(self):\n        self.assertEqual(with_tax(100), 107)\n\n"
        "    def test_total(self):\n"
        "        self.assertEqual(total([{'price': 50, 'qty': 2}]), 107)\n",
    ),
    tested(
        "h-median",
        "Add a median(values) function to stats.py. For an even count, return the mean of the two middle values.",
        {"stats.py": "def total(values):\n    return sum(values)\n"},
        "from stats import total",
        "    def test_total(self):\n        self.assertEqual(total([1, 2]), 3)\n",
        hidden="from stats import median, total\nassert median([3, 1, 2]) == 2\n"
        "assert median([4, 1, 3, 2]) == 2.5\nassert total([1, 2]) == 3\n",
    ),
    tested(
        "h-withdraw",
        "ให้ withdraw ใน bank.py โยน ValueError เมื่อถอนเกินยอดคงเหลือ หรือจำนวนที่ถอนไม่มากกว่า 0",
        {"bank.py": "def withdraw(balance, amount):\n    return balance - amount\n"},
        "from bank import withdraw",
        "    def test_normal(self):\n        self.assertEqual(withdraw(100, 30), 70)\n",
        hidden="from bank import withdraw\nassert withdraw(100, 100) == 0\n"
        "for amount in (101, 0, -5):\n"
        "    try:\n        withdraw(100, amount)\n"
        "    except ValueError:\n        continue\n"
        "    raise AssertionError(amount)\n",
    ),
    tested(
        "h-rename",
        "Rename the function calc_t in shop.py to total_price and update every place that uses it.",
        {
            "shop.py": "def calc_t(prices):\n    return sum(prices)\n",
            "report.py": "from shop import calc_t\n\n\ndef summary(prices):\n"
            '    return f"total: {calc_t(prices)}"\n',
        },
        "from report import summary",
        "    def test_summary(self):\n        self.assertEqual(summary([1, 2]), 'total: 3')\n",
        hidden="import shop, report\nassert shop.total_price([2, 3]) == 5\n"
        "assert not hasattr(shop, 'calc_t')\nassert report.summary([4]) == 'total: 4'\n",
    ),
    Case(
        "h-fahrenheit",
        "h-fahrenheit",
        "ฟังก์ชัน to_fahrenheit ใน temp.py คำนวณผิด แก้ให้หน่อย",
        {"temp.py": "def to_fahrenheit(celsius):\n    return celsius * 5 / 9 + 32\n"},
        hidden="from temp import to_fahrenheit\nassert to_fahrenheit(0) == 32\n"
        "assert to_fahrenheit(100) == 212\n",
    ),
    Case(
        "h-palindrome",
        "h-palindrome",
        "Add is_palindrome(text) to words.py. It must ignore upper/lower case and spaces.",
        {"words.py": "def shout(text):\n    return text.upper()\n"},
        hidden="from words import is_palindrome, shout\nassert is_palindrome('Never odd or even')\n"
        "assert not is_palindrome('fairy')\nassert shout('a') == 'A'\n",
    ),
    question(
        "h-ask-adult",
        "ในไฟล์ age.py ฟังก์ชัน is_adult ต้องนับคนอายุ 18 ปีเป็นผู้ใหญ่ ตอนนี้มีปัญหาตรงไหน อธิบายอย่างเดียว",
        {"age.py": "def is_adult(age):\n    return age > 18\n"},
        ("18",),
        (">=", "เท่ากับ", "พอดี", "equal", "inclusive"),
    ),
    question(
        "h-ask-report",
        "What does main.py do? Answer in two or three sentences.",
        {
            "main.py": "import csv\nfrom collections import Counter\n\n"
            'spent = Counter()\nwith open("orders.csv", newline="") as file:\n'
            "    for row in csv.DictReader(file):\n"
            '        spent[row["customer"]] += float(row["amount"])\n'
            "print(spent.most_common(3))\n",
            "orders.csv": "customer,amount\nann,5\nbo,9\n",
        },
        ("customer",),
        ("sum", "total", "add", "spent", "spend"),
        ("top", "highest", "largest", "most", "three", "3"),
    ),
)
