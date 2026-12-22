"""상품 목록 표의 회원가 칸에 쓰는 템플릿 필터.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
"""

from django import template

from catalog import pricing

register = template.Library()

register.filter("member_price", pricing.member_price)
