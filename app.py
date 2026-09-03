import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for
from flask_migrate import Migrate
from sqlalchemy import func
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from config import Config
from models import Budget, Task, Transaction, User, db
from services.email_service import send_verification_email, send_welcome_email

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)
migrate = Migrate(app, db)  


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


def current_user():
    return db.session.get(User, session["user_id"])


def parse_date(value):
    return datetime.strptime(value, "%Y-%m-%d").date() if value else None


def parse_amount(value):
    amount = Decimal(value)
    if amount <= 0:
        raise ValueError
    return amount


def verification_serializer():
    return URLSafeTimedSerializer(app.config["SECRET_KEY"])


def create_verification_token(user):
    return verification_serializer().dumps({"user_id": user.id, "email": user.email}, salt="email-verification")


def send_user_verification_email(user):
    token = create_verification_token(user)
    verification_url = url_for("verify_email", token=token, _external=True)
    return send_verification_email(user, verification_url)


@app.context_processor
def inject_current_user():
    return {"current_user": current_user() if "user_id" in session else None}


@app.route("/")
def index():
    return redirect(url_for("dashboard" if "user_id" in session else "login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Enter your name, a valid email, and a password of at least 6 characters.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "error")
        else:
            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            if send_user_verification_email(user):
                flash("Account created. Check your inbox to verify your email address.", "success")
            else:
                flash("Account created, but we could not send a verification email yet. You can resend it from the login page.", "error")
            return redirect(url_for("login"))
    return render_template("auth/register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session.clear()
            session["user_id"] = user.id
            flash(f"Welcome back, {user.name}!", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "error")
    return render_template("auth/login.html")


@app.get("/verify-email/<token>")
def verify_email(token):
    try:
        data = verification_serializer().loads(token, salt="email-verification", max_age=60 * 60 * 24)
    except SignatureExpired:
        flash("That verification link has expired. Request a new one below.", "error")
        return redirect(url_for("login"))
    except BadSignature:
        flash("That verification link is invalid.", "error")
        return redirect(url_for("login"))

    user = db.session.get(User, data.get("user_id"))
    if not user or user.email != data.get("email"):
        flash("That verification link is invalid.", "error")
        return redirect(url_for("login"))
    if user.email_verified:
        flash("Your email address was already verified.", "success")
        return redirect(url_for("login"))

    user.email_verified = True
    db.session.commit()
    send_welcome_email(user)
    flash("Email verified successfully. Welcome to FinPilot!", "success")
    return redirect(url_for("login"))


@app.post("/resend-verification")
def resend_verification():
    email = request.form.get("email", "").strip().lower()
    user = User.query.filter_by(email=email).first()
    if user and not user.email_verified:
        send_user_verification_email(user)
    flash("If that account exists and is not verified, a new verification email has been sent.", "success")
    return redirect(url_for("login"))


@app.post("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    month_start = date.today().replace(day=1)
    income = db.session.query(func.coalesce(func.sum(Transaction.amount), 0)).filter_by(user_id=user_id, type="income").scalar()
    expenses = db.session.query(func.coalesce(func.sum(Transaction.amount), 0)).filter_by(user_id=user_id, type="expense").scalar()
    monthly_expenses = db.session.query(func.coalesce(func.sum(Transaction.amount), 0)).filter(
        Transaction.user_id == user_id, Transaction.type == "expense", Transaction.transaction_date >= month_start
    ).scalar()
    budget = Budget.query.filter_by(user_id=user_id, month=date.today().strftime("%Y-%m")).first()
    pending_tasks = Task.query.filter_by(user_id=user_id, status="Pending").order_by(Task.due_date.asc().nullslast()).all()
    recent_transactions = Transaction.query.filter_by(user_id=user_id).order_by(Transaction.transaction_date.desc(), Transaction.id.desc()).limit(5).all()
    category_rows = db.session.query(Transaction.category, func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id, Transaction.type == "expense", Transaction.transaction_date >= month_start
    ).group_by(Transaction.category).order_by(func.sum(Transaction.amount).desc()).all()
    category_labels = [row[0] for row in category_rows]
    category_amounts = [float(row[1]) for row in category_rows]
    return render_template("dashboard.html", income=income, expenses=expenses, balance=income-expenses,
                           monthly_expenses=monthly_expenses, budget=budget, pending_tasks=pending_tasks,
                           recent_transactions=recent_transactions, category_rows=category_rows,
                           category_labels=category_labels, category_amounts=category_amounts)


@app.route("/transactions", methods=["GET", "POST"])
@login_required
def transactions():
    user_id = session["user_id"]
    if request.method == "POST":
        try:
            transaction_type = request.form["type"]
            if transaction_type not in ("income", "expense"):
                raise ValueError
            transaction = Transaction(user_id=user_id, type=transaction_type, amount=parse_amount(request.form["amount"]),
                                      category=request.form["category"].strip(), description=request.form.get("description", "").strip(),
                                      transaction_date=parse_date(request.form["transaction_date"]))
            if not transaction.category or not transaction.transaction_date:
                raise ValueError
            db.session.add(transaction)
            db.session.commit()
            flash("Transaction added.", "success")
        except (KeyError, ValueError, InvalidOperation):
            flash("Please complete all required transaction fields with a positive amount.", "error")
        return redirect(url_for("transactions"))
    filters = {
        "type": request.args.get("type", ""),
        "category": request.args.get("category", ""),
        "start_date": request.args.get("start_date", ""),
        "end_date": request.args.get("end_date", ""),
    }
    query = Transaction.query.filter_by(user_id=user_id)

    if filters["type"] in ("income", "expense"):
        query = query.filter(Transaction.type == filters["type"])
    if filters["category"]:
        query = query.filter(Transaction.category == filters["category"])

    try:
        if filters["start_date"]:
            query = query.filter(Transaction.transaction_date >= parse_date(filters["start_date"]))
        if filters["end_date"]:
            query = query.filter(Transaction.transaction_date <= parse_date(filters["end_date"]))
    except ValueError:
        flash("Please use valid dates when filtering transactions.", "error")
        filters["start_date"] = ""
        filters["end_date"] = ""

    items = query.order_by(Transaction.transaction_date.desc(), Transaction.id.desc()).all()
    categories = [row[0] for row in db.session.query(Transaction.category).filter_by(user_id=user_id).distinct().order_by(Transaction.category).all()]
    return render_template("transactions/list.html", transactions=items, categories=categories,
                           filters=filters, today=date.today().isoformat())


@app.route("/transactions/<int:transaction_id>/edit", methods=["GET", "POST"])
@login_required
def edit_transaction(transaction_id):
    transaction = Transaction.query.filter_by(id=transaction_id, user_id=session["user_id"]).first_or_404()
    if request.method == "POST":
        try:
            transaction.type = request.form["type"]
            transaction.amount = parse_amount(request.form["amount"])
            transaction.category = request.form["category"].strip()
            transaction.description = request.form.get("description", "").strip()
            transaction.transaction_date = parse_date(request.form["transaction_date"])
            if transaction.type not in ("income", "expense") or not transaction.category or not transaction.transaction_date:
                raise ValueError
            db.session.commit()
            flash("Transaction updated.", "success")
            return redirect(url_for("transactions"))
        except (KeyError, ValueError, InvalidOperation):
            flash("Please complete all required fields correctly.", "error")
    return render_template("transactions/edit.html", transaction=transaction)


@app.post("/transactions/<int:transaction_id>/delete")
@login_required
def delete_transaction(transaction_id):
    transaction = Transaction.query.filter_by(id=transaction_id, user_id=session["user_id"]).first_or_404()
    db.session.delete(transaction)
    db.session.commit()
    flash("Transaction deleted.", "success")
    return redirect(url_for("transactions"))


@app.route("/tasks", methods=["GET", "POST"])
@login_required
def tasks():
    user_id = session["user_id"]
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        priority = request.form.get("priority", "Medium")
        if not title or priority not in ("Low", "Medium", "High"):
            flash("Enter a task title and valid priority.", "error")
        else:
            db.session.add(Task(user_id=user_id, title=title, due_date=parse_date(request.form.get("due_date")), priority=priority))
            db.session.commit()
            flash("Task added.", "success")
        return redirect(url_for("tasks"))
    items = Task.query.filter_by(user_id=user_id).order_by(Task.status.asc(), Task.due_date.asc().nullslast(), Task.id.desc()).all()
    return render_template("tasks/list.html", tasks=items, today=date.today().isoformat())


@app.post("/tasks/<int:task_id>/toggle")
@login_required
def toggle_task(task_id):
    task = Task.query.filter_by(id=task_id, user_id=session["user_id"]).first_or_404()
    task.status = "Completed" if task.status == "Pending" else "Pending"
    db.session.commit()
    if request.is_json:
        return jsonify({"status": task.status})
    return redirect(url_for("tasks"))


@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    task = Task.query.filter_by(id=task_id, user_id=session["user_id"]).first_or_404()
    if request.method == "POST":
        try:
            title = request.form.get("title", "").strip()
            priority = request.form.get("priority", "")
            due_date = parse_date(request.form.get("due_date"))
            if not title or priority not in ("Low", "Medium", "High"):
                raise ValueError
            task.title = title
            task.due_date = due_date
            task.priority = priority
            db.session.commit()
            flash("Task updated.", "success")
            return redirect(url_for("tasks"))
        except ValueError:
            flash("Enter a task title, valid due date, and valid priority.", "error")
    return render_template("tasks/edit.html", task=task)


@app.post("/tasks/<int:task_id>/delete")
@login_required
def delete_task(task_id):
    task = Task.query.filter_by(id=task_id, user_id=session["user_id"]).first_or_404()
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted.", "success")
    return redirect(url_for("tasks"))


@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    user_id = session["user_id"]
    selected_month = request.values.get("month", date.today().strftime("%Y-%m"))
    if request.method == "POST":
        try:
            amount = parse_amount(request.form["amount"])
            budget_entry = Budget.query.filter_by(user_id=user_id, month=selected_month).first()
            if budget_entry:
                budget_entry.amount = amount
            else:
                db.session.add(Budget(user_id=user_id, month=selected_month, amount=amount))
            db.session.commit()
            flash("Budget saved.", "success")
        except (ValueError, InvalidOperation, KeyError):
            flash("Enter a positive budget amount.", "error")
        return redirect(url_for("budget", month=selected_month))
    entry = Budget.query.filter_by(user_id=user_id, month=selected_month).first()
    month_start = datetime.strptime(selected_month + "-01", "%Y-%m-%d").date()
    next_month = date(month_start.year + (month_start.month == 12), month_start.month % 12 + 1, 1)
    spent = db.session.query(func.coalesce(func.sum(Transaction.amount), 0)).filter(
        Transaction.user_id == user_id, Transaction.type == "expense", Transaction.transaction_date >= month_start,
        Transaction.transaction_date < next_month
    ).scalar()
    return render_template("budget.html", budget=entry, spent=spent, selected_month=selected_month)


if __name__ == "__main__":
    app.run(debug=True)
