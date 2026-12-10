"""Account registration, role-specific login and local admin provisioning."""
import re
import sqlite3

from confirmation import valid_email
import click
from flask import abort, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash


def valid_credentials(username, password):
    return (isinstance(username, str) and re.fullmatch(r"[A-Za-z0-9_.-]{3,40}", username)
            and isinstance(password, str) and 10 <= len(password) <= 128)


def require(role):
    if not g.account:
        abort(401, "Sign in to continue.")
    if g.account["role"] != role:
        abort(403, "This action requires the " + role + " role.")


def install(app, db):
    @app.before_request
    def current_account():
        g.account = db().execute("SELECT id,username,role,email FROM accounts WHERE id=?",
                                 (session.get("account"),)).fetchone() if "account" in session else None

    @app.cli.command("create-admin")
    @click.argument("username")
    @click.password_option(confirmation_prompt=True)
    def create_admin(username, password):
        """Create an administrator from a trusted local or hosting console."""
        if not valid_credentials(username, password):
            raise click.ClickException("Use 3–40 username characters (letters, digits, _, ., -) and a 10–128 character password.")
        try:
            with db() as conn:
                conn.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'admin')",
                             (username, generate_password_hash(password)))
        except sqlite3.IntegrityError:
            raise click.ClickException("Username already in use.")
        click.echo("Administrator created.")

    @app.post("/api/register")
    def register():
        data = request.get_json()
        if not isinstance(data, dict) or set(data) not in ({"username", "password"}, {"username", "password", "email"}):
            abort(400, "Provide a username and password.")
        username, password = data["username"], data["password"]
        if not valid_credentials(username, password):
            abort(400, "Use a 3–40 character username and a 10–128 character password.")
        email = data.get("email")
        if email is not None and not valid_email(email):
            abort(400, "Enter a valid receipt email.")
        try:
            with db() as conn:
                conn.execute("INSERT INTO accounts(username,password_hash,role,email) VALUES(?,?,'user',?)",
                             (username, generate_password_hash(password), email))
        except sqlite3.IntegrityError:
            abort(409, "Username already in use.")
        return jsonify(message="Account created. Sign in to book."), 201

    @app.post("/api/account/email")
    def add_email():
        require("user")
        data = request.get_json()
        if not isinstance(data, dict) or not valid_email(data.get("email")):
            abort(400, "Enter a valid receipt email.")
        with db() as conn:
            if not conn.execute("UPDATE accounts SET email=? WHERE id=? AND email IS NULL",
                                (data["email"], g.account["id"])).rowcount:
                abort(409, "Your account already has a receipt email. Refresh the page.")
        return jsonify(message="Receipt email saved.")

    @app.post("/api/login")
    def login():
        data = request.get_json()
        if not isinstance(data, dict) or not valid_credentials(data.get("username"), data.get("password")):
            abort(401, "Check your login details.")
        row = db().execute("SELECT * FROM accounts WHERE username=?", (data["username"],)).fetchone()
        if not row or row["role"] != data.get("role") or not check_password_hash(row["password_hash"], data["password"]):
            abort(401, "Check the selected role, username and password.")
        session.clear()
        session["account"] = row["id"]
        return jsonify(role=row["role"])

    @app.post("/api/logout")
    def logout():
        request.get_json()  # Require application/json on cookie-authenticated writes.
        session.clear()
        return jsonify(message="Signed out.")
