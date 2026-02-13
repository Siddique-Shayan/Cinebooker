from flask import Blueprint, render_template, request, redirect, flash, current_app
from decimal import Decimal

from db import movies_table, bookings_table
from utils.helpers import get_current_user, get_next_id, get_booked_seats
from utils.mail_utils import send_user_ticket_email, send_admin_booking_alert
from config.config import Config

booking_bp = Blueprint("booking_bp", __name__)

@booking_bp.route("/movie/<int:movie_id>/select-seats")
def seat_selection(movie_id):

    movie = movies_table.get_item(Key={"movie_id": movie_id}).get("Item")
    booking_date = request.args.get("date")
    show_time = request.args.get("time")

    booked = get_booked_seats(movie_id, booking_date, show_time)

    seat_grid = []
    for r in Config.SEAT_ROWS:
        for c in range(1, Config.SEAT_COLS+1):
            sid = f"{r}{c}"
            seat_grid.append({
                "seat_id": sid,
                "booked": sid in booked
            })

    return render_template(
        "seat_selection.html",
        movie=movie,
        booking_date=booking_date,
        show_time=show_time,
        show_times=Config.SHOW_TIMES,
        seat_grid=seat_grid,
        seat_rows=Config.SEAT_ROWS,
        seat_cols=Config.SEAT_COLS,
        price_per_ticket=Config.PRICE_PER_TICKET,
        current_user=get_current_user()
    )


@booking_bp.route("/movie/<int:movie_id>/confirm-booking", methods=["POST"])
def confirm_booking(movie_id):

    user = get_current_user()
    if not user:
        return redirect("/login")

    seats = request.form["seat_numbers"].split(",")

    booking_id = get_next_id(bookings_table, "booking_id")

    bookings_table.put_item(Item={
        "booking_id": booking_id,
        "user_id": user["user_id"],
        "movie_id": movie_id,
        "booking_date": request.form["booking_date"],
        "show_time": request.form["show_time"],
        "seat_numbers": seats,
        "total_price": Decimal(str(len(seats) * Config.PRICE_PER_TICKET))
    })

    movie = movies_table.get_item(
        Key={"movie_id": movie_id}
    ).get("Item")

    send_user_ticket_email(
        user["email"],
        {
            "movie_title": movie["title"],
            "booking_date": request.form["booking_date"],
            "show_time": request.form["show_time"],
            "seat_numbers": seats,
            "total_price": len(seats) * Config.PRICE_PER_TICKET
        }
    )

    send_admin_booking_alert({
        "user_id": user["user_id"],
        "movie_title": movie["title"],
        "booking_date": request.form["booking_date"],
        "show_time": request.form["show_time"],
        "seat_numbers": seats,
        "total_price": len(seats) * Config.PRICE_PER_TICKET
    })

    flash("Booking confirmed! Email sent.", "success")
    return redirect("/my-bookings")


@booking_bp.route("/my-bookings")
def my_bookings():

    user = get_current_user()
    if not user:
        return redirect("/login")

    all_bookings = bookings_table.scan()["Items"]
    user_bookings = [b for b in all_bookings if b["user_id"] == user["user_id"]]

    for b in user_bookings:
        m = movies_table.get_item(
            Key={"movie_id": b["movie_id"]}
        ).get("Item")

        if m:
            b["movie_title"] = m.get("title", "Unknown Movie")
            b["poster_url"] = m.get("poster_url", "")
        else:
            b["movie_title"] = "Movie Not Available"
            b["poster_url"] = ""


    return render_template(
        "my_bookings.html",
        bookings=user_bookings,
        current_user=user
    )
