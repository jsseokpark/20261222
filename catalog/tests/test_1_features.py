"""문제 1 회귀 테스트: 고치기 전후 모두 통과해야 한다. 정답은 업무 규칙(docs/rules-1.md · rules-2.md P2)으로 계산했다."""

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_ingredient, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows
from catalog.tests.pricing_flow import set_tier

# 4+4+5+4 = 17, 17/4 = 4.25 -> 4.3 (숨김 1점은 뺀다)
HALF_UP_REVIEWS = [4, 4, 5, 4, (1, True)]
# 4점 10개 + 5점 3개 = 55, 55/13 = 4.2307... -> 4.2
BELOW_HALF_REVIEWS = [4] * 10 + [5] * 3


class ListTestCase(TestCase):
    def rows(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return read_rows(response.content)

    def column(self, key, url="/products/"):
        return {name: row[key] for name, row in by_name(self.rows(url)).items()}


class ShownProductsTest(ListTestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        cake = make_category("케이크", "cake", display_order=1)
        for number in range(1, 6):
            make_product(f"판매 상품 {number}", cake)
        make_product("중지 상품", cake, is_active=False)
        expected = [f"판매 상품 {number}" for number in range(1, 6)]
        for url in ["/products/", "/products/?category=cake"]:
            with self.subTest(url=url):
                self.assertEqual(names(self.rows(url)), expected)

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_rows_follow_category_order_then_name(self):
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("곡물 식빵", bread)
        make_product("녹차 롤", cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "곡물 식빵", "우유 식빵"])
        self.assertEqual(names(self.rows("/products/?category=bread")), ["곡물 식빵", "우유 식빵"])


class IngredientsTest(ListTestCase):
    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_and_cut_after_three(self):
        cake = make_category("케이크", "cake")
        # 가나다순의 반대로 먼저 만들어, 정렬을 빠뜨리면 순서가 달라지게 한다
        for name in ["호두", "설탕", "밀가루", "버터", "달걀"]:
            make_ingredient(name)
        make_product("재료 0", cake)
        make_product("재료 3", cake, ingredients=["호두", "버터", "밀가루"])
        make_product("재료 4", cake, ingredients=["호두", "설탕", "버터", "밀가루"])
        make_product("재료 5", cake, ingredients=["호두", "설탕", "밀가루", "버터", "달걀"])
        self.assertEqual(
            self.column("ingredients"),
            {
                "재료 0": "",
                "재료 3": "밀가루, 버터, 호두",
                "재료 4": "밀가루, 버터, 설탕 외 1개",
                "재료 5": "달걀, 밀가루, 버터 외 2개",
            },
        )


class StockTest(ListTestCase):
    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_sums_open_stores_only(self):
        cake = make_category("케이크", "cake")
        main, branch = make_store("본점"), make_store("강남점")
        closed = make_store("수원점", is_open=False)
        # 리뷰를 함께 둬서, 재고와 리뷰를 한 번에 합쳐 부풀리는 실수도 드러나게 한다
        reviews = [4, 5, 3]
        make_product("영업 0", cake, stocks=[(main, 0)], reviews=reviews)
        make_product("영업 1", cake, stocks=[(main, 1)], reviews=reviews)
        make_product("영업 합산", cake, stocks=[(main, 3), (branch, 4), (closed, 10)], reviews=reviews)
        make_product("휴업만", cake, stocks=[(closed, 5)], reviews=reviews)
        make_product("재고 없음", cake)
        self.assertEqual(
            self.column("stock"),
            {"영업 0": "품절", "영업 1": "1개", "영업 합산": "7개", "휴업만": "품절", "재고 없음": "품절"},
        )


class RatingTest(ListTestCase):
    CASES = [
        ("반올림 올림", HALF_UP_REVIEWS, "4.3 (4)"),
        ("반올림 버림", BELOW_HALF_REVIEWS, "4.2 (13)"),
        ("리뷰 하나", [5], "5.0 (1)"),
        ("리뷰 영개", [], "리뷰 없음"),
        ("숨김만", [(5, True)], "리뷰 없음"),
    ]

    def setUp(self):
        cake = make_category("케이크", "cake")
        self.products = {name: make_product(name, cake, reviews=reviews) for name, reviews, _ in self.CASES}

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_list_rating(self):
        self.assertEqual(self.column("rating"), {name: expected for name, _, expected in self.CASES})

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r8_detail_rating_matches_list(self):
        listed = self.column("rating")
        for name, _, expected in self.CASES:
            with self.subTest(product=name):
                response = self.client.get(f"/products/{self.products[name].slug}/")
                self.assertContains(response, f'<h2>리뷰 <span class="muted">{expected}</span></h2>', html=True)
                self.assertEqual(listed[name], expected)


class LinkTest(ListTestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_its_detail(self):
        cake = make_category("케이크", "cake")
        make_product("녹차 롤", cake, slug="cake-002")
        make_product("호두 롤", cake, slug="cake-001")
        hrefs = self.column("href")
        self.assertEqual(hrefs, {"녹차 롤": "/products/cake-002/", "호두 롤": "/products/cake-001/"})
        for name, href in hrefs.items():
            with self.subTest(product=name):
                self.assertContains(self.client.get(href), f'<h1 id="product-name">{name}</h1>', html=True)


class FreshnessTest(ListTestCase):
    def setUp(self):
        cake = make_category("케이크", "cake")
        self.main, branch = make_store("본점"), make_store("강남점")
        self.product = make_product("호두 롤", cake, stocks=[(self.main, 3), (branch, 4)], reviews=[4])

    def row(self):
        return self.rows()[0]

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_shows_on_next_request(self):
        self.assertEqual(self.row()["stock"], "7개")
        Stock.objects.filter(store=self.main, product=self.product).update(quantity=8)
        self.assertEqual(self.row()["stock"], "12개")
        Stock.objects.filter(product=self.product).update(quantity=0)
        self.assertEqual(self.row()["stock"], "품절")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_shows_on_next_request(self):
        self.assertEqual(self.row()["rating"], "4.0 (1)")
        Review.objects.create(product=self.product, rating=5)
        self.assertEqual(self.row()["rating"], "4.5 (2)")
        Review.objects.filter(product=self.product).update(is_hidden=True)
        self.assertEqual(self.row()["rating"], "리뷰 없음")


class CategoryTest(ListTestCase):
    def setUp(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", cake)
        make_product("우유 식빵", bread)
        make_product("곡물 식빵", bread)
        make_product("중지 식빵", bread, is_active=False)

    # 종류를 고르면 그 종류의 상품만 보인다
    def test_r9_category_filter(self):
        self.assertEqual(names(self.rows("/products/?category=cake")), ["호두 롤"])
        self.assertEqual(names(self.rows("/products/?category=bread")), ["곡물 식빵", "우유 식빵"])
        self.assertEqual(self.client.get("/products/?category=none").status_code, 404)

    # 목록에 상품의 종류 이름과 보이는 상품 수 「N개」가 나온다
    def test_r10_category_names_and_row_count(self):
        self.assertEqual(self.column("category"), {"호두 롤": "케이크", "곡물 식빵": "식빵", "우유 식빵": "식빵"})
        for url, count in [("/products/", 3), ("/products/?category=bread", 2)]:
            with self.subTest(url=url):
                self.assertContains(
                    self.client.get(url), f'<span class="muted" id="row-count">{count}개</span>', html=True
                )


class MemberPriceColumnTest(ListTestCase):
    # 골드 등급이면 목록에 회원가(10원 미만 버림)가 보이고, 일반 등급이면 칸이 없다
    def test_r11_member_price_column(self):
        cake = make_category("케이크", "cake")
        for name, price in [("가", 4350), ("나", 4400), ("다", 2990), ("라", 5000)]:
            make_product(name, cake, price=price)
        self.assertTrue(all("member_price" not in row for row in self.rows()))
        set_tier(self.client, "gold")
        self.assertEqual(self.column("member_price"), {"가": "3,910원", "나": "3,960원", "다": "2,690원", "라": "4,500원"})
        self.assertEqual(self.column("price"), {"가": "4,350원", "나": "4,400원", "다": "2,990원", "라": "5,000원"})
