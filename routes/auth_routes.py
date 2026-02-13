from flask import Blueprint, render_template, request, redirect, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from db import users_table
from utils.helpers import get_next_id

auth_bp = Blueprint("auth_bp", __name__)

@auth_bp.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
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


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]

        existing_users = users_table.scan()["Items"]
        for u in existing_users:
            if u["email"] == email:
                flash("Email already registered.", "error")
                return redirect("/register")
            if u["username"] == username:
                flash("Username already taken.", "error")
                return redirect("/register")

        hashed_password = generate_password_hash(password)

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


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect("/")
