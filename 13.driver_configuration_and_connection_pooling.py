from neo4j import GraphDatabase, TrustAll, TrustSystemCAs
from neo4j.exceptions import ServiceUnavailable, AuthError, ConfigurationError
import logging

URI = "neo4j://localhost:7687"  # swap to "neo4j+s://<dbid>.databases.neo4j.io" for Aura
AUTH = ("neo4j", "saurav9786")


def build_driver(uri: str = URI, auth: tuple = AUTH):
    """
    Central place to construct a driver. Import this function anywhere else
    in the repo instead of calling GraphDatabase.driver() directly, so every
    script in the project shares one tuning strategy.
    """
    driver = GraphDatabase.driver(
        uri,
        auth=auth,
        max_connection_pool_size=100,
        connection_acquisition_timeout=60,
        max_connection_lifetime=3600,
        connection_timeout=30,
        max_transaction_retry_time=30,  # seconds the driver keeps retrying
        fetch_size=1000,
        user_agent="neo4j-complete-tutorial/1.0",
    )
    return driver


def verify_and_describe(driver):
    """
    GraphDatabase.driver() NEVER touches the network - it just builds an
    object. Nothing is verified until you use it. These two calls are the
    standard "is this thing actually alive" checks.
    """
    try:
        # Round-trips to the server; raises if auth/network is broken.
        driver.verify_connectivity()
        print("verify_connectivity() passed - server is reachable and creds are valid.")

        info = driver.get_server_info()
        print(f"Connected to: {info.address}")
        print(f"Server agent: {info.agent}")
        print(f"Bolt protocol version: {info.protocol_version}")

    except AuthError:
        print("Authentication failed - check username/password.")
        raise
    except ServiceUnavailable:
        print(
            "Could not reach the server - check the URI, network, and that Neo4j is running."
        )
        raise
    except ConfigurationError as e:
        print(f"Bad driver configuration: {e}")
        raise


# ---------------------------------------------------------------------------
# 4. How the connection pool behaves in practice (demo)
# ---------------------------------------------------------------------------
def demo_pool_reuse(driver):
    """
    Sessions are cheap and DO NOT hold a connection until a query actually
    runs. The pool hands out a connection when work starts and returns it
    to the pool (not closes it) when the session ends. Opening/closing many
    short-lived sessions is the *correct* pattern - it is not wasteful,
    because the underlying TCP connections are reused from the pool.
    """
    for i in range(5):
        with driver.session(database="neo4j") as session:
            record = session.run("RETURN $i AS iteration", i=i).single()
            print(
                f"Session {i}: got {record['iteration']} "
                f"(connection borrowed from pool, not newly opened)"
            )
    # After this loop, the pool still holds up to max_connection_pool_size
    # warm connections - closing the driver is what actually tears them down.


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)  # set to logging.DEBUG to see
    # the driver's own pool/bolt logs

    driver = build_driver()
    try:
        verify_and_describe(driver)
        demo_pool_reuse(driver)
    finally:
        # Always close the DRIVER (not just sessions) when your application
        # shuts down. This drains the pool and closes every underlying
        # socket. Forgetting this is the #1 cause of "too many connections"
        # errors on the server side during repeated script runs / hot-reload
        # dev loops.
        driver.close()
        print("Driver closed - connection pool drained.")
