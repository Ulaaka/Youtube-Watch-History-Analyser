import dash
import dash_mantine_components as dmc

from dash import html, Input, Output, callback, State, no_update
from utils.helpers import send_reset_digits
from flask import session

from utils.helpers import check_email_validity
from utils.codes import cooldown_left, save_code, check_code
from queries.query_connection import db
from queries.users import userQueries
from visual.components import create_paper, create_time_interval
from visual.components import create_text_link
from visual.inputs import (
    create_button,
    create_pin_input,
    create_text_input
)

DIGITS_SIZE = 6

dash.register_page(__name__, path="/reset_code", name="Reset Code")

def layout():
    content = [
        create_text_input("reset_email", "Email address", "Enter your email here"),
        create_time_interval("countdown_interval"),
        html.Br(),
        dmc.Center(dmc.Text(id="countdown_text")),
        html.Br(),
        dmc.Center(
            create_pin_input("pin_input", length=DIGITS_SIZE)
        ),
        html.Br(),
        dmc.Group(
            grow=True,
            gap=15,
            mb=20,
            children=[
                create_button("resend_button", "Request Code", as_row=False),
                create_button("submit_button", "Submit", as_row=False)
            ]
        ),
        dmc.Text(id="reset_error", c="red", size="sm", ta="center", mt=12),
        create_text_link("Go back to Login?", "Sign in", "/login")
    ]


    return dmc.Center(
        children=[
            create_paper(content, 520)
        ],
        mih="100vh",
        p="md"
    )


@callback(
    Output("resend_button", "disabled"),
    Output("countdown_text", "children"),
    Input("countdown_interval", "n_intervals"),
    prevent_initial_call=True
)
def countdown(time):
    remaining = max(60 - time, 0)

    if remaining == 0:
        return False, "You can now request code now"

    return True, f"Remaining time: {remaining} seconds"


@callback(
    Output("reset_error", "children"),
    Output("countdown_interval", "n_intervals"),
    Output("countdown_interval", "disabled"),
    Input("resend_button", "n_clicks"),
    State("reset_email", "value"),
    prevent_initial_call=True
)
def send_code(n_clicks, user_email):
    query = userQueries(db)

    if not n_clicks:
        return no_update, no_update, no_update

    if not check_email_validity(user_email):
         return "Invalid Email", no_update, no_update

    user_email = user_email.strip().lower()
    result = query.get_user_info_by_email(user_email)
    if not result:
         return "Email is not registered", no_update, no_update

    key = f"reset:{user_email}"
    if wait := cooldown_left(key):
        return f"Wait {wait} seconds before requesting another code", no_update, no_update

    code = send_reset_digits(DIGITS_SIZE, user_email, result[0])

    if not code:
        return "Could not send the code", no_update, no_update
    else:
        session.pop("verified_email", None)
        session["reset_email"] = user_email
        save_code(key, user_email, code)
        return "", 0, False


@callback(
    Output("url", "pathname", allow_duplicate=True),
    Output("reset_error", "children", allow_duplicate=True),
    Input("submit_button", "n_clicks"),
    State("pin_input", "value"),
    prevent_initial_call=True
)
def handle_pin(n_clicks, entered_value):
    if not n_clicks:
        return no_update, no_update

    if not entered_value:
        return no_update, "Field is empty"

    if len(entered_value) != DIGITS_SIZE:
        return no_update, "Entered code is incomplete"

    email = session.get("reset_email")
    if not email:
        return no_update, "Please request a code first"

    email, error = check_code(f"reset:{email}", entered_value)
    if error:
        return no_update, error

    session["verified_email"] = email

    return "/reset_password", ""
