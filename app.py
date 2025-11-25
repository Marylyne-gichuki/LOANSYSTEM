from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
import secrets
from flask_mail import Mail, Message
from sqlalchemy import func
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from flask_migrate import Migrate
from dateutil.relativedelta import relativedelta


app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://...'
db = SQLAlchemy(app)
migrate = Migrate(app, db)


def verify_invite_token(token, max_age=3600):  # max_age is 1 hour
    serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])
    try:
        # Decode the token and check if it's valid
        email = serializer.loads(token, max_age=max_age, salt='invite-salt')
        return email  # If valid, return the associated email
    except SignatureExpired:
        # Token is expired
        flash('The invitation link has expired!', 'danger')
        return None
    except BadSignature:
        # Token is invalid
        flash('The invitation link is invalid!', 'danger')
        return None
    except Exception as e:
        # Catch any other unexpected exceptions (this is optional)
        flash(f'An error occurred: {str(e)}', 'danger')
        return None


def generate_monthly_schedule(loan):
    """
    Generates a monthly repayment schedule for a loan.
    """
    schedule = []

    total_amount = loan.amount
    total_months = loan.term_years * 12  # Convert years to months
    monthly_payment = total_amount / total_months

    start_date = loan.created_at or datetime.utcnow()

    for i in range(total_months):
        due_date = start_date + relativedelta(months=i+1)
        schedule.append({
            "installment_no": i+1,
            "due_date": due_date.strftime("%d %b %Y"),
            "amount": round(monthly_payment, 2)
        })

    return schedule


app = Flask(__name__, template_folder='C:/Users/HP/LOANSYSTEM/templates')
# -------------------- Config --------------------
app.config["SQLALCHEMY_DATABASE_URI"] = "postgresql://flask_user:Marylyne12*@localhost/LOANSYSTEM"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.secret_key = "supersecretkey"

# -------------------- Mail Config --------------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'mathumarylyne@gmail.com'    
app.config['MAIL_PASSWORD'] = 'rgne rosd znyv pcel'
app.config['MAIL_DEFAULT_SENDER'] = 'mathumarylyne@gmail.com'


# Initialize SQLAlchemy and Mail
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
mail = Mail(app)


# Initialize Flask-Migrate
migrate = Migrate(app, db)  # <-- Add this line

# --- Initialize Flask-Login ---
# login_manager = LoginManager()
# login_manager.init_app(app)
# login_manager.login_view = "login"  # the name of your login route


# --- User loader function ---
@login_manager.user_loader
def load_user(uid):
    user = User.query.get(int(uid))
    if user is None:
        return None  # ensures Flask-Login knows the user is invalid
    return user


# -------------------- Decorators --------------------
def leader_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if current_user.role != "leader":
            flash("Leader access only.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated


# -------------------- Models --------------------

# models.py or in your app.py

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100))
    group_name = db.Column(db.String(150), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), default="member")
    invited = db.Column(db.Boolean, default=False)

    # Add relationship to contributions with cascade delete
    contributions = db.relationship(
        "Contribution",
        backref="user",
        cascade="all, delete",
        passive_deletes=True
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Contribution(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    method = db.Column(db.String(120), nullable=False)
    date = db.Column(db.Date, nullable=False)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False
    )


class Invite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    group_name = db.Column(db.String(150), nullable=False)
    token = db.Column(db.String(64), unique=True, nullable=False)
    used = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    

class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    income_annum = db.Column(db.Float, nullable=False)
    term_years = db.Column(db.Integer, nullable=False)
    cibil_score = db.Column(db.Integer, nullable=False)
    self_employed = db.Column(db.String(10), nullable=False)
    status = db.Column(db.String(20), default="pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 🔹 Add this relationship
    user = db.relationship("User", backref="loans")


with app.app_context():
    db.create_all() 


# -------------------- Email Function --------------------
def send_invitation_email(to_email, token, group_name):
    try:
        invite_link = url_for('register_token', token=token, _external=True)
        subject = "Invitation to Join Group"
        body = f"Hello,\n\nYou have been invited to join group '{group_name}'.\n"
        body += f"Use this link to register: {invite_link}\n\nThank you!"
        msg = Message(subject, sender=app.config['MAIL_USERNAME'], recipients=[to_email])
        msg.body = body
        mail.send(msg)
        print(f"✅ Invitation email sent to {to_email}")
        return True
    except Exception as e:
        print(f"❌ Failed to send email: {e}")
        return False


def calculate_cibil(user):
    """
    Simulates a CIBIL-like score based on user's data and history.
    Returns an integer between 300 and 900.
    """

    # Defaults
    base_score = 650

    # ✅ 1. Check past loans
    loans = Loan.query.filter_by(user_id=user.id).all()
    if loans:
        approved_loans = [l for l in loans if l.status == "approved"]
        repaid_loans = [l for l in loans if getattr(l, "repaid", False)]
        repayment_ratio = len(repaid_loans) / len(loans)
        base_score += int(100 * repayment_ratio)  # reward repayment
    else:
        base_score -= 30  # new borrower, less history

    # ✅ 2. Income vs loan ratio
    latest_loan = Loan.query.filter_by(user_id=user.id).order_by(Loan.id.desc()).first()
    if latest_loan and latest_loan.income_annum > 0:
        ratio = latest_loan.income_annum / latest_loan.amount
        if ratio > 2:
            base_score += 70
        elif ratio > 1.5:
            base_score += 40
        elif ratio < 1:
            base_score -= 40

    # ✅ 3. Employment
    if latest_loan and latest_loan.self_employed == "Yes":
        base_score -= 20  # self-employed: slightly more risk
    else:
        base_score += 20

    # ✅ 4. Loan count (too many loans = risky)
    if len(loans) > 3:
        base_score -= 50

    # ✅ 5. Cap the score between 300 and 900
    base_score = max(300, min(900, base_score))

    return base_score


# -------------------- Routes --------------------
@app.route("/")
def home():
    return redirect(url_for("welcome"))


@app.route("/welcome")
def welcome():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("welcome.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        first_name = request.form["first_name"]
        last_name = request.form["last_name"]
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        confirm_password = request.form["confirm"]
        role = request.form["role"]
        group_name = request.form["group_name"]  # ✅ Added this line

        # Check if passwords match
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        # Check if user already exists
        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "warning")
            return redirect(url_for("register"))

        # ✅ Include group_name when creating the user
        user = User(
            email=email,
            first_name=first_name,
            last_name=last_name,
            group_name=group_name,
            role=role,
            password_hash=generate_password_hash(password),
            invited=False
        )

        db.session.add(user)
        db.session.commit()

        flash("Account created! Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/register/<token>", methods=["GET", "POST"])
def register_token(token):
    # Check if token exists AND not used
    invite = Invite.query.filter_by(token=token, used=False).first()

    # CASE 1: Token already used → user already registered
    if not invite:
        possible_invite = Invite.query.filter_by(token=token).first()
        if possible_invite:
            user = User.query.filter_by(email=possible_invite.email).first()
            if user:
                flash("You’ve already completed your setup. Please log in.", "info")
                return redirect(url_for("login"))
        flash("Invalid or expired invitation link.", "danger")
        return redirect(url_for("login"))

    # CASE 2: GET → show setup page
    if request.method == "GET":
        return render_template(
            "setup_profile.html",
            email=invite.email,
            group_name=invite.group_name,
            token=token
        )

    # CASE 3: POST → save profile
    first_name = request.form["first_name"]
    last_name = request.form.get("last_name", "")
    password = request.form["password"]
    confirm_password = request.form["confirm"]

    # Password match check
    if password != confirm_password:
        flash("Passwords do not match.", "danger")
        return render_template(
            "setup_profile.html",
            email=invite.email,
            group_name=invite.group_name,
            token=token
        )

    # Create user
    user = User(
        email=invite.email,
        first_name=first_name,
        last_name=last_name,
        group_name=invite.group_name,
        role="member",
        password_hash=generate_password_hash(password),
        invited=True
    )
    db.session.add(user)
    db.session.commit()

    # Mark invite as used
    invite.used = True
    db.session.commit()

    flash("Account setup complete! Please log in to continue.", "success")
    return redirect(url_for("login"))

    return render_template("request_loan.html")


@app.route("/delete_member/<int:member_id>")
@login_required
@leader_required
def delete_member(member_id):
    member = User.query.get_or_404(member_id)
    # Delete contributions first to avoid IntegrityError
    Contribution.query.filter_by(user_id=member.id).delete()  
    db.session.delete(member)
    db.session.commit()
    flash("Member deleted successfully.", "success")
    return redirect(url_for("dashboard"))


@app.route("/invite_member", methods=["GET", "POST"])
@login_required
@leader_required  # if you have a decorator for leaders
def invite_member():
    if request.method == "POST":
        email = request.form.get("email")
        # logic to invite member (save to DB or send email)
        flash(f"Invitation sent to {email}", "success")
        return redirect(url_for("leader_dashboard"))

    return render_template("invite_member.html")


@app.route("/contribute", methods=["GET", "POST"])
@login_required
def contribute():
    if request.method == "POST":
        amount = float(request.form["amount"])
        method = request.form["method"]
        date = request.form["date"]
        member_id = request.form.get("member_id")  # This is for leaders

        if current_user.role == "leader" and member_id:
            # Leader is adding contribution for a member
            member = User.query.get(member_id)
            if member:
                contribution = Contribution(amount=amount, method=method, date=date, user_id=member.id)
                db.session.add(contribution)
        else:
            # Member is adding their own contribution
            contribution = Contribution(amount=amount, method=method, date=date, user_id=current_user.id)
            db.session.add(contribution)

        db.session.commit()
        return redirect(url_for('dashboard'))

    # Fetch members for the leader's group (only for leaders)
    members = User.query.filter_by(group_name=current_user.group_name).all() if current_user.role == "leader" else []

    # Fetch contributions (only the current user's contributions)
    contributions = Contribution.query.filter_by(user_id=current_user.id).order_by(Contribution.date.desc()).all()

    return render_template("contribute.html", contributions=contributions, members=members)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):

            # 🔹 Check if user was invited but has not completed setup
            if user.invited and (not user.first_name or user.first_name.strip() == ""):
                invite = Invite.query.filter_by(email=email).first()
                if invite:
                    flash("Please complete your profile setup first.", "warning")
                    return redirect(url_for("register_token", token=invite.token))

            # 🔹 Normal login flow
            login_user(user)
            flash(f"Welcome back, {user.first_name}!", "success")
            return redirect(url_for("dashboard"))

        else:
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))
    
    return render_template("login.html")


@app.route("/test")
def test():
    return render_template("test.html")


@app.route("/loan/<int:loan_id>")
@login_required
def view_loan(loan_id):
    loan = Loan.query.get_or_404(loan_id)

    if loan.status != "approved":
        flash("Loan not approved yet.", "warning")
        return redirect(url_for("dashboard"))

    schedule = generate_monthly_schedule(loan)

    return render_template("loan_schedule.html", loan=loan, schedule=schedule)


@app.route("/request_loan", methods=["GET", "POST"])
@login_required
def request_loan():
    if request.method == "POST":
        # Get form inputs
        loan_amount = request.form.get("loan_amount")
        income_annum = request.form.get("income_annum")
        loan_term = request.form.get("loan_term")
        self_employed = request.form.get("self_employed")

        # Calculate CIBIL-like score (you may have a separate function)
        cibil_score = calculate_cibil(current_user)

        # Validate numeric inputs
        try:
            loan_amount = float(loan_amount)
            income_annum = float(income_annum)
            loan_term = int(loan_term)
            cibil_score = int(cibil_score)
        except ValueError:
            flash("Please enter valid numeric values.", "danger")
            return render_template("request_loan.html")

        # Load ML model (if using)
        import joblib
        import numpy as np

        model = joblib.load("loan_model.pkl")
        input_data = np.array([[income_annum, loan_amount, loan_term, cibil_score, 1 if self_employed == "Yes" else 0]])
        prediction = model.predict(input_data)
        result = int(prediction[0])

        # Determine status & message
        if result == 1:
            if cibil_score > 700 and income_annum > loan_amount * 2:
                message = "Excellent! Your CIBIL score and income level made this approval easy."
            elif cibil_score > 650:
                message = "Approved! You have a solid credit profile."
            else:
                message = "Approved, though your score is average — great job maintaining your records."
            prediction_text = "Approved"
        else:
            if cibil_score < 600:
                message = "Rejected — your CIBIL score is below the acceptable range."
            elif income_annum < loan_amount:
                message = "Rejected — your income seems too low for the requested loan amount."
            elif loan_term > 10:
                message = "Rejected — long loan terms increase risk for this profile."
            else:
                message = "Unfortunately, your profile did not meet our lending criteria this time."
            prediction_text = "Rejected"

        # Save loan to DB
        new_loan = Loan(
            user_id=current_user.id,
            amount=loan_amount,
            income_annum=income_annum,
            term_years=loan_term,
            cibil_score=cibil_score,
            self_employed=self_employed,
            status=prediction_text.lower()
        )
        db.session.add(new_loan)
        db.session.commit()

        # 🔹 Render results page with correct variables
        return render_template(
            "results.html",
            prediction=prediction_text,
            reason=message,
            loan_amount=loan_amount,
            status=prediction_text.lower()
        )

    # GET request → render request loan form
    return render_template("request_loan.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("welcome"))  # or "home" if your homepage route is named "home"


@app.route("/dashboard")
@login_required
def dashboard():
    group_name = current_user.group_name

    # ---------------------------------------------
    # LEADER DASHBOARD
    # ---------------------------------------------
    if current_user.role == "leader":
        # Members in the same group
        members = User.query.filter_by(group_name=group_name).all()

        # Contributions joined with users
        contributions = (
            Contribution.query
            .join(User)
            .filter(User.group_name == group_name)
            .order_by(Contribution.date.desc())
            .all()
        )

        # Pending invites
        pending_invites = Invite.query.filter_by(group_name=group_name, used=False).all()

        # Loans joined with users
        loans = (
            Loan.query
            .join(User)
            .filter(User.group_name == group_name)
            .order_by(Loan.created_at.desc())
            .distinct()
            .all()
        )

        # 🔥 Add repayment schedules ONLY for approved loans
        for l in loans:
            if l.status == "approved":
                l.schedule = generate_monthly_schedule(l)
            else:
                l.schedule = []

        # Build recent activity
        recent_activity = []

        for c in contributions[:5]:
            date_str = c.date.strftime("%b %d, %Y") if c.date else "recently"
            member_name = f"{c.user.first_name} {c.user.last_name}" if hasattr(c, "user") else "A member"
            recent_activity.append({
                "icon": "💰",
                "text": f"{member_name} contributed KSh {c.amount:,.0f} ({date_str})",
                "type": "contribution"
            })

        for l in loans[:5]:
            date_str = l.created_at.strftime("%b %d, %Y") if l.created_at else "recently"
            member_name = f"{l.user.first_name} {l.user.last_name}" if hasattr(l, "user") else "A member"
            status_color = "🟢" if l.status.lower() == "approved" else "🟠" if l.status.lower() == "pending" else "🔴"
            recent_activity.append({
                "icon": "🏦",
                "text": f"{member_name} requested a loan of KSh {l.amount:,.0f} — Status: {status_color} {l.status.capitalize()} ({date_str})",
                "type": "loan"
            })

        # Sort newest first
        recent_activity = sorted(recent_activity, key=lambda x: x["text"], reverse=True)

        return render_template(
            "leader_dashboard.html",
            current_user=current_user,
            members=members,
            contributions=contributions,
            pending_invites=pending_invites,
            loans=loans,
            recent_activity=recent_activity,
            current_year=datetime.now().year
        )

    # ---------------------------------------------
    # MEMBER DASHBOARD
    # ---------------------------------------------
    elif current_user.role == "member":
        # Contributions by this user
        contributions = (
            Contribution.query
            .filter_by(user_id=current_user.id)
            .order_by(Contribution.date.desc())
            .distinct()
            .all()
        )

        # Loans by this user
        loans = (
            Loan.query
            .filter_by(user_id=current_user.id)
            .order_by(Loan.created_at.desc())
            .all()
        )

        # Calculate loan repayment details
        for loan_obj in loans:
            if loan_obj.status.lower() == "approved":
                try:
                    interest_rate = 0.10
                    total_interest = loan_obj.amount * interest_rate * loan_obj.term_years
                    total_with_interest = loan_obj.amount + total_interest

                    loan_obj.total_with_interest = total_with_interest
                    total_days = loan_obj.term_years * 365
                    loan_obj.daily_payment = total_with_interest / total_days

                    loan_obj.schedule = []
                    remaining_balance = total_with_interest

                    for day in range(1, total_days + 1):
                        payment = round(loan_obj.daily_payment, 2)
                        remaining_balance = max(0, remaining_balance - payment)
                        loan_obj.schedule.append({
                            "day": day,
                            "payment": payment,
                            "remaining": round(remaining_balance, 2)
                        })

                except Exception as e:
                    loan_obj.total_with_interest = None
                    loan_obj.daily_payment = None
                    loan_obj.schedule = []
            else:
                loan_obj.total_with_interest = None
                loan_obj.daily_payment = None
                loan_obj.schedule = []

        # RECENT ACTIVITY
        recent_activity = []

        for contrib in contributions[:5]:
            date_str = contrib.date.strftime("%b %d, %Y") if contrib.date else "recently"
            recent_activity.append({
                "icon": "💰",
                "text": f"You made a contribution of KSh {contrib.amount:,.0f} on {date_str}",
                "type": "contribution",
                "date": contrib.date
            })

        for loan_obj in loans[:5]:
            date_str = loan_obj.created_at.strftime("%b %d, %Y") if loan_obj.created_at else "recently"
            status_color = (
                "🟢" if loan_obj.status.lower() == "approved" else
                "🟠" if loan_obj.status.lower() == "pending" else
                "🔴"
            )
            recent_activity.append({
                "icon": "🏦",
                "text": f"You requested a loan of KSh {loan_obj.amount:,.0f} — Status: {status_color} {loan_obj.status.capitalize()} ({date_str})",
                "type": "loan",
                "date": loan_obj.created_at
            })

        # Sort newest first using already imported datetime
        recent_activity = sorted(
            recent_activity,
            key=lambda x: datetime.combine(x["date"], datetime.min.time()) if x.get("date") else datetime.min,
            reverse=True
        )

        stats = {
            "total_loans": len(loans),
            "total_contributions": len(contributions),
            "recent_activity": recent_activity
        }

        return render_template(
            "member_dashboard.html",
            current_user=current_user,
            contributions=contributions,
            loans=loans,
            stats=stats,
            current_year=datetime.now().year
        )

    # ---------------------------------------------
    # DEFAULT FALLBACK
    # ---------------------------------------------
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
