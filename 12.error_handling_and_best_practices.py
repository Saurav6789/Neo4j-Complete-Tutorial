from neo4j import GraphDatabase
from neo4j.exceptions import (
    AuthError,
    ServiceUnavailable,
    Neo4jError,
)

URI = "neo4j://localhost:7687"
AUTH = ("neo4j", "your_password")
DATABASE = "neo4j"


def create_person(tx, name, age):
    query = """
    CREATE (p:Person {name: $name, age: $age})
    RETURN p.name AS name, p.age AS age
    """
    result = tx.run(query, name=name, age=age)
    return result.single()


def safe_run_query(driver, query, parameters=None, database=DATABASE):
    parameters = parameters or {}

    try:
        with driver.session(database=database) as session:
            result = session.run(query, **parameters)
            return [record for record in result]

    except AuthError:
        print("Authentication failed. Check username and password.")
    except ServiceUnavailable:
        print("Neo4j service is unavailable. Check if Desktop DB is running.")
    except Neo4jError as e:
        print(f"Neo4j error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")

    return []


def main():
    try:
        with GraphDatabase.driver(URI, auth=AUTH) as driver:
            driver.verify_connectivity()
            print("Connected successfully")

            with driver.session(database=DATABASE) as session:
                created = session.execute_write(create_person, "Alice", 25)
                print("Created:", dict(created))

            people = safe_run_query(
                driver,
                """
                MATCH (p:Person)
                RETURN p.name AS name, p.age AS age
                ORDER BY p.name
                """,
            )

            print("\nPeople:")
            if not people:
                print("No records found or query failed.")
            for record in people:
                print(record["name"], record["age"])

    except AuthError:
        print("Could not connect: invalid credentials.")
    except ServiceUnavailable:
        print("Could not connect: Neo4j server is not reachable.")
    except Exception as e:
        print(f"Fatal error: {e}")


if __name__ == "__main__":
    main()
