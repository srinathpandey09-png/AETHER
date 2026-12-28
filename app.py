import os
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timezone
from functools import wraps
from urllib.parse import urlparse

from flask import Flask, request, redirect, url_for, flash, render_template_string, abort, jsonify, Response, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf.csrf import CSRFProtect, CSRFError
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, default_limits=["300 per day", "60 per hour"], storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"))

def utcnow():
    return datetime.now(timezone.utc)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="researcher", nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    @property
    def is_admin(self):
        return self.role in ("admin", "superadmin")
    @property
    def is_superadmin(self):
        return self.role == "superadmin"
    def set_password(self, value):
        self.password_hash = generate_password_hash(value)
    def check_password(self, value):
        return check_password_hash(self.password_hash, value)
    profile = db.relationship("ResearcherProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")

class ResearcherProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    display_name = db.Column(db.String(120))
    account_type = db.Column(db.String(40), default="Other")
    institution = db.Column(db.String(180))
    field_of_study = db.Column(db.String(120))
    country = db.Column(db.String(80))
    bio = db.Column(db.Text)
    website = db.Column(db.String(255))
    orcid = db.Column(db.String(19))
    preferred_language = db.Column(db.String(5), default="en", nullable=False)
    theme = db.Column(db.String(10), default="dark", nullable=False)
    profile_visibility = db.Column(db.String(12), default="public", nullable=False)
    timezone_name = db.Column(db.String(60), default="UTC", nullable=False)
    font_scale = db.Column(db.Integer, default=100, nullable=False)
    reduce_motion = db.Column(db.Boolean, default=False, nullable=False)
    user = db.relationship("User", back_populates="profile")

class Investigation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    abstract = db.Column(db.Text, nullable=False)
    discipline = db.Column(db.String(60), nullable=False)
    status = db.Column(db.String(20), default="open", nullable=False)
    visibility = db.Column(db.String(20), default="public", nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    author = db.relationship("User", backref="investigations")
    observations = db.relationship("Observation", backref="investigation", cascade="all, delete-orphan")
    evidence_items = db.relationship("Evidence", backref="investigation", cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="investigation", cascade="all, delete-orphan")

class Observation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    body = db.Column(db.Text, nullable=False)
    discipline = db.Column(db.String(60), nullable=False)
    visibility = db.Column(db.String(20), default="public", nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    investigation_id = db.Column(db.Integer, db.ForeignKey("investigation.id"))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    author = db.relationship("User", backref="observations")

class Evidence(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False)
    source_url = db.Column(db.String(1000))
    evidence_type = db.Column(db.String(30), default="supporting")
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    investigation_id = db.Column(db.Integer, db.ForeignKey("investigation.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    author = db.relationship("User")

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.Text, nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    investigation_id = db.Column(db.Integer, db.ForeignKey("investigation.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    author = db.relationship("User")

class Report(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    target_type = db.Column(db.String(30), nullable=False)
    target_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text, nullable=False)
    reporter_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(20), default="open", nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    action = db.Column(db.String(100), nullable=False)
    target = db.Column(db.String(200), nullable=False)
    detail = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    actor = db.relationship("User")

def log_action(action, target, detail=""):
    db.session.add(AuditLog(actor_id=current_user.id if current_user.is_authenticated else None,
                            action=action, target=str(target), detail=detail))

def create_app():
    app = Flask(__name__)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "")
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Set a strong SECRET_KEY environment variable before starting AETHER.")
    db_url = os.environ.get("DATABASE_URL", "sqlite:///aether.db")
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)
    if db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "false").lower() == "true"
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "login"
    login_manager.login_message = "Sign in to continue."
    csrf.init_app(app)
    limiter.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.before_request
    def enforce_account_status():
        if current_user.is_authenticated and not current_user.is_active:
            logout_user()
            flash("ACCOUNT ACCESS SUSPENDED — Your AETHER account is currently unavailable because an administrator has suspended access. If you believe this is an error, contact the AETHER administration team.", "error")
            return redirect(url_for("login"))

    with app.app_context():
        db.create_all()
        bootstrap_superadmin()

    @app.context_processor
    def inject_globals():
        profile = current_user.profile if current_user.is_authenticated else None
        language = profile.preferred_language if profile else session.get("language", "en")
        theme = profile.theme if profile else session.get("theme", "dark")
        font_scale = profile.font_scale if profile else 100
        reduce_motion = profile.reduce_motion if profile else False
        return {"year": utcnow().year, "disciplines": DISCIPLINES, "languages": LANGUAGES,
                "site_language": language, "site_theme": theme,
                "site_font_scale": font_scale, "site_reduce_motion": reduce_motion}

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    @app.get("/icon.svg")
    def site_icon():
        return Response(SVG_ICON, mimetype="image/svg+xml")

    @app.get("/favicon.ico")
    def legacy_favicon():
        return Response(SVG_ICON, mimetype="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"})

    @app.post("/language")
    def set_language():
        language = request.form.get("language", "en")
        if language not in LANGUAGES:
            abort(400)
        session["language"] = language
        if current_user.is_authenticated:
            profile = current_user.profile or ResearcherProfile(user=current_user)
            profile.preferred_language = language
            db.session.add(profile)
            db.session.commit()
        return redirect(request.referrer or url_for("home"))

    @app.post("/theme")
    def toggle_theme():
        profile = current_user.profile if current_user.is_authenticated else None
        current = profile.theme if profile else session.get("theme", "dark")
        theme = "light" if current == "dark" else "dark"
        session["theme"] = theme
        if current_user.is_authenticated:
            profile = profile or ResearcherProfile(user=current_user)
            profile.theme = theme
            db.session.add(profile)
            db.session.commit()
        return redirect(request.referrer or url_for("home"))

    @app.route("/")
    def home():
        featured = Investigation.query.filter_by(visibility="public").order_by(Investigation.created_at.desc()).limit(3).all()
        counts = {"investigations": Investigation.query.filter_by(visibility="public").count(),
                  "observations": Observation.query.filter_by(visibility="public").count(),
                  "researchers": User.query.filter_by(is_active=True).count()}
        return page(HOME, 'AETHER — The Open Research Commons', featured=featured, counts=counts)

    @app.route("/about")
    def about():
        return page(ABOUT, "About AETHER — The Open Research Commons")

    @app.route("/discover")
    def discover():
        q = request.args.get("q", "").strip()
        discipline = request.args.get("discipline", "")
        query = Investigation.query.filter_by(visibility="public")
        if q:
            query = query.filter(db.or_(Investigation.title.ilike(f"%{q}%"), Investigation.abstract.ilike(f"%{q}%")))
        if discipline in DISCIPLINES:
            query = query.filter_by(discipline=discipline)
        items = query.order_by(Investigation.created_at.desc()).limit(100).all()
        return page(DISCOVER, 'Discover — AETHER', items=items, q=q, selected=discipline)

    @app.route("/investigation/<int:item_id>")
    def investigation(item_id):
        item = db.get_or_404(Investigation, item_id)
        if item.visibility != "public" and not (current_user.is_authenticated and (current_user.is_admin or current_user.id == item.author_id)):
            abort(404)
        can_view_private = current_user.is_authenticated and (current_user.is_admin or current_user.id == item.author_id)
        observation_query = Observation.query.filter_by(investigation_id=item.id)
        if not can_view_private:
            observation_query = observation_query.filter_by(visibility="public")
        observations = observation_query.order_by(Observation.created_at.desc()).all()
        evidence = Evidence.query.filter_by(investigation_id=item.id).order_by(Evidence.created_at.desc()).all()
        comments = Comment.query.filter_by(investigation_id=item.id).order_by(Comment.created_at.asc()).all()
        return page(DETAIL, item.title + ' — AETHER', item=item, observations=observations, evidence=evidence, comments=comments)

    @app.route("/observations")
    def observations_feed():
        items = Observation.query.filter_by(visibility="public").order_by(Observation.created_at.desc()).limit(100).all()
        return page(OBSERVATIONS, "Field observations — AETHER", items=items)

    @app.route("/observe", methods=["GET", "POST"])
    @login_required
    def observe():
        if request.method == "POST":
            title, body = request.form.get("title", "").strip(), request.form.get("body", "").strip()
            discipline = request.form.get("discipline", "")
            if not title or not body or discipline not in DISCIPLINES:
                flash("Please complete all fields.", "error")
            else:
                obj = Observation(title=title[:180], body=body, discipline=discipline, author_id=current_user.id)
                db.session.add(obj); db.session.commit()
                flash("Your observation has been added to the research commons.", "success")
                return redirect(url_for("discover"))
        return page(OBSERVE, 'Record an observation — AETHER')

    @app.route("/investigation/new", methods=["GET", "POST"])
    @login_required
    def new_investigation():
        if request.method == "POST":
            title, abstract = request.form.get("title", "").strip(), request.form.get("abstract", "").strip()
            discipline = request.form.get("discipline", "")
            if not title or not abstract or discipline not in DISCIPLINES:
                flash("Please complete all fields.", "error")
            else:
                import re, secrets
                slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:150] or "inquiry"
                slug += "-" + secrets.token_hex(3)
                obj = Investigation(title=title[:180], slug=slug, abstract=abstract, discipline=discipline, author_id=current_user.id)
                db.session.add(obj); db.session.commit()
                flash("Investigation opened. Invite others to examine the question.", "success")
                return redirect(url_for("investigation", item_id=obj.id))
        return page(NEW_INVESTIGATION, 'Open an investigation — AETHER')

    @app.route("/investigation/<int:item_id>/evidence", methods=["POST"])
    @login_required
    def add_evidence(item_id):
        item = db.get_or_404(Investigation, item_id)
        label, description = request.form.get("label", "").strip(), request.form.get("description", "").strip()
        kind = request.form.get("evidence_type", "supporting")
        if item.visibility != "public" or not label or not description or kind not in ("supporting", "counter"):
            abort(400)
        url = request.form.get("source_url", "").strip()
        if url and urlparse(url).scheme not in ("http", "https"):
            flash("Source links must begin with https:// or http://.", "error")
            return redirect(url_for("investigation", item_id=item.id))
        db.session.add(Evidence(label=label[:180], description=description, source_url=url[:1000], evidence_type=kind,
                                author_id=current_user.id, investigation_id=item.id))
        db.session.commit()
        flash("Evidence submitted for the shared record.", "success")
        return redirect(url_for("investigation", item_id=item.id))

    @app.route("/investigation/<int:item_id>/comment", methods=["POST"])
    @login_required
    def add_comment(item_id):
        item = db.get_or_404(Investigation, item_id)
        body = request.form.get("body", "").strip()
        if item.visibility != "public" or not body or len(body) > 3000:
            abort(400)
        db.session.add(Comment(body=body, author_id=current_user.id, investigation_id=item.id))
        db.session.commit()
        flash("Discussion added.", "success")
        return redirect(url_for("investigation", item_id=item.id))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("discover"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if len(username) < 3 or len(username) > 40 or len(password) < 12 or "@" not in email:
                flash("Use a username of 3–40 characters, a valid email and a password of at least 12 characters.", "error")
            elif User.query.filter(db.or_(User.username == username, User.email == email)).first():
                flash("That username or email is already registered.", "error")
            else:
                user = User(username=username, email=email, role="researcher")
                user.set_password(password)
                profile = ResearcherProfile(user=user,
                    display_name=request.form.get("display_name", "").strip()[:120] or username,
                    account_type=request.form.get("account_type", "Student"),
                    institution=request.form.get("institution", "").strip()[:180] or None,
                    field_of_study=request.form.get("field_of_study", "").strip()[:120] or None,
                    country=request.form.get("country", "").strip()[:80] or None,
                    preferred_language=request.form.get("preferred_language", "en") if request.form.get("preferred_language", "en") in LANGUAGES else "en")
                db.session.add(user); db.session.add(profile); db.session.commit()
                login_user(user)
                flash("Welcome to AETHER. Your research journey begins here.", "success")
                return redirect(url_for("discover"))
        return page(AUTH, 'Join AETHER', mode='register')

    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        profile = current_user.profile or ResearcherProfile(user=current_user)
        if request.method == "POST":
            fields = {
                "display_name": (120, "display_name"),
                "institution": (180, "institution"),
                "field_of_study": (120, "field_of_study"),
                "country": (80, "country"),
                "bio": (1200, "bio"),
                "website": (255, "website"),
                "orcid": (19, "orcid"),
            }
            for field, (limit, attr) in fields.items():
                value = request.form.get(field, "").strip()
                if len(value) > limit:
                    flash("A profile field exceeds its permitted length.", "error")
                    return redirect(url_for("profile"))
                setattr(profile, attr, value or None)
            account_type = request.form.get("account_type", "Other")
            if account_type not in ("Student", "Researcher", "Educator", "Independent researcher", "Professional", "Institutional member", "Other"):
                abort(400)
            profile.account_type = account_type
            if profile.website and urlparse(profile.website).scheme not in ("http", "https"):
                flash("Website links must begin with https:// or http://.", "error")
                return redirect(url_for("profile"))
            if profile.orcid and not __import__("re").fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", profile.orcid):
                flash("Enter a valid ORCID format: 0000-0000-0000-0000.", "error")
                return redirect(url_for("profile"))
            db.session.add(profile)
            log_action("profile_updated", f"user:{current_user.id}")
            db.session.commit()
            flash("Researcher profile updated.", "success")
            return redirect(url_for("profile"))
        return page(PROFILE_EDIT, "Researcher profile — AETHER", researcher_profile=profile)

    @app.route("/u/<username>")
    def public_profile(username):
        user = User.query.filter_by(username=username, is_active=True).first_or_404()
        profile = user.profile
        if profile and profile.profile_visibility == "private" and not (current_user.is_authenticated and (current_user.id == user.id or current_user.is_admin)):
            abort(404)
        return page(PUBLIC_PROFILE, (profile.display_name if profile and profile.display_name else user.username) + " — AETHER", researcher=user, researcher_profile=profile)

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        profile = current_user.profile or ResearcherProfile(user=current_user)
        if request.method == "POST":
            language = request.form.get("preferred_language", "en")
            theme = request.form.get("theme", "dark")
            visibility = request.form.get("profile_visibility", "public")
            zone = request.form.get("timezone_name", "UTC").strip()
            try:
                font_scale = int(request.form.get("font_scale", "100"))
            except ValueError:
                font_scale = 100
            if language not in LANGUAGES or theme not in ("dark", "light") or visibility not in ("public", "private") or not 80 <= font_scale <= 125 or len(zone) > 60:
                abort(400)
            profile.preferred_language, profile.theme = language, theme
            profile.profile_visibility, profile.timezone_name = visibility, zone or "UTC"
            profile.font_scale = font_scale
            profile.reduce_motion = request.form.get("reduce_motion") == "on"
            session["language"], session["theme"] = language, theme
            db.session.add(profile)
            log_action("preferences_updated", f"user:{current_user.id}")
            db.session.commit()
            flash("Preferences saved.", "success")
            return redirect(url_for("settings"))
        return page(SETTINGS, "Settings — AETHER", researcher_profile=profile)

    @app.route("/my-work")
    @login_required
    def my_work():
        investigations = Investigation.query.filter_by(author_id=current_user.id).order_by(Investigation.created_at.desc()).all()
        observations = Observation.query.filter_by(author_id=current_user.id).order_by(Observation.created_at.desc()).all()
        evidence_items = Evidence.query.filter_by(author_id=current_user.id).order_by(Evidence.created_at.desc()).all()
        comments = Comment.query.filter_by(author_id=current_user.id).order_by(Comment.created_at.desc()).all()
        return page(MY_WORK, "My research — AETHER", investigations=investigations, observations=observations, evidence_items=evidence_items, comments=comments)

    @app.post("/my-work/investigation/<int:item_id>/delete")
    @login_required
    def delete_own_investigation(item_id):
        item = db.get_or_404(Investigation, item_id)
        if item.author_id != current_user.id: abort(403)
        if not current_user.check_password(request.form.get("password", "")):
            flash("Password verification failed. Your investigation was not deleted.", "error")
            return redirect(url_for("my_work"))
        title, target_id = item.title, item.id
        db.session.delete(item)
        log_action("own_investigation_deleted", "investigation:" + str(target_id), title)
        db.session.commit()
        flash("Your investigation and its linked records have been deleted.", "success")
        return redirect(url_for("my_work"))

    @app.post("/my-work/observation/<int:observation_id>/delete")
    @login_required
    def delete_own_observation(observation_id):
        obj = db.get_or_404(Observation, observation_id)
        if obj.author_id != current_user.id: abort(403)
        if not current_user.check_password(request.form.get("password", "")):
            flash("Password verification failed. Your observation was not deleted.", "error")
            return redirect(url_for("my_work"))
        target_id = obj.id
        db.session.delete(obj)
        log_action("own_observation_deleted", "observation:" + str(target_id), obj.title)
        db.session.commit()
        flash("Your observation has been deleted.", "success")
        return redirect(url_for("my_work"))

    @app.post("/my-work/evidence/<int:evidence_id>/delete")
    @login_required
    def delete_own_evidence(evidence_id):
        obj = db.get_or_404(Evidence, evidence_id)
        if obj.author_id != current_user.id: abort(403)
        if not current_user.check_password(request.form.get("password", "")):
            flash("Password verification failed. Your evidence was not deleted.", "error")
            return redirect(url_for("my_work"))
        target_id = obj.id
        db.session.delete(obj)
        log_action("own_evidence_deleted", "evidence:" + str(target_id), "Researcher deleted their own evidence contribution.")
        db.session.commit()
        flash("Your evidence contribution has been deleted.", "success")
        return redirect(url_for("my_work"))

    @app.post("/my-work/comment/<int:comment_id>/delete")
    @login_required
    def delete_own_comment(comment_id):
        obj = db.get_or_404(Comment, comment_id)
        if obj.author_id != current_user.id: abort(403)
        if not current_user.check_password(request.form.get("password", "")):
            flash("Password verification failed. Your comment was not deleted.", "error")
            return redirect(url_for("my_work"))
        target_id = obj.id
        db.session.delete(obj)
        log_action("own_comment_deleted", "comment:" + str(target_id), "Researcher deleted their own discussion contribution.")
        db.session.commit()
        flash("Your discussion contribution has been deleted.", "success")
        return redirect(url_for("my_work"))

    @app.post("/account/deactivate")
    @login_required
    def deactivate_account():
        if not current_user.check_password(request.form.get("password", "")):
            flash("Password verification failed. Your account remains active.", "error")
            return redirect(url_for("settings") + "#danger-zone")
        user_id = current_user.id
        current_user.is_active = False
        log_action("account_self_deactivated", "user:" + str(user_id), "Account holder temporarily deactivated this account.")
        db.session.commit()
        logout_user()
        session.clear()
        flash("Your account has been temporarily deactivated. Sign in again with your password whenever you are ready to reactivate it.", "success")
        return redirect(url_for("login"))

    @app.post("/account/delete")
    @login_required
    def delete_own_account():
        if not current_user.check_password(request.form.get("password", "")) or request.form.get("confirm_email", "").strip().lower() != current_user.email.lower():
            flash("Verification failed. Enter your current password and exact account email. No data has been deleted.", "error")
            return redirect(url_for("settings") + "#danger-zone")
        user_id, username = current_user.id, current_user.username
        user = db.session.get(User, user_id)
        logout_user()
        AuditLog.query.filter_by(actor_id=user_id).update({"actor_id": None}, synchronize_session=False)
        Report.query.filter_by(reporter_id=user_id).delete(synchronize_session=False)
        Comment.query.filter_by(author_id=user_id).delete(synchronize_session=False)
        Evidence.query.filter_by(author_id=user_id).delete(synchronize_session=False)
        Observation.query.filter_by(author_id=user_id).delete(synchronize_session=False)
        for item in Investigation.query.filter_by(author_id=user_id).all(): db.session.delete(item)
        db.session.flush()
        db.session.delete(user)
        db.session.add(AuditLog(actor_id=None, action="account_permanently_deleted", target="user:" + str(user_id), detail="Account holder deleted account: " + username))
        db.session.commit()
        session.clear()
        flash("Your AETHER account and authored research content have been permanently deleted.", "success")
        return redirect(url_for("home"))

    @app.route("/login", methods=["GET", "POST"])
    @limiter.limit("5 per minute")
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("admin_dashboard") if current_user.is_admin else url_for("discover"))
        if request.method == "POST":
            identity = request.form.get("identity", "").strip()
            user = User.query.filter(db.or_(User.username == identity, User.email == identity.lower())).first()
            if user and user.check_password(request.form.get("password", "")):
                if not user.is_active:
                    last_status = AuditLog.query.filter_by(target="user:" + str(user.id), action="account_status_changed").order_by(AuditLog.created_at.desc()).first()
                    if last_status and last_status.detail == "suspended":
                        flash("ACCOUNT ACCESS SUSPENDED — Your AETHER account has been temporarily suspended by an administrator. Sign-in is disabled while this restriction remains active. If you believe this is an error, contact the AETHER administration team and provide your username.", "error")
                        return page(AUTH, "Account access suspended — AETHER", mode="login")
                    user.is_active = True
                    log_action("account_reactivated_by_owner", "user:" + str(user.id), "Owner reactivated a temporarily deactivated account after password verification.")
                    db.session.commit()
                    flash("Your account has been reactivated. Welcome back to AETHER.", "success")
                login_user(user, remember=bool(request.form.get("remember")))
                return redirect(url_for("admin_dashboard") if user.is_admin else url_for("discover"))
            flash("Sign-in failed. Check your username/email and password.", "error")
        return page(AUTH, 'Sign in — AETHER', mode='login')

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        logout_user()
        flash("You have signed out.", "success")
        return redirect(url_for("home"))

    def admin_required(superadmin=False):
        def decorator(fn):
            @wraps(fn)
            @login_required
            def wrapped(*args, **kwargs):
                if not current_user.is_admin or (superadmin and not current_user.is_superadmin):
                    abort(403)
                return fn(*args, **kwargs)
            return wrapped
        return decorator

    @app.route("/admin")
    @admin_required()
    def admin_dashboard():
        stats = {"investigations": Investigation.query.count(), "observations": Observation.query.count(),
                 "researchers": User.query.count(), "active_users": User.query.filter_by(is_active=True).count(),
                 "admins": User.query.filter(User.role.in_(("admin", "superadmin"))).count(),
                 "reports": Report.query.filter_by(status="open").count(),
                 "evidence": Evidence.query.count(), "comments": Comment.query.count()}
        investigations = Investigation.query.order_by(Investigation.created_at.desc()).all()
        users = User.query.order_by(User.created_at.desc()).all()
        observations = Observation.query.order_by(Observation.created_at.desc()).all()
        evidence_items = Evidence.query.order_by(Evidence.created_at.desc()).all()
        comments = Comment.query.order_by(Comment.created_at.desc()).all()
        reports = Report.query.filter_by(status="open").order_by(Report.created_at.desc()).all()
        logs = AuditLog.query.order_by(AuditLog.created_at.desc()).all()
        return page(ADMIN, 'Command centre — AETHER', stats=stats, investigations=investigations, users=users, observations=observations, evidence_items=evidence_items, comments=comments, reports=reports, logs=logs)

    @app.post("/admin/investigation/<int:item_id>/visibility")
    @admin_required()
    def admin_visibility(item_id):
        item = db.get_or_404(Investigation, item_id)
        item.visibility = "private" if item.visibility == "public" else "public"
        log_action("visibility_changed", f"investigation:{item.id}", item.visibility)
        db.session.commit()
        flash(f"Investigation is now {item.visibility}.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/investigation/<int:item_id>/delete")
    @admin_required()
    def admin_delete_investigation(item_id):
        item = db.get_or_404(Investigation, item_id)
        title = item.title
        log_action("investigation_deleted", f"investigation:{item.id}", title)
        db.session.delete(item); db.session.commit()
        flash("Investigation and its attached records were deleted.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/user/<int:user_id>/status")
    @admin_required()
    def admin_user_status(user_id):
        user = db.get_or_404(User, user_id)
        if user.id == current_user.id or user.is_superadmin:
            abort(403)
        if user.is_admin and not current_user.is_superadmin:
            abort(403)
        requested = request.form.get("status")
        if requested not in ("active", "suspended"):
            abort(400)
        user.is_active = requested == "active"
        log_action("account_status_changed", f"user:{user.id}", requested)
        db.session.commit()
        flash("Account restored." if user.is_active else "Account suspended.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/user/<int:user_id>/delete")
    @admin_required()
    def admin_delete_user(user_id):
        user = db.get_or_404(User, user_id)
        if user.id == current_user.id or user.is_superadmin:
            abort(403)
        if user.is_admin and not current_user.is_superadmin:
            abort(403)
        username, target_id = user.username, user.id
        AuditLog.query.filter_by(actor_id=user.id).update({"actor_id": None}, synchronize_session=False)
        Report.query.filter_by(reporter_id=user.id).delete(synchronize_session=False)
        Comment.query.filter_by(author_id=user.id).delete(synchronize_session=False)
        Evidence.query.filter_by(author_id=user.id).delete(synchronize_session=False)
        Observation.query.filter_by(author_id=user.id).delete(synchronize_session=False)
        for investigation in Investigation.query.filter_by(author_id=user.id).all():
            db.session.delete(investigation)
        db.session.flush()
        db.session.delete(user)
        log_action("account_deleted", f"user:{target_id}", f"Deleted account: {username}")
        db.session.commit()
        flash("Account and its authored research records were permanently deleted.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/user/<int:user_id>/role")
    @admin_required(superadmin=True)
    def admin_user_role(user_id):
        user = db.get_or_404(User, user_id)
        role = request.form.get("role")
        if user.is_superadmin or role not in ("researcher", "admin"):
            abort(403)
        user.role = role
        log_action("role_changed", f"user:{user.id}", role)
        db.session.commit()
        flash("User role updated.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/report/<int:report_id>/resolve")
    @admin_required()
    def admin_resolve_report(report_id):
        report = db.get_or_404(Report, report_id)
        report.status = "resolved"
        log_action("report_resolved", f"report:{report.id}")
        db.session.commit()
        flash("Report marked as resolved.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/observation/<int:observation_id>/visibility", methods=["POST"])
    @admin_required()
    def admin_observation_visibility(observation_id):
        obj = db.get_or_404(Observation, observation_id)
        obj.visibility = "private" if obj.visibility == "public" else "public"
        log_action("observation_visibility_changed", f"observation:{obj.id}", obj.visibility)
        db.session.commit()
        flash(f"Observation is now {obj.visibility}.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/observation/<int:observation_id>/delete", methods=["POST"])
    @admin_required()
    def admin_delete_observation(observation_id):
        obj = db.get_or_404(Observation, observation_id)
        log_action("observation_deleted", f"observation:{obj.id}", obj.title)
        db.session.delete(obj); db.session.commit()
        flash("Observation deleted.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/evidence/<int:evidence_id>/delete", methods=["POST"])
    @admin_required()
    def admin_delete_evidence(evidence_id):
        obj = db.get_or_404(Evidence, evidence_id)
        log_action("evidence_deleted", f"evidence:{obj.id}", obj.label)
        db.session.delete(obj); db.session.commit()
        flash("Evidence deleted.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/comment/<int:comment_id>/delete", methods=["POST"])
    @admin_required()
    def admin_delete_comment(comment_id):
        obj = db.get_or_404(Comment, comment_id)
        log_action("comment_deleted", f"comment:{obj.id}")
        db.session.delete(obj); db.session.commit()
        flash("Comment deleted.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/report/<kind>/<int:target_id>", methods=["POST"])
    @login_required
    def report_item(kind, target_id):
        reason = request.form.get("reason", "").strip()
        if kind not in ("investigation", "observation", "evidence", "comment") or not reason or len(reason) > 2000:
            abort(400)
        targets = {
            "investigation": Investigation,
            "observation": Observation,
            "evidence": Evidence,
            "comment": Comment,
        }
        if db.session.get(targets[kind], target_id) is None:
            abort(404)
        db.session.add(Report(target_type=kind, target_id=target_id, reason=reason, reporter_id=current_user.id))
        db.session.commit()
        flash("Report submitted for administrator review.", "success")
        return redirect(request.referrer or url_for("discover"))

    @app.get("/manifest.webmanifest")
    def web_manifest():
        return jsonify({"name":"AETHER — The Open Research Commons","short_name":"AETHER","description":"An open research commons for questions, evidence and discovery.","start_url":"/","scope":"/","display":"standalone","background_color":"#070b14","theme_color":"#070b14","icons":[{"src":"/static/aether-icon.svg","sizes":"any","type":"image/svg+xml","purpose":"any"}]})

    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "service": "AETHER", "time": utcnow().isoformat()})

    @app.errorhandler(403)
    def forbidden(_):
        return page(ERROR, '403 — AETHER', code=403, message='This area is restricted.'), 403
    @app.errorhandler(404)
    def not_found(_):
        return page(ERROR, '404 — AETHER', code=404, message='This page is not in the observable universe.'), 404

    @app.errorhandler(CSRFError)
    def csrf_error(_):
        return page(ERROR, 'Security check — AETHER', code=400,
                    message='This form could not be verified. Refresh the page and submit it again. No account or research data was changed.'), 400
    return app

def bootstrap_superadmin():
    username = os.environ.get("ADMIN_USERNAME", "").strip()
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not (username and email and password):
        return
    if len(password) < 16:
        raise RuntimeError("ADMIN_PASSWORD must be at least 16 characters.")
    if len(username) < 3 or len(username) > 40 or "@" not in email:
        raise RuntimeError("ADMIN_USERNAME or ADMIN_EMAIL is invalid.")
    existing = User.query.filter(db.or_(User.username == username, User.email == email)).first()
    if existing:
        if existing.role != "superadmin":
            raise RuntimeError("Configured root administrator already exists without superadmin role. Resolve this manually; refusing privilege escalation.")
        return
    root = User(username=username, email=email, role="superadmin", is_active=True)
    root.set_password(password)
    db.session.add(root)
    db.session.commit()

DISCIPLINES = ["Arts & Humanities", "Biology", "Chemistry", "Computer Science", "Earth & Environment",
               "Economics", "Engineering", "Mathematics", "Medicine & Health", "Physics",
               "Psychology", "Social Sciences", "Interdisciplinary"]
LANGUAGES = {"en": "English", "hi": "हिन्दी", "es": "Español", "fr": "Français", "ar": "العربية"}
SVG_ICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#7ce9ed"/><stop offset="1" stop-color="#a995ff"/></linearGradient></defs><rect width="64" height="64" rx="18" fill="#091321"/><circle cx="32" cy="32" r="21" fill="none" stroke="url(#g)" stroke-width="1.7" opacity=".75"/><ellipse cx="32" cy="32" rx="27" ry="10" fill="none" stroke="#7ce9ed" stroke-width="1.3" transform="rotate(-34 32 32)"/><path d="M32 12l5.1 14.9L52 32l-14.9 5.1L32 52l-5.1-14.9L12 32l14.9-5.1z" fill="url(#g)"/><circle cx="51" cy="14" r="3" fill="#f4d69b"/></svg>"""

CSS = """
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root{--bg:#070b14;--panel:#0d1422;--panel2:#111c2d;--line:rgba(161,190,230,.13);--text:#edf4ff;--muted:#91a2bc;--cyan:#7ce9ed;--violet:#a995ff;--gold:#f4d69b;--green:#a3e6c1}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:radial-gradient(ellipse at 80% -10%,rgba(87,104,190,.18),transparent 42%),radial-gradient(ellipse at 10% 30%,rgba(45,185,188,.07),transparent 35%),var(--bg);color:var(--text);font-family:Manrope, sans-serif;line-height:1.65;min-height:100vh}body:before{content:"";position:fixed;inset:0;pointer-events:none;opacity:.18;background-image:linear-gradient(rgba(130,165,215,.06) 1px,transparent 1px),linear-gradient(90deg,rgba(130,165,215,.06) 1px,transparent 1px);background-size:54px 54px;mask-image:linear-gradient(to bottom,black,transparent 85%);z-index:-1}
a{color:inherit;text-decoration:none}button,input,textarea,select{font:inherit}.wrap{width:min(1160px,calc(100% - 44px));margin:auto}.nav{height:78px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);position:relative;z-index:5}.brand{display:flex;gap:12px;align-items:center;font:700 20px 'Space Grotesk';letter-spacing:.2em}.sigil{width:34px;height:34px;border:1px solid rgba(124,233,237,.5);border-radius:11px;display:grid;place-items:center;color:var(--cyan);box-shadow:0 0 25px #7ce9ed25}.links{display:flex;gap:25px;align-items:center;color:var(--muted);font-size:13px}.links a:hover{color:var(--cyan)}.btn{border:1px solid rgba(124,233,237,.35);border-radius:999px;padding:11px 18px;color:var(--text);background:linear-gradient(120deg,rgba(124,233,237,.13),rgba(169,149,255,.12));cursor:pointer;display:inline-flex;gap:9px;align-items:center;justify-content:center;transition:.25s}.btn:hover{transform:translateY(-2px);border-color:var(--cyan);box-shadow:0 8px 30px #7ce9ed1c}.btn.primary{background:linear-gradient(110deg,#8cebed,#b7a7ff);color:#07101b;border:0;font-weight:800}.btn.danger{border-color:#ff8c9b55;color:#ff9ba8}.eyebrow{font:500 11px 'DM Mono';letter-spacing:.22em;text-transform:uppercase;color:var(--cyan)}h1,h2,h3{font-family:'Space Grotesk';line-height:1.13;letter-spacing:-.035em}h1{font-size:clamp(44px,7vw,84px);margin:18px 0}h2{font-size:clamp(29px,4vw,44px)}h3{font-size:21px}.muted{color:var(--muted)}.hero{padding:105px 0 80px;position:relative;overflow:hidden}.hero-grid{display:grid;grid-template-columns:1.2fr .8fr;gap:60px;align-items:center}.hero p{max-width:620px;color:#a9b8cd;font-size:17px}.hero h1 span{background:linear-gradient(95deg,#effaff 10%,#7ce9ed 48%,#b6a5ff 92%);background-clip:text;color:transparent}.orbital{height:390px;position:relative;display:grid;place-items:center}.orbit{position:absolute;border:1px solid rgba(124,233,237,.24);border-radius:50%;animation:spin 26s linear infinite}.orbit.one{width:330px;height:330px}.orbit.two{width:245px;height:245px;animation-direction:reverse;animation-duration:19s;border-color:#ae9cff44}.orbit.three{width:160px;height:160px;animation-duration:13s}.orbit:after{content:"";position:absolute;width:8px;height:8px;border-radius:50%;background:var(--cyan);box-shadow:0 0 20px var(--cyan);top:18%;left:12%}.core{width:112px;height:112px;border-radius:32px;display:grid;place-items:center;background:radial-gradient(circle at 30% 20%,#273e58,#101b2c 65%);border:1px solid #7ce9ed66;box-shadow:0 0 80px #7ce9ed26,inset 0 0 30px #7ce9ed13;font:700 42px 'Space Grotesk';color:var(--cyan);animation:pulse 4s ease-in-out infinite}.float-label{position:absolute;font:10px 'DM Mono';color:#a7bdd2;letter-spacing:.12em}.fl1{top:12%;right:0}.fl2{bottom:13%;left:0}.fl3{bottom:24%;right:3%}@keyframes spin{to{transform:rotate(360deg)}}@keyframes pulse{50%{transform:scale(1.06);box-shadow:0 0 100px #7ce9ed3c}}@keyframes rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:translateY(0)}}.reveal{animation:rise .8s both}.section{padding:70px 0}.section-head{display:flex;align-items:end;justify-content:space-between;gap:20px;margin-bottom:28px}.stats{display:grid;grid-template-columns:repeat(3,1fr);border:1px solid var(--line);border-radius:20px;background:#0d14228c;overflow:hidden}.stat{padding:25px 30px;border-right:1px solid var(--line)}.stat:last-child{border:0}.stat strong{display:block;font:600 32px 'Space Grotesk';color:var(--cyan)}.stat span{font:10px 'DM Mono';letter-spacing:.13em;color:var(--muted);text-transform:uppercase}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:17px}.card{border:1px solid var(--line);background:linear-gradient(145deg,#111b2bdb,#0b1220e8);border-radius:19px;padding:23px;transition:.28s;position:relative;overflow:hidden}.card:hover{transform:translateY(-5px);border-color:#7ce9ed55;box-shadow:0 18px 45px #0005}.card:before{content:"";position:absolute;width:130px;height:130px;right:-75px;top:-75px;border-radius:50%;background:#7ce9ed0c;filter:blur(3px)}.tag{font:10px 'DM Mono';text-transform:uppercase;letter-spacing:.13em;color:var(--cyan)}.card h3{margin:12px 0}.card p{color:var(--muted);font-size:13px}.meta{font:10px 'DM Mono';color:#7f92ad;margin-top:18px}.searchbar,.field{background:#0c1524;border:1px solid var(--line);border-radius:12px;color:var(--text);padding:13px 15px;width:100%;outline:none}.searchbar:focus,.field:focus{border-color:#7ce9ed88;box-shadow:0 0 0 3px #7ce9ed12}.form-card{max-width:680px;margin:65px auto;padding:34px;border:1px solid var(--line);border-radius:22px;background:#0e1726}.form-card label{display:block;margin:16px 0 7px;color:#bdcce0;font-size:12px}.form-card textarea{min-height:150px;resize:vertical}.flash{padding:12px 16px;border-radius:12px;margin:14px 0;background:#162c36;border:1px solid #7ce9ed44;color:#c5f8f2;font-size:13px}.flash.error{background:#301b27;border-color:#ff8c9b55;color:#ffc1ca}.toolbar{display:flex;gap:12px;flex-wrap:wrap;margin:20px 0}.table-wrap{overflow:auto;border:1px solid var(--line);border-radius:16px}.table{width:100%;border-collapse:collapse;min-width:680px;font-size:12px}.table th,.table td{text-align:left;padding:13px 15px;border-bottom:1px solid var(--line);vertical-align:middle}.table th{font:10px 'DM Mono';color:var(--muted);text-transform:uppercase;letter-spacing:.1em}.inline{display:inline}.small{font-size:11px}.pill{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:4px 9px;color:var(--muted);font:10px 'DM Mono'}.panel{border:1px solid var(--line);border-radius:18px;background:#0e1726;padding:22px;margin:20px 0}.footer{border-top:1px solid var(--line);padding:35px 0;color:#7789a2;font-size:11px;margin-top:70px}.footer .wrap{display:flex;justify-content:space-between;gap:20px}.admin-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:13px}.admin-stat{padding:20px;border:1px solid var(--line);border-radius:15px;background:#101a2a}.admin-stat strong{font:600 30px 'Space Grotesk';display:block;color:var(--cyan)}.admin-stat span{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.12em}.action-form{display:inline-flex;gap:5px;align-items:center}.action-form button{font-size:10px;padding:6px 9px}.empty{padding:40px;text-align:center;color:var(--muted);border:1px dashed var(--line);border-radius:18px}.section-title{display:flex;justify-content:space-between;align-items:center;gap:15px}.prose{white-space:pre-wrap;color:#c2cede}.split{display:grid;grid-template-columns:1fr 300px;gap:25px}.mobile-menu{display:none}
@media(max-width:850px){.hero-grid{grid-template-columns:1fr}.orbital{height:280px}.orbit.one{width:260px;height:260px}.orbit.two{width:195px;height:195px}.orbit.three{width:130px;height:130px}.cards{grid-template-columns:repeat(2,1fr)}.admin-grid{grid-template-columns:repeat(2,1fr)}.split{grid-template-columns:1fr}.links{gap:12px}}@media(max-width:600px){.wrap{width:min(100% - 30px,1160px)}.nav{height:auto;min-height:70px;flex-wrap:wrap;padding:13px 0}.links{width:100%;justify-content:space-between;flex-wrap:wrap;padding:10px 0 2px;font-size:11px}.hero{padding:70px 0 45px}.hero-grid{gap:20px}.orbital{height:240px}.cards{grid-template-columns:1fr}.stats{grid-template-columns:1fr}.stat{border-right:0;border-bottom:1px solid var(--line)}.stat:last-child{border-bottom:0}.admin-grid{grid-template-columns:repeat(2,1fr)}.form-card{padding:23px;margin:35px auto}.section{padding:45px 0}.footer .wrap{display:block}.section-head{display:block}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation-duration:.01ms!important;animation-iteration-count:1!important;scroll-behavior:auto!important;transition:none!important}}
:root{font-size:var(--font-scale,100%)}
.nav{height:76px}.nav-right{display:flex;align-items:center;gap:16px}.menu-toggle{width:48px;height:46px;border:1px solid var(--line);border-radius:15px;background:var(--panel);display:flex;flex-direction:column;justify-content:center;align-items:center;gap:5px;cursor:pointer}.menu-toggle span{display:block;width:19px;height:2px;background:var(--text);border-radius:2px}
.drawer-backdrop{position:fixed;inset:0;background:rgba(2,7,15,.62);backdrop-filter:blur(5px);z-index:30;opacity:0;visibility:hidden;transition:.25s}.site-drawer{position:fixed;z-index:31;top:0;right:0;height:100dvh;width:min(390px,90vw);overflow:auto;padding:26px;background:var(--panel);border-left:1px solid var(--line);box-shadow:-24px 0 70px #0004;transform:translateX(105%);transition:transform .3s}.drawer-open .site-drawer{transform:translateX(0)}.drawer-open .drawer-backdrop{opacity:1;visibility:visible}.drawer-head{display:flex;align-items:center;justify-content:space-between;padding-bottom:20px;border-bottom:1px solid var(--line)}.drawer-close{width:38px;height:38px;border:1px solid var(--line);border-radius:12px;background:var(--panel2);color:var(--text);font-size:25px}.drawer-section{display:grid;gap:8px;padding:22px 0;border-bottom:1px solid var(--line)}.drawer-section>a{display:block;padding:11px 12px;border-radius:11px;color:var(--text)}.drawer-section>a:hover{background:var(--panel2);color:var(--cyan)}.drawer-label{font:10px 'DM Mono';letter-spacing:.17em;color:var(--muted)}.drawer-section label{display:block;font-size:12px;color:var(--muted);margin:5px 0}.drawer-theme,.drawer-signout{width:100%;margin-top:12px}
.settings-page{max-width:900px}.settings-card{max-width:850px;margin:28px 0;padding:30px;background:var(--panel);border:1px solid var(--line);border-radius:20px}.danger-zone{max-width:850px;margin:28px 0;padding:28px;border:1px solid rgba(220,75,91,.4);border-radius:20px;background:rgba(120,32,48,.045)}.danger-zone h2,.danger-zone h3{color:#d94d60}.danger-action{border-top:1px solid rgba(220,75,91,.2);padding:20px 0}.danger-action p{font-size:13px;color:var(--muted)}.danger-action .field{max-width:420px;margin:7px 0}.danger-action label{display:block;font-size:12px;color:var(--text);margin:10px 0 5px}
body[data-theme="light"]{--bg:#f4f7fc;--panel:#fff;--panel2:#eaf0f8;--line:rgba(30,53,83,.18);--text:#142238;--muted:#52647d;--cyan:#087e91;background:#f4f7fc;color:#142238}body[data-theme="light"] .card,body[data-theme="light"] .panel,body[data-theme="light"] .form-card,body[data-theme="light"] .admin-stat,body[data-theme="light"] .site-drawer,body[data-theme="light"] .settings-card{background:#fff;color:#142238}body[data-theme="light"] .card p,body[data-theme="light"] .prose,body[data-theme="light"] .hero p{color:#40536d}body[data-theme="light"] .meta,body[data-theme="light"] .footer{color:#586b84}body[data-theme="light"] .field,body[data-theme="light"] .searchbar,body[data-theme="light"] .language-select{background:#fff;color:#142238;border-color:#bdcadd}body[data-theme="light"] .form-card label,body[data-theme="light"] .danger-action label{color:#263b56}body[data-theme="light"] .table th{color:#52647d}body[data-theme="light"] .table td{color:#24364e}body[data-theme="light"] .eyebrow,body[data-theme="light"] .tag{color:#087e91}body[data-theme="light"] .hero h1 span{background:linear-gradient(95deg,#253c5a 10%,#087e91 48%,#6250b5 92%);background-clip:text;color:transparent}body[data-theme="light"] .btn{color:#142238;background:#edf4f8;border-color:#aabccc}body[data-theme="light"] .btn.primary{background:linear-gradient(110deg,#087e91,#7666c4);color:#fff}body[data-theme="light"] .btn.danger{color:#a3263b;border-color:#d98c98;background:#fff7f8}body[data-theme="light"] .drawer-section>a{color:#142238}body[data-theme="light"] .flash{background:#e8f7f3;color:#145c4d;border-color:#9dd9c9}body[data-theme="light"] .flash.error{background:#fff0f1;color:#922a3c;border-color:#efb5be}@media(max-width:600px){.nav{height:70px;min-height:70px;padding:0}.settings-card,.danger-zone{padding:20px}}
.sigil{width:40px;height:40px;border:1px solid rgba(124,233,237,.42);border-radius:14px;display:grid;place-items:center;background:linear-gradient(145deg,#14243a,#0a1423);box-shadow:0 0 28px #7ce9ed1c}.sigil img{width:40px;height:40px;display:block}
.language-select{width:auto;max-width:112px;background:#0c1524;border:1px solid var(--line);border-radius:10px;color:var(--text);padding:8px;font-size:11px}.icon-btn{width:36px;height:36px;border:1px solid var(--line);border-radius:12px;background:var(--panel);color:var(--gold);cursor:pointer;font-size:17px}
body[data-theme="light"]{--bg:#f3f6fb;--panel:#fff;--panel2:#e9eff7;--line:rgba(30,53,83,.15);--text:#17243a;--muted:#5d6d83;background:radial-gradient(ellipse at 80% -10%,rgba(104,123,200,.13),transparent 42%),var(--bg);color:var(--text)}
body[data-theme="light"] .card,body[data-theme="light"] .panel,body[data-theme="light"] .form-card,body[data-theme="light"] .admin-stat{background:linear-gradient(145deg,#fff,#f5f8fc);color:var(--text)}
body[data-theme="light"] .field,body[data-theme="light"] .language-select{background:#fff;color:#17243a}
html.reduce-motion *,html.reduce-motion *:before,html.reduce-motion *:after{animation-duration:.01ms!important;animation-iteration-count:1!important;scroll-behavior:auto!important;transition:none!important}
.about-hero{min-height:640px;display:grid;grid-template-columns:1.1fr .9fr;gap:45px;align-items:center;padding-top:85px;padding-bottom:75px}.about-kicker{font:500 12px 'DM Mono';letter-spacing:.18em;text-transform:uppercase;color:var(--gold);margin-top:32px}.about-hero h1{font-size:clamp(48px,7vw,86px);margin:20px 0}.about-hero h1 span{background:linear-gradient(100deg,var(--cyan),var(--violet));background-clip:text;color:transparent}.about-lead{font-size:17px;line-height:1.85;color:var(--muted);max-width:650px}.about-note{font:10px 'DM Mono';letter-spacing:.12em;color:var(--muted);margin-top:28px}.about-note i{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 14px var(--green);margin-right:10px}.about-visual{height:430px;position:relative;display:grid;place-items:center}.about-orbit{position:absolute;border:1px solid rgba(124,233,237,.3);border-radius:50%;transform:rotate(-28deg)}.ao-one{width:390px;height:180px;animation:about-rotate 24s linear infinite}.ao-two{width:320px;height:320px;border-color:#a995ff55;animation:about-rotate 30s linear infinite reverse}.ao-three{width:220px;height:220px;border-style:dashed;animation:about-rotate 40s linear infinite}.about-star{width:118px;height:118px;border-radius:36px;display:grid;place-items:center;background:radial-gradient(circle at 30% 20%,#2c5062,#101b2c 70%);border:1px solid #7ce9ed88;color:var(--cyan);font:700 60px 'Space Grotesk';box-shadow:0 0 90px #7ce9ed35}.about-node{position:absolute;font:10px 'DM Mono';letter-spacing:.16em;color:var(--muted);padding:8px 11px;border:1px solid var(--line);border-radius:30px;background:var(--panel)}.an-one{top:15%;left:2%}.an-two{right:0;top:48%}.an-three{bottom:12%;left:20%}@keyframes about-rotate{to{transform:rotate(332deg)}}.about-section{padding-top:90px;padding-bottom:90px;display:grid;grid-template-columns:.8fr 1.2fr;gap:60px}.about-heading h2,.about-process h2,.about-values h2,.about-boundaries h2,.about-contact h2{font-size:clamp(32px,4vw,50px);margin:15px 0}.about-heading p{max-width:430px}.about-explain p{color:var(--muted);font-size:15px;line-height:1.9}.about-explain .about-large{font:500 27px 'Space Grotesk';color:var(--text);line-height:1.45}.about-process{padding:90px 0;background:linear-gradient(130deg,rgba(124,233,237,.06),rgba(169,149,255,.07));border-block:1px solid var(--line)}.about-process h2{max-width:680px;margin:16px 0 35px}.about-steps{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.about-step{padding:24px;border:1px solid var(--line);border-radius:18px;background:var(--panel)}.about-step>span{font:11px 'DM Mono';color:var(--cyan)}.about-step>b{display:block;font-size:28px;color:var(--violet);margin:22px 0}.about-step h3{font-size:20px}.about-step p{font-size:13px;color:var(--muted);line-height:1.8}.about-disciplines{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}.about-disciplines div{padding:20px 22px;border:1px solid var(--line);border-radius:15px;background:var(--panel)}.about-disciplines b,.about-disciplines span{display:block}.about-disciplines b{font:600 16px 'Space Grotesk'}.about-disciplines span{font-size:12px;color:var(--muted);margin-top:6px}.about-values{padding:90px 0;background:var(--panel);border-block:1px solid var(--line)}.about-values-grid{display:grid;grid-template-columns:.8fr 1.2fr;gap:70px}.about-value-list article{padding:0 0 18px;margin-bottom:18px;border-bottom:1px solid var(--line)}.about-value-list strong{font:600 18px 'Space Grotesk'}.about-value-list p,.about-contact p{color:var(--muted);font-size:14px;line-height:1.8;margin-bottom:0}.about-boundary-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:28px 0}.about-boundary-grid article{border:1px solid var(--line);border-radius:18px;padding:24px;background:var(--panel)}.about-boundary-grid p{font-size:15px;line-height:1.8}.about-disclaimer{font-size:12px;max-width:850px}.about-contact{padding:65px 0;background:linear-gradient(110deg,rgba(124,233,237,.1),rgba(169,149,255,.1));border-block:1px solid var(--line)}.about-contact-inner{display:flex;justify-content:space-between;align-items:center;gap:35px}.about-contact-inner>div{max-width:560px}.about-email{display:grid;gap:8px;border:1px solid var(--line);border-radius:16px;padding:20px 24px;background:var(--panel);overflow-wrap:anywhere}.about-email span{font:10px 'DM Mono';letter-spacing:.15em;color:var(--cyan)}.about-email strong{font:600 17px 'Space Grotesk'}.about-final{text-align:center;padding-top:100px;padding-bottom:110px}.about-final h2{font-size:clamp(34px,5vw,58px);margin:18px 0 28px}.about-final h2:after{content:"";display:block;width:90px;height:2px;background:linear-gradient(90deg,var(--cyan),var(--violet));margin:25px auto 0}body[data-theme="light"] .about-step,body[data-theme="light"] .about-disciplines div,body[data-theme="light"] .about-boundary-grid article,body[data-theme="light"] .about-email{background:#fff}body[data-theme="light"] .about-explain p,body[data-theme="light"] .about-step p,body[data-theme="light"] .about-contact p{color:#465a74}
@media(max-width:850px){.about-hero{grid-template-columns:1fr;padding-top:60px}.about-visual{height:320px}.about-section,.about-values-grid{grid-template-columns:1fr;gap:25px}.about-steps{grid-template-columns:repeat(2,1fr)}.about-contact-inner{align-items:flex-start;flex-direction:column}}
@media(max-width:560px){.about-hero{padding-top:42px}.about-visual{height:250px}.ao-one{width:290px;height:140px}.ao-two{width:240px;height:240px}.ao-three{width:170px;height:170px}.about-steps,.about-disciplines,.about-boundary-grid{grid-template-columns:1fr}.about-section{padding-top:55px;padding-bottom:55px}.about-process,.about-values{padding:60px 0}.about-contact{padding:48px 0}.about-email{width:100%}}

"""

BASE = """<!doctype html><html lang="{{ site_language }}" dir="{{ 'rtl' if site_language=='ar' else 'ltr' }}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#070b14"><meta name="description" content="AETHER — an open research commons for questions, evidence and discovery."><link rel="icon" type="image/svg+xml" href="/static/aether-icon.svg?v=4"><link rel="shortcut icon" href="/static/aether-icon.svg?v=4" type="image/svg+xml"><link rel="apple-touch-icon" href="/static/aether-icon.svg?v=4"><link rel="manifest" href="/static/aether.webmanifest"><title>{{ title or 'AETHER — The Open Research Commons' }}</title><style>""" + CSS + """</style></head><body data-theme="{{ site_theme }}" style="--font-scale:{{ site_font_scale }}%"><div class="wrap"><nav class="nav"><a class="brand" href="/" aria-label="AETHER home"><span class="sigil" aria-hidden="true"><svg viewBox="0 0 64 64" width="34" height="34" role="img" focusable="false"><defs><linearGradient id="aether-mark-nav" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#7ce9ed"/><stop offset="1" stop-color="#a995ff"/></linearGradient></defs><circle cx="32" cy="32" r="21" fill="none" stroke="url(#aether-mark-nav)" stroke-width="1.7" opacity=".75"/><ellipse cx="32" cy="32" rx="27" ry="10" fill="none" stroke="#7ce9ed" stroke-width="1.3" transform="rotate(-34 32 32)"/><path d="M32 12l5.1 14.9L52 32l-14.9 5.1L32 52l-5.1-14.9L12 32l14.9-5.1z" fill="url(#aether-mark-nav)"/><circle cx="51" cy="14" r="3" fill="#f4d69b"/></svg></span>AETHER</a><div class="nav-right"><button class="menu-toggle" id="menuToggle" type="button" aria-label="Open navigation menu" aria-expanded="false"><span></span><span></span><span></span></button></div></nav><div class="drawer-backdrop" id="drawerBackdrop"></div><aside class="site-drawer" id="siteDrawer" aria-hidden="true"><div class="drawer-head"><span class="eyebrow">AETHER / NAVIGATION</span><button class="drawer-close" id="drawerClose" type="button" aria-label="Close menu">×</button></div><div class="drawer-section"><span class="drawer-label">EXPLORE</span><a href="/">Home</a><a href="/about">About AETHER</a><a href="/discover">Discover investigations</a><a href="/observations">Observations</a></div>{% if current_user.is_authenticated %}<div class="drawer-section"><span class="drawer-label">YOUR SPACE</span><a href="/u/{{ current_user.username }}">Public profile</a><a href="/profile">Edit profile</a><a href="/my-work">My research & work</a><a href="/settings">Settings</a>{% if current_user.is_admin %}<a href="/admin">Administrator control room</a>{% endif %}</div><div class="drawer-section"><span class="drawer-label">ACCOUNT</span><form method="post" action="/logout"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn drawer-signout" type="submit">Sign out</button></form></div>{% else %}<div class="drawer-section"><a href="/login">Sign in</a><a href="/register">Create researcher account</a></div>{% endif %}<div class="drawer-section"><span class="drawer-label">PREFERENCES</span><form method="post" action="/language"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Interface language</label><select name="language" class="field" onchange="this.form.submit()">{% for code,label in languages.items() %}<option value="{{ code }}" {% if site_language==code %}selected{% endif %}>{{ label }}</option>{% endfor %}</select></form><form method="post" action="/theme"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn drawer-theme" type="submit">Switch theme</button></form></div></aside>{% with messages=get_flashed_messages(with_categories=true) %}{% for category,message in messages %}<div class="flash {{ category }}">{{ message }}</div>{% endfor %}{% endwith %}</div>{{ content|safe }}<footer class="footer"><div class="wrap"><span>© {{ year }} AETHER · THE OPEN RESEARCH COMMONS · <a href="/about">About</a></span><span><a href="mailto:srinathpandey09@gmail.com">Contact the AETHER team</a> · Curiosity is a beginning. Evidence is a path.</span></div></footer><script src="/static/aether-i18n.js" defer></script><script>(function(){const b=document.body,o=document.getElementById("menuToggle"),c=document.getElementById("drawerClose"),d=document.getElementById("drawerBackdrop"),p=document.getElementById("siteDrawer");if(!o||!c||!d||!p)return;function show(){b.classList.add("drawer-open");o.setAttribute("aria-expanded","true");p.setAttribute("aria-hidden","false")}function hide(){b.classList.remove("drawer-open");o.setAttribute("aria-expanded","false");p.setAttribute("aria-hidden","true")}o.addEventListener("click",show);c.addEventListener("click",hide);d.addEventListener("click",hide);document.addEventListener("keydown",e=>{if(e.key==="Escape")hide()});})();document.querySelectorAll('form[data-confirm]').forEach(function(f){f.addEventListener('submit',function(e){if(!confirm(f.dataset.confirm)){e.preventDefault()}})});const T={en:{discover:'Discover',observations:'Observations',profile:'Profile',settings:'Settings',control:'Control room',signout:'Sign out',signin:'Sign in',join:'Join AETHER ↗'},hi:{discover:'खोजें',observations:'अवलोकन',profile:'प्रोफ़ाइल',settings:'सेटिंग्स',control:'प्रशासन कक्ष',signout:'साइन आउट',signin:'साइन इन',join:'AETHER से जुड़ें ↗'},es:{discover:'Descubrir',observations:'Observaciones',profile:'Perfil',settings:'Configuración',control:'Panel de control',signout:'Cerrar sesión',signin:'Iniciar sesión',join:'Unirse a AETHER ↗'},fr:{discover:'Découvrir',observations:'Observations',profile:'Profil',settings:'Paramètres',control:'Centre de contrôle',signout:'Déconnexion',signin:'Connexion',join:'Rejoindre AETHER ↗'},ar:{discover:'استكشف',observations:'الملاحظات',profile:'الملف الشخصي',settings:'الإعدادات',control:'مركز التحكم',signout:'تسجيل الخروج',signin:'تسجيل الدخول',join:'انضم إلى AETHER ↗'}};document.querySelectorAll('[data-i18n]').forEach(function(n){const v=(T[document.documentElement.lang]||T.en)[n.dataset.i18n];if(v)n.textContent=v});if({{ 'true' if site_reduce_motion else 'false' }})document.documentElement.classList.add('reduce-motion');document.documentElement.lang="{{ site_language }}";</script></body></html>"""

def page(content, title=None, **kwargs):
    return render_template_string(BASE, content=render_template_string(content, **kwargs), title=title)

ABOUT = """<main class="about-page">
<section class="about-hero wrap">
<div class="about-copy"><div class="eyebrow">AETHER / THE OPEN RESEARCH COMMONS</div><div class="about-kicker">A place for curious minds.</div><h1>Big questions.<br><span>Shared discovery.</span></h1>
<p class="about-lead">AETHER is a space where people can ask questions, explore ideas, record what they notice, and examine evidence together. You do not need to belong to a university or laboratory to begin thinking carefully about the world.</p>
<div class="toolbar"><a class="btn primary" href="/discover">Explore research ↗</a><a class="btn" href="/register">Join the commons</a></div><div class="about-note"><i></i> OPEN TO IDEAS · GROUNDED IN EVIDENCE · BUILT FOR LEARNING</div></div>
<div class="about-visual" aria-label="Orbital illustration representing shared inquiry"><div class="about-orbit ao-one"></div><div class="about-orbit ao-two"></div><div class="about-orbit ao-three"></div><div class="about-star">A</div><span class="about-node an-one">QUESTION</span><span class="about-node an-two">EVIDENCE</span><span class="about-node an-three">DISCOVERY</span></div>
</section>
<section class="wrap about-section"><div class="about-heading"><div class="eyebrow">01 / THE IDEA</div><h2>So, what is AETHER?</h2></div><div class="about-explain"><p class="about-large">Think of it as a shared notebook for serious curiosity.</p><p>Imagine noticing something interesting, wondering why it happens, and wanting to investigate it. AETHER gives that process a home. Members can open an investigation, add observations, share supporting or opposing evidence, and discuss what the information might mean.</p><p>It brings different fields of knowledge into one welcoming space. A question about mathematics can sit beside an observation about nature, a design problem, a historical puzzle, or a question about technology.</p></div></section>
<section class="about-process"><div class="wrap"><div class="eyebrow">02 / HOW IT WORKS</div><h2>From a question to a clearer picture.</h2><div class="about-steps">
<article class="about-step"><span>01</span><b>✳</b><h3>Ask a question</h3><p>Start with something you genuinely want to understand. Give your investigation a clear title, a field, and a short explanation.</p></article>
<article class="about-step"><span>02</span><b>⌁</b><h3>Record observations</h3><p>Describe what you noticed. Separate what you directly observed from what you think it might mean.</p></article>
<article class="about-step"><span>03</span><b>◇</b><h3>Examine evidence</h3><p>Add sources and reasoning. Include evidence that supports an idea as well as evidence that challenges it.</p></article>
<article class="about-step"><span>04</span><b>↗</b><h3>Discuss and refine</h3><p>Invite thoughtful discussion. Improve the question or conclusion when stronger information becomes available.</p></article>
</div></div></section>
<section class="wrap about-section"><div class="about-heading"><div class="eyebrow">03 / MANY WAYS TO EXPLORE</div><h2>One commons. Many disciplines.</h2><p class="muted">AETHER is interdisciplinary by design. You can explore a single subject or follow a question across several fields.</p></div><div class="about-disciplines">
<div><b>Mathematics & computing</b><span>Patterns, algorithms, logic and models</span></div><div><b>Natural sciences</b><span>Physics, chemistry, biology and Earth systems</span></div><div><b>Engineering & technology</b><span>Design, systems and practical problem-solving</span></div><div><b>Arts & humanities</b><span>History, language, philosophy and creative inquiry</span></div><div><b>Society & behaviour</b><span>Economics, psychology and social questions</span></div><div><b>Interdisciplinary work</b><span>Questions that cross traditional subject boundaries</span></div>
</div></section>
<section class="about-values"><div class="wrap about-values-grid"><div><div class="eyebrow">04 / WHAT MATTERS HERE</div><h2>Curiosity with responsibility.</h2><p class="muted">Open inquiry works best when it is careful, transparent and respectful.</p></div><div class="about-value-list">
<article><strong>Evidence before certainty</strong><p>Explain how you reached a conclusion. A confident statement is not a substitute for reliable evidence.</p></article>
<article><strong>Room for disagreement</strong><p>Counter-evidence and respectful criticism help ideas become stronger. Disagreement should address claims, not attack people.</p></article>
<article><strong>Clarity about limits</strong><p>Say what is known, what is uncertain, and what still needs to be tested. Correct mistakes when you find them.</p></article>
<article><strong>Respect for people and privacy</strong><p>Share responsibly. Do not publish private information, harmful material, or claims about people without a sound basis.</p></article>
</div></div></section>
<section class="wrap about-section about-boundaries"><div class="about-heading"><div class="eyebrow">05 / AN IMPORTANT DISTINCTION</div><h2>What AETHER is — and what it is not.</h2></div><div><div class="about-boundary-grid"><article><span class="tag">AETHER IS</span><p>A community space for sharing questions, observations, sources, reasoning and discussion across disciplines.</p></article><article><span class="tag">AETHER IS NOT</span><p>A university, laboratory, medical service, academic journal, or peer-review authority. A post on AETHER is not automatically verified or scientifically established.</p></article></div><p class="muted about-disclaimer">Readers should evaluate sources independently, especially before relying on information for medical, legal, financial, safety-critical or other high-stakes decisions. Authors remain responsible for the accuracy and lawful sharing of their contributions.</p></div></section>
<section class="about-contact"><div class="wrap about-contact-inner"><div><div class="eyebrow">06 / GET IN TOUCH</div><h2>Have a question or suggestion?</h2><p>For general enquiries, feedback, or help with the platform, write to the AETHER contact address.</p></div><a class="about-email" href="mailto:srinathpandey09@gmail.com"><span>EMAIL THE AETHER TEAM</span><strong>srinathpandey09@gmail.com ↗</strong></a></div></section>
<section class="wrap about-final"><div class="eyebrow">THE NEXT QUESTION IS YOURS</div><h2>Every meaningful discovery<br>begins with someone asking why.</h2><a class="btn primary" href="/register">Begin exploring AETHER ↗</a></section></main>"""

HOME = """<main class="wrap"><section class="hero"><div class="hero-grid"><div class="reveal"><div class="eyebrow">A living atlas of human inquiry · 01 / ∞</div><h1>Questions are<br>the <span>beginning.</span></h1><p>AETHER is an open research commons where curious minds turn observations into investigations, test ideas against evidence, and build knowledge across disciplines.</p><div class="toolbar"><a class="btn primary" href="/discover">Explore the commons ↗</a><a class="btn" href="/register">Contribute an idea</a></div><div class="muted small">OPEN KNOWLEDGE · SHARED EVIDENCE · INTERDISCIPLINARY DISCOVERY</div></div><div class="orbital"><div class="orbit one"></div><div class="orbit two"></div><div class="orbit three"></div><div class="core">A</div><span class="float-label fl1">SIGNAL / 001</span><span class="float-label fl2">IDEAS IN ORBIT</span><span class="float-label fl3">DISCOVERY ENGINE</span></div></div></section><section class="section"><div class="stats"><div class="stat"><strong>{{ counts.investigations }}</strong><span>Open investigations</span></div><div class="stat"><strong>{{ counts.observations }}</strong><span>Shared observations</span></div><div class="stat"><strong>{{ counts.researchers }}</strong><span>Researchers</span></div></div></section><section class="section"><div class="section-head"><div><div class="eyebrow">Recently opened</div><h2>Ideas worth examining.</h2></div><a class="btn" href="/discover">View all ↗</a></div>{% if featured %}<div class="cards">{% for item in featured %}<a class="card" href="/investigation/{{ item.id }}"><span class="tag">{{ item.discipline }}</span><h3>{{ item.title }}</h3><p>{{ item.abstract[:145] }}{% if item.abstract|length > 145 %}…{% endif %}</p><div class="meta">OPENED BY {{ item.author.username|upper }} · {{ item.created_at.strftime('%d %b %Y') }}</div></a>{% endfor %}</div>{% else %}<div class="empty">The first investigation is waiting to be opened. <a href="/register">Start one ↗</a></div>{% endif %}</section><section class="section"><div class="eyebrow">The AETHER method</div><h2>From a small observation<br>to a larger understanding.</h2><div class="cards"><div class="card"><span class="tag">01 / Notice</span><h3>Observe carefully.</h3><p>Record patterns, anomalies and questions from the world around you.</p></div><div class="card"><span class="tag">02 / Investigate</span><h3>Make the question testable.</h3><p>Open an investigation and invite perspectives beyond your own discipline.</p></div><div class="card"><span class="tag">03 / Examine</span><h3>Let evidence speak.</h3><p>Contribute sources, supporting evidence and counter-evidence. Revise when warranted.</p></div></div></section></main>"""

DISCOVER = """<main class="wrap section"><div class="eyebrow">The research commons / index</div><h1 style="font-size:clamp(40px,6vw,66px)">Explore the unknown.</h1><p class="muted">Search open investigations across the disciplines. Every good question is welcome; every claim deserves examination.</p><form class="toolbar" method="get"><input class="searchbar" style="max-width:450px" name="q" value="{{ q }}" placeholder="Search questions, ideas, fields…"><select class="field" style="max-width:240px" name="discipline"><option value="">All disciplines</option>{% for d in disciplines %}<option {% if selected==d %}selected{% endif %}>{{ d }}</option>{% endfor %}</select><button class="btn primary">Search ↗</button></form><div class="section-head"><span class="tag">{{ items|length }} RESULTS</span>{% if current_user.is_authenticated %}<a class="btn" href="/investigation/new">＋ Open investigation</a>{% else %}<a class="btn" href="/register">Contribute ↗</a>{% endif %}</div>{% if items %}<div class="cards">{% for item in items %}<a class="card" href="/investigation/{{ item.id }}"><span class="tag">{{ item.discipline }}</span><h3>{{ item.title }}</h3><p>{{ item.abstract[:175] }}{% if item.abstract|length>175 %}…{% endif %}</p><div class="meta">{{ item.author.username }} · {{ item.created_at.strftime('%d %b %Y') }}</div></a>{% endfor %}</div>{% else %}<div class="empty">No investigations match this search yet. Try another term or open a new question.</div>{% endif %}</main>"""

OBSERVATIONS = """<main class="wrap section"><div class="eyebrow">Field notes / public record</div><h1 style="font-size:clamp(40px,6vw,66px)">Small details.<br><span style="color:var(--cyan)">New directions.</span></h1><p class="muted">A public stream of observations contributed by the AETHER community.</p><div class="toolbar"><a class="btn primary" href="/observe">＋ Add an observation</a></div>{% if items %}<div class="cards">{% for o in items %}<article class="card"><span class="tag">{{ o.discipline }}</span><h3>{{ o.title }}</h3><p>{{ o.body[:250] }}{% if o.body|length>250 %}…{% endif %}</p><div class="meta">{{ o.author.username }} · {{ o.created_at.strftime("%d %b %Y") }}</div></article>{% endfor %}</div>{% else %}<div class="empty">No public observations yet. Be the first to contribute one.</div>{% endif %}</main>"""

AUTH = """<main class="wrap"><section class="form-card"><div class="eyebrow">AETHER / ACCESS</div><h2>{{ 'Create your researcher profile' if mode=='register' else 'Welcome back.' }}</h2><p class="muted">{{ 'Join a global commons of curiosity and careful inquiry.' if mode=='register' else 'Return to the questions you are exploring.' }}</p><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}">{% if mode=='register' %}<label>Username</label><input class="field" name="username" required minlength="3" maxlength="40" autocomplete="username"><label>Display name</label><input class="field" name="display_name" maxlength="120" autocomplete="name"><label>Researcher category</label><select class="field" name="account_type"><option>Student</option><option>Researcher</option><option>Educator</option><option>Independent researcher</option><option>Professional</option><option>Institutional member</option><option>Other</option></select><label>Institution / organisation (optional)</label><input class="field" name="institution" maxlength="180"><label>Field of study (optional)</label><input class="field" name="field_of_study" maxlength="120"><label>Country (optional)</label><input class="field" name="country" maxlength="80"><label>Preferred language</label><select class="field" name="preferred_language">{% for code,label in languages.items() %}<option value="{{ code }}">{{ label }}</option>{% endfor %}</select><label>Email address</label><input class="field" type="email" name="email" required autocomplete="email">{% else %}<label>Username or email</label><input class="field" name="identity" required autocomplete="username">{% endif %}<label>Password</label><input class="field" type="password" name="password" required minlength="{{ 12 if mode=='register' else 1 }}" autocomplete="{{ 'new-password' if mode=='register' else 'current-password' }}">{% if mode=='login' %}<label><input type="checkbox" name="remember"> Keep me signed in</label>{% endif %}<div class="toolbar"><button class="btn primary">{{ 'Create account ↗' if mode=='register' else 'Sign in ↗' }}</button></div></form><p class="muted small">{% if mode=='register' %}Already a member? <a href="/login">Sign in</a>.{% else %}New to AETHER? <a href="/register">Create a profile</a>.{% endif %}</p></section></main>"""

OBSERVE = """<main class="wrap"><section class="form-card"><div class="eyebrow">Field notes / contribution</div><h2>Record an observation.</h2><p class="muted">A clear observation can become the seed of an investigation.</p><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Observation title</label><input class="field" name="title" maxlength="180" required><label>Discipline</label><select class="field" name="discipline">{% for d in disciplines %}<option>{{ d }}</option>{% endfor %}</select><label>What did you observe?</label><textarea class="field" name="body" required></textarea><div class="toolbar"><button class="btn primary">Add to commons ↗</button></div></form></section></main>"""

NEW_INVESTIGATION = """<main class="wrap"><section class="form-card"><div class="eyebrow">Research protocol / new inquiry</div><h2>Open an investigation.</h2><p class="muted">State the question clearly. Leave room for others to challenge, refine and extend it.</p><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Working title</label><input class="field" name="title" maxlength="180" required><label>Primary discipline</label><select class="field" name="discipline">{% for d in disciplines %}<option>{{ d }}</option>{% endfor %}</select><label>Question, context and initial hypothesis</label><textarea class="field" name="abstract" required></textarea><div class="toolbar"><button class="btn primary">Open investigation ↗</button></div></form></section></main>"""

DETAIL = """<main class="wrap section"><a class="muted small" href="/discover">← Back to discovery</a><div class="section" style="padding-bottom:15px"><div class="eyebrow">{{ item.discipline }} / INVESTIGATION #{{ '%04d'|format(item.id) }}</div><h1 style="font-size:clamp(38px,6vw,65px)">{{ item.title }}</h1><p class="muted">Opened by {{ item.author.username }} · {{ item.created_at.strftime('%d %B %Y') }}</p><div class="panel prose">{{ item.abstract }}</div></div><div class="split"><div><div class="section-title"><h2>Evidence ledger</h2><span class="pill">{{ evidence|length }} entries</span></div>{% for e in evidence %}<div class="card" style="margin:12px 0"><span class="tag">{{ 'COUNTER-EVIDENCE' if e.evidence_type=='counter' else 'SUPPORTING EVIDENCE' }}</span><h3>{{ e.label }}</h3><p>{{ e.description }}</p>{% if e.source_url %}<a class="small" style="color:var(--cyan)" href="{{ e.source_url }}" target="_blank" rel="noopener noreferrer">Open source ↗</a>{% endif %}<div class="meta">CONTRIBUTED BY {{ e.author.username }}</div></div>{% else %}<div class="empty">No evidence has been submitted yet.</div>{% endfor %}{% if current_user.is_authenticated %}<div class="panel"><h3>Contribute evidence</h3><form method="post" action="/investigation/{{ item.id }}/evidence"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label class="small">Entry title</label><input class="field" name="label" required><label class="small">Type</label><select class="field" name="evidence_type"><option value="supporting">Supporting evidence</option><option value="counter">Counter-evidence</option></select><label class="small">Description and reasoning</label><textarea class="field" name="description" required></textarea><label class="small">Source URL (optional)</label><input class="field" type="url" name="source_url" placeholder="https://…"><div class="toolbar"><button class="btn primary">Submit evidence</button></div></form></div>{% endif %}<h2>Observations</h2>{% for o in observations %}<div class="panel"><span class="tag">{{ o.discipline }}</span><h3>{{ o.title }}</h3><p class="prose">{{ o.body }}</p><div class="meta">{{ o.author.username }}</div></div>{% else %}<div class="empty">No linked observations yet.</div>{% endfor %}</div><aside><div class="panel"><div class="eyebrow">Discussion</div><h3>Think together.</h3>{% if current_user.is_authenticated %}<form method="post" action="/investigation/{{ item.id }}/comment"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><textarea class="field" name="body" maxlength="3000" required placeholder="Add a considered comment…"></textarea><div class="toolbar"><button class="btn">Post comment</button></div></form>{% else %}<p class="muted small">Sign in to join the discussion.</p><a class="btn" href="/login">Sign in</a>{% endif %}{% for c in comments %}<div style="border-top:1px solid var(--line);padding:12px 0"><div class="small">{{ c.author.username }}</div><p class="muted small">{{ c.body }}</p></div>{% endfor %}</div></aside></div></main>"""

ADMIN = """<main class="wrap section"><div class="eyebrow">AETHER / ROOT CONTROL ROOM</div><div class="section-title"><div><h1 style="font-size:clamp(38px,5vw,60px)">Command centre.</h1><p class="muted">Signed in as {{ current_user.username }} · <span class="pill">{{ 'SUPER ADMINISTRATOR' if current_user.is_superadmin else 'ADMINISTRATOR' }}</span></p></div><span class="tag">SYSTEM AUTHORITY / ACTIVE</span></div><div class="admin-grid">{% for key,label in [('investigations','Investigations'),('observations','Observations'),('researchers','Accounts'),('reports','Open reports')] %}<div class="admin-stat"><strong>{{ stats[key] }}</strong><span>{{ label }}</span></div>{% endfor %}</div><section class="section"><div class="section-title"><h2>Investigations</h2><span class="pill">Visibility & removal</span></div><div class="table-wrap"><table class="table"><tr><th>Title / author</th><th>Discipline</th><th>Visibility</th><th>Controls</th></tr>{% for i in investigations %}<tr><td><a href="/investigation/{{ i.id }}">{{ i.title }}</a><div class="muted small">{{ i.author.username }}</div></td><td>{{ i.discipline }}</td><td><span class="pill">{{ i.visibility }}</span></td><td><form class="action-form" method="post" action="/admin/investigation/{{ i.id }}/visibility"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn">Make {{ 'private' if i.visibility=='public' else 'public' }}</button></form><form class="action-form" data-confirm="Permanently delete this investigation and its linked records?" method="post" action="/admin/investigation/{{ i.id }}/delete"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn danger">Delete</button></form></td></tr>{% else %}<tr><td colspan="4">No investigations yet.</td></tr>{% endfor %}</table></div></section><section class="section"><div class="section-title"><h2>Observations</h2><span class="pill">Content moderation</span></div><div class="table-wrap"><table class="table"><tr><th>Observation</th><th>Author</th><th>Visibility</th><th>Action</th></tr>{% for o in observations %}<tr><td>{{ o.title }}</td><td>{{ o.author.username }}</td><td>{{ o.visibility }}</td><td><form class="action-form" method="post" action="/admin/observation/{{ o.id }}/visibility"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn">Make {{ 'private' if o.visibility=='public' else 'public' }}</button></form><form class="action-form" data-confirm="Permanently delete this observation?" method="post" action="/admin/observation/{{ o.id }}/delete"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn danger">Delete</button></form></td></tr>{% else %}<tr><td colspan="4">No observations yet.</td></tr>{% endfor %}</table></div></section><section class="section"><div class="section-title"><h2>Evidence & discussions</h2><span class="pill">Moderation</span></div><div class="table-wrap"><table class="table"><tr><th>Evidence</th><th>Type</th><th>Investigation</th><th>Action</th></tr>{% for e in evidence_items %}<tr><td>{{ e.label }}</td><td>{{ e.evidence_type }}</td><td>{{ e.investigation.title }}</td><td><form class="action-form" data-confirm="Delete this evidence record?" method="post" action="/admin/evidence/{{ e.id }}/delete"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn danger">Delete</button></form></td></tr>{% else %}<tr><td colspan="4">No evidence records.</td></tr>{% endfor %}</table></div><div class="table-wrap" style="margin-top:14px"><table class="table"><tr><th>Discussion comment</th><th>Author</th><th>Action</th></tr>{% for c in comments %}<tr><td>{{ c.body[:140] }}</td><td>{{ c.author.username }}</td><td><form class="action-form" data-confirm="Delete this discussion comment?" method="post" action="/admin/comment/{{ c.id }}/delete"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn danger">Delete</button></form></td></tr>{% else %}<tr><td colspan="3">No discussion comments.</td></tr>{% endfor %}</table></div></section><section class="section"><div class="section-title"><h2>Researcher accounts</h2><span class="pill">Account oversight</span></div><div class="table-wrap"><table class="table"><tr><th>Researcher</th><th>Role</th><th>Status</th><th>Controls</th></tr>{% for u in users %}<tr><td>{{ u.username }}<div class="muted small">{{ u.email }}</div>{% if u.profile %}<div class="muted small">{{ u.profile.display_name or '' }} · {{ u.profile.account_type or '' }} · {{ u.profile.country or '' }}</div><div class="muted small">{{ u.profile.institution or '' }} · {{ u.profile.field_of_study or '' }}</div><a class="small" href="/u/{{ u.username }}">View profile ↗</a>{% endif %}</td><td>{{ u.role }}</td><td>{{ 'Active' if u.is_active else 'Suspended' }}</td><td>{% if not u.is_superadmin %}<form class="action-form" data-confirm="{{ 'Suspend this account?' if u.is_active else 'Restore this account?' }}" method="post" action="/admin/user/{{ u.id }}/status"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><input type="hidden" name="status" value="{{ 'suspended' if u.is_active else 'active' }}"><button class="btn">{{ 'Suspend' if u.is_active else 'Restore' }}</button></form><form class="action-form" data-confirm="PERMANENTLY DELETE this account and its authored investigations, observations, evidence and comments? This cannot be undone." method="post" action="/admin/user/{{ u.id }}/delete"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn danger">Delete account</button></form>{% if current_user.is_superadmin %}<form class="action-form" method="post" action="/admin/user/{{ u.id }}/role"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><select class="field" style="width:auto;padding:5px" name="role"><option value="researcher" {% if u.role=='researcher' %}selected{% endif %}>Researcher</option><option value="admin" {% if u.role=='admin' %}selected{% endif %}>Admin</option></select><button class="btn">Set role</button></form>{% endif %}{% else %}<span class="pill">Protected root</span>{% endif %}</td></tr>{% endfor %}</table></div></section><section class="section"><div class="section-title"><h2>Reports queue</h2><span class="pill">Community safety</span></div><div class="table-wrap"><table class="table"><tr><th>Target</th><th>Reason</th><th>Submitted</th><th>Action</th></tr>{% for r in reports %}<tr><td>{{ r.target_type }} #{{ r.target_id }}</td><td>{{ r.reason }}</td><td>{{ r.created_at.strftime('%d %b %Y') }}</td><td><form method="post" action="/admin/report/{{ r.id }}/resolve"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="btn">Resolve</button></form></td></tr>{% else %}<tr><td colspan="4">No open reports.</td></tr>{% endfor %}</table></div></section><section class="section"><h2>Recent audit trail</h2><div class="table-wrap"><table class="table"><tr><th>Time</th><th>Administrator</th><th>Action</th><th>Target</th><th>Details</th></tr>{% for l in logs %}<tr><td>{{ l.created_at.strftime('%d %b %H:%M') }}</td><td>{{ l.actor.username if l.actor else 'System' }}</td><td>{{ l.action }}</td><td>{{ l.target }}</td><td>{{ l.detail or '—' }}</td></tr>{% else %}<tr><td colspan="5">No actions recorded yet.</td></tr>{% endfor %}</table></div></section></main>"""

PROFILE_EDIT = """<main class="wrap section"><section class="form-card"><div class="eyebrow">AETHER / RESEARCHER IDENTITY</div><h1 style="font-size:42px">Your profile.</h1><p class="muted">Build a clear academic identity. Share only what you want public.</p><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Display name</label><input class="field" name="display_name" maxlength="120" value="{{ researcher_profile.display_name or current_user.username }}"><label>Researcher category</label><select class="field" name="account_type">{% for v in ['Student','Researcher','Educator','Independent researcher','Professional','Institutional member','Other'] %}<option {% if researcher_profile.account_type==v %}selected{% endif %}>{{ v }}</option>{% endfor %}</select><label>Institution</label><input class="field" name="institution" maxlength="180" value="{{ researcher_profile.institution or '' }}"><label>Field of study</label><input class="field" name="field_of_study" maxlength="120" value="{{ researcher_profile.field_of_study or '' }}"><label>Country</label><input class="field" name="country" maxlength="80" value="{{ researcher_profile.country or '' }}"><label>Biography</label><textarea class="field" name="bio" maxlength="1200">{{ researcher_profile.bio or '' }}</textarea><label>Website / portfolio</label><input class="field" type="url" name="website" maxlength="255" value="{{ researcher_profile.website or '' }}"><label>ORCID iD</label><input class="field" name="orcid" maxlength="19" value="{{ researcher_profile.orcid or '' }}" placeholder="0000-0000-0000-0000"><div class="toolbar"><button class="btn primary">Save profile</button><a class="btn" href="/u/{{ current_user.username }}">View public profile</a></div></form></section></main>"""
PUBLIC_PROFILE = """<main class="wrap section"><div class="eyebrow">AETHER / RESEARCHER DIRECTORY</div><section class="panel"><span class="tag">{{ researcher_profile.account_type if researcher_profile else 'AETHER MEMBER' }}</span><h1 style="font-size:clamp(38px,6vw,64px)">{{ (researcher_profile.display_name if researcher_profile else None) or researcher.username }}</h1><p class="muted">@{{ researcher.username }} · Joined {{ researcher.created_at.strftime('%B %Y') }}</p>{% if researcher_profile and researcher_profile.bio %}<p class="prose">{{ researcher_profile.bio }}</p>{% endif %}<div class="cards"><div class="card"><span class="tag">FIELD</span><h3>{{ researcher_profile.field_of_study if researcher_profile and researcher_profile.field_of_study else 'Not specified' }}</h3></div><div class="card"><span class="tag">INSTITUTION</span><h3>{{ researcher_profile.institution if researcher_profile and researcher_profile.institution else 'Independent' }}</h3></div><div class="card"><span class="tag">COUNTRY</span><h3>{{ researcher_profile.country if researcher_profile and researcher_profile.country else 'Not specified' }}</h3></div></div>{% if researcher_profile and researcher_profile.website %}<p><a class="btn" href="{{ researcher_profile.website }}" target="_blank" rel="noopener noreferrer">Website ↗</a></p>{% endif %}{% if researcher_profile and researcher_profile.orcid %}<p class="muted small">ORCID: {{ researcher_profile.orcid }}</p>{% endif %}{% if current_user.is_authenticated and current_user.id==researcher.id %}<div class="toolbar"><a class="btn primary" href="/profile">Edit profile</a><a class="btn" href="/settings">Preferences</a></div>{% endif %}</section><section class="section"><h2>Public investigations</h2><div class="cards">{% for item in researcher.investigations if item.visibility=='public' %}<a class="card" href="/investigation/{{ item.id }}"><span class="tag">{{ item.discipline }}</span><h3>{{ item.title }}</h3><p>{{ item.abstract[:160] }}</p></a>{% else %}<div class="empty">No public investigations yet.</div>{% endfor %}</div></section></main>"""
SETTINGS = """<main class="wrap section settings-page"><div class="eyebrow">AETHER / PERSONAL CONTROL</div><h1 style="font-size:clamp(38px,5vw,58px)">Settings.</h1><p class="muted">Your language, appearance, accessibility and account choices.</p><section class="form-card settings-card"><h2>Interface & accessibility</h2><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Interface language</label><select class="field" name="preferred_language">{% for code,label in languages.items() %}<option value="{{ code }}" {% if researcher_profile.preferred_language==code %}selected{% endif %}>{{ label }}</option>{% endfor %}</select><label>Appearance</label><select class="field" name="theme"><option value="dark" {% if researcher_profile.theme=='dark' %}selected{% endif %}>Dark observatory</option><option value="light" {% if researcher_profile.theme=='light' %}selected{% endif %}>Light studio</option></select><label>Profile visibility</label><select class="field" name="profile_visibility"><option value="public" {% if researcher_profile.profile_visibility=='public' %}selected{% endif %}>Public</option><option value="private" {% if researcher_profile.profile_visibility=='private' %}selected{% endif %}>Private</option></select><label>Time zone (IANA name)</label><input class="field" name="timezone_name" maxlength="60" value="{{ researcher_profile.timezone_name or 'UTC' }}" placeholder="Asia/Kolkata"><label>Text size · {{ researcher_profile.font_scale }}%</label><input class="field" type="range" name="font_scale" min="80" max="125" step="5" value="{{ researcher_profile.font_scale }}"><label><input type="checkbox" name="reduce_motion" {% if researcher_profile.reduce_motion %}checked{% endif %}> Reduce animations and motion</label><div class="toolbar"><button class="btn primary">Save settings</button><a class="btn" href="/profile">Edit profile</a><a class="btn" href="/my-work">My work</a></div></form></section><section class="danger-zone" id="danger-zone"><div class="eyebrow">ACCOUNT / IRREVERSIBLE ACTIONS</div><h2>Danger Zone</h2><p class="muted">These actions affect your account and research. Read carefully before proceeding.</p><div class="danger-action"><h3>Temporarily deactivate account</h3><p>Your account will be signed out and hidden from the active researcher directory. Your research records remain stored. Sign in again with your password to reactivate, unless an administrator has separately suspended your account.</p><form method="post" action="/account/deactivate" data-confirm="Temporarily deactivate your AETHER account? Your research will remain stored."><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Confirm your current password</label><input class="field" type="password" name="password" autocomplete="current-password" required><button class="btn danger" type="submit">Temporarily deactivate</button></form></div><div class="danger-action"><h3>Permanently delete account</h3><p>This permanently removes your account, profile, investigations you authored, observations, evidence and comments. This action cannot be undone.</p><form method="post" action="/account/delete" data-confirm="FINAL CONFIRMATION: permanently delete your AETHER account and authored research? This cannot be undone."><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Confirm your current password</label><input class="field" type="password" name="password" autocomplete="current-password" required><label>Enter your registered email exactly</label><input class="field" type="email" name="confirm_email" autocomplete="email" required><button class="btn danger" type="submit">Permanently delete my account</button></form></div></section></main>"""
MY_WORK = """<main class="wrap section"><div class="eyebrow">AETHER / YOUR RESEARCH ARCHIVE</div><h1 style="font-size:clamp(38px,5vw,60px)">My research & work.</h1><p class="muted">Manage investigations and contributions published under your account.</p><section class="section"><div class="section-title"><h2>My investigations</h2><a class="btn primary" href="/investigation/new">＋ New investigation</a></div><div class="cards">{% for item in investigations %}<article class="card"><span class="tag">{{ item.discipline }} · {{ item.visibility }}</span><h3><a href="/investigation/{{ item.id }}">{{ item.title }}</a></h3><p>{{ item.abstract[:180] }}</p><form method="post" action="/my-work/investigation/{{ item.id }}/delete" data-confirm="Permanently delete this investigation and all its linked records?"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label class="small">Password to confirm</label><input class="field" type="password" name="password" required autocomplete="current-password"><button class="btn danger">Delete investigation</button></form></article>{% else %}<div class="empty">You have not opened an investigation yet.</div>{% endfor %}</div></section><section class="section"><div class="section-title"><h2>My observations</h2><a class="btn" href="/observe">＋ Add observation</a></div><div class="cards">{% for item in observations %}<article class="card"><span class="tag">{{ item.discipline }} · {{ item.visibility }}</span><h3>{{ item.title }}</h3><p>{{ item.body[:180] }}</p><form method="post" action="/my-work/observation/{{ item.id }}/delete" data-confirm="Permanently delete this observation?"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label class="small">Password to confirm</label><input class="field" type="password" name="password" required autocomplete="current-password"><button class="btn danger">Delete observation</button></form></article>{% else %}<div class="empty">You have not published an observation yet.</div>{% endfor %}</div></section><section class="section"><h2>My evidence contributions</h2><div class="cards">{% for item in evidence_items %}<article class="card"><span class="tag">{{ item.evidence_type }} · {{ item.investigation.title }}</span><h3>{{ item.label }}</h3><p>{{ item.description[:180] }}</p><form method="post" action="/my-work/evidence/{{ item.id }}/delete" data-confirm="Delete this evidence contribution?"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label class="small">Password to confirm</label><input class="field" type="password" name="password" required autocomplete="current-password"><button class="btn danger">Delete evidence</button></form></article>{% else %}<div class="empty">No evidence contributions yet.</div>{% endfor %}</div></section><section class="section"><h2>My discussion contributions</h2><div class="cards">{% for item in comments %}<article class="card"><span class="tag">DISCUSSION · {{ item.investigation.title }}</span><p>{{ item.body[:240] }}</p><form method="post" action="/my-work/comment/{{ item.id }}/delete" data-confirm="Delete this discussion contribution?"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label class="small">Password to confirm</label><input class="field" type="password" name="password" required autocomplete="current-password"><button class="btn danger">Delete comment</button></form></article>{% else %}<div class="empty">No discussion contributions yet.</div>{% endfor %}</div></section></main>"""

ERROR = """<main class="wrap section"><div class="eyebrow">AETHER / SYSTEM RESPONSE</div><h1>{{ code }}</h1><h2>{{ message }}</h2><a class="btn" href="/">Return to observatory ↗</a></main>"""

app = create_app()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
