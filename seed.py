from db import users_table
from werkzeug.security import generate_password_hash

users_table.put_item(Item={
    "user_id": 1,
    "username": "admin",
    "email": "shayanmohd463@gmail.com",
    "password": generate_password_hash("admin123"),
    "role": "admin"
})

users_table.put_item(Item={
    "user_id": 2,
    "username": "Shayan",
    "email": "shayanmohd483@gmail.com",
    "password": generate_password_hash("Shayan123"),
    "role": "user"
})

print("Admin user created")
print("User created")
