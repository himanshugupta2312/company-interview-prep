import unittest

import insights


def question(title, company="Acme", difficulty="Medium", topics=("Array",), freq=50.0, link=None, windows=None):
    slug = title.casefold().replace(" ", "-")
    return {
        "type": "leetcode", "title": title, "company": company, "difficulty": difficulty,
        "topics": list(topics), "frequency": str(freq), "link": link or f"https://leetcode.com/problems/{slug}",
        "time_windows": list(windows or ["All time"]), "window_freq": {"All time": freq},
        "search_text": title.casefold(),
    }


class PatternAndPathTests(unittest.TestCase):
    def test_pattern_assignment_prefers_specific_tags(self):
        self.assertEqual(insights.pattern_of(question("a", topics=("Array", "Hash Table"))), "arrays")
        self.assertEqual(insights.pattern_of(question("b", topics=("Array", "Dynamic Programming"))), "dp")
        self.assertEqual(insights.pattern_of(question("c", topics=("String", "Dynamic Programming", "Backtracking"))), "backtracking")
        self.assertEqual(insights.pattern_of(question("d", topics=("Linked List", "Math", "Recursion"))), "linked-list")

    def test_recent_windows_raise_the_score(self):
        plain = question("plain", freq=50)
        recent = {**question("recent", freq=50), "window_freq": {"All time": 50, "Last 30 days": 80}}
        self.assertGreater(insights.score(recent), insights.score(plain))

    def test_annotate_counts_companies_and_flags_trending(self):
        rows = [question("Two Sum", "A", windows=["All time", "Last 30 days"]), question("Two Sum", "B", freq=90)]
        insights.annotate_questions(rows)
        self.assertEqual(rows[0]["company_count"], 2)
        self.assertEqual(rows[0]["asked_by"], ["B"])
        self.assertTrue(rows[0]["trending"])
        self.assertFalse(rows[1]["trending"])

    def build(self, level="senior", weeks=4, hours=8, company="Acme", selected=()):
        topics = [("Array",), ("Two Pointers",), ("Binary Search",), ("Tree",), ("Graph Theory",), ("Dynamic Programming",)]
        rows = [
            question(f"q{i}", difficulty=("Easy", "Medium", "Hard")[i % 3], topics=topics[i % 6], freq=100 - i)
            for i in range(120)
        ]
        rows.append(question("sql", topics=("Database",)))
        insights.annotate_questions(rows)
        general = [
            {"type": "system-design", "title": "Chapter 4: Design a Rate Limiter", "search_text": "design a rate limiter", "link": "x"},
            {"type": "system-design", "title": "Chapter 1: Scale from Zero to Millions of Users", "search_text": "scale from zero", "link": "x"},
        ] + [{"type": "behavioral", "title": f"b{i}", "search_text": f"b{i}", "link": ""} for i in range(10)]
        return insights.build_path(rows, general, company=company, level=level, weeks=weeks, hours_per_week=hours, topics=selected)

    def test_path_respects_budget_and_excludes_sql(self):
        path = self.build()
        titles = [q["title"] for p in path["patterns"] for q in p["questions"]]
        self.assertEqual(len(titles), path["coding_count"])
        self.assertEqual(len(titles), len(set(titles)))
        self.assertNotIn("sql", titles)
        self.assertTrue(12 <= path["coding_count"] <= 60)

    def test_level_changes_non_coding_load(self):
        self.assertEqual(self.build("junior")["design_count"], 0)
        self.assertEqual(self.build("senior")["behavioral_count"], 8)
        design = [o for w in self.build("senior")["weekly_plan"] for o in w["other"] if o["kind"] == "System design"]
        self.assertTrue(all("Scale from Zero" not in o["title"] for o in design))

    def test_every_planned_question_is_scheduled_once(self):
        path = self.build(weeks=4)
        scheduled = [q["title"] for w in path["weekly_plan"] for q in w["coding"]]
        self.assertEqual(sorted(scheduled), sorted(q["title"] for p in path["patterns"] for q in p["questions"]))
        self.assertEqual(path["weekly_plan"][-1]["coding"], [])  # final week is mocks for 3+ weeks

    def test_generic_path_works_without_company(self):
        path = self.build(company=None)
        self.assertIsNone(path["company"])
        self.assertTrue(path["patterns"])

    def test_selected_topics_limit_the_path_and_still_fill_it(self):
        path = self.build(selected=("trees", "dp"))
        self.assertEqual({p["pattern"] for p in path["patterns"]}, {"trees", "dp"})
        self.assertGreater(path["coding_count"], 2 * insights.MAX_PER_PATTERN)

    def test_topic_with_no_questions_is_an_error(self):
        with self.assertRaises(ValueError):
            self.build(selected=("math-bits",))

    def test_unknown_company_has_no_candidates(self):
        with self.assertRaises(ValueError):
            insights.build_path([], [], company="Nope", level="mid", weeks=2, hours_per_week=5)


if __name__ == "__main__":
    unittest.main()
