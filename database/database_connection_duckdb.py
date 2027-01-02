import duckdb
from decouple import config

class DatabaseDuck:
    """
    Creates non-persistent database using duckdb
    """

    def __init__(self, path=None):

        """
        Constructor for database creation
        """

        self.con = duckdb.connect(path or config("DB_PATH", default="watch_history.duckdb"))
        # create users table
        self.con.execute("CREATE SEQUENCE IF NOT EXISTS seq_user_id START 1")
        self.con.execute("""
        CREATE TABLE IF NOT EXISTS users (
                user_id         INTEGER PRIMARY KEY DEFAULT nextval('seq_user_id'),
                first_name      VARCHAR(255) NOT NULL,
                last_name       VARCHAR(255) NOT NULL,
                password_hashed VARCHAR(255) NOT NULL,
                email           VARCHAR(255) NOT NULL UNIQUE
        )
        """)

        # create watch history table
        self.con.execute("CREATE SEQUENCE IF NOT EXISTS seq_historyID START 1")
        self.con.execute("""
        CREATE TABLE IF NOT EXISTS watch_history (
                historyID       INTEGER PRIMARY KEY DEFAULT nextval('seq_historyID'),
                user_id         INTEGER NOT NULL,
                video_url       VARCHAR(255) NOT NULL,
                video_name      VARCHAR(255) NOT NULL,
                video_type      VARCHAR(255) NOT NULL,
                video_category  VARCHAR(255) NOT NULL,
                video_length    FLOAT        NOT NULL,
                channel_url     VARCHAR(255) NOT NULL,
                channel_name    VARCHAR(255) NOT NULL,
                time_stamp      DATETIME     NOT NULL,
                time_stamp_utc  DATETIME     NOT NULL,
                UNIQUE (user_id, video_url, time_stamp_utc)
        )
        """)
        columns = [row[0] for row in self.con.execute("DESCRIBE watch_history").fetchall()]
        if "time_stamp_utc" not in columns:
            raise RuntimeError("Old database schema: delete the .duckdb file, then register and upload again")

        self.con.execute("""
        CREATE INDEX IF NOT EXISTS video_index
        ON watch_history (video_name)
        """)
        self.con.execute("""
        CREATE INDEX IF NOT EXISTS channel_date_index
        ON watch_history (channel_name, time_stamp)
        """)

        # API results shared by all users: one row per video, no user data
        self.con.execute("""
        CREATE TABLE IF NOT EXISTS videos (
                video_id        VARCHAR PRIMARY KEY,
                video_type      VARCHAR NOT NULL,
                video_category  VARCHAR NOT NULL,
                video_length    FLOAT   NOT NULL
        )
        """)
