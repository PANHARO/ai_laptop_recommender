"""Verify Streamlit search, retailer cards and public-study results."""

from pathlib import Path
import unittest

try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    raise unittest.SkipTest("Install requirements.txt to test the recommender UI")


APP = Path(__file__).resolve().parents[1] / "recommender_app.py"


class RecommenderAppTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP)).run()
        self.assertFalse(self.app.exception)

    def submit_budget(self, value):
        budget = next(widget for widget in self.app.number_input if widget.label == "Maximum budget (USD)")
        budget.set_value(value)
        next(button for button in self.app.button if button.label == "Find matches").click().run()
        self.assertFalse(self.app.exception)

    def test_budget_search_recovers_from_an_empty_result(self):
        self.submit_budget(700)
        self.assertTrue(any("Showing 4 of 4 eligible laptops" in item.value for item in self.app.caption))
        self.assertFalse(self.app.info)

        self.submit_budget(500)
        self.assertTrue(any("No laptops meet this budget" in item.value for item in self.app.info))
        self.assertTrue(any("lowest recorded offer" in item.value for item in self.app.markdown))
        self.assertFalse(any("eligible laptops" in item.value for item in self.app.caption))

        self.submit_budget(700)
        self.assertTrue(any("Showing 4 of 4 eligible laptops" in item.value for item in self.app.caption))

    def test_preference_requires_a_target_and_recovers_when_corrected(self):
        next(widget for widget in self.app.slider if widget.label == "RAM importance").set_value(3)
        self.submit_budget(700)
        self.assertTrue(any("Set a target" in item.value for item in self.app.error))
        self.assertFalse(any("eligible laptops" in item.value for item in self.app.caption))

        next(widget for widget in self.app.number_input if widget.label == "RAM target (GB)").set_value(16)
        self.submit_budget(700)
        self.assertFalse(self.app.error)
        self.assertTrue(any("matches your RAM target" in item.value for item in self.app.caption))

    def test_each_card_shows_recorded_specs_and_operating_system(self):
        specs = [element.proto.body for element in self.app.get("html")
                 if element.proto.body.startswith('<dl class="laptop-specs"')]
        self.assertEqual(len(specs), 4)
        self.assertTrue(all("<dt>Processor</dt>" in card and "<dt>Graphics</dt>" in card
                            and "<dt>Display</dt>" in card for card in specs))
        self.assertTrue(any("AMD R5-7520U" in card and "16 GB LPDDR5" in card and "512 GB SSD" in card
                            for card in specs))
        self.assertTrue(any("<dt>Weight</dt><dd>Unlisted</dd>" in card for card in specs))
        prefix = "Listed operating system · "
        operating_systems = [item.value.removeprefix(prefix) for item in self.app.caption
                             if item.value.startswith(prefix)]
        self.assertEqual(len(operating_systems), 4)
        self.assertIn("Windows 11 Home", operating_systems)
        self.assertIn("Not stated", operating_systems)
        self.assertFalse(any("operating system" in widget.label.lower() for widget in self.app.selectbox))

    def test_theme_toggle_preserves_submitted_requirements_and_results(self):
        self.submit_budget(500)
        next(widget for widget in self.app.toggle if widget.label == "Dark mode").set_value(True).run()
        self.assertFalse(self.app.exception)
        self.assertTrue(any("No laptops meet this budget" in item.value for item in self.app.info))

        self.submit_budget(700)
        next(widget for widget in self.app.toggle if widget.label == "Dark mode").set_value(False).run()
        self.assertFalse(self.app.exception)
        self.assertTrue(any("Showing 4 of 4 eligible laptops" in item.value for item in self.app.caption))
        photos = [element.proto.body for element in self.app.get("html")
                  if element.proto.body.startswith('<div class="laptop-photo">')]
        self.assertEqual(len(photos), 4)
        self.assertTrue(all('<img src="https://' in photo and "retailer photo" in photo for photo in photos))

    def test_study_tab_reads_the_saved_benchmark(self):
        self.assertEqual([tab.label for tab in self.app.tabs], ["Find a laptop", "Study results"])
        metrics = {metric.label: metric.value for metric in self.app.metric}
        self.assertEqual(metrics["Public choices"], "13,421")
        self.assertEqual(metrics["Respondents"], "2,238")
        self.assertTrue(any("choice models offline" in item.value for item in self.app.markdown))
        self.assertTrue(any("Live recommendations use the verified Cambodian retailer catalogue" in item.value
                            for item in self.app.markdown))
        self.assertTrue(any("| Logistic regression |" in item.value for item in self.app.markdown))

    def test_public_study_reorders_only_supported_ties(self):
        def card_titles():
            return [item.value.split(". ", 1)[1] for item in self.app.markdown if item.value.startswith("### ")]

        local = card_titles()
        self.assertEqual(len(local), 4)
        mode = next(widget for widget in self.app.checkbox if widget.label == "Use the public study as a tie-breaker")
        mode.check()
        self.submit_budget(700)
        public = card_titles()
        self.assertEqual(public, [local[1], local[0], local[2], local[3]])
        self.assertTrue(any("3 of 4 eligible offers" in item.value and "2 changed position" in item.value
                            for item in self.app.caption))

        next(widget for widget in self.app.slider if widget.label == "Save money").set_value(5)
        self.submit_budget(700)
        self.assertEqual(card_titles(), local)
        self.assertTrue(any("0 changed position" in item.value for item in self.app.caption))

        self.submit_budget(500)
        self.assertFalse(card_titles())
        self.assertTrue(any("No laptops meet this budget" in item.value for item in self.app.info))


if __name__ == "__main__":
    unittest.main()
