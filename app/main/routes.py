from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_babel import _
from flask_login import current_user, login_required
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.main import bp
from app.main.agent_access import render_edit_profile
from app.main.forms import EditProfileForm, EmptyForm, PostForm, SearchForm
from app.models import Post, User
from app.search import search_posts_query
from app.timeutil import utcnow
from app.utils import is_safe_redirect_target, paginate


@bp.before_app_request
def update_last_seen():
    if current_user.is_authenticated:
        current_user.last_seen = utcnow()
        db.session.commit()


@bp.route("/", methods=["GET", "POST"])
@bp.route("/index", methods=["GET", "POST"])
@login_required
def index():
    form = PostForm()
    if form.validate_on_submit():
        db.session.add(Post(body=form.body.data, author=current_user))
        db.session.commit()
        flash(_("Your post is now live!"), "success")
        return redirect(url_for("main.index"))
    posts = paginate(current_user.followed_posts())
    return render_template("index.html", title=_("Home"), form=form, posts=posts)


@bp.route("/explore")
@login_required
def explore():
    query = select(Post).order_by(Post.timestamp.desc())
    posts = paginate(query)
    return render_template("explore.html", title=_("Explore"), posts=posts)


@bp.route("/user/<username>")
@login_required
def user(username):
    profile_user = db.first_or_404(select(User).where(User.username == username))
    query = profile_user.posts.select().order_by(Post.timestamp.desc())
    posts = paginate(query)
    return render_template("user.html", user=profile_user, posts=posts, form=EmptyForm())


@bp.route("/edit_profile", methods=["GET", "POST"])
@login_required
def edit_profile():
    form = EditProfileForm(current_user.username)
    if form.validate_on_submit():
        current_user.username = form.username.data
        current_user.about_me = form.about_me.data
        db.session.commit()
        flash(_("Your changes have been saved."), "success")
        return redirect(url_for("main.edit_profile"))
    if request.method == "GET":
        form.username.data = current_user.username
        form.about_me.data = current_user.about_me
    return render_edit_profile(form)


def change_follow(username, action, message):
    """Shared body of follow/unfollow: `action` is a User method name."""
    if not EmptyForm().validate_on_submit():
        return redirect(url_for("main.index"))
    target = db.session.scalar(select(User).where(User.username == username))
    if target is None:
        flash(_("User %(username)s not found.", username=username), "warning")
        return redirect(url_for("main.index"))
    if target == current_user:
        flash(_("You cannot follow or unfollow yourself!"), "warning")
    else:
        getattr(current_user, action)(target)
        db.session.commit()
        flash(message, "success")
    return redirect(url_for("main.user", username=username))


@bp.route("/follow/<username>", methods=["POST"])
@login_required
def follow(username):
    message = _("You are following %(username)s!", username=username)
    return change_follow(username, "follow", message)


@bp.route("/unfollow/<username>", methods=["POST"])
@login_required
def unfollow(username):
    message = _("You are not following %(username)s.", username=username)
    return change_follow(username, "unfollow", message)


@bp.route("/language/<lang>")
def set_language(lang):
    """Remember the interface language in the session and go back."""
    if lang in current_app.config["LANGUAGES"]:
        session["lang"] = lang
    target = request.args.get("next")
    return redirect(target if is_safe_redirect_target(target) else url_for("main.index"))


@bp.route("/search")
@login_required
def search():
    form = SearchForm()
    if not form.validate():
        return redirect(url_for("main.explore"))
    posts = paginate(search_posts_query(form.q.data))
    return render_template("search.html", title=_("Search"), posts=posts, q=form.q.data)


@bp.route("/healthz")
def healthz():
    """Liveness/readiness probe for Docker and the reverse proxy."""
    try:
        db.session.execute(select(1))
    except SQLAlchemyError:
        return {"status": "database unavailable"}, 503
    return {"status": "ok"}
