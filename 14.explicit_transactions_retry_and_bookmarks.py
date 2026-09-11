import time
import random
from neo4j import GraphDatabase, Query
from neo4j.exceptions import TransientError, ServiceUnavailable, SessionExpired

URI = "neo4j://localhost:7687"
AUTH = ("neo4j", "saurav9786")


# ---------------------------------------------------------------------------
# 1. Managed transactions (execute_read / execute_write) - the 95% case
# ---------------------------------------------------------------------------
def create_account_managed(driver, account_id: str, balance: float):
    """
    execute_write() wraps your function in a "managed transaction":
        - the driver automatically retries the WHOLE function on
          TransientError / ServiceUnavailable / SessionExpired /
          leader-switch during a cluster failover
        - retries happen with exponential backoff + jitter, up to
          max_transaction_retry_time (see file 13)
        - your function MUST be idempotent, because it may run more than
          once for a single logical "attempt"

    This is why MERGE (not CREATE) matters below - if the driver retries
    this function after a network blip on the *response* (write already
    succeeded server-side), CREATE would silently double-insert, MERGE
    will not.
    """

    def _work(tx):
        tx.run(
            """
            MERGE (a:Account {id: $account_id})
            SET a.balance = $balance, a.updatedAt = datetime()
            RETURN a
            """,
            account_id=account_id,
            balance=balance,
        )

    with driver.session(database="neo4j") as session:
        session.execute_write(_work)


# ---------------------------------------------------------------------------
# 2. What the driver retries automatically (and what it won't)
# ---------------------------------------------------------------------------
"""
AUTOMATICALLY retried inside execute_read/execute_write:
    - TransientError               (e.g. deadlock detected, leader switch)
    - ServiceUnavailable            (server temporarily unreachable)
    - SessionExpired                (bound server no longer part of cluster)

NEVER retried, and never should be:
    - ClientError                   (bad Cypher, constraint violation - your bug)
    - DatabaseError                 (server-side bug - retrying won't help)
    - Your own application exceptions raised inside the transaction function

This means: if you catch-and-swallow exceptions inside the transaction
function, you break the driver's ability to detect a transient failure and
retry. Let exceptions propagate out of the transaction function.
"""


# ---------------------------------------------------------------------------
# 3. Explicit (unmanaged) transactions + a manual retry loop
# ---------------------------------------------------------------------------
def transfer_funds_explicit(
    driver, from_id: str, to_id: str, amount: float, max_retries: int = 5
):
    """
    Sometimes you need MULTIPLE statements to succeed or fail together with
    logic in between that isn't allowed inside execute_write() (e.g. you
    want to inspect a result and decide whether to commit or roll back
    based on business logic, or you need begin_transaction() for a
    multi-step workflow spanning several function calls).

    session.begin_transaction() gives you that control - but now YOU are
    responsible for retrying transient failures. This is what
    execute_write() is doing for you under the hood.
    """
    attempt = 0
    while True:
        attempt += 1
        tx = None
        try:
            with driver.session(database="neo4j") as session:
                tx = session.begin_transaction()

                debit = tx.run(
                    """
                    MATCH (a:Account {id: $id})
                    WHERE a.balance >= $amount
                    SET a.balance = a.balance - $amount
                    RETURN a.balance AS newBalance
                    """,
                    id=from_id,
                    amount=amount,
                ).single()

                if debit is None:
                    tx.rollback()
                    raise ValueError(
                        f"Account {from_id} has insufficient funds - rolled back."
                    )

                tx.run(
                    """
                    MATCH (a:Account {id: $id})
                    SET a.balance = a.balance + $amount
                    """,
                    id=to_id,
                    amount=amount,
                )

                tx.commit()
                print(
                    f"Transfer succeeded on attempt {attempt}: "
                    f"{from_id} -> {to_id}, amount={amount}"
                )
                return

        except (TransientError, ServiceUnavailable, SessionExpired) as e:
            if tx is not None and not tx.closed():
                tx.rollback()
            if attempt >= max_retries:
                raise
            # Exponential backoff with jitter - mirrors what the driver
            # does internally for managed transactions.
            sleep_for = min(2**attempt, 10) + random.uniform(0, 0.5)
            print(
                f"Transient failure ({type(e).__name__}) on attempt {attempt}, "
                f"retrying in {sleep_for:.1f}s..."
            )
            time.sleep(sleep_for)


# ---------------------------------------------------------------------------
# 4. Bookmarks and causal consistency
# ---------------------------------------------------------------------------
def write_then_guaranteed_read(driver):
    """
    In a Neo4j Causal Cluster, writes go to the leader, and reads can be
    routed to any follower/read-replica for scalability. Followers can lag
    the leader by a few milliseconds. If your application writes data and
    then IMMEDIATELY reads it back (e.g. "create order" -> "show order
    confirmation page"), a read routed to a lagging follower could return
    stale (missing) data.

    A "bookmark" is a token representing a point in the transaction log.
    Passing the write session's bookmarks into the read session forces the
    server serving the read to first catch up to at least that point before
    running the query - guaranteeing you see your own write.
    """
    # --- Write session ---
    with driver.session(database="neo4j") as write_session:
        write_session.execute_write(
            lambda tx: tx.run(
                "MERGE (o:Order {id: $id}) SET o.status = 'CREATED'",
                id="order-1001",
            )
        )
        bookmarks = write_session.last_bookmarks()

    # --- Read session, causally chained to the write above ---
    with driver.session(database="neo4j", bookmarks=bookmarks) as read_session:
        result = read_session.execute_read(
            lambda tx: tx.run(
                "MATCH (o:Order {id: $id}) RETURN o.status AS status",
                id="order-1001",
            ).single()
        )
        print(f"Guaranteed-fresh read: order-1001 status = {result['status']}")

    # Without passing `bookmarks=` into the second session, this read is
    # still *eventually* consistent, but not *guaranteed* immediately
    # consistent - fine for dashboards, risky for "read your own write" UX.


if __name__ == "__main__":
    driver = GraphDatabase.driver(URI, auth=AUTH)
    try:
        create_account_managed(driver, "acct-A", 500.0)
        create_account_managed(driver, "acct-B", 100.0)
        transfer_funds_explicit(driver, "acct-A", "acct-B", 50.0)
        write_then_guaranteed_read(driver)
    finally:
        driver.close()
