"""ID 검사(문제 1 · 2): 매핑과 테스트 주석이 맞는지 본다. 공통 로직은 ids.py."""

from django.test import SimpleTestCase

from catalog.tests.ids import comment_errors, map_errors


class FeatureIdTest(SimpleTestCase):
    def test_ids_map_format_and_duplicates(self):
        self.assertEqual(map_errors(), [])

    # 문제 1의 테스트는 베이스라인에 고정돼 있어 주석에 ID를 요구하지 않는다
    def test_ids_problem_1_comments(self):
        self.assertEqual(comment_errors(1, ids_required=False), [])

    def test_ids_problem_2_comments(self):
        self.assertEqual(comment_errors(2, ids_required=True), [])
