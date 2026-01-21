from flask import Flask, render_template, request, redirect, url_for, jsonify, abort, flash, send_from_directory
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from sqlalchemy import create_engine, select, func, and_, text
from sqlalchemy.orm import sessionmaker, scoped_session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import config as cfg
from models import Base, User, Vehicle, Vote

# ----- Flask and DB setup -----
app = Flask(__name__)
app.config["SECRET_KEY"] = cfg.SECRET_KEY

# uploads
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_EXTS = {"jpg", "jpeg", "png", "webp", "gif"}

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTS

engine = create_engine(cfg.DATABASE_URL, pool_pre_ping=True, future=True)
SessionLocal = scoped_session(sessionmaker(bind=engine, autoflush=False, future=True))

# ----- Flask-Login setup -----
login_manager = LoginManager(app)
login_manager.login_view = "login"

class LoginUser(UserMixin):
    def __init__(self, db_user: User):
        self.id = db_user.id
        self.username = db_user.username
        self.role = db_user.role
        self.active = db_user.active

    @property
    def is_active(self):
        return bool(self.active)

@login_manager.user_loader
def load_user(user_id):
    db = SessionLocal()
    try:
        u = db.get(User, int(user_id))
        return LoginUser(u) if u else None
    finally:
        db.close()

# ----- DB initialization -----
def init_db():
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        # Ensure default admin exists
        admin = db.execute(select(User).where(User.username == "adm1n")).scalar_one_or_none()
        if not admin:
            admin = User(
                username="adm1n",
                password_hash=generate_password_hash("trebies99"),
                role="admin",
                active=True
            )
            db.add(admin)
            db.commit()
    finally:
        db.close()

@app.before_request
def before_request():
    # Lazy init to avoid issues on import
    init_db()

# ----- Helpers -----
def require_admin():
    if not current_user.is_authenticated or getattr(current_user, "role", None) != "admin":
        abort(403)

# ----- Routes -----
@app.get("/")
def index():
    if not current_user.is_authenticated:
        return redirect(url_for("login"))
    if current_user.role == "admin":
        return redirect(url_for("admin_dashboard"))
    return redirect(url_for("judge_portal"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        db = SessionLocal()
        try:
            u = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
            if u and check_password_hash(u.password_hash, password) and u.active:
                login_user(LoginUser(u))
                return redirect(url_for("index"))
            flash("Invalid credentials or inactive user.", "danger")
        finally:
            db.close()
    return render_template("login.html")

@app.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

# ----- Judge views -----
@app.get("/judge")
@login_required
def judge_portal():
    if current_user.role != "judge":
        return redirect(url_for("admin_dashboard"))
    db = SessionLocal()
    try:
        vehicles = db.execute(
            select(Vehicle).where(Vehicle.active == True).order_by(Vehicle.registration_no)
        ).scalars().all()

        existing = db.execute(
            select(Vote).where(Vote.judge_id == current_user.id)
        ).scalars().all()
        vote_map = {(v.vehicle_id): v for v in existing}
        return render_template("judge.html", vehicles=vehicles, vote_map=vote_map)
    finally:
        db.close()

@app.post("/api/save_vote")
@login_required
def api_save_vote():
    if current_user.role != "judge":
        abort(403)
    payload = request.get_json(force=True, silent=True) or {}
    vehicle_id = int(payload.get("vehicle_id", 0))

    # read six scores
    def to_int(name, default=1):
        try:
            return int(payload.get(name, default))
        except Exception:
            return default

    body_paint = to_int("body_paint")
    interior = to_int("interior")
    engine_bay = to_int("engine_bay")
    safety_reliability = to_int("safety_reliability")
    presentation = to_int("presentation")
    display_activity = to_int("display_activity")
    locked = bool(payload.get("locked", False))

    # Validate ranges
    if not (1 <= body_paint <= 15): return jsonify({"ok": False, "error":"Body/Paint must be 1–15"}), 400
    if not (1 <= interior <= 10): return jsonify({"ok": False, "error":"Interior must be 1–10"}), 400
    if not (1 <= engine_bay <= 15): return jsonify({"ok": False, "error":"Engine bay must be 1–15"}), 400
    if not (1 <= safety_reliability <= 10): return jsonify({"ok": False, "error":"Safety/Reliability must be 1–10"}), 400
    if not (1 <= presentation <= 40): return jsonify({"ok": False, "error":"Presentation must be 1–40"}), 400
    if not (1 <= display_activity <= 10): return jsonify({"ok": False, "error":"Display/Activity must be 1–10"}), 400

    db = SessionLocal()
    try:
        veh = db.get(Vehicle, vehicle_id)
        if not veh or not veh.active:
            return jsonify({"ok": False, "error": "Vehicle not found"}), 404

        vote = db.execute(
            select(Vote).where(and_(Vote.judge_id==current_user.id, Vote.vehicle_id==vehicle_id))
        ).scalar_one_or_none()
        if vote:
            vote.body_paint = body_paint
            vote.interior = interior
            vote.engine_bay = engine_bay
            vote.safety_reliability = safety_reliability
            vote.presentation = presentation
            vote.display_activity = display_activity
            vote.locked = locked
        else:
            vote = Vote(
                judge_id=current_user.id, vehicle_id=vehicle_id,
                body_paint=body_paint, interior=interior, engine_bay=engine_bay,
                safety_reliability=safety_reliability, presentation=presentation,
                display_activity=display_activity, locked=locked
            )
            db.add(vote)
        db.commit()
        return jsonify({"ok": True, "total": vote.total})
    finally:
        db.close()

@app.post("/judge/submit")
@login_required
def judge_submit():
    if current_user.role != "judge":
        abort(403)

    # parallel arrays aligned with vehicle_id[]
    vehicle_ids = [int(v) for v in request.form.getlist("vehicle_id")]
    body_paints = [int(x) for x in request.form.getlist("body_paint")]
    interiors = [int(x) for x in request.form.getlist("interior")]
    engine_bays = [int(x) for x in request.form.getlist("engine_bay")]
    safety_reliabilities = [int(x) for x in request.form.getlist("safety_reliability")]
    presentations = [int(x) for x in request.form.getlist("presentation")]
    display_activities = [int(x) for x in request.form.getlist("display_activity")]
    locked_flags = set(request.form.getlist("locked"))  # vehicle_ids (as strings) that are checked

    db = SessionLocal()
    try:
        for idx, vid in enumerate(vehicle_ids):
            veh = db.get(Vehicle, vid)
            if not veh or not veh.active:
                continue
            bp = body_paints[idx]; it = interiors[idx]; eb = engine_bays[idx]
            sr = safety_reliabilities[idx]; pr = presentations[idx]; da = display_activities[idx]
            # clamp/validate
            bp = min(max(bp,1),15); it = min(max(it,1),10); eb = min(max(eb,1),15)
            sr = min(max(sr,1),10); pr = min(max(pr,1),40); da = min(max(da,1),10)
            is_locked = str(vid) in locked_flags

            vote = db.execute(
                select(Vote).where(and_(Vote.judge_id==current_user.id, Vote.vehicle_id==vid))
            ).scalar_one_or_none()
            if vote:
                vote.body_paint = bp; vote.interior = it; vote.engine_bay = eb
                vote.safety_reliability = sr; vote.presentation = pr; vote.display_activity = da
                vote.locked = is_locked
            else:
                db.add(Vote(
                    judge_id=current_user.id, vehicle_id=vid,
                    body_paint=bp, interior=it, engine_bay=eb,
                    safety_reliability=sr, presentation=pr, display_activity=da,
                    locked=is_locked
                ))
        db.commit()
        flash("Scores submitted.", "success")
    finally:
        db.close()
    return redirect(url_for("judge_portal"))

# ----- Admin views -----
@app.get("/admin")
@login_required
def admin_dashboard():
    require_admin()
    db = SessionLocal()
    try:
        # summary with avg total and count
        rows = db.execute(
            select(
                Vehicle.id, Vehicle.registration_no,
                Vehicle.make, Vehicle.model, Vehicle.year, Vehicle.category, Vehicle.photo_path,
                func.coalesce(func.avg(
                    (Vote.body_paint + Vote.interior + Vote.engine_bay +
                     Vote.safety_reliability + Vote.presentation + Vote.display_activity)
                ), 0).label("avg_total"),
                func.count(Vote.id).label("votes")
            ).join(Vote, Vote.vehicle_id == Vehicle.id, isouter=True)
            .where(Vehicle.active == True)
            .group_by(Vehicle.id)
            .order_by(text("avg_total DESC"))
        ).all()
        return render_template("admin_dashboard.html", leaderboard=rows)
    finally:
        db.close()

@app.route("/admin/vehicles", methods=["GET", "POST"])
@login_required
def admin_vehicles():
    require_admin()
    db = SessionLocal()
    try:
        if request.method == "POST":
            action = request.form.get("action")
            if action == "add":
                reg = int(request.form.get("registration_no"))
                owner_name = request.form.get("owner_name") or None
                phone = request.form.get("phone") or None
                under21 = request.form.get("under21") == "on"
                make = request.form.get("make") or None
                model = request.form.get("model") or None
                year = request.form.get("year") or None
                category = request.form.get("category") or None

                if db.execute(select(Vehicle).where(Vehicle.registration_no==reg)).scalar_one_or_none():
                    flash("Registration number already exists.", "danger")
                else:
                    db.add(Vehicle(
                        registration_no=reg, owner_name=owner_name, phone=phone, under21=under21,
                        make=make, model=model, year=year, category=category, active=True
                    ))
                    db.commit()
                    flash("Vehicle added.", "success")

            elif action == "delete":
                vid = int(request.form.get("vehicle_id"))
                v = db.get(Vehicle, vid)
                if v:
                    db.delete(v)  # cascades delete votes
                    db.commit()
                    flash("Vehicle deleted.", "warning")

        vehicles = db.execute(select(Vehicle).order_by(Vehicle.registration_no)).scalars().all()
        return render_template("admin_vehicles.html", vehicles=vehicles)
    finally:
        db.close()

@app.post("/admin/vehicle_photo/<int:vehicle_id>")
@login_required
def admin_vehicle_photo(vehicle_id: int):
    require_admin()
    if "photo" not in request.files:
        return jsonify({"ok": False, "error": "No file"}), 400
    file = request.files["photo"]
    if file.filename == "":
        return jsonify({"ok": False, "error": "Empty filename"}), 400
    if not allowed_file(file.filename):
        return jsonify({"ok": False, "error": "Unsupported file type"}), 400

    db = SessionLocal()
    try:
        v = db.get(Vehicle, vehicle_id)
        if not v:
            return jsonify({"ok": False, "error": "Vehicle not found"}), 404

        fname = secure_filename(file.filename)
        fname = f"{vehicle_id}_{int(datetime.utcnow().timestamp())}_{fname}"
        save_path = os.path.join(UPLOAD_DIR, fname)
        file.save(save_path)

        rel_path = f"uploads/{fname}"  # relative to static/
        v.photo_path = rel_path
        db.commit()
        return jsonify({"ok": True, "photo_url": url_for('static', filename=rel_path)})
    finally:
        db.close()

@app.route("/admin/judges", methods=["GET", "POST"])
@login_required
def admin_judges():
    require_admin()
    db = SessionLocal()
    try:
        if request.method == "POST":
            action = request.form.get("action")
            if action == "add":
                username = request.form.get("username","").strip()
                password = request.form.get("password","")
                if not username or not password:
                    flash("Username and password required.", "danger")
                elif db.execute(select(User).where(User.username==username)).scalar_one_or_none():
                    flash("Username already exists.", "danger")
                else:
                    judge = User(username=username, password_hash=generate_password_hash(password), role="judge", active=True)
                    db.add(judge)
                    db.commit()
                    flash("Judge added.", "success")
            elif action == "delete":
                uid = int(request.form.get("user_id"))
                if uid == current_user.id:
                    flash("You cannot delete yourself.", "danger")
                else:
                    u = db.get(User, uid)
                    if u and u.role == "judge":
                        db.delete(u)  # cascades delete votes
                        db.commit()
                        flash("Judge deleted.", "warning")
        judges = db.execute(select(User).where(User.role=="judge").order_by(User.username)).scalars().all()
        return render_template("admin_judges.html", judges=judges)
    finally:
        db.close()

@app.get("/admin/leaderboard")
@login_required
def admin_leaderboard():
    require_admin()
    db = SessionLocal()
    try:
        rows = db.execute(
            select(
                Vehicle.registration_no, Vehicle.make, Vehicle.model, Vehicle.year, Vehicle.category,
                func.coalesce(func.avg(
                    (Vote.body_paint + Vote.interior + Vote.engine_bay +
                     Vote.safety_reliability + Vote.presentation + Vote.display_activity)
                ), 0).label("avg_total"),
                func.count(Vote.id).label("votes")
            ).join(Vote, Vote.vehicle_id == Vehicle.id, isouter=True)
            .where(Vehicle.active == True)
            .group_by(Vehicle.id)
            .order_by(text("avg_total DESC"))
        ).all()
        return render_template("admin_leaderboard.html", leaderboard=rows)
    finally:
        db.close()

# ----- Error handlers -----
@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html"), 403

# ----- Main -----
if __name__ == "__main__":
    app.run(debug=True)
