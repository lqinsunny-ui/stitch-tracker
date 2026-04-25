import os
import re
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, abort, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)
from sqlalchemy import inspect
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "pdf"}
ADMIN_EMAIL = "lqinsunny@gmail.com"
CRAFT_TYPE_LABELS = {"crochet": "钩针", "knitting": "棒针"}
STATUS_LABELS = {
    "planned": "想做",
    "in_progress": "进行中",
    "completed": "已完成",
    "paused": "暂停",
    "abandoned": "放弃",
}
SYMBOL_LEGENDS = {
    "crochet": [
        {"symbol": "MR", "zh": "环起 / 魔术环", "en": "magic ring / magic circle", "note": "玩偶和圆形起针最常见"},
        {"symbol": "R / RN", "zh": "第几圈", "en": "round / round number", "note": "例如 R1、R2、R15"},
        {"symbol": "X", "zh": "短针", "en": "single crochet (sc)", "note": "最常见基础针法"},
        {"symbol": "V", "zh": "短针加针", "en": "single crochet increase (inc)", "note": "1 针里钩 2 个短针"},
        {"symbol": "A", "zh": "短针减针", "en": "single crochet decrease (dec)", "note": "把 2 针并成 1 针"},
        {"symbol": "W", "zh": "短针 3 加针", "en": "3 single crochets in 1 stitch", "note": "1 针里钩 3 个短针"},
        {"symbol": "M", "zh": "短针 3 并 1", "en": "single crochet 3 together", "note": "3 针并成 1 针"},
        {"symbol": "T", "zh": "长针", "en": "double crochet (dc)", "note": "常见柱状针法"},
        {"symbol": "F", "zh": "中长针", "en": "half double crochet (hdc)", "note": "高度介于短针和长针之间"},
        {"symbol": "TR", "zh": "长长针", "en": "treble crochet (tr)", "note": "比长针更高的柱状针"},
        {"symbol": "DTR", "zh": "双长长针", "en": "double treble crochet (dtr)", "note": "更高的延伸柱状针"},
        {"symbol": "CH", "zh": "锁针 / 辫子针", "en": "chain (ch)", "note": "起针、连接或空隙常用"},
        {"symbol": "SL", "zh": "引拔针", "en": "slip stitch (sl st)", "note": "连接、收尾或移动位置"},
        {"symbol": "K", "zh": "翻面 / 翻转片钩", "en": "turn the work", "note": "部分中文片钩图解会这样写，本次烤红薯图解也有用到"},
        {"symbol": "BLO", "zh": "只钩后半针", "en": "back loop only", "note": "常用来做折痕或边缘层次"},
        {"symbol": "FLO", "zh": "只钩前半针", "en": "front loop only", "note": "常用来做层次或留外圈"},
        {"symbol": "REP", "zh": "重复", "en": "repeat", "note": "按指定区间反复钩织"},
        {"symbol": "( ) × n", "zh": "括号内容重复 n 次", "en": "repeat the bracketed stitches n times", "note": "例如 3(x, v)"},
        {"symbol": "* * × n", "zh": "星号内容重复 n 次", "en": "repeat from * to * n times", "note": "英文图解里很常见"},
        {"symbol": "首位相连", "zh": "首尾连接", "en": "join to the first stitch", "note": "常与引拔针一起出现"},
    ],
    "knitting": [
        {"symbol": "RS", "zh": "正面", "en": "right side", "note": "编织物的外侧 / 正面"},
        {"symbol": "WS", "zh": "反面", "en": "wrong side", "note": "编织物的里侧 / 反面"},
        {"symbol": "CO", "zh": "起针", "en": "cast on", "note": "开始织之前先起针"},
        {"symbol": "BO", "zh": "收针", "en": "bind off / cast off", "note": "结束时收边"},
        {"symbol": "K", "zh": "下针", "en": "knit", "note": "棒针最基础针法"},
        {"symbol": "P", "zh": "上针", "en": "purl", "note": "与下针配合形成花样"},
        {"symbol": "YO", "zh": "加针 / 空加针", "en": "yarn over", "note": "常用于镂空花样"},
        {"symbol": "K2TOG", "zh": "2 并 1 下针", "en": "knit 2 together", "note": "右上并针"},
        {"symbol": "SSK", "zh": "左上并针", "en": "slip, slip, knit", "note": "左倾减针"},
        {"symbol": "P2TOG", "zh": "2 并 1 上针", "en": "purl 2 together", "note": "上针减针"},
        {"symbol": "M1L", "zh": "左加针", "en": "make one left", "note": "左倾加针"},
        {"symbol": "M1R", "zh": "右加针", "en": "make one right", "note": "右倾加针"},
        {"symbol": "SL", "zh": "滑针", "en": "slip stitch", "note": "不织直接移到右针"},
        {"symbol": "PM", "zh": "放记号扣", "en": "place marker", "note": "标记位置"},
        {"symbol": "SM", "zh": "滑过记号扣", "en": "slip marker", "note": "继续下一段花样前常用"},
        {"symbol": "C4F", "zh": "4 针麻花前交叉", "en": "cable 4 front", "note": "麻花针常用写法"},
        {"symbol": "C4B", "zh": "4 针麻花后交叉", "en": "cable 4 back", "note": "与前交叉相对"},
        {"symbol": "REP", "zh": "重复", "en": "repeat", "note": "按指定区间重复花样"},
        {"symbol": "( ) × n", "zh": "括号内容重复 n 次", "en": "repeat the bracketed stitches n times", "note": "结构化棒针描述里也常见"},
    ],
}
STEP_SECTION_LABEL_PATTERN = re.compile(r"^(?P<section>.+?)\s+(?P<label>(?:R|第)\S.*)$")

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
    step_completions = db.relationship(
        "UserStepCompletion",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan",
    )

    @property
    def is_admin(self) -> bool:
        return self.email.lower() == ADMIN_EMAIL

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
    is_public = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tags = db.relationship("Tag", secondary=pattern_tags, lazy="subquery", backref=db.backref("patterns", lazy=True))
    steps = db.relationship(
        "PatternStep",
        backref="pattern",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="PatternStep.sort_order",
    )
    progress_logs = db.relationship(
        "ProgressLog",
        backref="pattern",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="desc(ProgressLog.created_at)",
    )

    def craft_label(self):
        return CRAFT_TYPE_LABELS.get(self.craft_type, self.craft_type)

    def status_label(self):
        return STATUS_LABELS.get(self.status, self.status)

    def visibility_label(self):
        return "公开图解" if self.is_public else "仅自己可见"

    def can_manage(self, user):
        return user.is_authenticated and getattr(user, "is_admin", False)

    def step_term(self):
        return "圈" if self.craft_type == "crochet" else "行"


class PatternStep(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    pattern_id = db.Column(db.Integer, db.ForeignKey("pattern.id"), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=1)
    section_name = db.Column(db.String(120))
    step_label = db.Column(db.String(50), nullable=False)
    instruction = db.Column(db.Text, nullable=False)
    stitch_count = db.Column(db.String(80))

    completions = db.relationship(
        "UserStepCompletion",
        backref="step",
        lazy=True,
        cascade="all, delete-orphan",
    )


class UserStepCompletion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    pattern_step_id = db.Column(db.Integer, db.ForeignKey("pattern_step.id"), nullable=False)
    completed_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("user_id", "pattern_step_id", name="uq_user_step_completion"),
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


def ensure_schema_updates():
    db.create_all()
    inspector = inspect(db.engine)
    if "pattern" not in inspector.get_table_names():
        return

    pattern_columns = {column["name"] for column in inspector.get_columns("pattern")}
    if "is_public" not in pattern_columns:
        with db.engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE pattern ADD COLUMN is_public BOOLEAN NOT NULL DEFAULT 1"
            )

    if "pattern_step" in inspector.get_table_names():
        step_columns = {column["name"] for column in inspector.get_columns("pattern_step")}
        if "section_name" not in step_columns:
            with db.engine.begin() as connection:
                connection.exec_driver_sql(
                    "ALTER TABLE pattern_step ADD COLUMN section_name VARCHAR(120)"
                )
        normalize_existing_step_sections()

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


def admin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped


def parse_public_checkbox():
    return request.form.get("is_public") == "on"


def build_library_sections(patterns):
    sections = []
    by_category = {}
    for pattern in patterns:
        by_category.setdefault(pattern.category, []).append(pattern)

    for category in sorted(by_category):
        category_patterns = sorted(
            by_category[category],
            key=lambda pattern: pattern.updated_at or pattern.created_at,
            reverse=True,
        )
        sections.append(
            {
                "name": category,
                "count": len(category_patterns),
                "patterns": category_patterns,
            }
        )
    return sections


def infer_step_section_and_label(raw_label):
    if not raw_label:
        return None, ""

    match = STEP_SECTION_LABEL_PATTERN.match(raw_label.strip())
    if match:
        return match.group("section").strip(), match.group("label").strip()
    return None, raw_label.strip()


def normalize_existing_step_sections():
    steps = PatternStep.query.all()
    changed = False

    for step in steps:
        if step.section_name:
            continue

        section_name, clean_label = infer_step_section_and_label(step.step_label)
        if section_name:
            step.section_name = section_name
            step.step_label = clean_label
            changed = True

    if changed:
        db.session.commit()


def parse_step_rows(form_data):
    step_ids = form_data.getlist("step_id[]")
    sections = form_data.getlist("step_section[]")
    labels = form_data.getlist("step_label[]")
    instructions = form_data.getlist("step_instruction[]")
    stitch_counts = form_data.getlist("step_stitch_count[]")

    rows = []
    for step_id, section, label, instruction, stitch_count in zip(step_ids, sections, labels, instructions, stitch_counts):
        clean_section = section.strip()
        clean_label = label.strip()
        clean_instruction = instruction.strip()
        clean_stitch_count = stitch_count.strip()

        if not clean_section and not clean_label and not clean_instruction and not clean_stitch_count:
            continue

        rows.append(
            {
                "id": step_id.strip(),
                "section_name": clean_section,
                "step_label": clean_label,
                "instruction": clean_instruction,
                "stitch_count": clean_stitch_count,
            }
        )

    return rows


def validate_step_rows(step_rows):
    if not step_rows:
        return "请至少填写一条图解步骤。"

    for index, row in enumerate(step_rows, start=1):
        if not row["step_label"] or not row["instruction"]:
            return f"第 {index} 条步骤需要同时填写标签和说明。"

    return None


def sync_pattern_steps(pattern, step_rows):
    existing_steps = {str(step.id): step for step in pattern.steps}
    retained_steps = []

    for order, row in enumerate(step_rows, start=1):
        step = existing_steps.get(row["id"])
        if not step:
            step = PatternStep(pattern=pattern)
            db.session.add(step)

        step.sort_order = order
        step.section_name = row["section_name"] or None
        step.step_label = row["step_label"]
        step.instruction = row["instruction"]
        step.stitch_count = row["stitch_count"] or None
        retained_steps.append(step)

    for step in list(pattern.steps):
        if step not in retained_steps:
            db.session.delete(step)


def get_completed_step_ids(pattern, user):
    if not user.is_authenticated or not pattern.steps:
        return set()

    step_ids = [step.id for step in pattern.steps]
    completions = UserStepCompletion.query.filter(
        UserStepCompletion.user_id == user.id,
        UserStepCompletion.pattern_step_id.in_(step_ids),
    ).all()
    return {completion.pattern_step_id for completion in completions}


def build_step_progress_summary(pattern, completed_step_ids):
    total_steps = len(pattern.steps)
    completed_count = sum(1 for step in pattern.steps if step.id in completed_step_ids)
    percent = int((completed_count / total_steps) * 100) if total_steps else 0
    next_step = next((step for step in pattern.steps if step.id not in completed_step_ids), None)

    return {
        "total_steps": total_steps,
        "completed_count": completed_count,
        "percent": percent,
        "next_step": next_step,
        "is_complete": bool(total_steps) and completed_count == total_steps,
    }


def build_grouped_step_sections(pattern):
    sections = []
    current_key = None
    current_group = None

    for step in pattern.steps:
        group_name = step.section_name or "图解步骤"
        if current_key != group_name:
            current_group = {"name": group_name, "steps": []}
            sections.append(current_group)
            current_key = group_name
        current_group["steps"].append(step)

    return sections

@app.route("/")
def home():
    return render_template("home.html")


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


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
            return redirect(url_for("library"))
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
    if current_user.is_admin:
        in_progress = Pattern.query.filter_by(status="in_progress").count()
        planned = Pattern.query.filter_by(status="planned").count()
        completed = Pattern.query.filter_by(status="completed").count()
        recent_patterns = Pattern.query.order_by(Pattern.updated_at.desc()).limit(5).all()
    else:
        in_progress = 0
        planned = 0
        completed = 0
        recent_patterns = []
    public_pattern_count = Pattern.query.filter_by(is_public=True).count()
    public_category_count = Pattern.query.with_entities(Pattern.category).filter_by(is_public=True).distinct().count()
    recent_public_patterns = (
        Pattern.query.filter_by(is_public=True)
        .order_by(Pattern.updated_at.desc())
        .limit(6)
        .all()
    )
    return render_template(
        "dashboard.html",
        in_progress=in_progress,
        planned=planned,
        completed=completed,
        recent_patterns=recent_patterns,
        public_pattern_count=public_pattern_count,
        public_category_count=public_category_count,
        recent_public_patterns=recent_public_patterns,
    )


@app.route("/library")
@login_required
def library():
    search = request.args.get("search", "").strip()
    craft_type = request.args.get("craft_type", "").strip()

    query = Pattern.query.filter_by(is_public=True)

    if search:
        query = query.filter(Pattern.title.ilike(f"%{search}%"))
    if craft_type:
        query = query.filter_by(craft_type=craft_type)

    public_patterns = query.order_by(Pattern.updated_at.desc()).all()
    sections = build_library_sections(public_patterns)

    return render_template(
        "library.html",
        sections=sections,
        public_patterns=public_patterns,
        search=search,
        craft_type=craft_type,
    )


@app.route("/library/category/<path:category_name>")
@login_required
def library_category(category_name):
    craft_type = request.args.get("craft_type", "").strip()
    query = Pattern.query.filter_by(is_public=True, category=category_name)

    if craft_type:
        query = query.filter_by(craft_type=craft_type)

    patterns = query.order_by(Pattern.updated_at.desc()).all()
    if not patterns:
        abort(404)

    return render_template(
        "library_category.html",
        category_name=category_name,
        patterns=patterns,
        craft_type=craft_type,
    )


@app.route("/patterns")
@login_required
@admin_required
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
@admin_required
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
        is_public = parse_public_checkbox()
        step_rows = parse_step_rows(request.form)

        if not title or not category:
            flash("图解名称和成品分类是必填项。", "danger")
            return render_template("pattern_form.html", pattern=None)
        step_error = validate_step_rows(step_rows)
        if step_error:
            flash(step_error, "danger")
            return render_template("pattern_form.html", pattern=None, step_rows=step_rows)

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
            is_public=is_public,
        )

        for raw_tag in [t.strip() for t in tags_text.split(",") if t.strip()]:
            tag = Tag.query.filter_by(name=raw_tag).first()
            if not tag:
                tag = Tag(name=raw_tag)
            pattern.tags.append(tag)

        db.session.add(pattern)
        sync_pattern_steps(pattern, step_rows)
        db.session.commit()
        flash("图解已新增。", "success")
        return redirect(url_for("pattern_detail", pattern_id=pattern.id))

    return render_template("pattern_form.html", pattern=None, step_rows=[])

@app.route("/patterns/<int:pattern_id>")
@login_required
def pattern_detail(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    if not pattern.is_public and pattern.user_id != current_user.id:
        abort(403)
    latest_progress = pattern.progress_logs[0] if pattern.progress_logs else None
    completed_step_ids = get_completed_step_ids(pattern, current_user)
    progress_summary = build_step_progress_summary(pattern, completed_step_ids)
    grouped_step_sections = build_grouped_step_sections(pattern)
    return render_template(
        "pattern_detail.html",
        pattern=pattern,
        latest_progress=latest_progress,
        completed_step_ids=completed_step_ids,
        progress_summary=progress_summary,
        grouped_step_sections=grouped_step_sections,
    )


@app.route("/patterns/<int:pattern_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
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
        pattern.is_public = parse_public_checkbox()
        step_rows = parse_step_rows(request.form)

        step_error = validate_step_rows(step_rows)
        if step_error:
            flash(step_error, "danger")
            return render_template("pattern_form.html", pattern=pattern, step_rows=step_rows)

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

        sync_pattern_steps(pattern, step_rows)
        db.session.commit()
        flash("图解已更新。", "success")
        return redirect(url_for("pattern_detail", pattern_id=pattern.id))

    return render_template("pattern_form.html", pattern=pattern, step_rows=pattern.steps)


@app.route("/patterns/<int:pattern_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_pattern(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    db.session.delete(pattern)
    db.session.commit()
    flash("图解已删除。", "info")
    return redirect(url_for("pattern_list"))


@app.route("/patterns/<int:pattern_id>/steps/<int:step_id>/toggle", methods=["POST"])
@login_required
def toggle_step_completion(pattern_id, step_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    if not pattern.is_public and pattern.user_id != current_user.id:
        abort(403)

    step = PatternStep.query.filter_by(id=step_id, pattern_id=pattern.id).first_or_404()
    should_complete = request.form.get("completed") == "1"
    completion = UserStepCompletion.query.filter_by(
        user_id=current_user.id,
        pattern_step_id=step.id,
    ).first()

    if should_complete and not completion:
        db.session.add(
            UserStepCompletion(
                user_id=current_user.id,
                pattern_step_id=step.id,
            )
        )
    elif not should_complete and completion:
        db.session.delete(completion)

    db.session.commit()
    return redirect(url_for("pattern_detail", pattern_id=pattern.id) + "#step-checklist")


@app.route("/patterns/<int:pattern_id>/steps/reset", methods=["POST"])
@login_required
def reset_step_completion(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    if not pattern.is_public and pattern.user_id != current_user.id:
        abort(403)

    step_ids = [step.id for step in pattern.steps]
    if step_ids:
        UserStepCompletion.query.filter(
            UserStepCompletion.user_id == current_user.id,
            UserStepCompletion.pattern_step_id.in_(step_ids),
        ).delete(synchronize_session=False)
        db.session.commit()

    flash("你的勾选进度已经重置。", "info")
    return redirect(url_for("pattern_detail", pattern_id=pattern.id) + "#step-checklist")


@app.route("/patterns/<int:pattern_id>/progress", methods=["POST"])
@login_required
@admin_required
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
    return {
        "now": datetime.utcnow(),
        "craft_type_labels": CRAFT_TYPE_LABELS,
        "status_labels": STATUS_LABELS,
        "admin_email": ADMIN_EMAIL,
        "symbol_legends": SYMBOL_LEGENDS,
    }


@app.cli.command("init-db")
def init_db_command():
    ensure_schema_updates()
    print("Database initialized.")


with app.app_context():
    ensure_schema_updates()


if __name__ == "__main__":
    app.run(debug=True)
