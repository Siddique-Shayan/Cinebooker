from db import users_table

users_table.put_item(Item={
    "user_id": 1,
    "username": "admin",
    "email": "shayanmohd463@gmail.com",
    "password": "admin123",
    "role": "admin"
})

users_table.put_item(Item={
    "user_id": 2,
    "username": "Shayan",
    "email": "shayanmohd483@gmail.com",
    "password": "Shayan123",
    "role": "user"
})

print("Admin user created")
print("User created")
