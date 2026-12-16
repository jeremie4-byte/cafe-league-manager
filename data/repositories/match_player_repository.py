from data.db import get_connection
from domains.match_player import MatchResult, Attendance, MatchPlayer 

# Translates a value read FROM the database into a MatchResult member.
# A NULL column means "no result yet", so it becomes MatchResult.NONE.
# Any other stored string (like "1st Place") is matched against each member's text.
def _match_result_from_db(stored_value):
    if stored_value is None:
        return MatchResult.NONE
    
    for placement in MatchResult:
        if placement.value[0] == stored_value:
            return placement
    raise ValueError(f"Unknown match result in the database: {stored_value}")

# Translates a MatchResult member TO the value saved in the database.
# MatchResult.NONE is stored as NULL (None in Python), because the table's CHECK
# only allows the eight place strings or NULL. Every other member saves its text.
def _match_result_to_db(match_result):
    if match_result is MatchResult.NONE:
        return None
    return match_result.value[0]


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
                _match_result_to_db(match_player_entry.match_result),
                match_player_entry.attendance.value,
            )
        )

        db_connection.commit()
        print("Match_player entry saved succesfully!")
        return(match_player_entry.player_id, match_player_entry.match_id)
    
    except Exception as e: 
        db_connection.rollback()
        print(f"Unable to save match_player entry because of error: {e}")
        raise

    finally:
        db_connection.close()

def get_match_player_by_id(player_id: int, match_id: int):
    db_connection = get_connection()
    match_player_cursor = db_connection.cursor()

    try:
        match_player_cursor.execute(
            """
            SELECT player_id, match_id, match_result, attendance
            FROM Cafe_Match_Players
            WHERE player_id = ? AND match_id = ?
            """,
            (
                player_id,
                match_id,
            )
        )

        matching_row = match_player_cursor.fetchone()

        if matching_row is not None:
            match_player_entry = MatchPlayer(
                matching_row["player_id"],
                matching_row["match_id"],
                _match_result_from_db(matching_row["match_result"]),
                Attendance(matching_row["attendance"])
            )
            return match_player_entry
        
        else:
            raise ValueError(f"No match_player entry found with player id: {player_id} and match id: {match_id}")
        
    finally:
        db_connection.close()    

def delete_match_player_by_ids(player_id: int, match_id: int):

    db_connection = get_connection()
    match_player_cursor = db_connection.cursor()

    try:
        match_player_cursor.execute(
            """
            DELETE FROM Cafe_Match_Players
            WHERE player_id = ? AND match_id = ?
            """,
            (player_id, match_id)
        )

        row_affected = match_player_cursor.rowcount

        if row_affected == 0:
            raise ValueError(f"No match player entry found with player id: {player_id} and match id: {match_id}")
        
        else:
            db_connection.commit()
            print(f"Match player object with player id {player_id} and match id {match_id} deleted succesfully!")
            return row_affected
        
    except Exception as e:
        db_connection.rollback()
        print(f"Could not delete because of error: {e}")
        raise 
    
    finally:
        db_connection.close()

def get_all_match_players():

    db_connection = get_connection()
    match_player_cursor = db_connection.cursor()

    try:
        match_player_cursor.execute(
            """
            SELECT player_id, match_id, match_result, attendance
            FROM Cafe_Match_Players
            ORDER BY player_id, match_id
            """
        )
        
        match_player_rows = match_player_cursor.fetchall()

        match_player_list= []

        for match_player in match_player_rows:
            match_player_entry= MatchPlayer(
                match_player["player_id"],
                match_player["match_id"],
                _match_result_from_db(match_player["match_result"]),
                Attendance(match_player["attendance"])
            )
            match_player_list.append(match_player_entry)

        return match_player_list
    
    finally:
        db_connection.close()
