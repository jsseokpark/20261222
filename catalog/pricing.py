"""회원가 계산(업무 규칙 P2 · P4). 할인율 설정과 끝자리 처리는 이 파일에서만 다룬다."""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%)."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """정가에 회원 할인을 적용한 단가(원). 할인이 없는 등급은 정가 그대로다(P1)."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림
