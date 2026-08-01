"""
SQLite database layer for the Stock Portfolio Tracker.
All persistence lives in %APPDATA%\\StockPortfolioTracker\\portfolio.db
"""
import sqlite3
import os
import logging
from datetime import date
from typing import List, Optional

from app.models import Position

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

def get_app_data_dir() -> str:
    """Return the application data directory, creating it if needed."""
    appdata = os.environ.get("APPDATA", os.path.expanduser("~"))
    app_dir = os.path.join(appdata, "StockPortfolioTracker")
    os.makedirs(app_dir, exist_ok=True)
    return app_dir


def get_db_path() -> str:
    return os.path.join(get_app_data_dir(), "portfolio.db")


# ---------------------------------------------------------------------------
# Database manager
# ---------------------------------------------------------------------------

class DatabaseManager:
    """Manages SQLite connection, schema, and CRUD for positions."""

    SCHEMA_VERSION = 1

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or get_db_path()
        self._conn: Optional[sqlite3.Connection] = None
        self._initialise()

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA foreign_keys=ON;")
        return self._conn

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    # ------------------------------------------------------------------
    # Schema creation / migration
    # ------------------------------------------------------------------

    def _initialise(self):
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS schema_version (
                version INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS positions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker          TEXT    NOT NULL,
                exchange_suffix TEXT    NOT NULL DEFAULT '',
                quantity        REAL    NOT NULL,
                avg_buy_price   REAL    NOT NULL,
                currency        TEXT    NOT NULL DEFAULT 'USD',
                purchase_date   TEXT,
                notes           TEXT    DEFAULT ''
            );
        """)

        # Seed version if not present
        cur = conn.execute("SELECT COUNT(*) FROM schema_version")
        if cur.fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO schema_version (version) VALUES (?)",
                (self.SCHEMA_VERSION,),
            )
        conn.commit()
        logger.info("Database initialised at %s", self.db_path)

    # ------------------------------------------------------------------
    # CRUD helpers
    # ------------------------------------------------------------------

    def _row_to_position(self, row: sqlite3.Row) -> Position:
        purchase_date = None
        if row["purchase_date"]:
            try:
                purchase_date = date.fromisoformat(row["purchase_date"])
            except ValueError:
                pass
        return Position(
            id=row["id"],
            ticker=row["ticker"],
            exchange_suffix=row["exchange_suffix"],
            quantity=float(row["quantity"]),
            avg_buy_price=float(row["avg_buy_price"]),
            currency=row["currency"],
            purchase_date=purchase_date,
            notes=row["notes"] or "",
        )

    # ---- Read --------------------------------------------------------

    def get_all_positions(self) -> List[Position]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM positions ORDER BY id ASC"
        ).fetchall()
        return [self._row_to_position(r) for r in rows]

    def get_position_by_id(self, position_id: int) -> Optional[Position]:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT * FROM positions WHERE id = ?", (position_id,)
        ).fetchone()
        return self._row_to_position(row) if row else None

    # ---- Create ------------------------------------------------------

    def add_position(self, position: Position) -> Position:
        conn = self._get_conn()
        cur = conn.execute(
            """
            INSERT INTO positions
                (ticker, exchange_suffix, quantity, avg_buy_price, currency, purchase_date, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                position.ticker.upper(),
                position.exchange_suffix,
                position.quantity,
                position.avg_buy_price,
                position.currency,
                position.purchase_date.isoformat() if position.purchase_date else None,
                position.notes,
            ),
        )
        conn.commit()
        position.id = cur.lastrowid
        logger.info("Added position id=%s symbol=%s", position.id, position.full_symbol)
        return position

    def add_positions_batch(self, positions: List[Position]) -> List[Position]:
        conn = self._get_conn()
        saved_positions = []
        for position in positions:
            cur = conn.execute(
                """
                INSERT INTO positions
                    (ticker, exchange_suffix, quantity, avg_buy_price, currency, purchase_date, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    position.ticker.upper(),
                    position.exchange_suffix,
                    position.quantity,
                    position.avg_buy_price,
                    position.currency,
                    position.purchase_date.isoformat() if position.purchase_date else None,
                    position.notes,
                ),
            )
            position.id = cur.lastrowid
            saved_positions.append(position)
        conn.commit()
        logger.info("Batch added %d positions", len(saved_positions))
        return saved_positions

    # ---- Update ------------------------------------------------------

    def update_position(self, position: Position) -> None:
        if position.id is None:
            raise ValueError("Cannot update a position without an id.")
        conn = self._get_conn()
        conn.execute(
            """
            UPDATE positions SET
                ticker          = ?,
                exchange_suffix = ?,
                quantity        = ?,
                avg_buy_price   = ?,
                currency        = ?,
                purchase_date   = ?,
                notes           = ?
            WHERE id = ?
            """,
            (
                position.ticker.upper(),
                position.exchange_suffix,
                position.quantity,
                position.avg_buy_price,
                position.currency,
                position.purchase_date.isoformat() if position.purchase_date else None,
                position.notes,
                position.id,
            ),
        )
        conn.commit()
        logger.info("Updated position id=%s", position.id)

    # ---- Delete ------------------------------------------------------

    def delete_position(self, position_id: int) -> None:
        conn = self._get_conn()
        conn.execute("DELETE FROM positions WHERE id = ?", (position_id,))
        conn.commit()
        logger.info("Deleted position id=%s", position_id)
