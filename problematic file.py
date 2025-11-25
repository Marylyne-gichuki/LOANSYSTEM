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
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    income_annum = db.Column(db.Float, nullable=False)
    term_years = db.Column(db.Integer, nullable=False)
    cibil_score = db.Column(db.Integer, nullable=False)
    self_employed = db.Column(db.String(10), nullable=False)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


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
        
        # Check if passwords match
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))
        
        # Check if the user already exists
        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "warning")
            return redirect(url_for("register"))

        # Add user to the database
        user = User(
            email=email,
            first_name=first_name,
            last_name=last_name,
            role=role,
            password_hash=generate_password_hash(password),
        )
        db.session.add(user)
        db.session.commit()

        flash("Account created! Please login.", "success")
        return redirect(url_for("login"))  
    return render_template("register.html")


@app.route("/register/<token>", methods=["GET", "POST"])
def register_token(token):
    invite = Invite.query.filter_by(token=token, used=False).first()
    if not invite:
        flash("Invalid or expired invitation link.", "danger")
        return redirect(url_for("welcome"))

    if request.method == "POST":
        first_name = request.form["first_name"]
        last_name = request.form.get("last_name", "")
        password = request.form["password"]
        confirm_password = request.form["confirm"]

        # Check if passwords match
        if password != confirm_password:
            flash("Passwords do not match. Please try again.", "danger")
            return render_template("setup_profile.html", email=invite.email, group_name=invite.group_name, token=token)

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

        # Mark invite as used
        invite.used = True
        db.session.commit()

        # Auto-login the user
        login_user(user)
        flash(f"Welcome {user.first_name}! Your account is ready.", "success")

        # Redirect to dashboard (renders member_dashboard.html for member)
        return redirect(url_for("dashboard"))

    return render_template("setup_profile.html", email=invite.email, group_name=invite.group_name, token=token)


@app.route("/invite_member", methods=["GET", "POST"])
@login_required
@leader_required
def invite_member():
    # Debugging: Check if the user is logged in and their role
    print("User logged in:", current_user.is_authenticated)
    print("User role:", current_user.role)

    if current_user.role != "leader":
        flash("Leader access only.", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "GET":
        return render_template("invite_member.html")

    # POST request
    email = request.form.get("email", "").strip().lower()

    # Check if user already exists or has a pending invite
    user_exists = User.query.filter(func.lower(User.email) == email).first()
    invite_exists = Invite.query.filter(func.lower(Invite.email) == email, Invite.used == False).first()

    if user_exists or invite_exists:
        flash("User already exists or already invited.", "warning")
        return redirect(url_for("invite_member"))

    # Create an invite
    token = secrets.token_urlsafe(32)
    invite = Invite(email=email, group_name=current_user.group_name, token=token)
    db.session.add(invite)
    db.session.commit()

    # 🔹 Use your Ngrok URL here
    ngrok_url = "https://unascertainable-theocratically-kathie.ngrok-free.dev"
    invite_link = f"{ngrok_url}/register/{token}"

    try:
        # Email HTML content
        html_body = f"""
        <html>
          <body style="font-family: Arial, sans-serif; line-height:1.6; color:#333;">
            <div style="max-width:600px; margin:auto; padding:20px; border:1px solid #ddd; border-radius:8px;">
              <h2 style="color:#4F46E5;">You're Invited!</h2>
              <p>Hello,</p>
              <p>You have been invited to join the group <strong>{current_user.group_name}</strong> in our Loan Management System.</p>
              <p style="text-align:center; margin:30px 0;">
                <a href="{invite_link}" 
                   style="background-color:#4F46E5; color:#fff; text-decoration:none; padding:12px 24px; border-radius:6px; display:inline-block;">
                  Click Here to Register
                </a>
              </p>
              <p>If you did not expect this email, you can safely ignore it.</p>
              <p>Thank you,<br>Loan Management System</p>
            </div>
          </body>
        </html>
        """

        # Send the email
        msg = Message(
            subject="You're invited to join a group",
            recipients=[email],
            sender="mathumarylyne@gmail.com"
        )
        msg.html = html_body
        mail.send(msg)

        flash(f"Invitation sent to {email}.", "success")
        print(f"Invitation sent to {email} with token {token}")

    except Exception as e:
        flash(f"Failed to send email: {e}", "danger")
        print("Email error:", e)

    return redirect(url_for("dashboard"))


@app.route("/request_loan", methods=["GET", "POST"])
@login_required
def request_loan():
    if request.method == "POST":
        # Get form data
        loan_amount = request.form.get("loan_amount")
        income_annum = request.form.get("income_annum")
        loan_term = request.form.get("loan_term")
        cibil_score = request.form.get("cibil_score")
        self_employed = request.form.get("self_employed")

        # Optional: Convert to correct types
        try:
            loan_amount = float(loan_amount)
            income_annum = float(income_annum)
            loan_term = int(loan_term)
            cibil_score = int(cibil_score)
        except ValueError:
            flash("Please enter valid numeric values.", "danger")
            return render_template("request_loan.html")

        # Create a new Loan object (replace with your Loan model)
        new_loan = Loan(
            user_id=current_user.id,
            amount=loan_amount,
            income_annum=income_annum,
            term_years=loan_term,
            cibil_score=cibil_score,
            self_employed=self_employed,
            status="pending"  # default status
        )

        db.session.add(new_loan)
        db.session.commit()

        flash("Loan request submitted successfully!", "success")
        return redirect(url_for("dashboard"))

    # GET request → render the form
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
            login_user(user)
            flash(f"Welcome back, {user.first_name}!", "success")
            # Redirect all users to /dashboard — it will render the correct template
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))
    
    return render_template("login.html")


@app.route("/test")
def test():
    return render_template("test.html")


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

    # Fetch contributions for the user
    contributions = Contribution.query.filter_by(user_id=current_user.id).order_by(Contribution.date.desc()).all()

    # For leader, fetch all group members and contributions
    members = []
    pending_invites = []
    if current_user.role == "leader":
        members = User.query.filter_by(group_name=group_name).all()
        contributions = Contribution.query.join(User).filter(User.group_name == group_name).order_by(Contribution.date.desc()).all()
        pending_invites = Invite.query.filter_by(group_name=group_name, used=False).all()
        return render_template(
            "leader_dashboard.html",
            current_user=current_user,
            members=members,
            contributions=contributions,
            pending_invites=pending_invites
        )

    # For members
    loans = []  # If you have a Loan model, replace with real query
    stats = {
        "total_loans": 0,       # Or compute actual stats
        "total_users": 0,
        "recent_activity": []
    }

    return render_template(
        "member_dashboard.html",
        current_user=current_user,
        contributions=contributions,
        loans=loans,
        stats=stats
    )


if __name__ == "__main__":
    app.run(debug=True)
