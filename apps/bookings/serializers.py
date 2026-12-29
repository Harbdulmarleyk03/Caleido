import pytz
from datetime import timedelta
from django.utils import timezone as dj_tz
from apps.events.models import AvailabilityRule, DateOverride
from apps.bookings.models import Booking, Invitee, BookingAudit, BookingAnswer
from rest_framework import serializers
from django.utils import timezone


class InviteeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invitee
        fields = ["booking", "name", "email", "timezone", "locale", "notes"]


class BookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = ["id", "status", "start_time", "end_time", "event_type"]


def validate_booking_window(event_type, start_time, end_time):
    now = dj_tz.now()

    if start_time < now + timedelta(hours=event_type.min_notice_hours):
        raise serializers.ValidationError(
            "This time is inside the minimum notice period."
        )
    if start_time > now + timedelta(days=event_type.max_future_days):
        raise serializers.ValidationError(
            "This time is beyond the allowed booking window."
        )

    owner_tz = pytz.timezone(event_type.owner.timezone)
    local_start = start_time.astimezone(owner_tz)
    local_end = end_time.astimezone(owner_tz)

    if local_start.date() != local_end.date():
        raise serializers.ValidationError(
            "A booking must end on the same day it starts."
        )

    override = DateOverride.objects.filter(
        event_type=event_type, specific_date=local_start.date()
    ).first()

    if override:
        if override.is_unavailable:
            raise serializers.ValidationError("This date is unavailable.")
        windows = [(override.custom_start, override.custom_end)]
    else:
        rules = AvailabilityRule.objects.filter(
            event_type=event_type, day_of_week=local_start.weekday()
        )
        windows = [(r.start_time, r.end_time) for r in rules]

    fits = any(
        start <= local_start.time() and local_end.time() <= end
        for start, end in windows
    )
    if not fits:
        raise serializers.ValidationError("This time is outside the available hours.")


class CreateBookingSerializer(serializers.ModelSerializer):
    invitee_name = serializers.CharField()
    invitee_email = serializers.EmailField()
    invitee_timezone = serializers.CharField()
    invitee_notes = serializers.CharField(
        required=False, allow_null=True, allow_blank=True
    )
    idempotency_key = serializers.CharField(
        required=True, allow_blank=True, allow_null=True
    )

    class Meta:
        model = Booking
        fields = [
            "event_type",
            "start_time",
            "invitee_name",
            "invitee_email",
            "invitee_timezone",
            "invitee_notes",
            "idempotency_key",
        ]

    def validate(self, data):
        start = data.get("start_time")
        event_type = data.get("event_type")
        end = start + timedelta(minutes=event_type.duration_minutes)
        data["end_time"] = end

        if start < timezone.now():
            raise serializers.ValidationError("Cannot book a slot in the past.")

        validate_booking_window(event_type, start, end)
        return data


class RescheduleBookingSerializer(serializers.Serializer):
    start_time = serializers.DateTimeField()

    def validate_start_time(self, value):
        if value < timezone.now():
            raise serializers.ValidationError(
                "Cannot reschedule to a slot in the past."
            )
        return value


class BookingAuditSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingAudit
        fields = ["booking", "action", "previous_data", "changed_at", "changed_by"]


class BookingAnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingAnswer
        fields = "__all__"
