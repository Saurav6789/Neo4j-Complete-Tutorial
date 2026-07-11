from neo4j import GraphDatabase

URI = "neo4j://localhost:7687"
AUTH = ("neo4j", "saurav9786")
DATABASE = "neo4j"


def create_person(tx, name, age):
    query = """
    CREATE (p:Person {name: $name, age: $age})
    RETURN p.name AS name, p.age AS age
    """
    result = tx.run(query, name=name, age=age)
    return result.single()


def find_people(tx):
    query = """
    MATCH (p:Person)
    RETURN p.name AS name, p.age AS age
    ORDER BY p.name
    """
    result = tx.run(query)
    return [record for record in result]


def update_person_age(tx, name, new_age):
    query = """
    MATCH (p:Person {name: $name})
    SET p.age = $new_age
    RETURN p.name AS name, p.age AS age
    """
    result = tx.run(query, name=name, new_age=new_age)
    return result.single()


def delete_person(tx, name):
    query = """
    MATCH (p:Person {name: $name})
    DETACH DELETE p
    RETURN count(p) AS deleted_count
    """
    result = tx.run(query, name=name)
    return result.single()


def main():
    with GraphDatabase.driver(URI, auth=AUTH) as driver:
        driver.verify_connectivity()
        print("Connected successfully")

        # SESSION + WRITE TRANSACTION
        with driver.session(database=DATABASE) as session:
            created = session.execute_write(create_person, "Alice", 25)
            print("Created:", dict(created))

        # SESSION + READ TRANSACTION
        with driver.session(database=DATABASE) as session:
            people = session.execute_read(find_people)
            print("People:")
            for person in people:
                print(person["name"], person["age"])

        # SESSION + WRITE TRANSACTION
        with driver.session(database=DATABASE) as session:
            updated = session.execute_write(update_person_age, "Alice", 30)
            print("Updated:", dict(updated))

        # SESSION + WRITE TRANSACTION
        with driver.session(database=DATABASE) as session:
            deleted = session.execute_write(delete_person, "Alice")
            print("Deleted:", dict(deleted))


if __name__ == "__main__":
    main()
