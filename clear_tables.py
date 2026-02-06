from db import users_table, movies_table, bookings_table

def clear_table(table, key):
    items = table.scan()["Items"]
    for item in items:
        table.delete_item(Key={key: item[key]})

clear_table(users_table, "user_id")
clear_table(movies_table, "movie_id")
clear_table(bookings_table, "booking_id")

print("All tables cleared successfully.")
