"""문제 3 재현 테스트: 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다. 정답은 업무 규칙(docs/rules-3.md RP1 · RP6)으로 정했다.

지금 = 2026-12-01(화) 14:00. 매장은 본점(08:00~20:00, 월요일 휴무).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
NOTHING = {"reservations": 0, "notifications": 0}
ONE = {"reservations": 1, "notifications": 1}


class PickupProblemCase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.campagne = make_product("호두 깜빠뉴", make_category("식빵", "bread"), slug="walnut-campagne")


class ClosedWeekdayTest(PickupProblemCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_monday_is_rejected(self):
        for date, expected, saved in [("2026-12-07", MSG_CLOSED, NOTHING)]:  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(date=date):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", 2, date, "11:00")
                # Then
                self.assertEqual(result["message"], expected)
                self.assertEqual(saved_counts(), saved)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_sunday_is_accepted(self):
        for date, saved in [("2026-12-06", ONE)]:  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(date=date):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", 2, date, "11:00")
                # Then
                self.assertTrue(result["ok"], result["message"])
                self.assertEqual(saved_counts(), saved)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-003
    def test_c1_each_store_uses_its_own_closed_weekday(self):
        # Given (모든 행 공통)
        branch = make_pickup_store("판교점", closed_weekday=1)  # 화요일 휴무
        for date, expected, saved in [  # 정답 데이터셋 한 줄 = 한 행
            ("2026-12-08", "선택한 날(화요일)은 판교점 휴무일입니다.", NOTHING),
            ("2026-12-07", DONE, ONE),
        ]:
            with self.subTest(date=date):
                # Given
                Reservation.objects.all().delete()
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, branch, "walnut-campagne", 2, date, "11:00")
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-004
    def test_c1_closed_notice_comes_before_hours_and_daily_limit(self):
        # Given (모든 행 공통)
        DailyCapacity.objects.create(store=self.store, product=self.campagne, daily_limit=12)
        for name, time, quantity in [("휴무 > 영업시간", "07:00", 2), ("휴무 > 한도", "11:00", 3)]:  # 한 줄 = 한 행
            with self.subTest(name):
                # Given
                Reservation.objects.all().delete()
                Reservation.objects.create(
                    store=self.store, product=self.campagne, quantity=10,
                    pickup_at=at("2026-12-07 11:00"), created_at=at(NOW),
                )
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-07", time)
                # Then
                self.assertEqual(result["message"], MSG_CLOSED)
                self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 0})


class DailyTotalTest(PickupProblemCase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_limit_counts_every_time_of_the_day(self):
        # Given (모든 행 공통)
        DailyCapacity.objects.create(store=self.store, product=self.campagne, daily_limit=12)
        for quantity, expected, saved in [  # 정답 데이터셋 한 줄 = 한 행
            (3, "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).", {"reservations": 2, "notifications": 0}),
            (2, DONE, {"reservations": 3, "notifications": 1}),
        ]:
            with self.subTest(quantity=quantity):
                # Given
                Reservation.objects.all().delete()
                # 08:00(서울)은 UTC로 전날이라, UTC 날짜로 더하면 이 4개가 빠진다
                for when, booked in [("2026-12-02 08:00", 4), ("2026-12-02 11:00", 6)]:
                    Reservation.objects.create(
                        store=self.store, product=self.campagne, quantity=booked,
                        pickup_at=at(when), created_at=at(NOW),
                    )
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "12:00")
                # Then
                self.assertEqual(DONE if result["ok"] and expected == DONE else result["message"], expected)
                self.assertEqual(saved_counts(), saved)
