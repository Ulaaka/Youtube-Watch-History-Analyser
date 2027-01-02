import dash, base64, logging
import dash_mantine_components as dmc

from dash import html, callback, Input, Output, State, no_update
from flask import session, has_request_context
from io import StringIO

from main.html_parser import HTML_Parser
from main.html_processor import HTML_Processor
from queries.query_connection import db
from queries.users import userQueries
from visual.components import create_load_screen, create_paper
from visual.inputs import create_upload_button


dash.register_page(__name__, path="/upload", name="Upload")

content = [
    dmc.Text("Upload your history", size="30px", fw=800, ta="center", mb=5),
    html.Br(),
    create_upload_button("history_upload", ".html", "Drop your file here"),
    create_load_screen("upload_status")
]


def can_skip():
    query = userQueries(db)
    if not has_request_context():
        return False

    user = session.get("user_info")
    return bool(user) and query.has_history(user[-1])


def layout(**kwargs):
    children = [create_paper(content, 520)]

    if can_skip():
        children.append(
            dmc.Button(
                "Skip",
                id="skip_button",
                n_clicks=0,
                variant="subtle",
                style={"position": "fixed", "left": 24, "top": 24}
            )
        )

    return dmc.Center(children, mih="100vh", p="md")


@callback(
    Output("url", "pathname", allow_duplicate=True),
    Output("upload_status", "children"),
    Input("history_upload", "contents"),
    State("history_upload", "filename"),
    prevent_initial_call=True
)
def save_file(contents, filename):

    if not contents or not filename:
        return no_update, no_update

    if not filename.lower().endswith(".html"):
        return no_update, "File format should be html"

    user = session.get("user_info")
    if not user:
        return "/login", no_update

    try:
        html_text = base64.b64decode(contents.split(",", 1)[-1]).decode("utf-8", errors="replace")
        history_list = HTML_Parser(StringIO(html_text), db, user[-1]).html_parser()
        if not history_list:
            return no_update, "No watch history found. Upload watch-history.html from Google Takeout (English)."
        HTML_Processor(history_list, db, user[-1])
        logging.info("upload processed: %d events", len(history_list))
    except Exception:
        logging.exception("upload failed")
        return no_update, "Could not process the file. Please try again."

    session["has_uploaded"] = True
    return "/", "File has been processed"


@callback(
    Output("url", "pathname", allow_duplicate=True),
    Input("skip_button", "n_clicks"),
    prevent_initial_call=True,
)
def go_to_dashboard(n_clicks):
    if not n_clicks or not can_skip():
        return no_update

    session["has_uploaded"] = True
    return "/"