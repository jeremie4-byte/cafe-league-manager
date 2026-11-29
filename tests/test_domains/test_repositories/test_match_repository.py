import unittest
from unittest import mock
import os
import sqlite3
import tempfile
from pathlib import Path
from datetime import date, datetime

from domains.match import Match
from domains.event import Event, EventType
from data.repositories.match_repository import (
    save_match_entry,
    get_match_by_id,
    delete_match_by_id,
    get_all_matches,
    get_all_matches_by_event_id,
    get_all_matches_by_date_and_time )
from data.repositories.event_repository import save_event_entry

class TestMatchRepository(unittest.TestCase):

    def setUp(self):
        self.file_descriptor, self.db_path = tempfile.mkstemp() # Close the raw file descriptor immediately so SQLite controls file access
        os.close(self.file_descriptor)

        schema_path = Path(__file__).parent.parent.parent / "data" / "schema.sql"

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
        save_event_entry(event)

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
