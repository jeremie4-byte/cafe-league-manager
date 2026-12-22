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
    get_match_player_by_id,
    delete_match_player_by_ids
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
    
    def assert_round_trip(self, entry):
        saved_player_id, saved_match_id = save_match_player_entry(entry)
        self.assertEqual((saved_player_id, saved_match_id), (entry.player_id, entry.match_id))
        fetched_match_player = get_match_player_by_id(saved_player_id, saved_match_id)
        self.assertEqual(entry.player_id, fetched_match_player.player_id)
        self.assertEqual(entry.match_id, fetched_match_player.match_id)
        self.assertEqual(entry.match_result, fetched_match_player.match_result)
        self.assertEqual(entry.attendance, fetched_match_player.attendance)

    def validate_unchanged_save(self, entry):
        fetched_match_player= get_match_player_by_id(entry.player_id, entry.match_id)
        self.assertEqual(fetched_match_player.player_id, entry.player_id)
        self.assertEqual(fetched_match_player.match_id, entry.match_id)
        self.assertEqual(fetched_match_player.match_result, entry.match_result)
        self.assertEqual(fetched_match_player.attendance, entry.attendance)

    def save_match_players(self, *match_players):
        return [save_match_player_entry(match_player) for match_player in match_players]

    # ------------------------------------------------------------------
    # _match_result_from_db
    # ------------------------------------------------------------------

    def test_match_result_from_db_for_every_place(self):
        cases= [
            ("1st Place", MatchResult.FIRST_PLACE),
            ("2nd Place", MatchResult.SECOND_PLACE),
            ("3rd Place", MatchResult.THIRD_PLACE),
            ("4th Place", MatchResult.FOURTH_PLACE),
            ("5th Place", MatchResult.FIFTH_PLACE),
            ("6th Place", MatchResult.SIXTH_PLACE),
            ("7th Place", MatchResult.SEVENTH_PLACE),
            ("8th Place", MatchResult.EIGHT_PLACE),
            (None, MatchResult.NONE)
        ]
        for stored, expected in cases:
            with self.subTest(stored=stored):
                self.assertEqual(_match_result_from_db(stored), expected)

    def test_invalid_match_result_from_db_returns_validation_error(self):
        invalid_placement = "9th Place"
        with self.assertRaises(ValueError):
            _match_result_from_db(invalid_placement)

    # ------------------------------------------------------------------
    # _match_result_to_db
    # ------------------------------------------------------------------

    def test_match_result_to_db_for_every_place(self):
        cases = [
            (MatchResult.FIRST_PLACE, "1st Place"),
            (MatchResult.SECOND_PLACE, "2nd Place"),
            (MatchResult.THIRD_PLACE, "3rd Place"),
            (MatchResult.FOURTH_PLACE, "4th Place"),
            (MatchResult.FIFTH_PLACE, "5th Place"),
            (MatchResult.SIXTH_PLACE, "6th Place"),
            (MatchResult.SEVENTH_PLACE, "7th Place"),
            (MatchResult.EIGHT_PLACE, "8th Place"),
            (MatchResult.NONE, None)
        ]
        for member, expected in cases:
            with self.subTest(member=member):
                self.assertEqual(_match_result_to_db(member), expected)
        
    # ------------------------------------------------------------------
    # save_match_player_entry
    # ------------------------------------------------------------------

    def test_save_match_player(self):
        match_player= self.helper_match_player()
        self.assert_round_trip(match_player)

    def test_save_match_player_with_no_result_and_registered(self):
        match_player = self.helper_match_player(
            match_result= MatchResult.NONE,
            attendance= Attendance.REGISTERED
        )
        self.assert_round_trip(match_player)


    def test_save_match_player_with_eight_place(self):
        match_player= self.helper_match_player(
            match_result= MatchResult.EIGHT_PLACE
        )
        self.assert_round_trip(match_player)

    def test_save_match_player_duplicate_pair_raises_integrity_error(self):
        match_player = self.helper_match_player()
        save_match_player_entry(match_player)
        duplicate = self.helper_match_player(
                match_result= MatchResult.FOURTH_PLACE,
                attendance= Attendance.ATTENDED
            )
        with self.assertRaises(sqlite3.IntegrityError):
            save_match_player_entry(duplicate)
        self.validate_unchanged_save(match_player)

    def test_save_match_player_with_missing_player_raises_integrity_error(self):
        match_player = self.helper_match_player()
        save_match_player_entry(match_player)
        missing_player= self.helper_match_player( 
            player_id= 999
        )
        with self.assertRaises(sqlite3.IntegrityError):
            save_match_player_entry(missing_player)
        self.validate_unchanged_save(match_player)
        with self.assertRaises(ValueError):
            get_match_player_by_id(999, 1)

    def test_save_match_player_with_missing_match_raises_integrity_error(self):
        match_player = self.helper_match_player()
        save_match_player_entry(match_player)
        missing_match= self.helper_match_player( 
            match_id= 999
        )     
        with self.assertRaises(sqlite3.IntegrityError):
            save_match_player_entry(missing_match)
        self.validate_unchanged_save(match_player)
        with self.assertRaises(ValueError):
            get_match_player_by_id(1, 999)

    def test_save_same_player_in_two_matches(self):
        match_player= self.helper_match_player()
        same_player= self.helper_match_player(
            match_id= 2
        )
        self.assert_round_trip(match_player)
        self.assert_round_trip(same_player)
        self.validate_unchanged_save(match_player)

    def test_save_two_players_in_same_match(self):
        match_player= self.helper_match_player()
        same_match= self.helper_match_player(
            player_id= 2
        )
        self.assert_round_trip(match_player)
        self.assert_round_trip(same_match)
        self.validate_unchanged_save(match_player)

    # ------------------------------------------------------------------
    # get_match_player_by_id
    # ------------------------------------------------------------------

    def test_get_match_player_with_missing_pair_raises_value_error(self):
        with self.assertRaises(ValueError):
            get_match_player_by_id(999, 999)

    def test_get_match_player_with_missing_player_raises_value_error(self):
        match_player= self.helper_match_player()
        save_match_player_entry(match_player)
        with self.assertRaises(ValueError):
            get_match_player_by_id(999, match_player.match_id)
        self.validate_unchanged_save(match_player)

    def test_get_match_player_with_missing_match_raises_value_error(self):
        match_player= self.helper_match_player()
        save_match_player_entry(match_player)
        with self.assertRaises(ValueError):
            get_match_player_by_id(match_player.player_id, 999)
        self.validate_unchanged_save(match_player)

    def test_get_matched_player_with_swapped_ids_raises_value_error(self):
        swapped_id= self.helper_match_player(
            match_id= 2
        )
        save_match_player_entry(swapped_id)
        with self.assertRaises(ValueError):
            get_match_player_by_id(swapped_id.match_id, swapped_id.player_id)
        self.validate_unchanged_save(swapped_id)

    def test_get_match_player_returns_the_requested_pair(self):
        match_player= self.helper_match_player(
            player_id= 2,
            match_id= 2,
            match_result= MatchResult.THIRD_PLACE
        )
        same_player= self.helper_match_player(
            player_id= 2,
            match_id= 1,
            match_result= MatchResult.FIRST_PLACE
        )
        same_match= self.helper_match_player(
            player_id= 1,
            match_id= 2,
            match_result= MatchResult.SECOND_PLACE
        )
        self.save_match_players(match_player, same_player, same_match)
        self.validate_unchanged_save(match_player)
        self.validate_unchanged_save(same_player)
        self.validate_unchanged_save(same_match)

    # ------------------------------------------------------------------
    # delete_match_player_by_id
    # ------------------------------------------------------------------

    def test_delete_match_player_by_id(self):
        match_player = self.helper_match_player()
        saved_player_id, saved_match_id = save_match_player_entry(match_player)
        row_deleted = delete_match_player_by_ids(saved_player_id, saved_match_id)
        self.assertEqual(row_deleted, 1)
        with self.assertRaises(ValueError):
            get_match_player_by_id(saved_player_id, saved_match_id)

    def test_delete_match_player_only_removes_targeted_row(self):
        match_player = self.helper_match_player()
        match_player_2 = MatchPlayer(
            player_id= 2,
            match_id= 1, 
            match_result= MatchResult.FIFTH_PLACE,
            attendance= Attendance.ATTENDED
        )
        self.save_match_players(match_player, match_player_2)
        row_deleted= delete_match_player_by_ids(match_player.player_id, match_player.match_id)
        self.assertEqual(row_deleted, 1)
        with self.assertRaises(ValueError):
            get_match_player_by_id(match_player.player_id, match_player.match_id)
        self.validate_unchanged_save(match_player_2)


    def test_delete_match_player_with_missing_pair_raises_value_error(self):
        with self.assertRaises(ValueError):
            delete_match_player_by_ids(999, 999)

    def test_delete_match_player_with_missing_match_raises_value_error(self):
        match_player = self.helper_match_player()
        self.save_match_players(match_player)
        with self.assertRaises(ValueError):
            delete_match_player_by_ids(match_player.player_id, 999)
        self.validate_unchanged_save(match_player)

    def test_delete_match_player_with_missing_player_raises_value_error(self):
        match_player = self.helper_match_player()
        self.save_match_players(match_player)
        with self.assertRaises(ValueError):
            delete_match_player_by_ids(999, match_player.match_id)
        self.validate_unchanged_save(match_player)

    def test_delete_match_player_with_swapped_ids_raises_value_error(self):
        match_player = self.helper_match_player(
            player_id= 2,
            match_id = 1,
        )
        self.save_match_players(match_player)
        with self.assertRaises(ValueError):
            delete_match_player_by_ids(match_player.match_id, match_player.player_id)
        self.validate_unchanged_save(match_player)

    def test_delete_match_player_twice_raises_value_error(self):
        match_player = self.helper_match_player()
        self.save_match_players(match_player)
        row_deleted = delete_match_player_by_ids(match_player.player_id, match_player.match_id)
        self.assertEqual(row_deleted, 1)
        with self.assertRaises(ValueError):
            delete_match_player_by_ids(match_player.player_id, match_player.match_id)

    # ------------------------------------------------------------------
    # get_all_match_players()
    # ------------------------------------------------------------------

    def test_get_all_match_players(self):
        match_player = self.helper_match_player()
        match_player_2 = MatchPlayer(
            player_id = 2,
            match_id = 2,
            match_result = MatchResult.SECOND_PLACE,
            attendance = Attendance.ATTENDED
        )
        match_player_3 = MatchPlayer(
            player_id = 3,
            match_id = 3,
            match_result = MatchResult.FIFTH_PLACE,
            attendance = Attendance.ATTENDED
        )
        self.save_match_players(
            match_player,
            match_player_2,
            match_player_3,
        )
        match_player_list = get_all_match_players()
        self.assertEqual(len(match_player_list), 3)

    def test_get_empty_all_match_players(self):
        empty_match_players = get_all_match_players()
        self.assertEqual(len(empty_match_players), 0)
        self.assertIsNotNone(empty_match_players)

    def test_get_all_match_players_returns_players_in_order(self):
        match_player_1 = self.helper_match_player(player_id=1, match_id=1)
        match_player_2 = self.helper_match_player(player_id=1, match_id=2)
        match_player_3 = self.helper_match_player(player_id=2, match_id=1)
        self.save_match_players(match_player_3, match_player_2, match_player_1)

        match_player_list = get_all_match_players()

        fetched = [(entry.player_id, entry.match_id) for entry in match_player_list]
        expected = [
            (match_player_1.player_id, match_player_1.match_id),
            (match_player_2.player_id, match_player_2.match_id),
            (match_player_3.player_id, match_player_3.match_id),
        ]
        self.assertEqual(fetched, expected)

    def test_get_all_match_players_returns_every_field(self):
        registered = self.helper_match_player(
            player_id=1,
            match_id=1,
            match_result=MatchResult.NONE,
            attendance=Attendance.REGISTERED
        )
        placed = self.helper_match_player(
            player_id=2,
            match_id=2,
            match_result=MatchResult.THIRD_PLACE,
            attendance=Attendance.ATTENDED
        )
        self.save_match_players(placed, registered)

        fetched = [
            (entry.player_id, entry.match_id, entry.match_result, entry.attendance)
            for entry in get_all_match_players()
        ]
        expected = [
            (registered.player_id, registered.match_id, registered.match_result, registered.attendance),
            (placed.player_id, placed.match_id, placed.match_result, placed.attendance),
        ]
        self.assertEqual(fetched, expected)
