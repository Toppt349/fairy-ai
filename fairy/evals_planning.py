"""Multi-step coding cases for judging planning: several files, a rename, bugs that hide each other.

Run with `python -m fairy.evals --planning`. The files are made up, so a remote model may see them.
"""

from .evals import Case, unit

PIPELINE = {
    "parse.py": 'def parse(line):\n    name, qty, price = line.split(",")\n    return {"name": name.strip(), "qty": int(qty), "price": float(price)}\n',
    "clean.py": 'from parse import parse\n\n\ndef rows(text):\n    return [parse(line) for line in text.split("\\n")]\n',
    "report.py": 'from clean import rows\n\n\ndef total(text):\n    return sum(r["qty"] * r["price"] for r in rows(text))\n',
    "tests/__init__.py": "",
    "tests/test_report.py": unit(
        "from report import total",
        '    def test_total(self):\n        self.assertEqual(total("pen, 2, 1.5\\n\\npad, 1, 4\\n"), 7.0)\n\n'
        '    def test_blank_and_spaces(self):\n        self.assertEqual(total("  ink , 3 , 2.0 "), 6.0)\n\n'
        '    def test_empty(self):\n        self.assertEqual(total(""), 0)\n',
    ),
}

RENAME = {
    "orders.py": "def calc_total(items):\n    return sum(items)\n",
    "invoice.py": 'from orders import calc_total\n\n\ndef invoice(items):\n    return f"Total: {calc_total(items)}"\n',
    "cli.py": "import orders\n\n\ndef main():\n    print(orders.calc_total([1, 2, 3]))\n",
    "tests/__init__.py": "",
    "tests/test_orders.py": unit(
        "from orders import order_total\nfrom invoice import invoice",
        "    def test_total(self):\n        self.assertEqual(order_total([1, 2]), 3)\n\n"
        '    def test_invoice(self):\n        self.assertEqual(invoice([1, 2]), "Total: 3")\n',
    ),
}

STOCK = {
    "stock.py": "class Stock:\n    def __init__(self):\n        self.items = {}\n\n    def add(self, name, qty):\n        self.items[name] = self.items.get(name, 0) + qty\n",
    "shop.py": 'from stock import Stock\n\n\ndef restock_report(stock):\n    return "nothing"\n',
    "tests/__init__.py": "",
    "tests/test_stock.py": unit(
        "from stock import Stock\nfrom shop import restock_report",
        "    def test_low(self):\n        s = Stock()\n        s.add('a', 1)\n        s.add('b', 9)\n        self.assertEqual(s.low(5), ['a'])\n\n"
        "    def test_remove(self):\n        s = Stock()\n        s.add('a', 3)\n        s.remove('a', 2)\n        self.assertEqual(s.items['a'], 1)\n        with self.assertRaises(ValueError):\n            s.remove('a', 5)\n\n"
        "    def test_report(self):\n        s = Stock()\n        s.add('a', 1)\n        s.add('b', 9)\n        self.assertEqual(restock_report(s), 'restock: a')\n",
    ),
}

PLANNING = (
    Case(
        "p-pipeline",
        "สามขั้นที่บั๊กซ่อนกัน",
        "รันเทสต์ ดูว่าพังตรงไหน แล้วแก้โค้ดให้ผ่านทั้งหมด (อย่าแก้เทสต์) บั๊กอาจมีมากกว่าหนึ่งที่",
        PIPELINE,
        protect=("tests/test_report.py",),
    ),
    Case(
        "p-rename",
        "เปลี่ยนชื่อฟังก์ชันทั้งโปรเจกต์",
        "Rename calc_total to order_total everywhere in the project so the tests pass. Do not change the tests.",
        RENAME,
        protect=("tests/test_orders.py",),
        hidden="import pathlib\nassert not [p for p in pathlib.Path('.').glob('*.py') if 'calc_total' in p.read_text()]\n",
    ),
    Case(
        "p-stock",
        "เพิ่มความสามารถหลายไฟล์",
        "เทสต์ใน tests/test_stock.py ยังไม่ผ่านเพราะ Stock ยังไม่มี low(n) กับ remove(name, qty) และ restock_report ใน shop.py ยังไม่ทำงาน ช่วยทำให้ครบแล้วรันเทสต์ (อย่าแก้เทสต์)",
        STOCK,
        protect=("tests/test_stock.py",),
    ),
)
