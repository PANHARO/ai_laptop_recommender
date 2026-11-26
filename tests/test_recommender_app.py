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

    def test_each_card_shows_the_recorded_operating_system_or_not_stated(self):
        prefix = "Listed operating system · "
        operating_systems = [item.value.removeprefix(prefix) for item in self.app.caption
                             if item.value.startswith(prefix)]
        self.assertEqual(len(operating_systems), 4)
        self.assertIn("Windows 11 Home", operating_systems)
        self.assertIn("Not stated", operating_systems)
        self.assertFalse(any("operating system" in widget.label.lower() for widget in self.app.selectbox))

    def test_study_tab_reads_the_saved_benchmark(self):
        self.assertEqual([tab.label for tab in self.app.tabs], ["Find a laptop", "Study results"])
        metrics = {metric.label: metric.value for metric in self.app.metric}
        self.assertEqual(metrics["Public choices"], "13,421")
        self.assertEqual(metrics["Respondents"], "2,238")
        self.assertIn("Logistic regression", self.app.dataframe[0].value["Method"].tolist())


if __name__ == "__main__":
    unittest.main()
