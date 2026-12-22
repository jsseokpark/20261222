"""ID 검사(문제 3): 매핑과 테스트 주석이 맞는지 본다. 공통 로직은 catalog/tests/ids.py."""

from django.test import SimpleTestCase

from catalog.tests.ids import comment_errors, map_errors


class FeatureIdTest(SimpleTestCase):
    def test_ids_map_format_and_duplicates(self):
        self.assertEqual(map_errors(), [])

    def test_ids_problem_3_comments(self):
        self.assertEqual(comment_errors(3, ids_required=True), [])
