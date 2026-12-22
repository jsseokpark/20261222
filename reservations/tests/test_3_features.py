"""문제 3 회귀 테스트: 고치기 전후 모두 통과해야 한다. 정답은 업무 규칙(docs/rules-3.md)으로 정했다.

지금 = 2026-12-01(화) 14:00. 매장은 본점(08:00~20:00, 월요일 휴무).
접수를 기대하는 픽업 날짜는 화~토요일이다(휴무 요일 판단은 재현 테스트 C1이 맡는다).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Notification, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
NOTHING = {"reservations": 0, "notifications": 0}
ONE = {"reservations": 1, "notifications": 1}
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."


def msg_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupTestCase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        bread = make_category("식빵", "bread")
        self.campagne = make_product("호두 깜빠뉴", bread, slug="walnut-campagne")
        self.loaf = make_product("우유 식빵", bread, slug="milk-bread")

    # 제공 도구에 없는 Given: 이미 들어온 예약과 하루 한도
    def prior(self, when, quantity, product=None, store=None):
        Reservation.objects.create(
            store=store or self.store, product=product or self.campagne,
            quantity=quantity, pickup_at=at(when), created_at=at(NOW),
        )

    def limit(self, daily_limit=12):
        DailyCapacity.objects.create(store=self.store, product=self.campagne, daily_limit=daily_limit)


class AcceptedReservationTest(PickupTestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_saves_one_reservation_and_one_notification(self):
        for date, time, quantity in [("2026-12-02", "11:00", 2)]:  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(date=date, time=time, quantity=quantity):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)
                # Then
                self.assertEqual(saved_counts(), ONE)
                saved = Reservation.objects.get()
                self.assertEqual(result["message"], f"예약 완료: 확인 번호 P{saved.id:05d}")
                self.assertEqual(
                    (saved.store, saved.product, saved.quantity, saved.pickup_at),
                    (self.store, self.campagne, quantity, at(f"{date} {time}")),
                )
                self.assertEqual(Notification.objects.get().reservation, saved)


class TimeRuleTest(PickupTestCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_opening_and_last_pickup_boundaries(self):
        for time, expected, saved in [  # 정답 데이터셋 한 줄 = 한 행
            ("19:30", DONE, ONE),
            ("19:31", MSG_HOURS, NOTHING),
            ("08:00", DONE, ONE),
            ("07:59", MSG_HOURS, NOTHING),
        ]:
            with self.subTest(time=time):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", time)
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_from_now_boundary(self):
        for time, expected, saved in [  # 정답 데이터셋 한 줄 = 한 행
            ("16:00", DONE, ONE),
            ("15:59", MSG_LEAD, NOTHING),
        ]:
            with self.subTest(time=time):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-01", time)
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_today_through_seventh_day(self):
        for date, time, expected, saved in [  # 정답 데이터셋 한 줄 = 한 행
            ("2026-12-01", "17:00", DONE, ONE),
            ("2026-12-08", "11:00", DONE, ONE),
            ("2026-12-09", "11:00", MSG_DAYS, NOTHING),
            ("2026-11-30", "11:00", MSG_DAYS, NOTHING),
        ]:
            with self.subTest(date=date):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", 2, date, time)
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)


class QuantityRuleTest(PickupTestCase):
    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_boundaries(self):
        for quantity, expected, saved in [  # 정답 데이터셋 한 줄 = 한 행
            (1, DONE, ONE),
            (10, DONE, ONE),
            (0, MSG_QUANTITY, NOTHING),
            (11, MSG_QUANTITY, NOTHING),
        ]:
            with self.subTest(quantity=quantity):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)


class DailyLimitTest(PickupTestCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_fills_the_limit_exactly_and_rejects_one_more(self):
        # Given (모든 행 공통)
        self.limit(12)
        for booked, quantity, expected, saved in [  # 정답 데이터셋 한 줄 = 한 행 (booked: 화면에서 먼저 받은 수량)
            (0, 3, msg_over(2), {"reservations": 1, "notifications": 0}),
            (0, 2, DONE, {"reservations": 2, "notifications": 1}),
            (2, 1, msg_over(0), {"reservations": 2, "notifications": 1}),
        ]:
            with self.subTest(booked=booked, quantity=quantity):
                # Given
                Reservation.objects.all().delete()
                self.prior("2026-12-02 11:00", 10)
                if booked:
                    with frozen_now(NOW):
                        reserve(self.client, self.store, "walnut-campagne", booked, "2026-12-02", "11:00")
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-002
    def test_rp6_default_limit_is_twenty_without_capacity_row(self):
        for quantity, expected, saved in [  # 정답 데이터셋 한 줄 = 한 행
            (6, msg_over(5), {"reservations": 1, "notifications": 0}),
            (5, DONE, {"reservations": 2, "notifications": 1}),
        ]:
            with self.subTest(quantity=quantity):
                # Given
                Reservation.objects.all().delete()
                self.prior("2026-12-02 11:00", 15)
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-003
    def test_rp6_other_day_store_and_product_are_not_counted(self):
        # Given (모든 행 공통)
        self.limit(12)
        branch = make_pickup_store("강남점")
        for quantity, expected, saved in [(10, DONE, {"reservations": 4, "notifications": 1})]:  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(quantity=quantity):
                # Given
                Reservation.objects.all().delete()
                # 08:00(서울)은 UTC로 전날이라, UTC 날짜로 더하는 실수도 드러난다
                self.prior("2026-12-03 08:00", 10)
                self.prior("2026-12-02 12:00", 10, store=branch)
                self.prior("2026-12-02 12:00", 10, product=self.loaf)
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "12:00")
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)


class PriorityTest(PickupTestCase):
    # 휴무 안내가 영업시간 · 2시간 · 한도 안내보다 앞서는 것은 지금 코드의 휴무 판단이 틀려 재현 테스트 C1에 둔다.

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_quantity_and_date_range_come_first(self):
        for name, expected, date, time, quantity in [  # 정답 데이터셋 한 줄 = 한 행
            ("수량 > 날짜 범위 · 영업시간", MSG_QUANTITY, "2026-12-09", "07:00", 11),
            ("수량 > 휴무(월)", MSG_QUANTITY, "2026-12-07", "11:00", 11),
            ("수량 > 영업시간 · 2시간", MSG_QUANTITY, "2026-12-01", "07:00", 11),
            ("날짜 범위 > 휴무(월)", MSG_DAYS, "2026-12-14", "11:00", 2),
            ("날짜 범위 > 영업시간", MSG_DAYS, "2026-12-09", "07:00", 2),
        ]:
            with self.subTest(name):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)
                # Then
                self.assertEqual(result["message"], expected)
                self.assertEqual(saved_counts(), NOTHING)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-002
    def test_prio_hours_then_lead_time_then_daily_limit(self):
        # Given (모든 행 공통)
        self.limit(12)
        for name, expected, date, time, quantity in [  # 정답 데이터셋 한 줄 = 한 행
            ("영업시간 > 2시간", MSG_HOURS, "2026-12-01", "07:00", 2),
            ("영업시간 > 한도", MSG_HOURS, "2026-12-02", "19:45", 3),
            ("2시간 > 한도", MSG_LEAD, "2026-12-01", "15:00", 3),
        ]:
            with self.subTest(name):
                # Given
                Reservation.objects.all().delete()
                self.prior("2026-12-01 15:00", 10)
                self.prior("2026-12-02 19:45", 10)
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)
                # Then
                self.assertEqual(result["message"], expected)
                self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 0})
