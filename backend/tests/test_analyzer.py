
import unittest

from pydantic import ValidationError

from analyzer import analyze_request
from main import AnalyzeRequest


class AnalyzeRequestModelTests(unittest.TestCase):
    def test_strips_whitespace(self) -> None:
        payload = AnalyzeRequest(request="  Build a website  ")
        self.assertEqual(payload.request, "Build a website")

    def test_rejects_empty_request(self) -> None:
        with self.assertRaises(ValidationError):
            AnalyzeRequest(request="   ")


class AnalyzerTests(unittest.TestCase):
    def test_extracts_tc06_uiux_fitness_requirements(self) -> None:
        request = (
            "Design a user-friendly and modern mobile app UI for a fitness application. "
            "Create screens for user registration, workout tracking, and progress reports. "
            "The design should look clean and professional."
        )
        requirements, questions = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        expected_confirmed = {
            "UI/UX design": "mobile app UI",
            "User registration screen": "user registration",
            "Workout tracking": "workout tracking",
            "Progress reports": "progress reports",
        }
        for requirement_name, evidence in expected_confirmed.items():
            self.assertEqual(by_name[requirement_name].status, "Confirmed")
            self.assertEqual(by_name[requirement_name].evidence, evidence)
            self.assertIn(evidence, request)

        for requirement_name in (
            "Visual design style",
            "Usability expectations",
            "Quality expectations",
        ):
            self.assertEqual(by_name[requirement_name].status, "Unclear")

        for requirement_name in ("Target audience", "Budget", "Deadline"):
            self.assertEqual(by_name[requirement_name].status, "Missing")

        self.assertEqual(by_name["Platform"].status, "Confirmed")

        self.assertNotIn("Mobile app", by_name)
        self.assertNotIn("Core features", by_name)
        question_text = " ".join(questions).lower()
        self.assertNotIn("user registration", question_text)
        self.assertNotIn("workout tracking", question_text)
        self.assertNotIn("progress reports", question_text)
        self.assertGreaterEqual(len(questions), 3)
        self.assertLessEqual(len(questions), 7)

    def test_uiux_variants_are_not_mobile_app_development(self) -> None:
        for request in (
            "Design a website UI for a booking service.",
            "Design a dashboard UI for internal reporting.",
            "Create wireframes for a mobile product.",
        ):
            requirements, _ = analyze_request(request)
            names = {item.requirement for item in requirements}
            self.assertIn("UI/UX design", names)
            self.assertNotIn("Mobile app", names)

    def test_mobile_app_development_without_ui_intent_stays_mobile(self) -> None:
        requirements, _ = analyze_request("Develop a mobile app for field service teams.")
        names = {item.requirement for item in requirements}

        self.assertIn("Mobile app", names)
        self.assertNotIn("UI/UX design", names)

    def test_taxonomy_handles_uiux_content_and_software_requests(self) -> None:
        uiux_requirements, _ = analyze_request("Design a dashboard UI with user flows for web.")
        content_requirements, _ = analyze_request("Write website content about our services.")
        software_requirements, _ = analyze_request("Develop software with an API and database.")

        self.assertIn("UI/UX design", {item.requirement for item in uiux_requirements})
        self.assertIn("Content project", {item.requirement for item in content_requirements})
        self.assertIn("Software project", {item.requirement for item in software_requirements})
        self.assertNotIn("Website or online store", {item.requirement for item in content_requirements})

    def test_short_and_contradictory_requests_do_not_inject_project_types(self) -> None:
        short_requirements, short_questions = analyze_request("Need help with a project.")
        logo_requirements, _ = analyze_request("Create a logo for a clothing brand, not an online store.")
        app_requirements, _ = analyze_request("Build a mobile app that lets users place orders.")

        self.assertNotIn("Website or online store", {item.requirement for item in short_requirements})
        self.assertGreaterEqual(len(short_questions), 3)
        self.assertNotIn("Website or online store", {item.requirement for item in logo_requirements})
        self.assertNotIn("Website or online store", {item.requirement for item in app_requirements})
        self.assertIn("Mobile app", {item.requirement for item in app_requirements})

    def test_affordable_is_an_unclear_budget_not_a_confirmed_amount(self) -> None:
        requirements, _ = analyze_request("Build a website with an affordable budget.")
        budget = next(item for item in requirements if item.requirement == "Budget")

        self.assertEqual(budget.status, "Unclear")
        self.assertEqual(budget.evidence, "affordable")

    def test_extracts_logo_design_project_requirements(self) -> None:
        request = (
            "Create a modern and attractive logo for my new clothing brand. "
            "It should look professional and be delivered as soon as possible."
        )
        requirements, questions = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        expected_evidence = {
            "Logo design": "logo",
            "Visual design style": "modern",
            "Visual design appeal": "attractive",
            "Quality expectations": "professional",
            "Delivery timeline": "as soon as possible",
        }
        for requirement_name, evidence in expected_evidence.items():
            self.assertEqual(by_name[requirement_name].status, "Unclear" if requirement_name != "Logo design" else "Confirmed")
            self.assertEqual(by_name[requirement_name].evidence, evidence)

        for requirement_name in ("Target audience", "Budget", "Deadline"):
            self.assertEqual(by_name[requirement_name].status, "Missing")

        self.assertNotIn("Website or online store", by_name)
        self.assertNotIn("Design project", by_name)
        self.assertNotIn("Product variants", by_name)
        self.assertGreaterEqual(len(questions), 3)
        self.assertLessEqual(len(questions), 7)
        question_text = " ".join(questions).lower()
        self.assertIn("logo design project", question_text)
        self.assertNotIn("online store", question_text)
    
    def test_logo_symbol_and_usage_requirements_are_extracted_separately(self) -> None:
        request = (
            "Create a modern and minimalist logo for a coffee shop named Brew Haven. "
            "Use brown and beige colours. "
            "The logo should include a coffee cup symbol and be suitable for "
            "social media and product packaging."
        )

        requirements, _ = analyze_request(request)

        confirmed = [
            item.evidence.lower()
            for item in requirements
            if item.status == "Confirmed" and item.evidence
        ]

        self.assertTrue(
            any("coffee cup symbol" in item for item in confirmed)
        )
        self.assertTrue(
            any("social media" in item for item in confirmed)
        )
        self.assertTrue(
            any("product packaging" in item for item in confirmed)
        )
        self.assertFalse(
            any(
                "social media" in item and "product packaging" in item
                for item in confirmed
            )
        )
    def test_graphic_design_confirms_explicit_delivery_requirements(self) -> None:
        requirements, _ = analyze_request(
            "Create a promotional poster for a college cultural event. "
            "Use A4 dimensions, deliver it as a PDF, and provide both "
            "print and digital versions. The client will provide the event photos."
        )

        by_name = {
            item.requirement: item
            for item in requirements
        }

        expected = {
            "Dimensions": "A4 dimensions",
            "Output format": "deliver it as a PDF",
            "Print or digital delivery": "provide both print and digital versions",
            "Assets": "The client will provide the event photos.",
        }

        for name, evidence in expected.items():
            self.assertEqual(by_name[name].status, "Confirmed")
            self.assertIn(evidence, by_name[name].evidence)

        for name in ("Target audience", "Budget", "Deadline"):
            self.assertEqual(by_name[name].status, "Missing")
    def test_extracts_mobile_food_delivery_requirements(self) -> None:
        request = (
            "Develop a mobile app for food delivery.\n"
            "Users should be able to browse restaurants, view menus, add food to cart, and place orders."
        )
        requirements, questions = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        for requirement_name, evidence in {
            "Mobile app": "mobile app",
            "Browse restaurants": "browse restaurants",
            "View menus": "view menus",
            "Add food to cart": "add food to cart",
            "Place orders": "place orders",
            "Food delivery": "food delivery",
        }.items():
            self.assertEqual(by_name[requirement_name].status, "Confirmed")
            self.assertEqual(by_name[requirement_name].evidence, evidence)

        for requirement_name in (
            "Target audience",
            "Budget",
            "Deadline",
            "Payment methods",
            "Order tracking",
        ):
            self.assertEqual(by_name[requirement_name].status, "Missing")

        self.assertNotIn("Website or online store", by_name)
        self.assertNotIn("Product variants", by_name)
        self.assertGreaterEqual(len(questions), 3)
        self.assertLessEqual(len(questions), 7)
        question_text = " ".join(questions).lower()
        self.assertIn("mobile food delivery app", question_text)
        self.assertNotIn("online store", question_text)
        self.assertNotIn("product variants", question_text)
        self.assertIn("payment methods", question_text)
        self.assertIn("order tracking", question_text)

    def test_detects_subjective_visual_and_usability_language_without_duplicates(self) -> None:
        requirements, _ = analyze_request(
            "Build a modern, user-friendly website for my business. "
            "It should look attractive and be completed quickly."
        )
        by_name = {item.requirement: item for item in requirements}

        self.assertEqual(by_name["Visual design style"].status, "Unclear")
        self.assertEqual(by_name["Visual design style"].evidence, "modern")
        self.assertEqual(by_name["Usability expectations"].status, "Unclear")
        self.assertEqual(by_name["Usability expectations"].evidence, "user-friendly")
        self.assertEqual(
            sum(item.requirement == "Visual design style" for item in requirements),
            1,
        )
        self.assertEqual(
            sum(item.requirement == "Usability expectations" for item in requirements),
            1,
        )

    def test_extracts_explicit_colour_theme_separately_from_subjective_style(self) -> None:
        request = (
            "Build an online shopping website. "
            "Use a clean, elegant design with a gold and cream colour theme."
        )

        requirements, _ = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        self.assertEqual(by_name["Visual design style"].status, "Unclear")
        self.assertEqual(by_name["Visual design style"].evidence, "clean")

        self.assertIn("Colour theme", by_name)
        self.assertEqual(by_name["Colour theme"].status, "Confirmed")
        self.assertIn("gold and cream", by_name["Colour theme"].evidence)

    def test_responsive_with_explicit_scope_is_not_marked_ambiguous(self) -> None:
        requirements, _ = analyze_request(
            "Build a responsive website across mobile, tablet, and desktop screens."
        )

        self.assertNotIn(
            "Usability expectations",
            {item.requirement for item in requirements},
        )

    def test_extracts_explicit_ecommerce_features_with_exact_evidence(self) -> None:
        request = (
            "Build an online shopping website for a clothing store."
            "\nCustomers should be able to browse products, add items to their cart, and place orders."
        )
        requirements, questions = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        self.assertEqual(by_name["Website or online store"].status, "Confirmed")
        self.assertEqual(by_name["Website or online store"].evidence, "online shopping website")
        self.assertEqual(by_name["Browse products"].status, "Confirmed")
        self.assertEqual(by_name["Browse products"].evidence, "browse products")
        self.assertEqual(by_name["Add items to cart"].status, "Confirmed")
        self.assertEqual(by_name["Add items to cart"].evidence, "add items to their cart")
        self.assertEqual(by_name["Place orders"].status, "Confirmed")
        self.assertEqual(by_name["Place orders"].evidence, "place orders")
        self.assertEqual(by_name["Target audience"].status, "Missing")
        self.assertEqual(by_name["Budget"].status, "Missing")
        self.assertEqual(by_name["Deadline"].status, "Missing")
        self.assertNotIn("Core features", by_name)
        self.assertGreaterEqual(len(questions), 3)
        self.assertLessEqual(len(questions), 7)
        question_text = " ".join(questions).lower()
        self.assertNotIn("browse products", question_text)
        self.assertNotIn("add items to", question_text)
        self.assertNotIn("place orders", question_text)
        self.assertIn("payment methods", question_text)
        self.assertIn("delivery", question_text)
    def test_ecommerce_includes_missing_content_and_hosting_requirements(self) -> None:
        request = (
            "Build an e-commerce website for a fashion brand with "
            "product listings and checkout."
        )

        requirements, _ = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        self.assertIn("Content", by_name)
        self.assertEqual(by_name["Content"].status, "Missing")

        self.assertIn("Hosting/domain", by_name)
        self.assertEqual(by_name["Hosting/domain"].status, "Missing")   
    def test_logo_design_excludes_website_content_and_hosting_requirements(self) -> None:
        request = (
            "Design a professional logo for a clothing brand "
            "using purple and black colours."
        )

        requirements, _ = analyze_request(request)
        requirement_names = {item.requirement for item in requirements}

        self.assertNotIn("Content", requirement_names)
        self.assertNotIn("Hosting/domain", requirement_names)     

    def test_project_type_detection_avoids_unrelated_requirement_groups(self) -> None:
        design_requirements, _ = analyze_request("Create a branding and logo design project.")
        content_requirements, _ = analyze_request("Plan a content strategy for a blog.")
        mobile_requirements, _ = analyze_request("Build a mobile app for customers.")

        self.assertIn("Design project", {item.requirement for item in design_requirements})
        self.assertNotIn("Core features", {item.requirement for item in design_requirements})
        self.assertIn("Content project", {item.requirement for item in content_requirements})
        self.assertNotIn("Core features", {item.requirement for item in content_requirements})
        self.assertIn("Mobile app", {item.requirement for item in mobile_requirements})

    def test_extracts_confirmed_and_unclear_requirements(self) -> None:
        requirements, questions = analyze_request(
            "Build a modern e-commerce website quickly"
        )
        statuses = {item.status for item in requirements}
        self.assertIn("Confirmed", statuses)
        self.assertIn("Unclear", statuses)
        self.assertIn("Missing", statuses)
        self.assertTrue(any(item.evidence == "e-commerce website" for item in requirements))
        self.assertGreaterEqual(len(questions), 3)
        self.assertLessEqual(len(questions), 7)

    def test_questions_match_a_college_website_request(self) -> None:
        _, questions = analyze_request("Build a professional website for a college.")
        question_text = " ".join(questions).lower()

        self.assertGreaterEqual(len(questions), 3)
        self.assertLessEqual(len(questions), 7)
        self.assertNotIn("quickly", question_text)
        self.assertNotIn("catalog", question_text)
        self.assertNotIn("checkout", question_text)
        self.assertNotIn("payments", question_text)
        self.assertIn("audience", question_text)
        self.assertIn("budget", question_text)
        self.assertIn("deadline", question_text)
        self.assertIn("features", question_text)

    def test_confirmed_requirements_are_not_asked_again(self) -> None:
        _, questions = analyze_request(
            "Build a website for customers with a $5000 budget and a deadline."
        )
        question_text = " ".join(questions).lower()

        self.assertNotIn("what budget", question_text)
        self.assertNotIn("what deadline", question_text)

    def test_does_not_mark_unmentioned_details_as_confirmed(self) -> None:
        requirements, _ = analyze_request("Build a website")
        missing = {
            item.requirement for item in requirements if item.status == "Missing"
        }
        self.assertIn("Budget", missing)
        self.assertIn("Target audience", missing)

    def test_college_website_request_preserves_audience_features_pages_and_scope(self) -> None:
        request = (
            "Build a website for a college.\n"
            "It should have Home, About, Courses and Contact pages.\n"
            "Students should be able to view course details and submit enquiries.\n"
            "The website should be mobile-friendly.\n"
            "Complete the project within 30 days."
        )
        requirements, questions = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        self.assertEqual(by_name["Target audience"].status, "Confirmed")
        self.assertEqual(by_name["Target audience"].evidence, "Students")
        self.assertEqual(by_name["Responsive behavior"].status, "Confirmed")
        self.assertEqual(by_name["Responsive behavior"].evidence, "mobile-friendly")
        self.assertEqual(by_name["Core features"].status, "Confirmed")
        self.assertEqual(by_name["Core features"].evidence, "view course details and submit enquiries")
        self.assertEqual(
            by_name["Website type/pages"].evidence,
            "Home, About, Courses and Contact pages",
        )

        for page in ("Home", "About", "Courses", "Contact"):
            self.assertEqual(by_name[f"Page: {page}"].status, "Confirmed")
            self.assertEqual(by_name[f"Page: {page}"].evidence, page)

        confirmed_or_unclear = [item for item in requirements if item.status != "Missing"]
        for item in confirmed_or_unclear:
            self.assertIsNotNone(item.evidence)
            self.assertIn(item.evidence, request)

        self.assertNotIn("Assessments", by_name)
        self.assertNotIn("Quiz scoring", by_name)
        self.assertNotIn("Video hosting", by_name)
        self.assertNotIn("Enrolment", by_name)
        self.assertNotIn("Learning progress", by_name)
        self.assertNotIn("Role: The website", by_name)
        self.assertEqual(
            sum(item.requirement == "Core features" for item in requirements),
            1,
        )
        self.assertNotIn("Feature: have Home", by_name)
        self.assertNotIn("Feature: Contact pages", by_name)
        self.assertNotIn("Feature: be mobile-friendly", by_name)
        self.assertNotIn("Workflow: Students should be able to view course details and submit enquiries", by_name)
        self.assertNotIn("Quantity: 30 days", by_name)
        self.assertEqual(
            {item.evidence for item in requirements if item.requirement.startswith("Feature:")},
            {"view course details", "submit enquiries"},
        )
        question_text = " ".join(questions).lower()
        self.assertNotIn("assessment", question_text)
        self.assertNotIn("video hosting", question_text)
        self.assertNotIn("enrolment", question_text)

    def test_paraphrased_college_site_keeps_functional_features_separate(self) -> None:
        request = (
            "Create a college website with Home, Programs, and Contact pages. "
            "Students can view program information and send enquiries. "
            "Make the site mobile friendly and deliver it within 45 days."
        )
        requirements, _ = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        self.assertEqual(by_name["Core features"].status, "Confirmed")
        self.assertEqual(by_name["Core features"].evidence, "view program information and send enquiries")
        self.assertEqual(by_name["Deadline"].evidence, "within 45 days")
        self.assertNotIn("Quantity: 45 days", by_name)
        self.assertNotIn("Feature: mobile friendly", by_name)
        self.assertEqual(
            {by_name[f"Page: {page}"].evidence for page in ("Home", "Programs", "Contact")},
            {"Home", "Programs", "Contact"},
        )

    def test_study_tracker_does_not_activate_lms_requirements(self) -> None:
        requirements, _ = analyze_request(
            "Create a mobile app for students to manage study schedules, reminders, and weekly progress."
        )
        names = {item.requirement for item in requirements}

        self.assertNotIn("Course management", names)
        self.assertNotIn("Assessments", names)
        self.assertNotIn("Enrolment", names)
        self.assertNotIn("Learning progress", names)

    def test_learning_platform_activates_learning_decisions(self) -> None:
        requirements, _ = analyze_request(
            "Create an online learning platform where teachers upload lessons and students complete quizzes."
        )
        names = {item.requirement for item in requirements}

        self.assertIn("Course management", names)
        self.assertIn("Assessments", names)

    def test_deliverable_precedes_embedded_logo_asset(self) -> None:
        poster, _ = analyze_request(
            "Design a promotional poster for a college event with the college logo."
        )
        poster_names = {item.requirement for item in poster}
        self.assertEqual(next(item for item in poster if item.requirement == "Deliverable: promotional poster").status, "Confirmed")
        self.assertNotIn("Brand identity", poster_names)

        logo, _ = analyze_request("Create a logo for a coffee shop.")
        self.assertIn("Logo design", {item.requirement for item in logo})

    def test_conflicting_dates_do_not_create_unsupported_core_feature_or_deadline(self) -> None:
        requirements, questions = analyze_request(
            "Build a landing page and deliver it by 10 June. The launch must happen by 1 June."
        )
        by_name = {item.requirement: item for item in requirements}

        self.assertNotIn("Deadline", by_name)
        self.assertNotIn("Core features", {item.requirement for item in requirements if item.status == "Confirmed"})
        self.assertEqual(by_name["Date: 10 June"].evidence, "10 June")
        self.assertEqual(by_name["Date: 1 June"].evidence, "1 June")
        self.assertEqual(len(questions), 1)
def test_product_listings_confirms_browse_products() -> None:
    request = "Build an e-commerce website with product listings."

    requirements, _ = analyze_request(request)
    by_name = {
        item.requirement: item
        for item in requirements
    }

    assert by_name["Browse products"].status == "Confirmed"
    assert by_name["Browse products"].evidence == "product listings"
if __name__ == "__main__":
    unittest.main()
