from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.availability.models import AvailabilityException, AvailabilityRule
from apps.availability.services import get_user_available_intervals


class AvailabilityRuleTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="availability@example.com", password="password")

    def test_active_weekly_rules_may_touch_but_not_overlap(self):
        AvailabilityRule.objects.create(
            user=self.user,
            weekday=AvailabilityRule.Weekday.MONDAY,
            start_time="09:00",
            end_time="11:00",
        )
        AvailabilityRule.objects.create(
            user=self.user,
            weekday=AvailabilityRule.Weekday.MONDAY,
            start_time="11:00",
            end_time="12:00",
        )

        with self.assertRaises(ValidationError):
            AvailabilityRule.objects.create(
                user=self.user,
                weekday=AvailabilityRule.Weekday.MONDAY,
                start_time="10:30",
                end_time="12:30",
            )

    def test_rule_must_end_after_it_starts(self):
        rule = AvailabilityRule(
            user=self.user,
            weekday=AvailabilityRule.Weekday.TUESDAY,
            start_time="13:00",
            end_time="12:00",
        )

        with self.assertRaises(ValidationError):
            rule.save()

    def test_rule_time_precision_is_one_minute(self):
        rule = AvailabilityRule(
            user=self.user,
            weekday=AvailabilityRule.Weekday.TUESDAY,
            start_time="13:00:30",
            end_time="14:00",
        )

        with self.assertRaises(ValidationError):
            rule.save()


class AvailabilityExceptionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="exception@example.com", password="password")

    def test_different_exception_types_may_overlap_due_to_explicit_precedence(self):
        AvailabilityException.objects.create(
            user=self.user,
            date="2026-12-10",
            start_time="09:00",
            end_time="11:00",
            type=AvailabilityException.Type.REPLACE,
        )

        addition = AvailabilityException.objects.create(
            user=self.user,
            date="2026-12-10",
            start_time="10:00",
            end_time="12:00",
            type=AvailabilityException.Type.ADD,
        )
        block = AvailabilityException.objects.create(
            user=self.user,
            date="2026-12-10",
            start_time="10:30",
            end_time="11:00",
            type=AvailabilityException.Type.BLOCK,
        )

        self.assertEqual(addition.type, AvailabilityException.Type.ADD)
        self.assertEqual(block.type, AvailabilityException.Type.BLOCK)

    def test_same_type_exceptions_on_a_date_cannot_overlap(self):
        AvailabilityException.objects.create(
            user=self.user,
            date="2026-12-10",
            start_time="09:00",
            end_time="11:00",
            type=AvailabilityException.Type.ADD,
        )

        with self.assertRaises(ValidationError):
            AvailabilityException.objects.create(
                user=self.user,
                date="2026-12-10",
                start_time="10:00",
                end_time="12:00",
                type=AvailabilityException.Type.ADD,
            )

    def test_adjacent_exception_intervals_are_allowed(self):
        AvailabilityException.objects.create(
            user=self.user,
            date="2026-12-10",
            start_time="09:00",
            end_time="10:00",
            type=AvailabilityException.Type.ADD,
        )
        second = AvailabilityException.objects.create(
            user=self.user,
            date="2026-12-10",
            start_time="10:00",
            end_time="11:00",
            type=AvailabilityException.Type.ADD,
        )

        self.assertEqual(second.user, self.user)


class AvailabilityCalculationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="schedule@example.com", password="password")
        UserProfile.objects.create(user=self.user, timezone="Europe/Kyiv")

    def add_rule(self, weekday, start, end):
        return AvailabilityRule.objects.create(
            user=self.user,
            weekday=weekday,
            start_time=start,
            end_time=end,
        )

    def add_exception(self, day, start, end, kind, **kwargs):
        return AvailabilityException.objects.create(
            user=self.user,
            date=day,
            start_time=start,
            end_time=end,
            type=kind,
            **kwargs,
        )

    def test_weekly_rules_repeat_and_keep_multiple_intervals(self):
        self.add_rule(AvailabilityRule.Weekday.MONDAY, "09:00", "12:00")
        self.add_rule(AvailabilityRule.Weekday.MONDAY, "14:00", "17:00")

        intervals = get_user_available_intervals(self.user, date(2026, 12, 7), date(2026, 12, 14))

        monday_intervals = [item for item in intervals if item.start_at.date() == date(2026, 12, 7)]
        next_monday_intervals = [item for item in intervals if item.start_at.date() == date(2026, 12, 14)]
        self.assertEqual(len(monday_intervals), 2)
        self.assertEqual(len(next_monday_intervals), 2)
        self.assertTrue(all(item.start_at.tzinfo is not None and item.end_at.tzinfo is not None for item in intervals))
        self.assertEqual(sum(item.duration_minutes for item in monday_intervals), 360)

    def test_replace_then_add_then_block_precedence(self):
        day = date(2026, 12, 8)  # Tuesday
        self.add_rule(AvailabilityRule.Weekday.TUESDAY, "09:00", "17:00")
        self.add_exception(day, "11:00", "14:00", AvailabilityException.Type.REPLACE)
        self.add_exception(day, "14:00", "16:00", AvailabilityException.Type.ADD)
        self.add_exception(day, "12:00", "12:30", AvailabilityException.Type.BLOCK)

        intervals = get_user_available_intervals(self.user, day, day)

        self.assertEqual(
            [(item.start_at.strftime("%H:%M"), item.end_at.strftime("%H:%M")) for item in intervals],
            [("11:00", "12:00"), ("12:30", "16:00")],
        )

    def test_full_day_block_removes_weekly_availability(self):
        day = date(2026, 12, 7)
        self.add_rule(AvailabilityRule.Weekday.MONDAY, "09:00", "17:00")
        self.add_exception(
            day,
            "00:00",
            "23:59:59.999999",
            AvailabilityException.Type.BLOCK,
            is_all_day=True,
        )

        self.assertEqual(get_user_available_intervals(self.user, day, day), [])

    def test_rules_and_slots_api_are_private_and_return_python_usable_datetimes(self):
        self.add_rule(AvailabilityRule.Weekday.MONDAY, "09:00", "12:00")
        other = get_user_model().objects.create_user(email="other-schedule@example.com", password="password")
        AvailabilityRule.objects.create(
            user=other,
            weekday=AvailabilityRule.Weekday.MONDAY,
            start_time="13:00",
            end_time="15:00",
        )
        client = APIClient()
        client.force_authenticate(self.user)

        rules_response = client.get("/api/v1/availability/rules/")
        slots_response = client.get(
            "/api/v1/availability/slots/",
            {"start_date": "2026-12-07", "end_date": "2026-12-07"},
        )

        self.assertEqual(rules_response.status_code, 200)
        self.assertEqual(rules_response.data["count"], 1)
        self.assertEqual(slots_response.status_code, 200)
        self.assertEqual(slots_response.data["total_minutes"], 180)
        self.assertEqual(slots_response.data["intervals"][0]["start_at"], "2026-12-07T09:00:00+02:00")

    def test_api_rejects_overlapping_rules_and_cross_user_updates(self):
        self.add_rule(AvailabilityRule.Weekday.MONDAY, "09:00", "11:00")
        client = APIClient()
        client.force_authenticate(self.user)

        conflict = client.post(
            "/api/v1/availability/rules/",
            {"weekday": 0, "start_time": "10:00", "end_time": "12:00", "is_active": True},
            format="json",
        )
        other = get_user_model().objects.create_user(email="owner-only@example.com", password="password")
        other_rule = AvailabilityRule.objects.create(
            user=other,
            weekday=AvailabilityRule.Weekday.TUESDAY,
            start_time="09:00",
            end_time="10:00",
        )
        cross_user = client.patch(
            f"/api/v1/availability/rules/{other_rule.pk}/",
            {"end_time": "11:00"},
            format="json",
        )

        self.assertEqual(conflict.status_code, 400)
        self.assertEqual(cross_user.status_code, 404)

    def test_api_creates_full_day_exception_and_scopes_exceptions_to_owner(self):
        client = APIClient()
        client.force_authenticate(self.user)

        created = client.post(
            "/api/v1/availability/exceptions/",
            {"date": "2026-12-07", "type": "block", "is_all_day": True, "description": "Вихідний"},
            format="json",
        )
        other = get_user_model().objects.create_user(email="exception-owner@example.com", password="password")
        AvailabilityException.objects.create(
            user=other,
            date="2026-12-07",
            start_time="09:00",
            end_time="10:00",
            type=AvailabilityException.Type.ADD,
        )
        listed = client.get("/api/v1/availability/exceptions/", {"start_date": "2026-12-07", "end_date": "2026-12-07"})

        self.assertEqual(created.status_code, 201)
        self.assertTrue(created.data["is_all_day"])
        self.assertEqual(created.data["start_time"], "00:00:00")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["count"], 1)
