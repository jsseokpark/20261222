"""문제 2 회귀 테스트: 고치기 전후 모두 통과해야 한다. 정답은 업무 규칙(docs/rules-2.md P1~P4)으로 계산했다.

할인율은 운영팀이 바꾸는 설정이므로(제약 1 · 3), 여기서는 10%로 고정해 두고 계산한다. 15%를 따르는지는 재현 테스트(G1)가 본다.
장바구니의 4,350원 골드 단가는 지금 틀리는 값이라 여기서 보지 않는다(재현 테스트 C1).
"""

import re

from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Order, Review
from catalog.tests.factories import make_category, make_ingredient, make_product, make_store
from catalog.tests.pages import by_name, read_rows
from catalog.tests.pricing_flow import _rows, screen_prices, set_tier
from catalog.tests.pricing_flow import _text as text_of

RATES_10 = {"basic": 0, "gold": 10}


def plain(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def line_rows(html):
    """장바구니 · 주문 완료 표를 {상품명: (단가, 수량, 금액)}으로 읽는다."""
    return {row["name"]: (row["unit_price"], row["quantity"], row["line_total"]) for row in _rows(html, "data-line")}


class ShopTestCase(TestCase):
    def setUp(self):
        self.bread = make_category("하드빵", "hard", display_order=1)

    def html(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return response.content.decode("utf-8")

    def add(self, product, quantity):
        response = self.client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
        self.assertEqual(response.status_code, 302)

    def order(self):
        response = self.client.post("/order/", follow=True)
        self.assertEqual(response.status_code, 200)
        return response.content.decode("utf-8")


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class BasicPriceTest(ShopTestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price_on_every_screen(self):
        def every_screen(one, two):
            return {"list": one, "detail": one, "cart_unit": one, "cart_line": two, "cart_total": two,
                    "order_unit": one, "order_total": two, "banner": ""}

        # 4,355원은 10원 미만이 있어, 일반 등급에 버림을 적용하면 드러난다
        # 골드 행은 같은 4,350원 상품의 회원가다. 장바구니는 지금 틀리는 값이라 보지 않는다(C1)
        for price, quantity, tier, expected in [
            (4350, 2, "basic", every_screen("4,350원", "8,700원")),
            (4355, 2, "basic", every_screen("4,355원", "8,710원")),
            (2995, 3, "basic", every_screen("2,995원", "8,985원")),
            (4350, 2, "gold", {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원", "order_total": "7,820원"}),
        ]:
            with self.subTest(price=price, tier=tier):
                # Given
                slug = f"{tier}-{price}"
                make_product(f"빵 {slug}", self.bread, price=price, slug=slug)
                # When
                seen = screen_prices(self.client, slug, quantity=quantity, tier=tier)
                # Then
                self.assertEqual({key: seen[key] for key in expected}, expected)


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class GoldPriceTest(ShopTestCase):
    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_remainder_is_dropped_on_list_detail_and_order(self):
        # 4,350 × 90 ÷ 100 = 3,915 → 3,910 (반올림이면 3,920)
        for price, expected in [
            (4350, {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원", "order_total": "7,820원"}),
        ]:
            with self.subTest(price=price):
                # Given
                make_product("호두 깜빠뉴", self.bread, price=price, slug="walnut-campagne")
                # When
                seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
                # Then
                self.assertEqual({key: seen[key] for key in expected}, expected)

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-002
    def test_p2_same_gold_price_on_every_screen(self):
        # 5,000 → 4,500(버릴 끝자리 없음), 2,990 → 2,691 → 2,690
        for price, one, two in [(5000, "4,500원", "9,000원"), (2990, "2,690원", "5,380원")]:
            with self.subTest(price=price):
                # Given
                make_product(f"빵 {price}", self.bread, price=price, slug=f"bread-{price}")
                # When
                seen = screen_prices(self.client, f"bread-{price}", quantity=2, tier="gold")
                # Then
                del seen["banner"]
                self.assertEqual(
                    seen,
                    {"list": one, "detail": one, "cart_unit": one, "cart_line": two, "cart_total": two,
                     "order_unit": one, "order_total": two},
                )


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class LineTotalTest(ShopTestCase):
    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_gold_lines_and_total(self):
        # 4,500 × 3 = 13,500 · 2,690 × 2 = 5,380 · 합 18,880
        # 3,910 × 2 = 7,820 · 7,820 + 4,500 = 12,320. 4,350원의 장바구니는 지금 틀려(C1) 이 두 행은 주문 화면만 본다
        for products, expected_lines, expected_total, check_cart in [
            ([("우유 식빵", 5000, 3), ("바게트", 2990, 2)],
             {"우유 식빵": ("4,500원", "3", "13,500원"), "바게트": ("2,690원", "2", "5,380원")},
             "18,880원", True),
            ([("호두 깜빠뉴", 4350, 2)],
             {"호두 깜빠뉴": ("3,910원", "2", "7,820원")},
             "7,820원", False),
            ([("호두 깜빠뉴", 4350, 2), ("우유 식빵", 5000, 1)],
             {"호두 깜빠뉴": ("3,910원", "2", "7,820원"), "우유 식빵": ("4,500원", "1", "4,500원")},
             "12,320원", False),
        ]:
            with self.subTest(total=expected_total):
                # Given
                set_tier(self.client, "gold")
                self.client.post("/cart/clear/")
                for name, price, quantity in products:
                    self.add(make_product(name, self.bread, price=price), quantity)
                # When
                cart = self.html("/cart/")
                done = self.order()
                # Then
                if check_cart:
                    self.assertEqual(line_rows(cart), expected_lines)
                    self.assertEqual(text_of(cart, "cart-total"), expected_total)
                self.assertEqual(line_rows(done), expected_lines)
                self.assertEqual(text_of(done, "order-total"), expected_total)

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_basic_lines_and_total(self):
        # 4,350 × 2 = 8,700 · 5,000 × 3 = 15,000 · 합 23,700
        for products, expected_lines, expected_total in [
            ([("호두 깜빠뉴", 4350, 2), ("우유 식빵", 5000, 3)],
             {"호두 깜빠뉴": ("4,350원", "2", "8,700원"), "우유 식빵": ("5,000원", "3", "15,000원")},
             "23,700원"),
        ]:
            with self.subTest(total=expected_total):
                # Given
                set_tier(self.client, "basic")
                for name, price, quantity in products:
                    self.add(make_product(name, self.bread, price=price), quantity)
                # When
                cart = self.html("/cart/")
                done = self.order()
                # Then
                self.assertEqual(line_rows(cart), expected_lines)
                self.assertEqual(text_of(cart, "cart-total"), expected_total)
                self.assertEqual(line_rows(done), expected_lines)
                self.assertEqual(text_of(done, "order-total"), expected_total)


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class BannerTest(ShopTestCase):
    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_shows_applied_rate_for_gold_only(self):
        # Given
        product = make_product("우유 식빵", self.bread, price=5000)
        urls = ["/", "/products/", f"/products/{product.slug}/", "/cart/", reverse("reservations:new")]
        for tier, banner in [("gold", "골드 회원 10% 할인"), ("basic", "")]:
            set_tier(self.client, tier)
            for url in urls:
                with self.subTest(tier=tier, url=url):
                    # When
                    html = self.html(url)
                    # Then
                    self.assertEqual(text_of(html, "member-banner"), banner)
        # 배너의 10%가 실제 적용값과 같다: 5,000 → 4,500
        # Given
        set_tier(self.client, "gold")
        # When
        detail = self.html(f"/products/{product.slug}/")
        # Then
        self.assertEqual(text_of(detail, "member-price"), "4,500원")


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class TierSelectTest(ShopTestCase):
    def selected_tier(self, html):
        return re.findall(r'<option value="(\w+)"\s+selected', html)

    # 기능: 머리글에서 회원 등급을 바꾸면 그 등급이 선택되고, 보던 화면으로 돌아간다 (P5) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_p5_changing_tier_keeps_screen_and_selection(self):
        # Given
        screen = "/products/?category=hard"
        for tier in ["gold", "basic"]:
            with self.subTest(tier=tier):
                # When
                next_url = re.search(r'name="next" value="([^"]*)"', self.html(screen)).group(1)
                response = self.client.post("/member/tier/", {"tier": tier, "next": next_url})
                shown = self.html(screen)
                # Then
                self.assertEqual(response["Location"], screen)
                self.assertEqual(self.selected_tier(shown), [tier])


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class TierDisplayTest(ShopTestCase):
    # 기능: 회원가 표시와 장바구니 제목의 등급 이름은 고른 등급을 따른다 (P6) · F-PRICING-010 · T-PRICING-010-FUNC-001
    def test_p6_member_price_and_tier_name_follow_tier(self):
        # Given
        product = make_product("우유 식빵", self.bread, price=5000)
        self.add(product, 1)
        for tier, label, price in [("gold", "골드", "4,500원"), ("basic", "일반", "")]:
            with self.subTest(tier=tier):
                set_tier(self.client, tier)
                # When
                listing = self.html("/products/")
                detail = self.html(f"/products/{product.slug}/")
                cart = self.html("/cart/")
                # Then
                self.assertEqual(by_name(read_rows(listing))["우유 식빵"].get("member_price", ""), price)
                self.assertEqual("골드 회원가" in listing, tier == "gold")
                self.assertEqual(text_of(detail, "member-price"), price)
                self.assertEqual("골드 회원가" in detail, tier == "gold")
                self.assertIn(f"<h1>장바구니 ({label} 회원)</h1>",
                              re.sub(r'<span class="muted">|</span>', "", cart))


class CartCountTest(ShopTestCase):
    # 기능: 머리글의 장바구니 수는 담은 수량의 합이다 (P7) · F-PRICING-011 · T-PRICING-011-FUNC-001
    def test_p7_header_cart_count_is_sum_of_quantities(self):
        # Given
        first = make_product("우유 식빵", self.bread, price=5000)
        second = make_product("바게트", self.bread, price=2990)
        urls = ["/", "/products/", f"/products/{first.slug}/", "/cart/", reverse("reservations:new")]
        # When
        home = self.html("/")
        # Then
        self.assertEqual(text_of(home, "nav-cart"), "장바구니 (0)")
        # Given
        self.add(first, 2)
        self.add(second, 3)
        for url in urls:
            with self.subTest(url=url):
                # When
                html = self.html(url)
                # Then
                self.assertEqual(text_of(html, "nav-cart"), "장바구니 (5)")
        # When
        self.client.post("/cart/clear/")
        home = self.html("/")
        # Then
        self.assertEqual(text_of(home, "nav-cart"), "장바구니 (0)")


class DetailContentTest(ShopTestCase):
    # 기능: 상품 상세에는 재료, 영업 매장 재고, 숨기지 않은 리뷰와 별점이 보인다 (P8) · F-PRICING-012 · T-PRICING-012-FUNC-001
    def test_p8_detail_shows_ingredients_open_stock_and_visible_reviews(self):
        # Given
        for name in ["호두", "밀가루", "버터", "달걀"]:  # 가나다순이 아닌 순서로 만든다
            make_ingredient(name)
        main, branch = make_store("본점"), make_store("강남점")
        closed = make_store("수원점", is_open=False)
        product = make_product("호두 깜빠뉴", self.bread, price=4350, ingredients=["호두", "밀가루", "버터", "달걀"],
                               stocks=[(main, 3), (branch, 2), (closed, 10)])
        # 4+4+5+4 = 17, 17/4 = 4.25 → 4.3 (숨김 1점은 뺀다). 리뷰 본문까지 정해야 해서 factories의 reviews 대신 직접 만든다
        for body, rating, hidden in [("첫째", 4, False), ("둘째", 4, False), ("셋째", 5, False),
                                     ("넷째", 4, False), ("숨김글", 1, True)]:
            Review.objects.create(product=product, rating=rating, body=body, is_hidden=hidden)
        # When
        shown = plain(self.html(f"/products/{product.slug}/"))
        # Then
        for part, expected, absent in [
            ("재료", "재료: 달걀, 밀가루, 버터, 호두", None),
            ("매장 재고", "강남점: 2개 본점: 3개", "수원점"),
            ("리뷰와 별점", "리뷰 4.3 (4) ★4 넷째 ★5 셋째 ★4 둘째 ★4 첫째", "숨김글"),
        ]:
            with self.subTest(part=part):
                self.assertIn(expected, shown)
                if absent:
                    self.assertNotIn(absent, shown)

    # 기능: 상품 상세에는 재료, 영업 매장 재고, 숨기지 않은 리뷰와 별점이 보인다 (P8) · F-PRICING-012 · T-PRICING-012-FUNC-002
    def test_p8_detail_shows_empty_states(self):
        # Given
        product = make_product("바게트", self.bread, price=2990)
        # When
        shown = plain(self.html(f"/products/{product.slug}/"))
        # Then
        for part, expected in [("재료", "등록된 재료 없음"), ("매장 재고", "품절"), ("리뷰와 별점", "리뷰 리뷰 없음 리뷰 없음")]:
            with self.subTest(part=part):
                self.assertIn(expected, shown)


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class OrderRecordTest(ShopTestCase):
    # 기능: 주문하면 주문 기록이 남고 장바구니가 비워진다 (P9) · F-PRICING-013 · T-PRICING-013-FUNC-001
    def test_p9_order_is_saved_and_cart_is_emptied(self):
        for items, total, lines in [
            ([("우유 식빵", 5000, 3), ("바게트", 2990, 2)], 18880,
             [("바게트", 2, 2690, 5380), ("우유 식빵", 3, 4500, 13500)]),
        ]:
            with self.subTest(total=total):
                # Given
                set_tier(self.client, "gold")
                for name, price, quantity in items:
                    self.add(make_product(name, self.bread, price=price), quantity)
                # When
                self.order()
                cart = self.html("/cart/")
                # Then
                order = Order.objects.get()
                self.assertEqual((order.tier, order.total), ("gold", total))
                self.assertEqual(
                    sorted(order.lines.values_list("product__name", "quantity", "unit_price", "line_total")), lines,
                )
                self.assertIn("장바구니가 비어 있습니다.", cart)
                self.assertEqual(text_of(cart, "nav-cart"), "장바구니 (0)")
                # 빈 장바구니로는 주문 기록이 생기지 않는다
                # When
                self.order()
                # Then
                self.assertEqual(Order.objects.count(), 1)
