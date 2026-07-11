from neo4j import GraphDatabase

URI = "neo4j://127.0.0.1:7687"
AUTH = ("neo4j", "saurav9786")


def main() -> None:
    with GraphDatabase.driver(URI, auth=AUTH) as driver:
        # 1. Optional: check that the connection works
        driver.verify_connectivity()

        # 2. Run a tiny test query
        records, summary, keys = driver.execute_query(
            "RETURN 1 AS result",
            database_="neo4j",  # change if your DB has another name
        )

        print("Connected! Test query result:", records[0]["result"])


if __name__ == "__main__":
    main()
