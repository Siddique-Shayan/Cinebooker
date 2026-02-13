from flask import Blueprint, render_template, redirect, flash, request
from datetime import date, timedelta
import requests

from db import movies_table
from utils.helpers import get_current_user
from config.config import Config

movie_bp = Blueprint("movie_bp", __name__)

@movie_bp.route("/")
def home():
    movies = movies_table.scan()["Items"]

    tmdb_movies = []
    if Config.TMDB_API_KEY:
        r = requests.get(
            f"{Config.TMDB_BASE_URL}/movie/now_playing",
            params={"api_key": Config.TMDB_API_KEY}
        )
        data = r.json()

        tmdb_movies = [
            {
                "title": m["title"],
                "poster_url": Config.TMDB_IMG_BASE + m.get("poster_path","")
            }
            for m in data.get("results",[])[:8]
        ]

    return render_template(
        "home.html",
        movies=movies,
        tmdb_movies=tmdb_movies,
        current_user=get_current_user()
    )


@movie_bp.route("/movies")
def movie_list():
    movies = movies_table.scan()["Items"]
    return render_template("movies.html", movies=movies, current_user=get_current_user())


@movie_bp.route("/movie/<int:movie_id>")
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
        show_times=Config.SHOW_TIMES,
        other_movies=others,
        current_user=get_current_user()
    )
