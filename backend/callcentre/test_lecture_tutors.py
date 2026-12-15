"""Each missed lecture names its tutor from the LMS module (lecture_details.add_lecture_tutors). The LMS is faked.

Run with ``python check_isolated_tests.py callcentre.test_lecture_tutors``.
"""
from unittest import mock

from django.db import DatabaseError
from django.test import SimpleTestCase

from . import lecture_details

MODULES = [{'title': 'Social Media', 'programme': 'marketing l4', 'tutor': 'Sara Ali'},
           {'title': 'Strategy', 'programme': 'marketing l4', 'tutor': 'Omar Badr'},
           {'title': 'Strategy', 'programme': 'project controls', 'tutor': 'Lina Hart'}]


def lms(alias, sql, params=()):
    if 'live_session_learner_attendance' in sql:
        found = [{'ref': '77', 'module': 'Strategy', 'tutor': 'Omar Badr'}, {'ref': '88', 'module': 'Agile', 'tutor': 'Kim Lee'}]
        return [row for row in found if row['ref'] in params[0]]
    return MODULES


def case(module, ref='', programme=''):
    return {'programme': programme, 'missed_lecture': {'module': module, 'ref': ref, 'tutor': ''}}


class LectureTutorTests(SimpleTestCase):
    def setUp(self):
        lecture_details._module_tutors.update(until=0.0, titles={})
        lecture_details._lecture_tutors.clear()

    def test_the_lecture_names_its_tutor_from_its_own_row_else_its_module(self):
        cases = [case('Strategy', ref='77'), case('Social Media'), case('Strategy', programme='Project Controls'),
                 case('Strategy'), case('Social Media', ref='88'), {'missed_lecture': None}]
        with mock.patch('callcentre.lecture_details.rows', side_effect=lms):
            lecture_details.add_lecture_tutors(cases)
        self.assertEqual([c['missed_lecture'] and c['missed_lecture']['tutor'] for c in cases],
                         # its own row; the only tutor of that title; the learner's programme; two tutors: none
                         # guessed; a register key whose row is another module is not trusted: the title's tutor.
                         ['Omar Badr', 'Sara Ali', 'Lina Hart', '', 'Sara Ali', None])

    def test_the_lms_is_read_once_and_an_outage_leaves_the_tutor_empty(self):
        with mock.patch('callcentre.lecture_details.rows', side_effect=lms) as read:
            lecture_details.add_lecture_tutors([case('Strategy', ref='77')])
            lecture_details.add_lecture_tutors([case('Strategy', ref='77')])
        self.assertEqual(read.call_count, 2)   # the row once, the modules once
        lecture_details._module_tutors.update(until=0.0)
        lecture_details._lecture_tutors.clear()
        cases = [case('Strategy', ref='77')]
        with mock.patch('callcentre.lecture_details.rows', side_effect=DatabaseError('down')):
            lecture_details.add_lecture_tutors(cases)
        self.assertEqual(cases[0]['missed_lecture']['tutor'], '')


class LearnerTutorTests(SimpleTestCase):
    def setUp(self):
        lecture_details._learner_tutors.clear()

    def test_a_review_names_the_learners_recent_tutors_most_recent_first(self):
        found = [{'email': 'ann@x.test', 'tutor': name} for name in ('Sara Ali', 'Omar Badr', 'Lina Hart', 'Kim Lee')]
        cases = [{'source_type': 'learner_satisfaction', 'learner_email': ' Ann@x.test '},
                 {'source_type': 'learner_satisfaction', 'learner_email': 'bob@x.test'},
                 {'source_type': 'attendance', 'learner_email': 'ann@x.test'}]
        with mock.patch('callcentre.lecture_details.rows', return_value=found) as read:
            lecture_details.add_learner_tutors(cases)
            lecture_details.add_learner_tutors([dict(cases[0])])
        self.assertEqual(read.call_count, 1)   # each learner read once in ten minutes
        self.assertEqual([c.get('tutors') for c in cases], [['Sara Ali', 'Omar Badr', 'Lina Hart'], [], None])
        with mock.patch('callcentre.lecture_details.rows', side_effect=DatabaseError('down')):
            lecture_details._learner_tutors.clear()
            fresh = [{'source_type': 'learner_satisfaction', 'learner_email': 'ann@x.test'}]
            lecture_details.add_learner_tutors(fresh)
        self.assertEqual(fresh[0]['tutors'], [])
