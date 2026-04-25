import os
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "pdf"}

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key"
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(BASE_DIR, 'site.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"

pattern_tags = db.Table(
    "pattern_tags",
    db.Column("pattern_id", db.Integer, db.ForeignKey("pattern.id"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tag.id"), primary_key=True),
)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    patterns = db.relationship("Pattern", backref="owner", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

class Tag(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)


class Pattern(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    craft_type = db.Column(db.String(20), nullable=False)  # crochet / knitting
    category = db.Column(db.String(50), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False)
    yarn_info = db.Column(db.String(120))
    needle_size = db.Column(db.String(50))
    source = db.Column(db.String(200))
    status = db.Column(db.String(20), default="planned")
    notes = db.Column(db.Text)
    image_filename = db.Column(db.String(255))
    file_filename = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tags = db.relationship("Tag", secondary=pattern_tags, lazy="subquery", backref=db.backref("patterns", lazy=True))
    progress_logs = db.relationship(
        "ProgressLog",
        backref="pattern",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="desc(ProgressLog.created_at)",
    )


class ProgressLog(db.Model):    
    id = db.Column(db.Integer, primary_key=True)
    pattern_id = db.Column(db.Integer, db.ForeignKey("pattern.id"), nullable=False)
    content = db.Column(db.Text, nullable=False)
    percent = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file_storage, prefix: str = ""):
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        return None

    filename = secure_filename(file_storage.filename)
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    final_name = f"{prefix}{timestamp}_{filename}"
    file_storage.save(os.path.join(app.config["UPLOAD_FOLDER"], final_name))
    return final_name


def owner_required(model_getter):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            obj = model_getter(*args, **kwargs)
            if not obj or obj.user_id != current_user.id:
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped

    return decorator

@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not email or not password:
            flash("请完整填写用户名、邮箱和密码。", "danger")
        elif password != confirm_password:
            flash("两次输入的密码不一致。", "danger")
        elif User.query.filter_by(email=email).first():
            flash("这个邮箱已经注册过了。", "warning")
        else:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("注册成功，请登录。", "success")
            return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            login_user(user)
            flash("登录成功。", "success")
            return redirect(url_for("dashboard"))
        flash("邮箱或密码错误。", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("你已经退出登录。", "info")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    in_progress = Pattern.query.filter_by(user_id=current_user.id, status="in_progress").count()
    planned = Pattern.query.filter_by(user_id=current_user.id, status="planned").count()
    completed = Pattern.query.filter_by(user_id=current_user.id, status="completed").count()
    recent_patterns = (
        Pattern.query.filter_by(user_id=current_user.id)
        .order_by(Pattern.updated_at.desc())
        .limit(5)
        .all()
    )
    return render_template(
        "dashboard.html",
        in_progress=in_progress,
        planned=planned,
        completed=completed,
        recent_patterns=recent_patterns,
    )


@app.route("/patterns")
@login_required
def pattern_list():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    craft_type = request.args.get("craft_type", "").strip()

    query = Pattern.query.filter_by(user_id=current_user.id)

    if search:
        query = query.filter(Pattern.title.ilike(f"%{search}%"))
    if status:
        query = query.filter_by(status=status)
    if craft_type:
        query = query.filter_by(craft_type=craft_type)

    patterns = query.order_by(Pattern.updated_at.desc()).all()
    return render_template("pattern_list.html", patterns=patterns, search=search, status=status, craft_type=craft_type)


@app.route("/patterns/new", methods=["GET", "POST"])
@login_required
def create_pattern():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        craft_type = request.form.get("craft_type", "crochet")
        category = request.form.get("category", "").strip()
        difficulty = request.form.get("difficulty", "beginner")
        yarn_info = request.form.get("yarn_info", "").strip()
        needle_size = request.form.get("needle_size", "").strip()
        source = request.form.get("source", "").strip()
        status = request.form.get("status", "planned")
        notes = request.form.get("notes", "").strip()
        tags_text = request.form.get("tags", "").strip()

        if not title or not category:
            flash("图解名称和成品分类是必填项。", "danger")
            return render_template("pattern_form.html", pattern=None)

        image_filename = save_uploaded_file(request.files.get("image"), prefix="img_")
        file_filename = save_uploaded_file(request.files.get("pattern_file"), prefix="file_")

        pattern = Pattern(
            user_id=current_user.id,
            title=title,
            craft_type=craft_type,
            category=category,
            difficulty=difficulty,
            yarn_info=yarn_info,
            needle_size=needle_size,
            source=source,
            status=status,
            notes=notes,
            image_filename=image_filename,
            file_filename=file_filename,
        )

        for raw_tag in [t.strip() for t in tags_text.split(",") if t.strip()]:
            tag = Tag.query.filter_by(name=raw_tag).first()
            if not tag:
                tag = Tag(name=raw_tag)
            pattern.tags.append(tag)

        db.session.add(pattern)
        db.session.commit()
        flash("图解已新增。", "success")
        return redirect(url_for("pattern_detail", pattern_id=pattern.id))

    return render_template("pattern_form.html", pattern=None)

@app.route("/patterns/<int:pattern_id>")
@login_required
@owner_required(lambda pattern_id: Pattern.query.get_or_404(pattern_id))
def pattern_detail(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    latest_progress = pattern.progress_logs[0] if pattern.progress_logs else None
    return render_template("pattern_detail.html", pattern=pattern, latest_progress=latest_progress)


@app.route("/patterns/<int:pattern_id>/edit", methods=["GET", "POST"])
@login_required
@owner_required(lambda pattern_id: Pattern.query.get_or_404(pattern_id))
def edit_pattern(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)

    if request.method == "POST":
        pattern.title = request.form.get("title", "").strip()
        pattern.craft_type = request.form.get("craft_type", "crochet")
        pattern.category = request.form.get("category", "").strip()
        pattern.difficulty = request.form.get("difficulty", "beginner")
        pattern.yarn_info = request.form.get("yarn_info", "").strip()
        pattern.needle_size = request.form.get("needle_size", "").strip()
        pattern.source = request.form.get("source", "").strip()
        pattern.status = request.form.get("status", "planned")
        pattern.notes = request.form.get("notes", "").strip()

        new_image = save_uploaded_file(request.files.get("image"), prefix="img_")
        new_file = save_uploaded_file(request.files.get("pattern_file"), prefix="file_")
        if new_image:
            pattern.image_filename = new_image
        if new_file:
            pattern.file_filename = new_file

        pattern.tags.clear()
        tags_text = request.form.get("tags", "").strip()
        for raw_tag in [t.strip() for t in tags_text.split(",") if t.strip()]:
            tag = Tag.query.filter_by(name=raw_tag).first()
            if not tag:
                tag = Tag(name=raw_tag)
            pattern.tags.append(tag)

        db.session.commit()
        flash("图解已更新。", "success")
        return redirect(url_for("pattern_detail", pattern_id=pattern.id))

    return render_template("pattern_form.html", pattern=pattern)


@app.route("/patterns/<int:pattern_id>/delete", methods=["POST"])
@login_required
@owner_required(lambda pattern_id: Pattern.query.get_or_404(pattern_id))
def delete_pattern(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    db.session.delete(pattern)
    db.session.commit()
    flash("图解已删除。", "info")
    return redirect(url_for("pattern_list"))


@app.route("/patterns/<int:pattern_id>/progress", methods=["POST"])
@login_required
@owner_required(lambda pattern_id: Pattern.query.get_or_404(pattern_id))
def add_progress(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    content = request.form.get("content", "").strip()
    percent_raw = request.form.get("percent", "0").strip()

    if not content:
        flash("进度内容不能为空。", "danger")
        return redirect(url_for("pattern_detail", pattern_id=pattern_id))

    try:
        percent = max(0, min(100, int(percent_raw)))
    except ValueError:
        percent = 0

    log = ProgressLog(pattern_id=pattern.id, content=content, percent=percent)
    if percent == 100:
        pattern.status = "completed"
    elif pattern.status == "planned":
        pattern.status = "in_progress"

    db.session.add(log)
    db.session.commit()
    flash("进度已更新。", "success")
    return redirect(url_for("pattern_detail", pattern_id=pattern.id))


@app.context_processor
def inject_now():
    return {"now": datetime.utcnow()}


@app.cli.command("init-db")
def init_db_command():
    db.create_all()
    print("Database initialized.")


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)