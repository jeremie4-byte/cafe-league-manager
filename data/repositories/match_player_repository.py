from data.db import get_connection
from domains.match_player import MatchResult, Attendance, MatchPlayer 
from services.validators import validate_positive_id

def save_match_player_entry(match_player_entry: MatchPlayer):
    db_connection = get_connection()
    match_player_cursor = db_connection.cursor()

    try:
        match_player_cursor.execute(
            """
            INSERT INTO Cafe_Match_Players (player_id, match_id, match_result, attendance)
            VALUES(?, ?, ?, ?)
            """,
            (
                match_player_entry.player_id,
                match_player_entry.match_id,
                match_player_entry.match_result.isoformat(),
                match_player_entry.attendance.isoformat(),
            )
        )

        new_match_player= match_player_cursor.lastrowid

        db_connection.commit()
        print("Match_player entry saved succesfully!")
        return new_match_player
    
    except Exception as e: 
        db_connection.rollback()
        print(f"Unable to save match_player entry because of error: {e}")
        raise

    finally:
        db_connection.close()
