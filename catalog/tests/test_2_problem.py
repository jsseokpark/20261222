"""문제 2 재현 테스트: 고치기 전에는 실패가 정상, 고친 뒤 통과. 정답은 업무 규칙(docs/rules-2.md)으로 계산했다."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTest(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_price_matches_detail_price(self):
        # 4,350 × 90 ÷ 100 = 3,915 → 3,910, 2개 7,820
        for price, expected in [
            (4350, {"detail": "3,910원", "cart_unit": "3,910원", "cart_total": "7,820원", "order_total": "7,820원"}),
        ]:
            with self.subTest(price=price):
                # Given
                make_product("호두 깜빠뉴", make_category("하드빵", "hard"), price=price, slug="walnut-campagne")
                # When
                with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 10}):
                    seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
                # Then
                self.assertEqual({key: seen[key] for key in expected}, expected)

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_five_screens_follow_the_rate_setting(self):
        # 4,350 × 85 ÷ 100 = 3,697.5 → 3,690
        for rate, expected in [
            (15, {"목록": "3,690원", "상세": "3,690원", "장바구니": "3,690원", "주문": "3,690원",
                  "헤더 배너": "골드 회원 15% 할인"}),
        ]:
            with self.subTest(rate=rate):
                # Given
                make_product("호두 깜빠뉴", make_category("하드빵", "hard"), price=4350, slug="walnut-campagne")
                # When
                with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": rate}):
                    seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
                # Then
                report = follow_report(seen)
                self.assertEqual({name: value for name, (_, value) in report.items()}, expected)

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_in_one_place_and_not_hardcoded(self):
        # 검증 기준의 통과 조건이 소스 확인이라, 화면이 아니라 앱 코드를 확인한다
        for setting_reads, literals in [(1, [])]:
            with self.subTest(setting_reads=setting_reads):
                # Given: 지금의 앱 코드(catalog/ 의 .py, templates/ 의 .html)
                # When
                report = source_report()
                # Then
                self.assertEqual((len(report["setting_reads"]), report["literals"]), (setting_reads, literals), report)
