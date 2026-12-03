"""Offline tests: the requirement examples, run with the built-in rules and a temporary CSV sheet.

    python -m unittest discover -s tests -v
"""
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hrbot.extractor import Extractor  # noqa: E402
from hrbot.fields import FieldCatalog  # noqa: E402
from hrbot.processor import MessageProcessor  # noqa: E402
from hrbot.store import CsvStore  # noqa: E402

TODAY = date(2026, 4, 12)


class BotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "sheet.csv"
        self.catalog = FieldCatalog()
        self.store = CsvStore(self.path)
        self.bot = MessageProcessor(self.store, Extractor(self.catalog), self.catalog)

    def tearDown(self):
        self.tmp.cleanup()

    def say(self, text, today=TODAY):
        return self.bot.handle(text, today=today)

    def rows(self):
        return self.store.records()

    # ---------------------------------------------------------------- 4.1 / 4.2 / 4.4
    def test_bulk_voice_message(self):
        reply = self.say("Aaj 3 students register hue hain. Bilal web development, Hamza graphic design, Sara data science.")
        rows = self.rows()
        self.assertEqual([(r["Name"], r["Field"], r["Supervisor"]) for r in rows], [
            ("Bilal", "Web Development", "Usman"),
            ("Hamza", "Graphic Design", "Sara"),
            ("Sara", "Data Science", "Hamza"),
        ])
        self.assertTrue(all(r["Registration Date"] == "2026-04-12" for r in rows))
        self.assertIn("3 entries", reply)

    def test_whisper_english_translation(self):
        self.say("Today, 3 students have registered. Bilal Web Development, Hamza Graphic Design, Sara Data Science.")
        self.assertEqual([r["Name"] for r in self.rows()], ["Bilal", "Hamza", "Sara"])

    def test_urdu_script(self):
        self.say("آج تین طلبا رجسٹر ہوئے۔ بلال ویب ڈویلپمنٹ، حمزہ گرافک ڈیزائن")
        self.assertEqual([(r["Name"], r["Field"]) for r in self.rows()],
                         [("بلال", "Web Development"), ("حمزہ", "Graphic Design")])

    def test_typos_from_real_messages(self):
        self.say("Bilal we development ma register hoa ha")
        self.say("Hamza graphic designing ma reguster ha")
        self.say("Sara grafic design")
        self.assertEqual([(r["Name"], r["Field"]) for r in self.rows()], [
            ("Bilal", "Web Development"), ("Hamza", "Graphic Design"), ("Sara", "Graphic Design")])

    def test_real_voice_transcript(self):
        # What local Whisper actually produced from a WhatsApp voice note.
        self.say("Billaal, web development mergerister Amsa Graphic Designing mergerister")
        self.assertEqual([(r["Name"], r["Field"]) for r in self.rows()],
                         [("Billaal", "Web Development"), ("Amsa", "Graphic Design")])

    def test_no_duplicates(self):
        self.say("Bilal web development")
        reply = self.say("Bilal web developer")
        self.assertEqual(len(self.rows()), 1)
        self.assertIn("Pehle se", reply)

    # ---------------------------------------------------------------- 4.3 dynamic columns
    def test_dynamic_joining_date_column(self):
        reply = self.say("Ali web development aur joining date 10 March hai.")
        self.assertIn("Joining Date", self.store.headers())
        row = self.rows()[0]
        self.assertEqual((row["Name"], row["Field"], row["Supervisor"], row["Joining Date"]),
                         ("Ali", "Web Development", "Usman", "10 March"))
        self.assertIn("Nayi column", reply)

    def test_details_update_existing_person(self):
        self.say("Daniel digital marketing")
        self.say("Daniel ki salary 38 hazar aur commission 5000")
        self.assertEqual(len(self.rows()), 1)
        row = self.rows()[0]
        self.assertEqual((row["Salary"], row["Commission"]), ("38000", "5000"))

    # ---------------------------------------------------------------- 4.5 queries
    def _seed(self):
        with open(self.path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Name", "Field", "Supervisor", "Registration Date", "Salary", "Commission"])
            w.writerow(["Bilal", "Web Development", "Usman", "2026-04-12", "45000", "5000"])
            w.writerow(["Hamza", "Graphic Design", "Sara", "2026-04-12", "", "3000"])
            w.writerow(["Fatima", "Data Science", "Hamza", "2026-04-03", "40000", "4000"])
            w.writerow(["Ali", "Web Development", "Usman", "2026-03-20", "50000", ""])
            w.writerow(["Daniel", "Digital Marketing", "Fatima", "2026-03-01", "38000", ""])
            w.writerow(["Zara", "Graphic Design", "Sara", "2026-04-11", "", ""])

    def test_month_count(self):
        self._seed()
        self.assertEqual(self.say("April mein kitne students register hue?"),
                         "April mein total 4 students register hue.")

    def test_today_count(self):
        self._seed()
        self.assertEqual(self.say("Aaj kitne registrations hue?"), "Aaj total 2 students register hue.")

    def test_field_count(self):
        self._seed()
        self.assertEqual(self.say("Web development ke kitne students hain?"),
                         "Web Development field mein total 2 students registered hain.")

    def test_supervisor_count(self):
        self._seed()
        self.assertEqual(self.say("Usman ke under kitne students hain?"),
                         "Supervisor Usman ke under total 2 students registered hain.")
        self.assertEqual(self.say("Sara ke under total registrations kitne hain?"),
                         "Supervisor Sara ke under total 2 students registered hain.")

    def test_misheard_supervisor_from_voice(self):
        self._seed()
        for heard in ("Usama", "Osama"):
            self.assertEqual(self.say(f"{heard} ke under kitne students hain?"),
                             "Supervisor Usman ke under total 2 students registered hain.")

    def test_salary(self):
        self._seed()
        self.assertEqual(self.say("Daniel ki salary kitni hai?"), "Daniel ki salary 38,000 PKR hai.")

    def test_commission_of_student(self):
        self._seed()
        self.assertEqual(self.say("Hamza ka total commission kya hai?"), "Hamza ka commission 3,000 PKR hai.")

    def test_commission_total_for_supervisor(self):
        self._seed()
        self.assertEqual(self.say("Usman ke under total commission kitna hai?"),
                         "Supervisor Usman ke under total commission 5,000 PKR hai (1 record).")

    def test_individual_field(self):
        self._seed()
        self.assertTrue(self.say("Ali kis field mein registered hai?").startswith(
            "Ali Web Development field mein registered hai aur supervisor Usman hai."))

    def test_individual_supervisor(self):
        self._seed()
        self.assertTrue(self.say("Fatima ka supervisor kon hai?").startswith(
            "Fatima Data Science field mein registered hai aur supervisor Hamza hai."))

    def test_unknown_person(self):
        self._seed()
        self.assertEqual(self.say("Kamran ki salary kitni hai?"), "Kamran naam ka koi record nahi mila.")

    def test_english_query(self):
        self._seed()
        self.assertEqual(self.say("How many students are under Sara?"),
                         "Supervisor Sara ke under total 2 students registered hain.")

    def test_urdu_query(self):
        self._seed()
        self.assertEqual(self.say("آج کتنے طلبا رجسٹر ہوئے؟"), "Aaj total 2 students register hue.")

    def test_urdu_supervisor_name(self):
        self._seed()
        self.assertEqual(self.say("عثمان کے انڈر کتنے طلبا ہیں؟"),
                         "Supervisor Usman ke under total 2 students registered hain.")

    def test_query_does_not_save(self):
        self._seed()
        before = len(self.rows())
        self.say("Web development ke kitne students hain?")
        self.assertEqual(len(self.rows()), before)

    def test_unknown_message_gets_help(self):
        self.assertIn("samajh nahi", self.say("hello"))
        self.assertEqual(self.rows(), [])


if __name__ == "__main__":
    unittest.main()
