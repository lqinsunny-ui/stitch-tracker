import json
import os
import re
import shutil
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
DATA_DIR = os.environ.get("APP_DATA_DIR", BASE_DIR)
BUNDLED_UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
SEED_PATTERNS_FILE = os.path.join(BASE_DIR, "seed_public_patterns.json")
UPLOAD_FOLDER = os.path.join(DATA_DIR, "uploads")
DATABASE_PATH = os.path.join(DATA_DIR, "site.db")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "pdf"}
ADMIN_EMAIL = "lqinsunny@gmail.com"
SEED_USER_EMAIL = "seed-public-library@example.com"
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
        {"symbol": "CH", "zh": "锁针 / 辫子针", "en": "chain (ch)", "note": "起针常用"},
        {"symbol": "SL", "zh": "引拔针", "en": "slip stitch (sl st)", "note": "收针、连接"},
        {"symbol": "X", "zh": "短针", "en": "single crochet (sc)", "note": "最常见基础针法"},
        {"symbol": "V", "zh": "短针加针", "en": "single crochet increase (inc)", "note": "1 个针目里钩 2 个短针"},
        {"symbol": "A", "zh": "短针减针", "en": "single crochet decrease (dec)", "note": "2 个针目并成 1 针"},
        {"symbol": "W", "zh": "短针加 3 针", "en": "3 single crochets in 1 stitch", "note": "1 个针目里钩 3 个短针"},
        {"symbol": "M", "zh": "短针减 3 针", "en": "single crochet 3 together", "note": "3 个针目并成 1 针"},
        {"symbol": "T", "zh": "中长针", "en": "half double crochet (hdc)", "note": "钩针绕线一圈"},
        {"symbol": "TV", "zh": "中长针加针", "en": "2 half double crochets in 1 stitch", "note": "1 个针目里钩 2 个中长针"},
        {"symbol": "TA", "zh": "中长针减针", "en": "half double crochet decrease", "note": "2 个针目并成 1 个中长针"},
        {"symbol": "TW", "zh": "中长针加 3 针", "en": "3 half double crochets in 1 stitch", "note": "1 个针目里钩 3 个中长针"},
        {"symbol": "TM", "zh": "中长针减 3 针", "en": "half double crochet 3 together", "note": "3 个针目并成 1 个中长针"},
        {"symbol": "F", "zh": "长针", "en": "double crochet (dc)", "note": "钩针绕线一圈"},
        {"symbol": "FV", "zh": "长针加针", "en": "2 double crochets in 1 stitch", "note": "1 个针目里钩 2 个长针"},
        {"symbol": "FA", "zh": "长针减针", "en": "double crochet decrease", "note": "2 个针目并成 1 个长针"},
        {"symbol": "FW", "zh": "长针加 3 针", "en": "3 double crochets in 1 stitch", "note": "1 个针目里钩 3 个长针"},
        {"symbol": "FM", "zh": "长针减 3 针", "en": "double crochet 3 together", "note": "3 个针目并成 1 个长针"},
        {"symbol": "E", "zh": "长长针", "en": "treble crochet (tr)", "note": "钩针绕线两圈"},
        {"symbol": "EV", "zh": "长长针加针", "en": "2 treble crochets in 1 stitch", "note": "1 个针目里钩 2 个长长针"},
        {"symbol": "EA", "zh": "长长针减针", "en": "treble crochet decrease", "note": "2 个针目并成 1 个长长针"},
        {"symbol": "EW", "zh": "长长针加 3 针", "en": "3 treble crochets in 1 stitch", "note": "1 个针目里钩 3 个长长针"},
        {"symbol": "R", "zh": "圈数", "en": "round", "note": "例如 R1、R2"},
        {"symbol": "H", "zh": "行数", "en": "row", "note": "片织时常用"},
        {"symbol": "MR / ○", "zh": "环形起针", "en": "magic ring / ring start", "note": "玩偶和圆形起针常见"},
        {"symbol": "锁编起针", "zh": "锁编起针", "en": "chain foundation", "note": "用锁针先起底边"},
        {"symbol": "K", "zh": "空一针", "en": "skip 1 stitch", "note": "跳过一个针目"},
        {"symbol": "( )", "zh": "一组花样", "en": "pattern group", "note": "括号内作为一组处理"},
        {"symbol": "[ ]", "zh": "一个针目里钩", "en": "work into the same stitch", "note": "方括号内都钩进同一针目"},
        {"symbol": "NX", "zh": "内钩短针", "en": "inner single crochet", "note": "按你给的对照表命名"},
        {"symbol": "NT", "zh": "内钩中长针", "en": "inner half double crochet", "note": "按你给的对照表命名"},
        {"symbol": "NF", "zh": "内钩长针", "en": "inner double crochet", "note": "按你给的对照表命名"},
        {"symbol": "WX", "zh": "外钩短针", "en": "outer single crochet", "note": "按你给的对照表命名"},
        {"symbol": "WT", "zh": "外钩中长针", "en": "outer half double crochet", "note": "按你给的对照表命名"},
        {"symbol": "WF", "zh": "外钩长针", "en": "outer double crochet", "note": "按你给的对照表命名"},
        {"symbol": "UX", "zh": "萝卜丝短针", "en": "ribbed single crochet", "note": "按你给的对照表命名"},
        {"symbol": "UF", "zh": "萝卜丝长针", "en": "ribbed double crochet", "note": "按你给的对照表命名"},
        {"symbol": "G", "zh": "爆米花针", "en": "popcorn stitch", "note": "蓬起的一团花样"},
        {"symbol": "Q", "zh": "枣形针", "en": "cluster stitch", "note": "3 个长针的枣形针"},
        {"symbol": "B", "zh": "5 针爆米花针", "en": "5-double-crochet popcorn stitch", "note": "5 个长针组成的爆米花针"},
        {"symbol": "N", "zh": "扭转短针 / 反短针", "en": "reverse single crochet / crab stitch", "note": "常用于边缘"},
        {"symbol": "FLO", "zh": "前半针 / 外半针", "en": "front loop only", "note": "只钩前半针"},
        {"symbol": "BLO", "zh": "后半针 / 内半针", "en": "back loop only", "note": "只钩后半针"},
    ],
    "knitting": [
        {"symbol": "K", "zh": "下针", "en": "knit", "note": "棒针最基础针法"},
        {"symbol": "P", "zh": "上针", "en": "purl", "note": "与下针配合形成花样"},
        {"symbol": "YO", "zh": "空加针", "en": "yarn over", "note": "最常见加针"},
        {"symbol": "Ktbl", "zh": "扭针", "en": "knit through back loop", "note": "从后半针织下针"},
        {"symbol": "Lli", "zh": "左加针", "en": "left lifted increase", "note": "按你给的对照表命名"},
        {"symbol": "Rli", "zh": "右加针", "en": "right lifted increase", "note": "按你给的对照表命名"},
        {"symbol": "K2tog", "zh": "左上 2 并 1", "en": "knit 2 stitches together", "note": "按你给的图表对应"},
        {"symbol": "Ssk", "zh": "右上 2 并 1", "en": "slip, slip, knit", "note": "按你给的图表对应"},
        {"symbol": "S2kp", "zh": "中上 3 并 1", "en": "central double decrease", "note": "居中的 3 并 1"},
        {"symbol": "K3tog", "zh": "左上 3 并 1", "en": "knit 3 stitches together", "note": "向一侧收拢"},
        {"symbol": "Sk2p", "zh": "右上 3 并 1", "en": "slip 1, k2tog, pass slipped stitch over", "note": "按你给的对照表命名"},
        {"symbol": "Rc", "zh": "左上 1 针交叉", "en": "right cable", "note": "按你给的对照表命名"},
        {"symbol": "Lc", "zh": "右上 1 针交叉", "en": "left cable", "note": "按你给的对照表命名"},
        {"symbol": "C4b", "zh": "左上 2 针交叉", "en": "cable 4 back", "note": "4 针麻花后交叉"},
        {"symbol": "C4f", "zh": "右上 2 针交叉", "en": "cable 4 front", "note": "4 针麻花前交叉"},
        {"symbol": "YO inc", "zh": "无洞空加针", "en": "yarn over increase", "note": "更接近无洞效果"},
        {"symbol": "M1R", "zh": "右加针", "en": "make 1 right slanting", "note": "右倾加针"},
        {"symbol": "M1L", "zh": "左加针", "en": "make 1 left slanting", "note": "左倾加针"},
        {"symbol": "KFB", "zh": "1 针放 2 针", "en": "knit 1, front and back", "note": "一针放二针"},
        {"symbol": "KLL", "zh": "左侧提升加针", "en": "knit left lifted increase", "note": "按你给的对照表命名"},
        {"symbol": "KRL", "zh": "右侧提升加针", "en": "knit right lifted increase", "note": "按你给的对照表命名"},
        {"symbol": "M1-PL", "zh": "上针的左加针", "en": "make 1 purlwise left slanting", "note": "上针版左加针"},
        {"symbol": "M1-PR", "zh": "上针的右加针", "en": "make 1 purlwise right slanting", "note": "上针版右加针"},
        {"symbol": "P1FB", "zh": "上针的 1 针放 2 针", "en": "purl 1, front and back", "note": "上针一针放二针"},
        {"symbol": "PLL", "zh": "上针的左侧提升加针", "en": "purlwise left lifted increase", "note": "按你给的对照表命名"},
        {"symbol": "PLR", "zh": "上针的右侧提升加针", "en": "purlwise right lifted increase", "note": "按你给的对照表命名"},
        {"symbol": "K2tog-tbl", "zh": "扭针的 2 针并 1 针", "en": "knit 2 stitches together through the back loops", "note": "从后半针并针"},
        {"symbol": "SSP", "zh": "2 针并 1 针", "en": "slip, slip, purl", "note": "上针版左倾减针"},
        {"symbol": "SKP", "zh": "2 针并 1 针（右上）", "en": "slip 1, knit 1, pass slipped stitch over", "note": "按你给的对照表命名"},
        {"symbol": "SPP", "zh": "2 针并 1 针", "en": "slip 1, purl 1, pass slipped stitch over", "note": "上针版套收"},
        {"symbol": "P2tog", "zh": "上针的 2 针并 1 针", "en": "purl 2 stitches together", "note": "上针减针"},
        {"symbol": "P2tog-tbl", "zh": "上针的扭针 2 针并 1 针", "en": "purl 2 stitches together through the back loop", "note": "按你给的对照表命名"},
        {"symbol": "SSSK", "zh": "3 针并 1 针（向左倾斜）", "en": "slip, slip, slip, knit", "note": "左倾 3 并 1"},
        {"symbol": "P3tog", "zh": "上针 3 针并 1 针", "en": "purl 3 stitches together", "note": "上针版 3 并 1"},
        {"symbol": "RS", "zh": "正面", "en": "right side", "note": "编织物外侧"},
        {"symbol": "WS", "zh": "反面", "en": "wrong side", "note": "编织物里侧"},
        {"symbol": "CO", "zh": "起针", "en": "cast on", "note": "开始编织前起针"},
        {"symbol": "BO", "zh": "收针", "en": "bind off / cast off", "note": "结束时收边"},
        {"symbol": "SL", "zh": "滑针", "en": "slip stitch", "note": "不织直接移针"},
        {"symbol": "PM", "zh": "放记号扣", "en": "place marker", "note": "标记位置"},
        {"symbol": "SM", "zh": "滑过记号扣", "en": "slip marker", "note": "继续下一段花样前常用"},
        {"symbol": "REP", "zh": "重复", "en": "repeat", "note": "按指定区间重复"},
    ],
}
STEP_SECTION_LABEL_PATTERN = re.compile(r"^(?P<section>.+?)\s+(?P<label>(?:R|第)\S.*)$")

database_url = os.environ.get("DATABASE_URL")
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key")
app.config["SQLALCHEMY_DATABASE_URI"] = database_url or f"sqlite:///{DATABASE_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(DATA_DIR, exist_ok=True)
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
    projects = db.relationship(
        "UserPatternProject",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan",
    )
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
    user_projects = db.relationship(
        "UserPatternProject",
        backref="pattern",
        lazy=True,
        cascade="all, delete-orphan",
    )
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
        return user.is_authenticated and (
            getattr(user, "is_admin", False) or self.user_id == user.id
        )

    def step_term(self):
        return "圈" if self.craft_type == "crochet" else "行"


class UserPatternProject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    pattern_id = db.Column(db.Integer, db.ForeignKey("pattern.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="planned")
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("user_id", "pattern_id", name="uq_user_pattern_project"),
    )

    def status_label(self):
        return STATUS_LABELS.get(self.status, self.status)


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


def ensure_seed_uploads(pattern_data):
    for key in ("image_filename", "file_filename"):
        filename = pattern_data.get(key)
        if not filename:
            continue

        source_path = os.path.join(BUNDLED_UPLOAD_FOLDER, filename)
        destination_path = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(source_path) and not os.path.exists(destination_path):
            shutil.copy2(source_path, destination_path)


def seed_public_patterns_if_empty():
    if Pattern.query.count() > 0 or not os.path.exists(SEED_PATTERNS_FILE):
        return

    with open(SEED_PATTERNS_FILE, "r", encoding="utf-8") as seed_file:
        patterns_data = json.load(seed_file)

    seed_user = User.query.filter_by(email=SEED_USER_EMAIL).first()
    if not seed_user:
        seed_user = User(username="公开图解馆", email=SEED_USER_EMAIL)
        seed_user.set_password(os.environ.get("SEED_USER_PASSWORD", "seed-only-account"))
        db.session.add(seed_user)
        db.session.flush()

    for pattern_data in patterns_data:
        ensure_seed_uploads(pattern_data)

        pattern = Pattern(
            user_id=seed_user.id,
            title=pattern_data["title"],
            craft_type=pattern_data["craft_type"],
            category=pattern_data["category"],
            difficulty=pattern_data["difficulty"],
            yarn_info=pattern_data.get("yarn_info", ""),
            needle_size=pattern_data.get("needle_size", ""),
            source=pattern_data.get("source", ""),
            notes=pattern_data.get("notes", ""),
            image_filename=pattern_data.get("image_filename"),
            file_filename=pattern_data.get("file_filename"),
            is_public=pattern_data.get("is_public", True),
        )
        db.session.add(pattern)
        db.session.flush()

        for tag_name in pattern_data.get("tags", []):
            tag = Tag.query.filter_by(name=tag_name).first()
            if not tag:
                tag = Tag(name=tag_name)
            pattern.tags.append(tag)

        for order, step_data in enumerate(pattern_data.get("steps", []), start=1):
            db.session.add(
                PatternStep(
                    pattern_id=pattern.id,
                    sort_order=order,
                    section_name=step_data.get("section_name"),
                    step_label=step_data["step_label"],
                    instruction=step_data["instruction"],
                    stitch_count=step_data.get("stitch_count"),
                )
            )

    db.session.commit()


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


def get_user_project(pattern, user):
    if not user.is_authenticated:
        return None
    return UserPatternProject.query.filter_by(user_id=user.id, pattern_id=pattern.id).first()


def get_or_create_user_project(pattern, user_id, status="planned"):
    project = UserPatternProject.query.filter_by(
        user_id=user_id,
        pattern_id=pattern.id,
    ).first()
    if project:
        return project, False

    project = UserPatternProject(
        user_id=user_id,
        pattern_id=pattern.id,
        status=status,
    )
    db.session.add(project)
    return project, True


def get_completed_step_ids_for_project(project):
    if not project or not project.pattern.steps:
        return set()

    step_ids = [step.id for step in project.pattern.steps]
    completions = UserStepCompletion.query.filter(
        UserStepCompletion.user_id == project.user_id,
        UserStepCompletion.pattern_step_id.in_(step_ids),
    ).all()
    return {completion.pattern_step_id for completion in completions}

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
    project_query = UserPatternProject.query.filter_by(user_id=current_user.id)
    in_progress = project_query.filter_by(status="in_progress").count()
    planned = project_query.filter_by(status="planned").count()
    completed = project_query.filter_by(status="completed").count()
    recent_projects = project_query.order_by(UserPatternProject.updated_at.desc()).limit(5).all()
    recent_patterns = Pattern.query.order_by(Pattern.updated_at.desc()).limit(5).all() if current_user.is_admin else []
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
        recent_projects=recent_projects,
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
    saved_pattern_ids = {
        project.pattern_id
        for project in UserPatternProject.query.filter_by(user_id=current_user.id).all()
    }

    return render_template(
        "library.html",
        sections=sections,
        public_patterns=public_patterns,
        search=search,
        craft_type=craft_type,
        saved_pattern_ids=saved_pattern_ids,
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
    saved_pattern_ids = {
        project.pattern_id
        for project in UserPatternProject.query.filter_by(user_id=current_user.id).all()
    }

    return render_template(
        "library_category.html",
        category_name=category_name,
        patterns=patterns,
        craft_type=craft_type,
        saved_pattern_ids=saved_pattern_ids,
    )


@app.route("/patterns")
@login_required
def pattern_list():
    search = request.args.get("search", "").strip()
    craft_type = request.args.get("craft_type", "").strip()

    if current_user.is_admin:
        query = Pattern.query
    else:
        query = Pattern.query.filter_by(user_id=current_user.id)

    if search:
        query = query.filter(Pattern.title.ilike(f"%{search}%"))
    if craft_type:
        query = query.filter_by(craft_type=craft_type)

    patterns = query.order_by(Pattern.updated_at.desc()).all()
    return render_template("pattern_list.html", patterns=patterns, search=search, craft_type=craft_type)


@app.route("/patterns/new", methods=["GET", "POST"])
@login_required
def create_pattern():
    creation_mode = request.form.get("creation_mode", request.args.get("mode", "pattern")).strip() or "pattern"
    is_project_mode = creation_mode == "project"

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        craft_type = request.form.get("craft_type", "crochet")
        category = request.form.get("category", "").strip()
        difficulty = request.form.get("difficulty", "beginner")
        yarn_info = request.form.get("yarn_info", "").strip()
        needle_size = request.form.get("needle_size", "").strip()
        source = request.form.get("source", "").strip()
        notes = request.form.get("notes", "").strip()
        tags_text = request.form.get("tags", "").strip()
        is_public = False if is_project_mode else parse_public_checkbox()
        step_rows = parse_step_rows(request.form)

        if not title or not category:
            flash("图解名称和成品分类是必填项。", "danger")
            return render_template(
                "pattern_form.html",
                pattern=None,
                step_rows=step_rows,
                creation_mode=creation_mode,
            )
        step_error = validate_step_rows(step_rows)
        if step_error:
            flash(step_error, "danger")
            return render_template(
                "pattern_form.html",
                pattern=None,
                step_rows=step_rows,
                creation_mode=creation_mode,
            )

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
        if is_project_mode:
            project, _ = get_or_create_user_project(pattern, current_user.id)
        db.session.commit()
        if is_project_mode:
            flash("私人项目已创建，并加入你的项目列表。", "success")
            return redirect(url_for("project_detail", project_id=project.id))

        flash("图解已新增。", "success")
        return redirect(url_for("pattern_detail", pattern_id=pattern.id))

    return render_template(
        "pattern_form.html",
        pattern=None,
        step_rows=[],
        creation_mode=creation_mode,
    )

@app.route("/patterns/<int:pattern_id>")
@login_required
def pattern_detail(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    if not pattern.is_public and not pattern.can_manage(current_user):
        abort(403)
    user_project = get_user_project(pattern, current_user)
    grouped_step_sections = build_grouped_step_sections(pattern)
    return render_template(
        "pattern_detail.html",
        pattern=pattern,
        user_project=user_project,
        grouped_step_sections=grouped_step_sections,
    )


@app.route("/patterns/<int:pattern_id>/edit", methods=["GET", "POST"])
@login_required
def edit_pattern(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    if not pattern.can_manage(current_user):
        abort(403)

    if request.method == "POST":
        pattern.title = request.form.get("title", "").strip()
        pattern.craft_type = request.form.get("craft_type", "crochet")
        pattern.category = request.form.get("category", "").strip()
        pattern.difficulty = request.form.get("difficulty", "beginner")
        pattern.yarn_info = request.form.get("yarn_info", "").strip()
        pattern.needle_size = request.form.get("needle_size", "").strip()
        pattern.source = request.form.get("source", "").strip()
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
def delete_pattern(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    if not pattern.can_manage(current_user):
        abort(403)
    db.session.delete(pattern)
    db.session.commit()
    flash("图解已删除。", "info")
    return redirect(url_for("pattern_list"))


@app.route("/patterns/<int:pattern_id>/save", methods=["POST"])
@login_required
def save_pattern_to_projects(pattern_id):
    pattern = Pattern.query.get_or_404(pattern_id)
    if not pattern.is_public:
        abort(403)

    project, created = get_or_create_user_project(pattern, current_user.id)
    if not created:
        flash("这条图解已经在你的项目列表里了。", "info")
        return redirect(url_for("project_detail", project_id=project.id))

    db.session.commit()
    flash("已保存到你的项目里。", "success")
    return redirect(url_for("project_detail", project_id=project.id))


@app.route("/projects")
@login_required
def my_projects():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()

    query = UserPatternProject.query.filter_by(user_id=current_user.id).join(Pattern)

    if search:
        query = query.filter(Pattern.title.ilike(f"%{search}%"))
    if status:
        query = query.filter(UserPatternProject.status == status)

    projects = query.order_by(UserPatternProject.updated_at.desc()).all()
    return render_template(
        "my_projects.html",
        projects=projects,
        search=search,
        status=status,
    )


@app.route("/projects/<int:project_id>")
@login_required
def project_detail(project_id):
    project = UserPatternProject.query.get_or_404(project_id)
    if project.user_id != current_user.id:
        abort(403)

    grouped_step_sections = build_grouped_step_sections(project.pattern)
    completed_step_ids = get_completed_step_ids_for_project(project)
    progress_summary = build_step_progress_summary(project.pattern, completed_step_ids)

    return render_template(
        "project_detail.html",
        project=project,
        pattern=project.pattern,
        grouped_step_sections=grouped_step_sections,
        completed_step_ids=completed_step_ids,
        progress_summary=progress_summary,
    )


@app.route("/projects/<int:project_id>/status", methods=["POST"])
@login_required
def update_project_status(project_id):
    project = UserPatternProject.query.get_or_404(project_id)
    if project.user_id != current_user.id:
        abort(403)

    status = request.form.get("status", "").strip()
    if status not in STATUS_LABELS:
        flash("项目状态无效。", "danger")
        return redirect(url_for("project_detail", project_id=project.id))

    project.status = status
    db.session.commit()
    flash("项目状态已更新。", "success")
    return redirect(url_for("project_detail", project_id=project.id))


@app.route("/projects/<int:project_id>/steps/<int:step_id>/toggle", methods=["POST"])
@login_required
def toggle_project_step_completion(project_id, step_id):
    project = UserPatternProject.query.get_or_404(project_id)
    if project.user_id != current_user.id:
        abort(403)

    step = PatternStep.query.filter_by(id=step_id, pattern_id=project.pattern_id).first_or_404()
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

    db.session.flush()
    completed_step_ids = get_completed_step_ids_for_project(project)
    progress_summary = build_step_progress_summary(project.pattern, completed_step_ids)
    if progress_summary["is_complete"]:
        project.status = "completed"
    elif progress_summary["completed_count"] > 0 and project.status == "planned":
        project.status = "in_progress"
    elif progress_summary["completed_count"] == 0 and project.status == "completed":
        project.status = "planned"

    db.session.commit()
    return redirect(url_for("project_detail", project_id=project.id) + "#project-steps")


@app.route("/projects/<int:project_id>/steps/reset", methods=["POST"])
@login_required
def reset_project_step_completion(project_id):
    project = UserPatternProject.query.get_or_404(project_id)
    if project.user_id != current_user.id:
        abort(403)

    step_ids = [step.id for step in project.pattern.steps]
    if step_ids:
        UserStepCompletion.query.filter(
            UserStepCompletion.user_id == current_user.id,
            UserStepCompletion.pattern_step_id.in_(step_ids),
        ).delete(synchronize_session=False)
    if project.status in {"completed", "in_progress"}:
        project.status = "planned"
    db.session.commit()

    flash("你的勾选进度已经重置。", "info")
    return redirect(url_for("project_detail", project_id=project.id) + "#project-steps")


@app.route("/projects/<int:project_id>/remove", methods=["POST"])
@login_required
def remove_project(project_id):
    project = UserPatternProject.query.get_or_404(project_id)
    if project.user_id != current_user.id:
        abort(403)

    step_ids = [step.id for step in project.pattern.steps]
    if step_ids:
        UserStepCompletion.query.filter(
            UserStepCompletion.user_id == current_user.id,
            UserStepCompletion.pattern_step_id.in_(step_ids),
        ).delete(synchronize_session=False)
    db.session.delete(project)
    db.session.commit()

    flash("这条图解已经从你的项目里移除。", "info")
    return redirect(url_for("my_projects"))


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
    seed_public_patterns_if_empty()


if __name__ == "__main__":
    app.run(debug=True)
