# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

코드는 고치지 않았다. 근거: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」과 아래의 코드.

## 1. 요청이 지나는 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `bakery/urls.py:4` → `catalog/urls.py:9` | `/products/` → `views.product_list` |
| 뷰 | `catalog/views.py:27-40` | 판매 중 상품 쿼리셋을 만들고(29행) 종류를 거른다(31-34행). 연결된 데이터(종류 · 재료 · 재고 · 리뷰)는 미리 가져오지 않는다 |
| 공통 컨텍스트 | `catalog/context_processors.py:6-13` | 회원 등급 · 장바구니. 세션이 서명 쿠키(`bakery/settings.py:31`)라 DB 쿼리가 없다 |
| 템플릿 | `templates/catalog/product_list.html:17-28` | 상품 한 줄마다 종류 · 재료 · 재고 · 별점을 읽는다 |
| 모델 | `catalog/models.py:51-72` | 세 속성이 부를 때마다 새 쿼리를 보낸다 |

## 2. 원인

상품 한 줄을 그릴 때마다 쿼리가 5번 나간다(N+1).

| 읽는 곳 (템플릿 행) | 실행되는 코드 | 상품 1개당 쿼리 |
|---|---|---|
| 20행 `product.category.name` | 외래 키를 처음 읽을 때 조회 | 1 |
| 23행 `product.ingredient_names` | `models.py:54` `ingredients.order_by("name")` | 1 |
| 24행 `product.stock_total` | `models.py:62` `stocks.filter(...).aggregate(...)` | 1 |
| 27행 `product.rating_summary` (class 판단) | `models.py:68` `reviews.filter(...).aggregate(...)` | 1 |
| 27행 `product.rating_summary` (화면 글자) | 같은 속성을 한 번 더 부른다 | 1 |

행과 무관한 쿼리: 상품 목록 1번(5 · 17행, 결과를 다시 쓴다) + 종류 필터 1번(`views.py:11`) + 종류를 골랐을 때 `get_object_or_404` 1번(`views.py:33`).

### 계산과 측정 비교

| 화면 | 상품 수 | 계산 | 측정 | 같나 |
|---|---|---|---|---|
| 케이크 | 20 | 5×20 + 3 = 103 | 103 | 같다 |
| 식빵·하드빵 | 120 | 5×120 + 3 = 603 | 603 | 같다 |
| 전체 | 600 | 5×600 + 2 = 3,002 | 3,002 | 같다 |

## 3. 고치는 방법 두 가지

두 방법 모두 `views.py`만 바꿔서는 안 된다. 모델 속성이 `.order_by` · `.filter` · `.aggregate`를 새로 불러, 뷰에서 미리 가져온 결과를 쓰지 않기 때문이다.

| | 방법 A: 미리 가져와 파이썬에서 계산 (추천) | 방법 B: DB에서 집계해 상품에 붙이기 |
|---|---|---|
| 뷰 | `select_related("category")` + `Prefetch` 3개(정렬한 재료, 영업 매장 재고, 숨김 아닌 리뷰를 각각 `to_attr`로) | `select_related("category")` + 재고 합 · 별점 합 · 리뷰 수를 `Subquery`로 `annotate` + 재료 `Prefetch` |
| 모델 | 속성이 미리 가져온 목록이 있으면 쓰고, 없으면 지금처럼 조회한다 | 속성이 붙은 값이 있으면 쓰고, 없으면 조회한다(R5 반올림은 파이썬에 남긴다) |
| 바꾸는 파일 | 2개: `views.py` · `models.py` | 2개(템플릿이 새 이름을 직접 읽게 하면 3개) |
| 목록 쿼리 수(계산) | 5번(종류 선택 시 6번) | 3번(종류 선택 시 4번) |
| 장점 | 지금 계산 규칙을 거의 그대로 둔다 | 리뷰 · 재고 행을 파이썬으로 가져오지 않는다 |
| 단점 | 판매 중 상품의 리뷰 · 재고를 모두 메모리로 가져온다 | 서브쿼리가 복잡하고, 조인 합산으로 값이 부풀 수 있어 주의가 필요하다 |

**추천: A.** 파일 수가 가장 적은 편(2개)이고 템플릿을 바꾸지 않으며, R3~R5 계산이 지금 코드 모양 그대로라 값이 달라질 위험이 작다. 쿼리 수가 상품 수와 무관해져 G1(8개 이하)을 만족한다. 시간이 얼마나 줄지는 고친 뒤 측정해야 안다.

제약 확인: 페이지를 나누지 않는다(제약 1). 미리 가져온 결과는 요청 하나 안에서만 쓰고 저장하지 않는다(제약 2 · R7).

### 방법 A에서 주의할 점

- 「미리 가져온 것이 없음」(`None`)과 「가져왔는데 0건」(`[]`)을 구분한다. 섞으면 리뷰 · 재고가 없는 상품에서 다시 쿼리가 나간다.
- 리뷰에는 `is_hidden=False`, 재고에는 `store__is_open=True` 조건을 `Prefetch`에도 똑같이 건다(R4 · R5).
- 상품 상세는 미리 가져오지 않으므로 속성의 조회 경로가 남아 있어야 한다.
- `rating_summary`는 템플릿에서 두 번 불리지만, 미리 가져온 목록으로 계산하면 쿼리가 늘지 않는다.

## 4. 범위

- 수정 파일: `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/context_processors.py` · `catalog/templatetags/member.py` · `reservations/` 전체 · seed · `bakery/diagnostics.py` · `harness/`
- 함께 영향받는 화면: 상품 상세 `/products/<slug>/` — `product_detail.html:21`이 `rating_summary`를 쓴다
- 영향 없음: 홈(`category_nav`는 바꾸지 않는다), 장바구니 · 주문(세 속성을 쓰지 않는다), 픽업 예약(검색 결과 없음)

## 5. 영향을 받는 기능 (지킬 기능 후보)

| 기능 | 번호 | 바꿀 코드 |
|---|---|---|
| 판매 중인 상품만 목록에 보인다 | R1 | 목록 쿼리셋 |
| 종류 순서, 같은 종류 안에서는 상품명 가나다순 | R2 | 목록 쿼리셋 |
| 종류를 고르면 그 종류만 보인다 | 새 기능 | 목록 쿼리셋 |
| 목록의 종류 이름 · 상품 수 「N개」 | 새 기능 | 목록 쿼리셋 |
| 목록의 골드 회원가 칸(값은 바꾸지 않는다) | 새 기능 | 목록 쿼리셋 |
| 주요 재료 가나다순 3개 + 「외 N개」 | R3 | `ingredient_names` |
| 영업 매장 재고 합, 0이면 「품절」 | R4 | `stock_total` |
| 목록의 평균 별점(리뷰 수), 「리뷰 없음」 | R5 | `rating_summary` |
| 상품 상세의 평균 별점(리뷰 수) | 새 기능 | `rating_summary` |
| 상품명을 누르면 상세로 간다 | R6 | 목록 쿼리셋 |
| 재고 · 리뷰 변경이 다음 요청에 바로 보인다 | R7 | 뷰 · 속성 전체 |
