from flask_mail import Mail, Message
from flask import render_template, current_app
import boto3



mail = Mail()


def init_mail(app):
    """
    Initialize Flask-Mail with the app instance.
    Called inside create_app().
    """
    mail.init_app(app)



def send_user_ticket_email(email, booking):
    """
    Sends ticket confirmation email to user.
    Must be called inside a request context.
    """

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
        sender=current_app.config["MAIL_USERNAME"],
        recipients=[email],
        html=html_body
    )

    mail.send(msg)



def send_admin_booking_alert(booking):
    """
    Sends SNS notification to admin.
    Uses app config instead of os.getenv().
    """

    sns_client = boto3.client(
        "sns",
        region_name=current_app.config["AWS_REGION"],
        aws_access_key_id=current_app.config["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=current_app.config["AWS_SECRET_ACCESS_KEY"]
    )

    sns_client.publish(
        TopicArn=current_app.config["SNS_TOPIC_ARN"],
        Message=(
            f"🎬 CineBooker Booking Confirmed\n\n"
            f"Movie: {booking['movie_title']}\n"
            f"Date: {booking['booking_date']}\n"
            f"Time: {booking['show_time']}\n"
            f"Seats: {', '.join(booking['seat_numbers'])}\n"
            f"Total Price: ₹{booking['total_price']}"
        ),
        Subject="🎟️ CineBooker Ticket Confirmation"
    )
