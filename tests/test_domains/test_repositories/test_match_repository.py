import unittest
from unittest import mock
import os
import sqlite3
import tempfile
from pathlib import Path
from datetime import date, datetime, time

from domains.match import Match
from domains.event import Event, EventType
from data.repositories.match_repository import (
    save_match_entry,
    get_match_by_id,
    delete_match_by_id,
    get_all_matches,
    get_all_matches_by_event_id,
    get_all_matches_by_date_and_time )
from data.repositories.event_repository import save_event_entry, delete_event_by_id

class TestMatchRepository(unittest.TestCase):

    def setUp(self):
        self.file_descriptor, self.db_path = tempfile.mkstemp() # Close the raw file descriptor immediately so SQLite controls file access
        os.close(self.file_descriptor)

        schema_path = Path(__file__).parent.parent.parent.parent / "data" / "schema.sql"

        with open(schema_path, "r") as schema_file:
            schema_content = schema_file.read()

        schema_connection = sqlite3.connect(self.db_path)
        schema_connection.executescript(schema_content)
        schema_connection.commit()
        schema_connection.close()

        # Each repository imports get_connection into its own module, so each one needs its own patch
        self.patcher = mock.patch(
            "data.repositories.match_repository.get_connection",
            side_effect=self.get_test_connection
        )
        self.event_patcher = mock.patch(
            "data.repositories.event_repository.get_connection",
            side_effect=self.get_test_connection
        )
        self.patcher.start()
        self.event_patcher.start()

        # A match points at an event (foreign key), so event 1 must exist before any match is saved.
        # This runs AFTER both patches start, so it goes to the temp database and not the real one.
        event = Event(1, "Mario Bros 3 Speedrun", EventType.RANKED_LEAGUE_MATCH, "Super Mario Brothers 3", 50, date(2020, 10, 10))
        event_2 = Event(2, "Mario Bros Speedrun", EventType.TOURNAMENT_MATCH, "Super Mario Brothers", 25, date(2021, 11, 11))
        save_event_entry(event)
        save_event_entry(event_2)

    def get_test_connection(self):
        connection = sqlite3.connect(self.db_path)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        return connection

    def tearDown(self):
        try:
            self.event_patcher.stop()
        finally:
            try:
                self.patcher.stop()
            finally:
                if os.path.exists(self.db_path):
                    os.remove(self.db_path)

    def helper_match(
            self,
            match_id=1,
            event_id=1,
            schedule_match_time= time(11, 30, 00)
    ):
     #Builds a Match without saving it. 
        return Match(match_id, event_id, schedule_match_time)
    
    def save_matches(self, *matches):
        """Saves each match and returns the list of ids that save_match_entry gave back."""
        return [save_match_entry(match) for match in matches]

    # ------------------------------------------------------------------
    # save_match_entry
    # ------------------------------------------------------------------
    
    def test_save_match_entry(self):
        match= self.helper_match()
        match_id= save_match_entry(match)
        saved_match = get_match_by_id(match_id)
        self.assertEqual(saved_match.match_id, match.match_id)
        self.assertEqual(saved_match.event_id, match.event_id)
        self.assertEqual(saved_match.schedule_match_time, match.schedule_match_time)

    def test_save_match_duplicate_match_id(self):
        self.save_matches(self.helper_match())
        duplicated_match= self.helper_match(event_id=2, schedule_match_time= time(12, 45, 00))
        with self.assertRaises(sqlite3.IntegrityError):
            save_match_entry(duplicated_match)

    def test_save_match_with_missing_event_id(self):
        match= self.helper_match(event_id=999)
        with self.assertRaises(sqlite3.IntegrityError):
            save_match_entry(match)
        with self.assertRaises(ValueError):
            get_match_by_id(1)

    def test_save_match_with_zero_match_id(self):
        match= self.helper_match(match_id= 0)
        match_id= save_match_entry(match)
        saved_match= get_match_by_id(match_id)
        self.assertEqual(saved_match.match_id, match.match_id)
        self.assertEqual(saved_match.event_id, match.event_id)
        self.assertEqual(saved_match.schedule_match_time, match.schedule_match_time)

    def test_save_match_with_second_event_id(self):
        match= self.helper_match(event_id= 2) # Event 2 from the setUp function
        match_id= save_match_entry(match)
        saved_match= get_match_by_id(match_id)
        self.assertEqual(saved_match.match_id, match.match_id)
        self.assertEqual(saved_match.event_id, match.event_id)

    # ------------------------------------------------------------------
    # get_match_by_id()
    # ------------------------------------------------------------------

    def test_get_match_by_missing_id(self):
        match= self.helper_match()
        with self.assertRaises(ValueError):
            get_match_by_id(999)

    # ------------------------------------------------------------------
    # delete_match_by_id()
    # ------------------------------------------------------------------

    def test_delete_match_by_id(self):
       match_id = save_match_entry(self.helper_match())
       row_deleted= delete_match_by_id(match_id)
       self.assertEqual(row_deleted, 1)
       with self.assertRaises(ValueError):
           get_match_by_id(match_id)

    def test_delete_nonexistent_match_by_id(self):
        with self.assertRaises(ValueError):
            delete_match_by_id(999)

    def test_delete_match_same_id_twice(self):
        match_id= save_match_entry(self.helper_match())
        self.assertEqual(delete_match_by_id(match_id), 1)
        with self.assertRaises(ValueError):
            delete_match_by_id(match_id)

    def test_delete_only_removes_targeted_row(self):
        match_1= Match(match_id=1, event_id=1, schedule_match_time=time(11, 30, 00))
        match_2 = Match(match_id=2, event_id=2, schedule_match_time=time(12, 45, 00))
        id_1, id_2= self.save_matches(match_1, match_2)
        self.assertEqual(delete_match_by_id(id_1), 1)

        remaining= get_all_matches()

        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0].match_id, id_2)
        self.assertEqual(remaining[0].event_id, match_2.event_id)
        
        with self.assertRaises(ValueError):
            get_match_by_id(id_1)

    def test_delete_event_cascades_to_its_matches(self):
        match_1= Match(match_id=1, event_id=1, schedule_match_time=time(11, 30, 00))
        match_2 = Match(match_id=2, event_id=2, schedule_match_time=time(12, 45, 00))
        id_1, id_2= self.save_matches(match_1, match_2)

        self.assertEqual(delete_event_by_id(match_1.event_id), 1)

        with self.assertRaises(ValueError):
            get_match_by_id(id_1)

        saved_match_2 = get_match_by_id(id_2)
        self.assertEqual(saved_match_2.match_id, match_2.match_id)
        self.assertEqual(saved_match_2.event_id, match_2.event_id)
        self.assertEqual(saved_match_2.schedule_match_time, match_2.schedule_match_time)

    # ------------------------------------------------------------------
    # get_all_matches()
    # ------------------------------------------------------------------
    
    def test_get_all_matches(self):
        match_1= self.helper_match()
        match_2= Match(match_id=2, event_id=2, schedule_match_time=time(12, 45, 00))
        self.save_matches(match_2, match_1)

        fetched_matches= get_all_matches()
        self.assertIsNotNone(fetched_matches)
        self.assertEqual(len(fetched_matches), 2)
        self.assertEqual(fetched_matches[0].match_id, match_1.match_id)
        self.assertEqual(fetched_matches[1].match_id, match_2.match_id)
        self.assertEqual(fetched_matches[0].event_id, match_1.event_id)
        self.assertEqual(fetched_matches[1].event_id, match_2.event_id)

    def test_get_all_matches_with_empty_table(self):
        no_matches= get_all_matches()
        self.assertEqual(no_matches, [])

    # ------------------------------------------------------------------
    # get_all_matches_by_event_id()
    # ------------------------------------------------------------------

    def test_get_all_matches_by_event_id(self):
        match_1 = self.helper_match(match_id=1, event_id=1, schedule_match_time=time(11, 30))
        match_2 = self.helper_match(match_id=2, event_id=1, schedule_match_time=time(17, 30))
        match_3 = self.helper_match(match_id=3, event_id=2, schedule_match_time=time(19, 30))
        self.save_matches(match_3, match_2, match_1)  # saved in the opposite order to the expected result

        fetched_matches = get_all_matches_by_event_id(event_id=1)

        fetched = [(m.match_id, m.event_id, m.schedule_match_time) for m in fetched_matches]
        expected_matches = [
            (match_1.match_id, match_1.event_id, match_1.schedule_match_time),
            (match_2.match_id, match_2.event_id, match_2.schedule_match_time),
        ]
        self.assertEqual(fetched, expected_matches)

    def test_get_all_matches_by_event_id_with_event_without_matches(self):
        match_1 = self.helper_match(match_id=1, event_id=1, schedule_match_time=time(11, 30))
        match_2 = self.helper_match(match_id=2, event_id=1, schedule_match_time=time(17, 30))
        match_3 = self.helper_match(match_id=3, event_id=2, schedule_match_time=time(19, 30))
        self.save_matches(match_3, match_2, match_1)  # saved in the opposite order to the expected result

        no_match = get_all_matches_by_event_id(event_id=3)
        self.assertEqual(no_match, [])

    def test_get_all_matches_by_event_id_with_unsaved_id(self):
        match_1 = self.helper_match(match_id=1, event_id=1, schedule_match_time=time(11, 30))
        match_2 = self.helper_match(match_id=2, event_id=1, schedule_match_time=time(17, 30))
        match_3 = self.helper_match(match_id=3, event_id=2, schedule_match_time=time(19, 30))
        self.save_matches(match_1, match_2, match_3)
        no_matches= get_all_matches_by_event_id(event_id=999)
        self.assertEqual(no_matches, [])

    def test_get_all_matches_by_event_id_with_empty_table(self):
        no_matches= get_all_matches_by_event_id(event_id=1)
        self.assertEqual(no_matches, [])
