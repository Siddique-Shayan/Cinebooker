"""
CineBooker – Movie ticket booking (DynamoDB Version)
"""

import os
import requests
from datetime import date, timedelta
from flask import Flask, render_template, redirect, url_for, request, session, flash
from decimal import Decimal
from flask_mail import Mail, Message
from dotenv import load_dotenv
import boto3
from werkzeug.security import generate_password_hash, check_password_hash


from db import users_table, movies_table, bookings_table

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-later")

# ---------------- CONFIG ----------------

TMDB_API_KEY = os.environ.get("TMDB_API_KEY")
TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMG_BASE = "https://image.tmdb.org/t/p/w500"

SHOW_TIMES = ["09:00 AM", "12:00 PM", "03:00 PM", "06:00 PM", "09:00 PM"]
SEAT_ROWS = ["A", "B", "C", "D", "E"]
SEAT_COLS = 8
PRICE_PER_TICKET = 350

# ---------------- HELPERS ----------------


SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN")

sns_client = boto3.client(
    "sns",
    region_name=os.getenv("AWS_REGION"),
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY")
)


app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER")
app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT"))
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_USE_TLS"] = os.getenv("MAIL_USE_TLS") == "True"
app.config["MAIL_USE_SSL"] = False

mail = Mail(app)


def send_user_ticket_email(email, booking):
    html_body = render_template(
        "ticket_confirmation.html",
        movie_title=booking["movie_title"],
        booking_date=booking["booking_date"],
        show_time=booking["show_time"],
        seats=", ".join(booking["seat_numbers"]),
        total_price=booking["total_price"],
        poster_url=booking.get("poster_url") or "https://via.placeholder.com/200x300"
    )

    msg = Message(
        subject="🎟️ Your CineBooker Ticket is Confirmed",
        sender=app.config["MAIL_USERNAME"],
        recipients=[email],
        html=html_body
    )

    mail.send(msg)




def send_admin_booking_alert(booking):
    message = f"""
🎬 CineBooker Booking Confirmed

Movie: {booking['movie_title']}
Date: {booking['booking_date']}
Time: {booking['show_time']}
Seats: {", ".join(booking['seat_numbers'])}
Total Price: ₹{booking['total_price']}

Thank you for booking with CineBooker!
"""

    sns_client.publish(
        TopicArn=SNS_TOPIC_ARN,
        Message=message,
        Subject="🎟️ CineBooker Ticket Confirmation"
    )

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

# ---------------- TMDB ----------------

def fetch_tmdb_now_playing(limit=8):
    if not TMDB_API_KEY:
        return []
    r = requests.get(
        f"{TMDB_BASE_URL}/movie/now_playing",
        params={"api_key": TMDB_API_KEY}
    )
    data = r.json()

    return [
        {
            "title": m["title"],
            "poster_url": TMDB_IMG_BASE + m.get("poster_path","")
        }
        for m in data.get("results",[])[:limit]
    ]

def fetch_tmdb_upcoming(limit=20):
    if not TMDB_API_KEY:
        return []

    today = date.today().isoformat()
    url = f"{TMDB_BASE_URL}/discover/movie"

    r = requests.get(url, params={
        "api_key": TMDB_API_KEY,
        "primary_release_date.gte": today
    })

    data = r.json()
    result = []

    for m in data.get("results", [])[:limit]:
        poster_path = m.get("poster_path")

        result.append({
            "title": m.get("title"),
            "overview": m.get("overview", ""),
            "poster_url": TMDB_IMG_BASE + poster_path if poster_path else None
        })

    return result

# ---------------- ROUTES ----------------

@app.route("/")
def home():
    movies = movies_table.scan()["Items"]
    return render_template(
        "home.html",
        movies=movies,
        tmdb_movies=fetch_tmdb_now_playing(),
        current_user=get_current_user()
    )

# ---------- AUTH ----------

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        email = request.form["email"]
        password = request.form["password"]

        for u in users_table.scan()["Items"]:
            if u["email"] == email and check_password_hash(u["password"], password):
                session["username"] = u["username"]
                session["user_id"] = u["user_id"]
                session["role"] = u["role"]
                return redirect("/")


        flash("Invalid credentials","error")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]

        # Check for existing user (email or username)
        existing_users = users_table.scan()["Items"]
        for u in existing_users:
            if u["email"] == email:
                flash("Email already registered.", "error")
                return redirect("/register")
            if u["username"] == username:
                flash("Username already taken.", "error")
                return redirect("/register")
            
        
        hashed_password = generate_password_hash(password)

        # Always create NORMAL USER
        users_table.put_item(
            Item={
                "user_id": get_next_id(users_table, "user_id"),
                "username": username,
                "email": email,
                "password": hashed_password,  
                "role": "user",       
            }
        )

        flash("Registered successfully. Please log in.", "success")
        return redirect("/login")

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ---------- MOVIES ----------

@app.route("/movies")
def movie_list():
    movies = movies_table.scan()["Items"]
    return render_template("movies.html", movies=movies, current_user=get_current_user())


@app.route("/movie/<int:movie_id>")
def movie_detail(movie_id):
    movie = movies_table.get_item(Key={"movie_id": movie_id}).get("Item")

    if not movie:
        flash("Movie not found", "error")
        return redirect("/")

    dates = [date.today()+timedelta(days=i) for i in range(7)]

    others = movies_table.scan()["Items"]
    others = [m for m in others if m["movie_id"] != movie_id][:4]

    return render_template(
        "movie_detail.html",
        movie=movie,
        dates=dates,
        show_times=SHOW_TIMES,
        other_movies=others,
        current_user=get_current_user()
    )

# ---------- SEATS ----------

@app.route("/movie/<int:movie_id>/select-seats")
def seat_selection(movie_id):

    movie = movies_table.get_item(Key={"movie_id": movie_id}).get("Item")
    booking_date = request.args.get("date")
    show_time = request.args.get("time")

    booked = get_booked_seats(movie_id, booking_date, show_time)

    seat_grid = []
    for r in SEAT_ROWS:
        for c in range(1, SEAT_COLS+1):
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
        show_times=SHOW_TIMES,
        seat_grid=seat_grid,
        seat_rows=SEAT_ROWS,
        seat_cols=SEAT_COLS,
        price_per_ticket=PRICE_PER_TICKET,
        current_user=get_current_user()
    )

# ---------- CONFIRM BOOKING ----------
@app.route("/movie/<int:movie_id>/confirm-booking", methods=["POST"])
def confirm_booking(movie_id):

    user = get_current_user()
    if not user:
        return redirect("/login")

    seats = request.form["seat_numbers"].split(",")

    booking_id = get_next_id(bookings_table, "booking_id")

    bookings_table.put_item(Item={
        "booking_id": booking_id,   # NUMBER
        "user_id": user["user_id"],
        "movie_id": movie_id,
        "booking_date": request.form["booking_date"],
        "show_time": request.form["show_time"],
        "seat_numbers": seats,
        "total_price": Decimal(str(len(seats) * PRICE_PER_TICKET))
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
            "total_price": len(seats) * PRICE_PER_TICKET
        }
    )

    send_admin_booking_alert({
        "user_id": user["user_id"],
        "movie_title": movie["title"],
        "booking_date": request.form["booking_date"],
        "show_time": request.form["show_time"],
        "seat_numbers": seats,
        "total_price": len(seats) * PRICE_PER_TICKET
    })


    flash("Booking confirmed! Email sent.", "success")
    return redirect("/my-bookings")

@app.route("/my-bookings")
def my_bookings():

    user = get_current_user()
    if not user:
        return redirect("/login")

    all_bookings = bookings_table.scan()["Items"]
    user_bookings = [b for b in all_bookings if b["user_id"] == user["user_id"]]

    for b in user_bookings:
        m = movies_table.get_item(Key={"movie_id": b["movie_id"]}).get("Item")
        b["movie_title"] = m["title"]
        b["poster_url"] = m.get("poster_url","")

    return render_template(
        "my_bookings.html",
        bookings=user_bookings,
        current_user=user
    )

# ---------- ADMIN ----------

@app.route("/admin", methods=["GET","POST"])
def admin_dashboard():

    if not require_admin():
        return redirect("/")

    if request.method == "POST":
        movies_table.put_item(Item={
            "movie_id": get_next_id(movies_table,"movie_id"),
            "title": request.form["title"],
            "genre": request.form["genre_ids[0].name"],
            "language": request.form["language"],
            "duration": request.form["duration"],
            "show_time": request.form["show_time"],
            "available_seats": int(request.form["available_seats"]),
            "location": request.form["location"],
            "poster_url": request.form["poster_url"],
            "overview": request.form["overview"],
            "rating": Decimal(request.form["rating"])
        })

    return render_template(
        "admin_dashboard.html",
        users=users_table.scan()["Items"],
        movies=movies_table.scan()["Items"],
        bookings=bookings_table.scan()["Items"],
        current_user=get_current_user()
    )


# ---------- ADMIN: ADD MOVIE FORM ----------

@app.route("/admin/movies/new", methods=["GET", "POST"])
def admin_new_movie():

    if not require_admin():
        return redirect("/")

    if request.method == "POST":

        movies_table.put_item(Item={
            "movie_id": get_next_id(movies_table, "movie_id"),
            "title": request.form["title"],
            "genre": request.form.get("genre"),
            "language": request.form.get("language"),
            "duration": request.form.get("duration"),
            "show_time": request.form.get("show_time"),
            "available_seats": int(request.form.get("available_seats") or 0),
            "location": request.form.get("location"),
            "poster_url": request.form.get("poster_url"),
            "overview": request.form.get("overview"),
            "rating": Decimal(request.form.get("rating") or 0),
        })

        flash("Movie created.", "success")
        return redirect("/admin")

    return render_template(
        "admin_movie_form.html",
        form_action=url_for("admin_new_movie"),
        form_title="Add Movie",
        movie=None,
        current_user=get_current_user()
    )


# ---------- ADMIN: EDIT MOVIE ----------

@app.route("/admin/movies/<int:movie_id>/edit", methods=["GET", "POST"])
def admin_edit_movie(movie_id):

    if not require_admin():
        return redirect("/")

    movie = movies_table.get_item(
        Key={"movie_id": movie_id}
    ).get("Item")

    if not movie:
        flash("Movie not found.", "error")
        return redirect("/admin")

    if request.method == "POST":

        movies_table.put_item(Item={
            "movie_id": movie_id,
            "title": request.form["title"],
            "genre": request.form.get("genre"),
            "language": request.form.get("language"),
            "duration": request.form.get("duration"),
            "show_time": request.form.get("show_time"),
            "available_seats": int(request.form.get("available_seats") or 0),
            "location": request.form.get("location"),
            "poster_url": request.form.get("poster_url"),
            "overview": request.form.get("overview"),
            "rating": Decimal(request.form.get("rating") or "0"),
        })

        flash("Movie updated.", "success")
        return redirect("/admin")

    return render_template(
        "admin_movie_form.html",
        form_action=url_for("admin_edit_movie", movie_id=movie_id),
        form_title="Edit Movie",
        movie=movie,
        current_user=get_current_user()
    )


# ---------- ADMIN: DELETE MOVIE ----------

@app.route("/admin/movies/<int:movie_id>/delete", methods=["POST"])
def admin_delete_movie(movie_id):

    if not require_admin():
        return redirect("/")

    movies_table.delete_item(
        Key={"movie_id": movie_id}
    )

    flash("Movie deleted.", "success")
    return redirect("/admin")


# ---------- ADMIN: TMDB UPCOMING ----------

@app.route("/admin/tmdb-upcoming")
def admin_tmdb_upcoming():

    if not require_admin():
        return redirect("/")

    tmdb_movies = fetch_tmdb_upcoming()

    return render_template(
        "admin_tmdb_import.html",
        tmdb_movies=tmdb_movies,
        current_user=get_current_user()
    )


# ---------- ADMIN: ADD FROM TMDB ----------

@app.route("/admin/tmdb-upcoming/add", methods=["POST"])
def admin_tmdb_add_movie():

    if not require_admin():
        return redirect("/")

    movies_table.put_item(Item={
        "movie_id": get_next_id(movies_table, "movie_id"),
        "title": request.form["title"],
        "genre": request.form.get('genre[genre_ids]') or "Unknown",
        "language": request.form.get("original_language") or "English",
        "duration": request.form.get("duration") or "3 hr",
        "show_time": request.form.get("show_time") or "7:30 PM",
        "available_seats": int(request.form.get("available_seats") or 100),
        "location": request.form.get("location") or "CineBooker Multiplex",
        "poster_url": request.form.get("poster_url"),
        "overview": request.form.get("overview"),
        "rating": Decimal(request.form.get("vote_average") or "0"),
    })

    flash("Movie added from TMDB.", "success")
    return redirect("/admin")





# ---------------- RUN ----------------

if __name__ == "__main__":
    app.run(debug=True)
