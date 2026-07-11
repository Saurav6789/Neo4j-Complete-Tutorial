from neo4j import GraphDatabase
from datetime import date

URI = "neo4j://localhost:7687"
AUTH = ("neo4j", "saurav9786")
DATABASE = "neo4j"


def seed_data(tx):
    query = """
    CREATE (p1:Person {
        name: $name,
        age: $age,
        created_on: $created_on
    })
    CREATE (p2:Person {
        name: $name2,
        age: $age2,
        created_on: $created_on
    })
    CREATE (p1)-[:KNOWS {since: $since}]->(p2)
    RETURN p1, p2
    """
    result = tx.run(
        query,
        name="Alice",
        age=25,
        created_on="2026-07-09",
        name2="Bob",
        age2=30,
        since=2024,
    )
    return result.single()


def fetch_people(tx):
    query = """
    MATCH (p:Person)
    RETURN p.name AS name, p.age AS age, p.created_on AS created_on
    ORDER BY p.name
    """
    result = tx.run(query)
    return [record for record in result]


def fetch_relationships(tx):
    query = """
    MATCH (a:Person)-[r:KNOWS]->(b:Person)
    RETURN a.name AS from_person, b.name AS to_person, r.since AS since
    """
    result = tx.run(query)
    return [record for record in result]


def main():
    with GraphDatabase.driver(URI, auth=AUTH) as driver:
        driver.verify_connectivity()
        print("Connected successfully")

        with driver.session(database=DATABASE) as session:
            created = session.execute_write(seed_data)
            print("Created nodes:")
            print(created)

        with driver.session(database=DATABASE) as session:
            people = session.execute_read(fetch_people)

            print("\nPeople records:")
            for record in people:
                print(
                    f"Name: {record['name']}, Age: {record['age']}, Created On: {record['created_on']}"
                )
                print("As dict:", dict(record))
                print("Keys:", list(record.keys()))
                print("-" * 30)

        with driver.session(database=DATABASE) as session:
            rels = session.execute_read(fetch_relationships)

            print("\nRelationship records:")
            for record in rels:
                print(
                    f"{record['from_person']} knows {record['to_person']} since {record['since']}"
                )

        with driver.session(database=DATABASE) as session:
            summary = session.run(
                "MATCH (p:Person) RETURN count(p) AS total_people"
            ).single()
            print("\nTotal people:", summary["total_people"])


if __name__ == "__main__":
    main()
