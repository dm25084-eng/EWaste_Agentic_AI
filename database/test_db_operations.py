from db_operations import (
    get_latest_inventory,
    get_recycler_capacity,
    get_available_tables
)

print("\nLATEST INVENTORY")

inventory = get_latest_inventory()
print(inventory)

print("\nRECYCLER CAPACITY")

capacity = get_recycler_capacity()
print(capacity)

print("\nTABLE COUNT")

tables = get_available_tables()
print(len(tables))