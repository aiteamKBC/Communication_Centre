"""Call-centre and Zoom Phone models.

These map the existing tables in the shared login database (created by the legacy
superAdminDashboard migrations). Every model is ``managed = False``: Django never
creates or alters them. Routed to ``login_db`` by ``backend.db_routers.CallCentreRouter``.
"""

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from .rules import out_of_scope


class ZoomPhoneCall(models.Model):
    source_account = models.CharField(max_length=16, db_index=True)
    zoom_account_id = models.CharField(max_length=128)
    history_id = models.CharField(max_length=255)
    call_id = models.CharField(max_length=255, blank=True)
    direction = models.CharField(max_length=16)
    caller_number = models.CharField(max_length=128, blank=True)
    caller_name = models.CharField(max_length=255, blank=True)
    caller_user_id = models.CharField(max_length=128, blank=True)
    caller_email = models.CharField(max_length=255, blank=True)
    callee_number = models.CharField(max_length=128, blank=True)
    callee_name = models.CharField(max_length=255, blank=True)
    started_at = models.DateTimeField()
    answered_at = models.DateTimeField(null=True)
    ended_at = models.DateTimeField(null=True)
    duration_seconds = models.PositiveIntegerField(null=True)
    raw_result = models.CharField(max_length=128, blank=True)
    result = models.CharField(max_length=32)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'dashboard_zoom_phone_call'
        managed = False
        constraints = [models.UniqueConstraint(
            fields=['zoom_account_id', 'history_id'], name='zoom_account_history_unique',
        )]
        indexes = [models.Index(fields=['source_account', 'started_at'], name='zoom_source_started_idx')]
        ordering = ['-started_at', '-id']


class ZoomSyncState(models.Model):
    source_account = models.CharField(max_length=16, primary_key=True)
    zoom_account_id = models.CharField(max_length=128)
    last_success_at = models.DateTimeField(null=True)
    covered_through = models.DateField(null=True)
    last_error = models.CharField(max_length=255, blank=True)
    locked_until = models.DateTimeField(null=True)
    lock_token = models.CharField(max_length=36, blank=True)
    recordings_covered_through = models.DateField(null=True)
    recordings_last_success_at = models.DateTimeField(null=True)
    recordings_error = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = 'dashboard_zoom_sync_state'
        managed = False


class ZoomPhoneRecording(models.Model):
    source_account = models.CharField(max_length=16, db_index=True)
    zoom_account_id = models.CharField(max_length=128)
    recording_id = models.CharField(max_length=255)
    call_id = models.CharField(max_length=255, blank=True, db_index=True)
    call_log_id = models.CharField(max_length=255, blank=True)
    call_element_id = models.CharField(max_length=255, blank=True)
    direction = models.CharField(max_length=16, blank=True)
    caller_number = models.CharField(max_length=128, blank=True)
    caller_name = models.CharField(max_length=255, blank=True)
    callee_number = models.CharField(max_length=128, blank=True)
    callee_name = models.CharField(max_length=255, blank=True)
    owner_id = models.CharField(max_length=128, blank=True)
    owner_name = models.CharField(max_length=255, blank=True)
    recording_type = models.CharField(max_length=32, blank=True)
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True)
    duration_seconds = models.PositiveIntegerField(null=True)
    transcript_status = models.CharField(max_length=16, default='pending')
    transcript_text = models.TextField(blank=True)
    transcript_data = models.JSONField(default=dict, blank=True)
    transcript_error = models.CharField(max_length=255, blank=True)
    transcript_checked_at = models.DateTimeField(null=True)
    transcript_next_retry_at = models.DateTimeField(null=True, db_index=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'dashboard_zoom_phone_recording'
        managed = False
        constraints = [models.UniqueConstraint(
            fields=['zoom_account_id', 'recording_id'], name='zoom_account_recording_unique',
        )]
        indexes = [models.Index(fields=['source_account', 'started_at'], name='zoom_recording_started_idx')]
        ordering = ['-started_at', '-id']


class RetainedQuerySet(models.QuerySet):
    def delete(self):
        raise ValidationError('Call Centre records are retained. Archive instead.')


class Retained(models.Model):
    objects = RetainedQuerySet.as_manager()

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        raise ValidationError('Call Centre records are retained. Archive instead.')


class Agent(Retained):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    display_name = models.CharField(max_length=120)
    zoom_email = models.EmailField()
    zoom_user_id = models.CharField(max_length=128, blank=True)
    zoom_phone_number = models.CharField(max_length=16, blank=True, validators=[
        RegexValidator(r'^\+[1-9][0-9]{6,14}$', 'Use the assigned Zoom number in E.164 format.'),
    ])
    # One of the Zoom accounts added on the Zoom Phone page (zoom_accounts); checked when it is changed (save_agent).
    zoom_account = models.CharField(max_length=16)
    daily_talk_target_minutes = models.PositiveIntegerField(default=180)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = 'callcenter_agent'
        managed = False
        constraints = [
            models.UniqueConstraint(Lower('zoom_email'), 'zoom_account', name='cc_agent_email_account'),
            models.UniqueConstraint(fields=['zoom_user_id', 'zoom_account'], condition=~models.Q(zoom_user_id=''),
                                    name='cc_agent_user_account'),
        ]

    def save(self, *args, **kwargs):
        self.zoom_email = self.zoom_email.strip().lower()
        self.zoom_user_id = self.zoom_user_id.strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.display_name


class CaseQuerySet(RetainedQuerySet):
    def open(self):
        """Cases being worked: not archived, not resolved, and not paused or before a cutoff."""
        return self.filter(archived=False).exclude(status='resolved').exclude(out_of_scope())


class CaseTicket(Retained):
    objects = CaseQuerySet.as_manager()
    CATEGORIES = [(s, s.upper() if s in ('pr', 'mcm', 'otj', 'epa') else s.replace('_', ' ').title())
                  for s in ('attendance', 'pr', 'mcm', 'pr_missed', 'mcm_missed', 'signature', 'otj', 'epa', 'reminder',
                            'satisfaction', 'learner_satisfaction', 'employer_feedback', 'manual', 'tech_support')]
    STATES = [(s, s.replace('_', ' ').title()) for s in (
        'new', 'in_progress', 'pending_learner', 'pending_verification', 'ai_suggested_close',
        'resolved', 'unreachable', 'escalated',
    )]
    source_type = models.CharField(max_length=20, choices=CATEGORIES, db_index=True)
    source_id = models.BigIntegerField(null=True, blank=True)
    reason_key = models.CharField(max_length=500, unique=True)
    learner_email = models.EmailField(db_index=True)
    learner_name = models.CharField(max_length=255)
    learner_phone = models.CharField(max_length=32, blank=True, db_index=True)
    coach = models.CharField(max_length=255, blank=True)
    organisation = models.CharField(max_length=255, blank=True)
    programme = models.CharField(max_length=255, blank=True)
    manager_name = models.CharField(max_length=255, blank=True)
    manager_email = models.EmailField(blank=True)
    source_data = models.JSONField(default=dict)
    risk = models.CharField(max_length=10, default='amber')
    overdue_since = models.DateField(null=True, blank=True)
    misses = models.PositiveIntegerField(default=0)
    booking_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=30, choices=STATES, default='new', db_index=True)
    claimed_by = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='claims')
    claimed_at = models.DateTimeField(null=True, blank=True)
    last_activity_at = models.DateTimeField(null=True, blank=True)
    last_actor = models.CharField(max_length=255, default='System')
    last_action_at = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveIntegerField(default=0)
    last_contact_at = models.DateTimeField(null=True, blank=True)
    next_followup_at = models.DateTimeField(null=True, blank=True, db_index=True)
    promised_at = models.DateTimeField(null=True, blank=True)
    evidence_after = models.DateTimeField(null=True, blank=True)
    resolution_option = models.CharField(max_length=40, blank=True)
    resolved_by = models.CharField(max_length=16, blank=True)
    resolved_agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='resolutions')
    resolved_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(db_index=True)
    sla_breached = models.BooleanField(default=False)
    escalated = models.BooleanField(default=False)
    ai_summary = models.TextField(blank=True)
    ai_confidence = models.FloatField(null=True, blank=True)
    # Missed lectures: the same session with another group of the learner's cohort, still ahead, found in the LMS
    # (alternative_sessions.py). Kept as agreed while the learner has promised to attend it.
    alternative_occurrence_id = models.CharField(max_length=128, blank=True, default='')
    alternative_session_at = models.DateTimeField(null=True, blank=True)
    alternative_group = models.CharField(max_length=255, blank=True, default='')
    archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_case'
        managed = False
        constraints = [models.UniqueConstraint(fields=['source_type', 'source_id'],
                       condition=models.Q(source_id__isnull=False), name='cc_source_ticket_unique')]
        indexes = [models.Index(fields=['status', 'due_at'], name='cc_status_due')]


class EventQuerySet(RetainedQuerySet):
    def update(self, **kwargs):
        raise ValidationError('Events are append-only.')

    def bulk_update(self, *args, **kwargs):
        raise ValidationError('Events are append-only.')


class TicketEvent(Retained):
    ticket = models.ForeignKey(CaseTicket, on_delete=models.PROTECT, related_name='events')
    kind = models.CharField(max_length=40, db_index=True)
    actor = models.CharField(max_length=255, default='System')
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT)
    call = models.ForeignKey(ZoomPhoneCall, null=True, blank=True, on_delete=models.PROTECT)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    objects = EventQuerySet.as_manager()

    class Meta:
        db_table = 'callcenter_event'
        managed = False
        ordering = ['created_at', 'id']

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError('Events are append-only.')
        super().save(*args, **kwargs)


class CallIntent(Retained):
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    tickets = models.ManyToManyField(CaseTicket, related_name='intents', db_table='callcenter_call_intent_tickets')
    learner_email = models.EmailField(db_index=True)
    number = models.CharField(max_length=32)
    created_at = models.DateTimeField(auto_now_add=True)
    matched_call = models.OneToOneField(ZoomPhoneCall, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        db_table = 'callcenter_call_intent'
        managed = False


class CallMatch(Retained):
    call = models.OneToOneField(ZoomPhoneCall, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    learner_email = models.EmailField(db_index=True)
    manual = models.BooleanField(default=False)
    # A voicemail picked up this "answered" call (voicemail_calls): 'specialist' (saved No answer) or 'transcript'.
    voicemail = models.CharField(max_length=12, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_call_match'
        managed = False


class EventsHubCall(Retained):
    """A Zoom call a specialist made from the Events hub, matched to its press of Call there (events_hub.match_dials).
    It counts towards their talk time and daily target as event calls (call_scope.event_call_list).
    See docs/callcentre-port/event_calls.sql."""
    call = models.OneToOneField(ZoomPhoneCall, on_delete=models.PROTECT, related_name='events_hub_call')
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    events_dial_id = models.UUIDField(unique=True)
    matched_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_event_call'
        managed = False


class CaseCall(Retained):
    ticket = models.ForeignKey(CaseTicket, on_delete=models.PROTECT, related_name='calls')
    match = models.ForeignKey(CallMatch, on_delete=models.PROTECT, related_name='cases')
    processed_result = models.CharField(max_length=32, blank=True)
    outcome = models.CharField(max_length=30, blank=True)
    outcome_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'callcenter_case_call'
        managed = False
        constraints = [models.UniqueConstraint(fields=['ticket', 'match'], name='cc_case_call_unique')]


class AIAnalysis(Retained):
    recording = models.ForeignKey(ZoomPhoneRecording, on_delete=models.PROTECT)
    transcript_hash = models.CharField(max_length=64)
    model = models.CharField(max_length=128)
    result = models.JSONField(default=dict)
    state = models.CharField(max_length=20, default='pending')
    error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_ai_analysis'
        managed = False
        constraints = [models.UniqueConstraint(fields=['recording', 'transcript_hash'], name='cc_ai_version_unique')]


class EmailDelivery(Retained):
    ticket = models.ForeignKey(CaseTicket, on_delete=models.PROTECT, related_name='emails')
    dedupe_key = models.CharField(max_length=200, unique=True)
    recipient = models.EmailField()
    kind = models.CharField(max_length=32)
    mode = models.CharField(max_length=10)
    status = models.CharField(max_length=20, default='pending')
    subject = models.CharField(max_length=255)
    html = models.TextField()
    text = models.TextField()
    cc = models.EmailField(blank=True)
    error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'callcenter_email'
        managed = False


class EmailQuota(models.Model):
    recipient = models.EmailField()
    day = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'callcenter_email_quota'
        managed = False
        constraints = [models.UniqueConstraint(fields=['recipient', 'day'], name='cc_email_daily_quota')]


class EmployerSatisfaction(Retained):
    ticket = models.OneToOneField(CaseTicket, on_delete=models.PROTECT, related_name='survey')
    manager_email = models.EmailField()
    organisation = models.CharField(max_length=255, blank=True)
    quarter = models.CharField(max_length=7)
    nonce = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    comment = models.TextField(blank=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'callcenter_satisfaction'
        managed = False
        constraints = [
            models.UniqueConstraint(fields=['manager_email', 'quarter'], name='cc_survey_quarter_unique'),
            models.CheckConstraint(condition=models.Q(score__isnull=True) | models.Q(score__gte=1, score__lte=5),
                                   name='cc_survey_score_range'),
        ]


class CycleState(models.Model):
    name = models.CharField(max_length=60, primary_key=True)
    locked_until = models.DateTimeField(null=True)
    token = models.CharField(max_length=36, blank=True)
    last_success_at = models.DateTimeField(null=True)
    details = models.JSONField(default=dict)

    class Meta:
        db_table = 'callcenter_cycle_state'
        managed = False


class Allocation(models.Model):
    """The engagement specialist who looks after a learner; no row (or no agent) means the shared queue."""
    learner_email = models.EmailField(max_length=254, primary_key=True)
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='allocations')
    revision = models.PositiveIntegerField(default=1)
    updated_by = models.CharField(max_length=255)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_allocation'
        managed = False


class AllocationHistory(Retained):
    learner_email = models.EmailField(db_index=True)
    previous_agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    reason = models.TextField()
    actor = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_allocation_history'
        managed = False


class Setting(models.Model):
    """A director-managed setting group (e.g. 'email'); the value overrides the .env defaults."""
    key = models.CharField(max_length=64, primary_key=True)
    value = models.JSONField()
    revision = models.PositiveIntegerField(default=1)
    updated_by = models.CharField(max_length=255)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_setting'
        managed = False


class SettingHistory(Retained):
    key = models.CharField(max_length=64)
    previous = models.JSONField(null=True)
    value = models.JSONField()
    reason = models.TextField()
    actor = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_setting_history'
        managed = False


class CoachBookingPage(models.Model):
    """The LMS coach directory page (``login.coach_directory.slug``) a director confirmed for a coach.

    ``page_slug`` '' means the director confirmed the coach has no booking page. Coaches without a row use
    the page the bundled catalogue gives their email (``booking_links``).
    """
    coach_email = models.EmailField(max_length=254, primary_key=True)
    page_slug = models.CharField(max_length=255, blank=True)
    updated_by = models.CharField(max_length=255)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_coach_booking_page'
        managed = False


class ZoomVoicemail(models.Model):
    """A voicemail left on one of the team's Zoom numbers, with Zoom's transcript. The audio stays in Zoom."""
    source_account = models.CharField(max_length=16)
    zoom_account_id = models.CharField(max_length=128)
    voicemail_id = models.CharField(max_length=255)
    call_history_id = models.CharField(max_length=255, blank=True)
    call_id = models.CharField(max_length=255, blank=True)
    caller_number = models.CharField(max_length=128, blank=True)
    caller_name = models.CharField(max_length=255, blank=True)
    callee_number = models.CharField(max_length=128, blank=True)
    callee_name = models.CharField(max_length=255, blank=True)
    owner_id = models.CharField(max_length=128, blank=True)
    owner_name = models.CharField(max_length=255, blank=True)
    received_at = models.DateTimeField()
    duration_seconds = models.PositiveIntegerField(null=True)
    zoom_status = models.CharField(max_length=16, blank=True)
    transcript_status = models.CharField(max_length=16, default='pending')
    transcript_text = models.TextField(blank=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_voicemail'
        managed = False
        constraints = [models.UniqueConstraint(fields=['zoom_account_id', 'voicemail_id'], name='callcenter_voicemail_unique')]
        ordering = ['-received_at', '-id']


class Inbound(Retained):
    """A missed call or voicemail to follow up: a learner's (or line manager's) call-back, or an enquiry from a number
    we do not know. Done when someone calls the number back, the caller gets through, or it is marked done."""
    CALLBACK, ENQUIRY = 'callback', 'enquiry'
    call = models.OneToOneField(ZoomPhoneCall, null=True, blank=True, on_delete=models.PROTECT, related_name='inbound')
    voicemail = models.OneToOneField(ZoomVoicemail, null=True, blank=True, on_delete=models.PROTECT, related_name='inbound')
    kind = models.CharField(max_length=12)
    caller_number = models.CharField(max_length=32)
    caller_name = models.CharField(max_length=255, blank=True)
    caller_email = models.CharField(max_length=254, blank=True)
    caller_role = models.CharField(max_length=20, blank=True)
    line = models.CharField(max_length=32, blank=True)
    received_at = models.DateTimeField()
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    assigned_agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    status = models.CharField(max_length=12, default='open')
    done_how = models.CharField(max_length=20, blank=True)
    done_by = models.CharField(max_length=255, blank=True)
    done_at = models.DateTimeField(null=True, blank=True)
    done_call = models.ForeignKey(ZoomPhoneCall, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_inbound'
        managed = False
        ordering = ['-received_at', '-id']


class ReviewMeeting(Retained):
    """A progress review or monthly coaching meeting in a coach's Outlook calendar, kept in step with Outlook by the
    cycle (review_meetings.py). The next day's PR/MCM reminders come from these, and every change is kept in
    ReviewMeetingEvent: found, moved, the learner's reply, confirmed on a call, cancelled (in Outlook or from here)."""
    SCHEDULED, CANCELLED = 'scheduled', 'cancelled'
    ical_uid = models.CharField(max_length=255, unique=True)
    review_type = models.CharField(max_length=8)
    subject = models.CharField(max_length=500, blank=True)
    organizer_email = models.CharField(max_length=254, blank=True)
    coach_email = models.CharField(max_length=254, blank=True)
    # The copy of the meeting read last (the organiser's when their calendar can be read), to look it up and cancel it.
    event_mailbox = models.CharField(max_length=254, blank=True)
    event_id = models.CharField(max_length=512, blank=True)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField(null=True, blank=True)
    learner_email = models.CharField(max_length=254, blank=True)
    learner_name = models.CharField(max_length=255, blank=True)
    matched_by = models.CharField(max_length=12, blank=True)
    learner_response = models.CharField(max_length=24, blank=True)
    learner_response_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, default=SCHEDULED)
    cancelled_how = models.CharField(max_length=20, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.CharField(max_length=255, blank=True)
    cancel_reason = models.TextField(blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.CharField(max_length=255, blank=True)
    first_seen_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_review_meeting'
        managed = False
        ordering = ['start_at', 'id']


class ReviewMeetingEvent(Retained):
    """One change to a review meeting, never edited: the audit trail."""
    meeting = models.ForeignKey(ReviewMeeting, on_delete=models.PROTECT, related_name='events')
    at = models.DateTimeField(auto_now_add=True)
    kind = models.CharField(max_length=32)
    detail = models.JSONField(default=dict, blank=True)
    actor = models.CharField(max_length=255, blank=True)
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'callcenter_review_meeting_event'
        managed = False
        ordering = ['at', 'id']


class ReviewOutcome(Retained):
    """What happened at a past review meeting: the Teams check the cycle reads from Microsoft Graph
    (review_outcomes.py) and a reviewer's decision on it, for the managers' Review outcomes page."""
    HELD, SHORT, ABSENT, NOBODY, NOT_TEAMS, ERROR = 'held', 'short', 'learner_absent', 'nobody_joined', 'not_teams', 'error'
    meeting = models.OneToOneField(ReviewMeeting, on_delete=models.PROTECT, related_name='outcome')
    teams_result = models.CharField(max_length=20, blank=True)
    learner_seconds = models.IntegerField(default=0)
    recorded_seconds = models.IntegerField(null=True, blank=True)
    guest_joined = models.BooleanField(default=False)
    coach_joined = models.BooleanField(null=True, blank=True)
    detail = models.TextField(blank=True)
    checks = models.IntegerField(default=0)
    checked_at = models.DateTimeField(null=True, blank=True)
    decision = models.CharField(max_length=20, blank=True)
    note = models.TextField(blank=True)
    reviewed_by = models.CharField(max_length=255, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_review_outcome'
        managed = False


class Absence(Retained):
    """A specialist marked away by a director, until marked back in. ``line_cover`` sees the missed calls to their
    number that no task covers (enquiries, unknown numbers, learners not in any task)."""
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name='absences')
    line_cover = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    started_at = models.DateTimeField(auto_now_add=True)
    started_by = models.CharField(max_length=255)
    ended_at = models.DateTimeField(null=True, blank=True)
    ended_by = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = 'callcenter_absence'
        managed = False


class DelegatedTask(Retained):
    """One list of one desk handed to another specialist until a director recalls it (``delegation``): the whole list
    (``catch_new``: it keeps taking the list's new cases), chosen learners on it, or both (a part of a split list that
    also takes the new ones). ``after_topic`` places it in the receiver's Today order."""
    AGENT, SHARED, EMPLOYER = 'agent', 'shared', 'employer'
    source = models.CharField(max_length=12)
    from_agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    category = models.CharField(max_length=32)
    to_agent = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name='delegated_tasks')
    catch_new = models.BooleanField(default=False)
    after_topic = models.CharField(max_length=64, blank=True)
    # The parts of one split list, or of one Mark absent plan, share a group.
    group = models.CharField(max_length=36)
    absence = models.ForeignKey(Absence, null=True, blank=True, on_delete=models.PROTECT, related_name='tasks')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.CharField(max_length=255)
    recalled_at = models.DateTimeField(null=True, blank=True)
    recalled_by = models.CharField(max_length=255, blank=True)
    # When the receiver first opened it (until then their Today page shows it as new).
    seen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'callcenter_task'
        managed = False


class DelegatedLearner(Retained):
    """A learner chosen for a task, by contact (``delegation.member``)."""
    task = models.ForeignKey(DelegatedTask, on_delete=models.PROTECT, related_name='learners')
    contact = models.CharField(max_length=300)

    class Meta:
        db_table = 'callcenter_task_learner'
        managed = False
        unique_together = [('task', 'contact')]


class DelegationHistory(Retained):
    """Every delegation, recall, absence and return, never edited: the audit trail."""
    task = models.ForeignKey(DelegatedTask, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    absence = models.ForeignKey(Absence, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    action = models.CharField(max_length=24)
    data = models.JSONField(default=dict, blank=True)
    actor = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_task_history'
        managed = False


class DoNotCall(Retained):
    """A learner a director or their coach took off every call list (``do_not_call``): no calls, emails still allowed.
    Removing them ends the entry instead of deleting it, so the history is kept."""
    learner_email = models.EmailField()
    learner_name = models.CharField(max_length=255, blank=True)
    reason = models.CharField(max_length=20)
    note = models.TextField()
    added_by = models.CharField(max_length=255)
    added_at = models.DateTimeField(auto_now_add=True)
    # The last day the learner is not called (London); null: until someone removes the entry.
    until = models.DateField(null=True, blank=True)
    # director or coach (coach_centre.py).
    added_role = models.CharField(max_length=10, default='director')
    removed_by = models.CharField(max_length=255, blank=True)
    removed_at = models.DateTimeField(null=True, blank=True)
    removed_note = models.TextField(blank=True)

    class Meta:
        db_table = 'callcenter_do_not_call'
        managed = False


class PhoneNumberChange(Retained):
    """A number a director set for a learner or a line manager (``phone_numbers``), used instead of the one in the LMS
    or Aptem. Every change is a new row: the latest for a person is in force, and an empty ``phone`` puts the LMS or
    Aptem number back. Nothing is written to the LMS or Aptem."""
    role = models.CharField(max_length=10)   # learner or employer (the line manager)
    email = models.EmailField()
    name = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    # The LMS/Aptem number for this person when the change was made, for the history and the card.
    previous_phone = models.CharField(max_length=32, blank=True)
    note = models.TextField(blank=True)
    changed_by = models.CharField(max_length=255)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_phone_number_change'
        managed = False


class AttendanceEdit(Retained):
    """A correction to a learner's lecture attendance made on a missed-lecture call (``attendance_edits``). The change
    is written to the LMS's own tables; this row keeps who made it, why, what it replaced and the AI's check."""
    ticket = models.ForeignKey(CaseTicket, on_delete=models.PROTECT, related_name='attendance_edits')
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    actor = models.CharField(max_length=255)
    actor_email = models.EmailField()
    learner_email = models.EmailField()
    learner_name = models.CharField(max_length=255, blank=True)
    record_ref = models.CharField(max_length=160)
    session_date = models.DateField(null=True, blank=True)
    module = models.CharField(max_length=255, blank=True)
    lecture = models.CharField(max_length=255, blank=True)
    action = models.CharField(max_length=10)
    reason = models.CharField(max_length=20)
    note = models.TextField(blank=True)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    state = models.CharField(max_length=10, default='applying')
    error = models.TextField(blank=True)
    intent_id = models.BigIntegerField(null=True, blank=True)
    ai_state = models.CharField(max_length=16, default='pending')
    ai_evidence = models.TextField(blank=True)
    ai_checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    undone_by = models.CharField(max_length=255, blank=True)
    undone_at = models.DateTimeField(null=True, blank=True)
    undone_note = models.TextField(blank=True)

    class Meta:
        db_table = 'callcenter_attendance_edit'
        managed = False


class AuthorisedAbsence(Retained):
    """A coming lecture a learner told their coach they will miss, with the reason (``authorised_absence``). When the
    register then shows them absent, the missed-lecture case closes as soon as it is made (``ticket``)."""
    learner_email = models.EmailField()
    learner_name = models.CharField(max_length=255, blank=True)
    coach_email = models.EmailField()
    # occurrence:<curriculum.live_session_occurrences.id> or series:<curriculum.live_sessions.id> (a one-off session).
    session_ref = models.CharField(max_length=80)
    occurrence_id = models.CharField(max_length=64, blank=True)
    session_date = models.DateField()
    starts_at = models.DateTimeField()
    module = models.CharField(max_length=255, blank=True)
    module_id = models.CharField(max_length=64, blank=True)
    reason = models.CharField(max_length=20)
    note = models.TextField(blank=True)
    added_by = models.CharField(max_length=255)
    added_role = models.CharField(max_length=10)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_by = models.CharField(max_length=255, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_note = models.TextField(blank=True)
    ticket = models.ForeignKey(CaseTicket, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    applied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'callcenter_authorised_absence'
        managed = False


class CoachLog(Retained):
    """What was done on a coach's desk (coach_centre.py), by the coach or by a director: append-only."""
    coach_email = models.EmailField()
    actor = models.CharField(max_length=255)
    actor_role = models.CharField(max_length=10)
    action = models.CharField(max_length=30)
    learner_email = models.EmailField(blank=True)
    learner_name = models.CharField(max_length=255, blank=True)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    objects = EventQuerySet.as_manager()

    class Meta:
        db_table = 'callcenter_coach_log'
        managed = False

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError('The coach log is append-only.')
        super().save(*args, **kwargs)


class CoachEvidence(Retained):
    """A file attached to an action on a coach's desk (coach_evidence.py), named in its coach log entry: append-only.
    The file itself is in Azure Blob Storage (azure_blob.py): ``blob_name`` in ``container`` of ``storage_account``."""
    coach_email = models.EmailField()
    learner_email = models.EmailField(blank=True)
    uploaded_by = models.CharField(max_length=255)
    uploaded_role = models.CharField(max_length=10)
    file_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=120)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    storage_account = models.CharField(max_length=24)
    container = models.CharField(max_length=63)
    blob_name = models.CharField(max_length=1024)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_coach_evidence'
        managed = False

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError('Coach evidence is append-only.')
        super().save(*args, **kwargs)


class SatisfactionAI(Retained):
    """The AI's reading of one completed learner satisfaction review (satisfaction_insights.py).
    See docs/callcentre-port/satisfaction_insights.sql."""
    event = models.OneToOneField(TicketEvent, on_delete=models.PROTECT, related_name='satisfaction_ai')
    model = models.CharField(max_length=128)
    state = models.CharField(max_length=12)
    result = models.JSONField(default=dict)
    error = models.CharField(max_length=200, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_satisfaction_ai'
        managed = False


class SatisfactionCallAI(Retained):
    """The AI's reading of the call a learner satisfaction review was given on, next to the typed feedback
    (satisfaction_calls.py): what the learner said that the form leaves out, per coach. See
    docs/callcentre-port/satisfaction_call_ai.sql."""
    event = models.OneToOneField(TicketEvent, on_delete=models.PROTECT, related_name='satisfaction_call_ai')
    input_hash = models.CharField(max_length=64)
    recording_ids = models.JSONField(default=list)
    model = models.CharField(max_length=128)
    state = models.CharField(max_length=12)
    result = models.JSONField(default=dict)
    error = models.CharField(max_length=200, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_satisfaction_call_ai'
        managed = False


class SatisfactionInsight(Retained):
    """One AI analysis of all completed learner satisfaction reviews; every run is kept."""
    model = models.CharField(max_length=128)
    state = models.CharField(max_length=12)
    review_count = models.IntegerField()
    last_event_id = models.BigIntegerField(null=True)
    fingerprint = models.CharField(max_length=64)
    result = models.JSONField(default=dict)
    error = models.CharField(max_length=200, blank=True, default='')
    requested_by = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_satisfaction_insight'
        managed = False


class ZoomCallEvent(models.Model):
    """What Zoom's webhook said about one person a call rang (call_history.remember): rejected (declined) or missed.
    Zoom's call history has no "rejected" of its own; this is how the history tells a declined call from a missed one.
    See docs/callcentre-port/call_history.sql."""
    source_account = models.CharField(max_length=16)
    call_id = models.CharField(max_length=255)
    event = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_zoom_call_event'
        managed = False
        constraints = [models.UniqueConstraint(fields=['source_account', 'call_id', 'event'], name='cc_zoom_call_event_unique')]


class VoicemailAI(Retained):
    """The AI's reading of one voicemail's transcript (call_history.analyse_voicemails)."""
    voicemail = models.ForeignKey(ZoomVoicemail, on_delete=models.PROTECT, related_name='analyses')
    transcript_hash = models.CharField(max_length=64)
    model = models.CharField(max_length=128)
    state = models.CharField(max_length=12)
    result = models.JSONField(default=dict)
    error = models.CharField(max_length=200, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_voicemail_ai'
        managed = False
        constraints = [models.UniqueConstraint(fields=['voicemail', 'transcript_hash'], name='cc_voicemail_ai_unique')]


class RequestForm(models.Model):
    """The questions the AI answers from each call of one list of extra calls, drawn from the list's purpose
    (request_analysis.py). Made again when the purpose changes. See docs/callcentre-port/request_analysis.sql."""
    request_key = models.CharField(max_length=36, primary_key=True)
    purpose_hash = models.CharField(max_length=64)
    model = models.CharField(max_length=128)
    state = models.CharField(max_length=12)
    questions = models.JSONField(default=list)
    error = models.CharField(max_length=200, blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_request_form'
        managed = False


class RequestReading(models.Model):
    """The AI's form, filled in from one learner's answered calls of a list of extra calls: one per case, read again
    when a new transcript arrives or the questions change."""
    ticket = models.OneToOneField(CaseTicket, on_delete=models.PROTECT, related_name='request_reading')
    request_key = models.CharField(max_length=36, db_index=True)
    input_hash = models.CharField(max_length=64)
    recording_ids = models.JSONField(default=list)
    model = models.CharField(max_length=128)
    state = models.CharField(max_length=12)
    result = models.JSONField(default=dict)
    error = models.CharField(max_length=200, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'callcenter_request_reading'
        managed = False


class RequestInsight(Retained):
    """One AI analysis of all the readings of a list of extra calls; every run is kept, the page shows the latest."""
    request_key = models.CharField(max_length=36, db_index=True)
    model = models.CharField(max_length=128)
    state = models.CharField(max_length=12)
    reading_count = models.IntegerField()
    fingerprint = models.CharField(max_length=64)
    result = models.JSONField(default=dict)
    error = models.CharField(max_length=200, blank=True, default='')
    requested_by = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'callcenter_request_insight'
        managed = False
