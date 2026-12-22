# 문제 2 코드 리뷰 (`review-diff`)

**결론: 필수 수정은 없습니다.** 승인한 앱 파일 5개만 바뀌었고, 검사는 모두 통과했으며, 개선 요청서 2의 완료 조건 두 가지를 채웠습니다.

## 확인한 결과

| 확인 | 결과 | 근거 (파일:줄 또는 명령 출력) |
|---|---|---|
| 약속한 범위 | 통과 | `git status`의 변경은 수정 파일 5개(`catalog/pricing.py`는 새 파일), `notes/FEATURE_MAP.md`, 기존에 있던 `notes/review-2.md`뿐입니다. `git diff baseline-2`에서 `harness`, 두 앱의 `tests`, `docs`, `bakery`는 바뀐 것이 없습니다. `.claude/settings.local.json`에 앱 코드 수정 허용은 남아 있지 않습니다. |
| 기능 유지 | 통과 | P1~P9가 모두 통과했고, 테스트가 없는 영향 기능은 0개입니다. 테스트는 바뀐 코드를 실제로 거칩니다. 일반 등급 분기는 P1(4,355원 · 2,995원), 버림은 P2, 장바구니와 주문은 P3 · P9, 배너와 context processor는 P4 · P7, 목록 필터는 P2 · P6이 실행합니다. `manage.py test catalog`는 32개 모두 통과했습니다. |
| 완료 조건 1: 모든 화면이 P1~P4대로 | 통과 | `catalog/shop_views.py:17`, `:63`, `:82`와 `catalog/templatetags/member.py:13`이 모두 `pricing.member_price`를 씁니다. 장바구니 단가는 3,920원에서 3,910원이 됐고 C1이 통과합니다. |
| 완료 조건 2: 설정 한 곳만 바꾸면 다섯 화면이 따라감 | 통과 | 설정 반영 화면이 2/5에서 5/5가 됐고 G1이 통과합니다. 설정 참조는 `catalog/pricing.py:8` 한 곳입니다. 배너는 `templates/partials/header_extra.html:11`이 `member_discount_rate`를 씁니다. |
| 제약 1 · 2 | 통과 | G2가 통과합니다(하드코딩 0곳). 끝자리 처리도 뷰와 템플릿에서 빠지고 `catalog/pricing.py`에만 있습니다. |
| 제약 3 | 통과 | `bakery/settings.py:69`는 `{"basic": 0, "gold": 10}` 그대로입니다. |
| 제약 4: 표시 형식과 화면 구성 | 통과 | 템플릿 변경은 배너의 숫자 한 곳뿐이고 `won` 필터는 그대로입니다. |
| 테스트 값에 맞춘 분기 · 상수 | 없음 | `catalog/pricing.py`에는 설정값과 업무 규칙의 일반식만 있습니다. |

검사 출력의 요약 줄(`check.py 2 --label after`):

```
[영향 범위] 바꿀 코드 10곳 → 영향을 받는 기능 12개 · 그중 테스트가 없는 기능 0개
[회귀 테스트] 9개 중 9개 통과
[재현 테스트] 3개 중 3개 통과
[그 밖의 테스트] test_2_ids.py — 3개 중 3개 통과
[범위] 통과 — baseline-2 뒤 수정 파일 5개 중 5개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로
```

| 지표 | 전 | 후 |
|---|---|---|
| 장바구니 단가 | 3,920 | 3,910 |
| 상세 회원가 | 3,910 | 3,910 |
| 설정 반영 화면 | 2 | 5 |
| 설정 참조 | 2 | 1 |
| 하드코딩 | 3 | 0 |
| 15%로 바꿀 곳 | 4 | 1 |

## 지적

| 구분 | 파일:줄 | 문제 | 고칠 방법 |
|---|---|---|---|
| 참고 | `catalog/pricing.py:14-15` | 골드 할인율을 0%로 설정하면 정가 4,355원이 버림 없이 4,355원으로 나옵니다. P2를 글자 그대로 적용하면 4,350원입니다. 지금 설정(10%)과 예정된 15%에는 영향이 없고, 추천안에도 "할인율 0이면 정가 그대로"라고 적혀 있습니다. | 골드 0%를 운영할 가능성이 있으면, 버림을 건너뛰는 조건을 할인율 대신 일반 등급 여부로 할지 운영팀에 확인합니다. |

## 확인하지 않은 것과 부수 효과

- 리뷰에서는 `check.py all`과 뮤테이션을 돌리지 않았고, 브라우저 화면도 직접 열어 보지 않았습니다.
- 검사 명령이 측정 기록 `harness/results/2/measure-after.json`을 다시 썼습니다.

---

## 두 번째 리뷰 (`code-review`, `baseline-2`..`fixed-2`)

**결론: 문제 2 수정(`f99a62d`)은 Standards · Spec 두 축 모두 필수 수정이 없습니다. 참고 4건.**

담당 서브에이전트가 `code-review` 스킬의 두 축을 직접 차례로 리뷰했습니다. 첫 번째 리뷰(위 내용)는 읽지 않았습니다.

### Standards 축 (CLAUDE.md)

- 수정 파일 범위: 바뀐 앱 파일은 `harness/CONTRACT-2.md:322`의 「수정 파일」 5개와 같습니다. 그 밖에는 `notes/FEATURE_MAP.md`와 `notes/review-2.md`만 바뀌었습니다(`git diff --stat baseline-2 fixed-2`). `docs/`, `harness/`, 테스트, seed, `bakery/`는 그대로입니다.
- 일반 코드: 테스트 값에 맞춘 분기나 상수가 없습니다(`catalog/pricing.py:11-17`).
- 매핑 유지: `catalog/pricing.py`를 「공용」으로 올린 것은 `catalog/context_processors.py:13`이 모든 화면에서 호출하므로 맞습니다.
- 코드 스멜: 계산 4곳을 한 곳으로 모아 중복이 줄었고, 새로 생긴 뚜렷한 문제는 없습니다.

### Spec 축 (`request-2` · `rules-2` · `CONTRACT-2`)

- P1: 할인율이 0이면 정가를 그대로 씁니다(`catalog/pricing.py:14-15`).
- P2: 상세(`catalog/shop_views.py:17`), 장바구니(`:63`), 주문(`:82`), 목록 필터(`catalog/templatetags/member.py:13`)가 같은 함수를 씁니다. 버림은 `catalog/pricing.py:16-17`입니다.
- P3: 줄 금액과 합계 로직은 그대로이고, 주문 완료는 저장된 금액을 보여 줍니다.
- P4 · 완료 조건: 배너가 `{{ member_discount_rate }}`를 씁니다(`templates/partials/header_extra.html:11`). 15%로 덮어쓰는 G1 테스트가 통과합니다.
- 제약 1 · 2: 설정은 `catalog/pricing.py:8`에서만 읽고, 화면 코드에 `0.9`, `10%`, 버림 처리가 남아 있지 않습니다(`git grep`).
- 제약 3 · 4: `bakery/settings.py:69`의 10, 금액 형식, 화면 구성은 그대로입니다.
- 범위 초과: 없습니다.
- 테스트: `manage.py test catalog.tests.test_2_features catalog.tests.test_2_problem`은 `Ran 15 tests ... OK`, `manage.py test`는 `Ran 49 tests ... OK`입니다(현재 HEAD에서 실행. `fixed-2..HEAD`에서 `catalog`, `templates`, `bakery`, `harness`는 바뀌지 않았습니다).

### 지적

필수 수정은 **없음**입니다.

| 구분 | 축 | 파일:줄 | 문제 | 고칠 방법 |
|---|---|---|---|---|
| 참고 | Standards | `notes/FEATURE_MAP.md`의 F-PRICING-002 · 006 · 007 · 008 · 010 행 | `catalog/templatetags/member.py:member_price`라고 적혀 있지만, 그 함수는 없어졌고 지금은 필터 등록 한 줄(`member.py:13`)입니다 | 필터 등록임을 알 수 있게 표기를 고칩니다 |
| 참고 | Standards | `catalog/shop_views.py:18`, `catalog/context_processors.py:14` | `show_member_price = tier != "basic"`가 두 곳에 있습니다(이번 수정 전부터 있던 중복) | 뷰 쪽 줄을 빼는 것을 검토합니다 |
| 참고 | Spec | `catalog/pricing.py:14-15` | 골드 할인율이 0이면 10원 미만 버림 없이 정가가 나오고, 배너는 「0% 할인」이 됩니다. 명세에 정해지지 않은 경계입니다 | 지금은 조치하지 않아도 됩니다 |
| 참고 | Standards | `catalog/context_processors.py:13` | 설정에 없는 등급이 세션에 있으면 모든 화면에서 KeyError가 납니다. `set_tier`가 basic/gold만 저장하므로(`catalog/shop_views.py:30-31`) 지금은 생기지 않습니다 | 등급을 늘릴 때 설정도 함께 추가합니다 |

### 확인하지 않은 것

- `check.py`는 실행하지 않아 `[범위]` 줄이 없고, 범위는 git으로 확인했습니다.
- `fixed-2`를 checkout해서 테스트하지는 않았습니다.
- `mutate.py`는 실행하지 않았습니다.
- 브라우저 화면은 직접 보지 않았습니다.
