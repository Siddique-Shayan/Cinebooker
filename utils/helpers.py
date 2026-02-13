from flask import session, flash
from db import users_table, bookings_table

def get_current_user():
    if "username" not in session:
        return None

    users = users_table.scan()["Items"]
    for u in users:
        if u["username"] == session["username"]:
            return u
    return None


def require_admin():
    user = get_current_user()
    if not user or user["role"] != "admin":
        flash("Admin access required", "error")
        return False
    return True


def get_next_id(table, key):
    items = table.scan()["Items"]
    if not items:
        return 1
    return max(int(i[key]) for i in items) + 1


def get_booked_seats(movie_id, booking_date, show_time):
    booked = set()
    for b in bookings_table.scan()["Items"]:
        if (
            b["movie_id"] == movie_id and
            b["booking_date"] == booking_date and
            b["show_time"] == show_time
        ):
            booked.update(b["seat_numbers"])
    return booked
