import unittest
from unittest import mock
import os
import sqlite3
import tempfile
from pathlib import Path
from datetime import datetime, date, time

from domains.match_player import MatchPlayer, MatchResult, Attendance
from domains.player import Player, PlayerType
from domains.match import Match
from domains.event import Event, EventType
from data.repositories.match_player_repository import(
    _match_result_from_db,
    _match_result_to_db,
    save_match_player_entry,
    get_match_player_by_id
)
from data.repositories.event_repository import save_event_entry, delete_event_by_id
from data.repositories.match_repository import save_match_entry, delete_match_by_id
from data.repositories.player_repository import save_player_entry, delete_player_by_id

class TestMatchPlayerRepository(unittest.TestCase):

    def setUp(self):
        self.file_descriptor, self.db_path = tempfile.mkstemp()
        os.close(self.file_descriptor)

        schema_path = Path(__file__).parent.parent.parent / "data" / "schema.sql"
        with open(schema_path, "r") as schema_file:
            schema_content = schema_file.read()

        schema_connection = sqlite3.connect(self.db_path)
        schema_connection.executescript(schema_content)
        schema_connection.commit()
        schema_connection.close()

        # Each repository imports get_connection into its own module, so each one needs its own patch
        self.patchers = []
        for module in ("match_player_repository", "match_repository",
                       "event_repository", "player_repository"):
            patcher = mock.patch(
                f"data.repositories.{module}.get_connection",
                side_effect=self.get_test_connection
            )
            patcher.start()
            self.patchers.append(patcher)

        event = Event(1, "Mario Bros 3 Speedrun", EventType.RANKED_LEAGUE_MATCH, "Super Mario Brothers 3", 50, date(2020, 10, 10))
        event_2 = Event(2, "Mario Bros Speedrun", EventType.TOURNAMENT_MATCH, "Super Mario Brothers", 25, date(2021, 11, 11))
        event_3 = Event(3, "Mario Bros Wii Night", EventType.OPEN_GAME_NIGHT, "Super Mario Bros Wii", 55, date(2022, 10, 10))
        event_4 = Event(4, "Mario Kart Double Dash Competition", EventType.RANKED_LEAGUE_MATCH, "Mario Kart Double Dash", 25, date(2020, 10, 10))
        save_event_entry(event)
        save_event_entry(event_2)
        save_event_entry(event_3)
        save_event_entry(event_4)

        match = Match(1, 1, time (16, 00))
        match_2 = Match(2, 2, time(11, 45))
        match_3 = Match(3, 3, time(21, 30))
        match_4 = Match(4, 4, time(12, 50))
        save_match_entry(match)
        save_match_entry(match_2)
        save_match_entry(match_3)
        save_match_entry(match_4)

        player = Player(1, "Jeremie Lortie", PlayerType.TOURNAMENT_COMPETITOR, datetime(2024, 11, 10), 3500)
        player_2 = Player(2, "Isis Cespedes", PlayerType.CASUAL_DROP_IN, datetime(2024, 9, 22), 3750)
        player_3 = Player(3, "Evan Osulivan", PlayerType.LEAGUE_REGULAR, datetime(2025, 5, 15), 3000)
        player_4 = Player(4, "Yannick Lemieux", PlayerType.TOURNAMENT_COMPETITOR, datetime(2023, 4, 19), 2000)
        save_player_entry(player)
        save_player_entry(player_2)
        save_player_entry(player_3)
        save_player_entry(player_4)

    def get_test_connection(self):
        connection = sqlite3.connect(self.db_path)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        return connection
    
    def tearDown(self):
        try:
            for patcher in reversed(self.patchers):
                patcher.stop()
        finally:
            if os.path.exists(self.db_path):
                os.remove(self.db_path)

    def helper_match_player(
            self,
            player_id = 1,
            match_id = 1,
            match_result = MatchResult.FIRST_PLACE,
            attendance = Attendance.ATTENDED
    ):
        return MatchPlayer(player_id, match_id, match_result, attendance)
    
    # ------------------------------------------------------------------
    # save_match_player_entry
    # ------------------------------------------------------------------

    # Once all tests passed, refactor with a helper match_player object. 

    def test_save_match_player(self):
        match_player= self.helper_match_player()
        saved_player_id, saved_match_id = save_match_player_entry(match_player)
        fetched_match_player = get_match_player_by_id(saved_player_id, saved_match_id)
        self.assertEqual(match_player.player_id, fetched_match_player.player_id)
        self.assertEqual(match_player.match_id, fetched_match_player.match_id)
        self.assertEqual(match_player.match_result, fetched_match_player.match_result)
        self.assertEqual(match_player.attendance, fetched_match_player.attendance)

    def test_save_match_player_with_no_result_and_registered(self):
        match_player = self.helper_match_player(
            match_result= MatchResult.NONE,
            attendance= Attendance.REGISTERED
        )
        saved_player_id, saved_match_id = save_match_player_entry(match_player)
        fetched_match_player = get_match_player_by_id(saved_player_id, saved_match_id)
        self.assertEqual(match_player.player_id, fetched_match_player.player_id)
        self.assertEqual(match_player.match_id, fetched_match_player.match_id)
        self.assertEqual(match_player.match_result, fetched_match_player.match_result)
        self.assertEqual(match_player.attendance, fetched_match_player.attendance)
