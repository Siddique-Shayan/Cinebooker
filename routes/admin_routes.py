from flask import Blueprint, render_template, request, redirect, flash
from decimal import Decimal
import requests

from db import users_table, movies_table, bookings_table
from utils.helpers import require_admin, get_next_id, get_current_user
from datetime import date
from config.config import Config

admin_bp = Blueprint("admin_bp", __name__)

@admin_bp.route("/admin", methods=["GET","POST"])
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


@admin_bp.route("/admin/movies/new", methods=["GET", "POST"])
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
            "rating": Decimal(request.form.get("rating") or "0"),
        })

        flash("Movie created.", "success")
        return redirect("/admin")

    return render_template(
        "admin_movie_form.html",
        form_action="/admin/movies/new",
        form_title="Add Movie",
        movie=None,
        current_user=get_current_user()
    )


@admin_bp.route("/admin/movies/<int:movie_id>/edit", methods=["GET", "POST"])
def admin_edit_movie(movie_id):

    if not require_admin():
        return redirect("/")

    movie = movies_table.get_item(Key={"movie_id": movie_id}).get("Item")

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
        form_action=f"/admin/movies/{movie_id}/edit",
        form_title="Edit Movie",
        movie=movie,
        current_user=get_current_user()
    )


@admin_bp.route("/admin/movies/<int:movie_id>/delete", methods=["POST"])
def admin_delete_movie(movie_id):

    if not require_admin():
        return redirect("/")

    movies_table.delete_item(Key={"movie_id": movie_id})

    flash("Movie deleted.", "success")
    return redirect("/admin")




@admin_bp.route("/admin/tmdb-upcoming")
def admin_tmdb_upcoming():

    if not require_admin():
        return redirect("/")

    tmdb_movies = []

    if Config.TMDB_API_KEY:

        today = date.today().isoformat()

        r = requests.get(
            f"{Config.TMDB_BASE_URL}/discover/movie",
            params={
                "api_key": Config.TMDB_API_KEY,
                "primary_release_date.gte": today,
                "sort_by": "primary_release_date.asc"
            }
        )

        data = r.json()

        for m in data.get("results", []):
            tmdb_movies.append({
                "title": m.get("title"),
                "overview": m.get("overview"),
                "poster_url": (
                    f"{Config.TMDB_IMG_BASE}{m.get('poster_path')}"
                    if m.get("poster_path") else None
                ),
                "vote_average": m.get("vote_average", 0)
            })

    return render_template(
        "admin_tmdb_import.html",
        tmdb_movies=tmdb_movies,
        current_user=get_current_user()
    )


@admin_bp.route("/admin/tmdb-upcoming/add", methods=["POST"])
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
