from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_user, logout_user, login_required, current_user
from datetime import datetime
from sqlalchemy import or_

from extensions import db, login_manager


# ============================================================
# APPLICATION
# ============================================================

app = Flask(__name__)

app.config["SECRET_KEY"] = "trekking-management-secret-key"

# SQLite database
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///trekking.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# ============================================================
# INITIALIZE EXTENSIONS
# ============================================================

db.init_app(app)
login_manager.init_app(app)

login_manager.login_view = "login"


# ============================================================
# FLASK LOGIN USER LOADER
# ============================================================

@login_manager.user_loader
def load_user(user_id):

    from models import User

    return db.session.get(User, int(user_id))


# ============================================================
# CREATE ADMIN
# ============================================================

def create_admin():

    from models import User

    admin = User.query.filter_by(
        email="admin@trekking.com"
    ).first()

    if admin is None:

        admin = User(
            name="Administrator",
            email="admin@trekking.com",
            password=generate_password_hash("admin123"),
            contact="0000000000",
            role="admin",
            status="active"
        )

        db.session.add(admin)
        db.session.commit()

        print("Admin account created.")


# ============================================================
# HOME
# ============================================================

@app.route("/")
def home():

    return redirect(url_for("login"))


# ============================================================
# REGISTER
# ============================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        from models import User, StaffRequest

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        contact = request.form.get("contact", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "")

        if not name or not email or not contact or not password:

            flash("Please fill all fields.")

            return redirect(url_for("register"))

        if role not in ["user", "staff"]:

            flash("Please select a valid role.")

            return redirect(url_for("register"))

        existing_user = User.query.filter_by(
            email=email
        ).first()

        if existing_user:

            flash("Email already registered.")

            return redirect(url_for("register"))

        new_user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            contact=contact,
            role=role,
            status="active" if role == "user" else "pending"
        )

        db.session.add(new_user)
        db.session.commit()

        if role == "staff":

            staff_request = StaffRequest(
                user_id=new_user.id,
                status="Pending"
            )

            db.session.add(staff_request)
            db.session.commit()

            flash(
                "Staff registration submitted. "
                "Wait for admin approval."
            )

        else:

            flash(
                "Registration successful. "
                "You can now login."
            )

        return redirect(url_for("login"))

    return render_template("register.html")


# ============================================================
# LOGIN
# ============================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        from models import User

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(
            email=email
        ).first()

        if user is None:

            flash("Invalid email or password.")

            return redirect(url_for("login"))

        if not check_password_hash(
            user.password,
            password
        ):

            flash("Invalid email or password.")

            return redirect(url_for("login"))

        if user.status == "blacklisted":

            flash(
                "Your account has been blacklisted."
            )

            return redirect(url_for("login"))

        if (
            user.role == "staff"
            and user.status != "active"
        ):

            flash(
                "Your staff account is waiting "
                "for admin approval."
            )

            return redirect(url_for("login"))

        login_user(user)

        if user.role == "admin":

            return redirect(
                url_for("admin_dashboard")
            )

        elif user.role == "staff":

            return redirect(
                url_for("staff_dashboard")
            )

        else:

            return redirect(
                url_for("user_dashboard")
            )

    return render_template("login.html")


# ============================================================
# LOGOUT
# ============================================================

@app.route("/logout")
@login_required
def logout():

    logout_user()

    flash(
        "You have been logged out."
    )

    return redirect(url_for("login"))


# ============================================================
# ADMIN DASHBOARD
# ============================================================

@app.route("/admin/dashboard")
@login_required
def admin_dashboard():

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import User, Trek, Booking

    total_treks = Trek.query.count()

    total_users = User.query.filter_by(
        role="user"
    ).count()

    total_staff = User.query.filter_by(
        role="staff"
    ).count()

    total_bookings = Booking.query.count()

    recent_bookings = Booking.query.order_by(
        Booking.booking_date.desc()
    ).limit(5).all()

    return render_template(
        "admin/dashboard.html",
        total_treks=total_treks,
        total_users=total_users,
        total_staff=total_staff,
        total_bookings=total_bookings,
        recent_bookings=recent_bookings
    )


# ============================================================
# ADMIN - MANAGE TREKS
# ============================================================

@app.route("/admin/treks")
@login_required
def admin_treks():

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek

    search = request.args.get(
        "search",
        ""
    ).strip()

    if search:

        treks = Trek.query.filter(
            or_(
                Trek.name.ilike(f"%{search}%"),
                Trek.location.ilike(f"%{search}%")
            )
        ).order_by(
            Trek.start_date.asc()
        ).all()

    else:

        treks = Trek.query.order_by(
            Trek.start_date.asc()
        ).all()

    return render_template(
        "admin/treks.html",
        treks=treks,
        search=search
    )


# ============================================================
# ADMIN - ADD TREK
# ============================================================

@app.route(
    "/admin/treks/add",
    methods=["GET", "POST"]
)
@login_required
def admin_add_trek():

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    if request.method == "POST":

        from models import Trek

        name = request.form.get(
            "name",
            ""
        ).strip()

        location = request.form.get(
            "location",
            ""
        ).strip()

        difficulty = request.form.get(
            "difficulty",
            ""
        )

        duration = request.form.get(
            "duration",
            ""
        )

        available_slots = request.form.get(
            "available_slots",
            ""
        )

        start_date = request.form.get(
            "start_date",
            ""
        )

        end_date = request.form.get(
            "end_date",
            ""
        )

        description = request.form.get(
            "description",
            ""
        ).strip()

        status = request.form.get(
            "status",
            "Pending"
        )

        if not name or not location:

            flash(
                "Name and location are required."
            )

            return redirect(
                url_for("admin_add_trek")
            )

        try:

            duration = int(duration)
            available_slots = int(available_slots)

        except ValueError:

            flash(
                "Duration and available slots "
                "must be numbers."
            )

            return redirect(
                url_for("admin_add_trek")
            )

        if duration <= 0:

            flash(
                "Duration must be greater than 0."
            )

            return redirect(
                url_for("admin_add_trek")
            )

        if available_slots <= 0:

            flash(
                "Available slots must be greater than 0."
            )

            return redirect(
                url_for("admin_add_trek")
            )

        try:

            start = datetime.strptime(
                start_date,
                "%Y-%m-%d"
            ).date()

            end = datetime.strptime(
                end_date,
                "%Y-%m-%d"
            ).date()

        except ValueError:

            flash(
                "Please enter valid dates."
            )

            return redirect(
                url_for("admin_add_trek")
            )

        if end < start:

            flash(
                "End date cannot be before start date."
            )

            return redirect(
                url_for("admin_add_trek")
            )

        trek = Trek(
            name=name,
            location=location,
            difficulty=difficulty,
            duration=duration,
            available_slots=available_slots,
            start_date=start,
            end_date=end,
            description=description,
            status=status
        )

        db.session.add(trek)
        db.session.commit()

        flash(
            "Trek added successfully."
        )

        return redirect(
            url_for("admin_treks")
        )

    return render_template(
        "admin/add_trek.html"
    )


# ============================================================
# ADMIN - EDIT TREK
# ============================================================

@app.route(
    "/admin/treks/edit/<int:trek_id>",
    methods=["GET", "POST"]
)
@login_required
def admin_edit_trek(trek_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek

    trek = db.session.get(
        Trek,
        trek_id
    )

    if trek is None:

        flash("Trek not found.")

        return redirect(
            url_for("admin_treks")
        )

    if request.method == "POST":

        trek.name = request.form.get(
            "name",
            ""
        ).strip()

        trek.location = request.form.get(
            "location",
            ""
        ).strip()

        trek.difficulty = request.form.get(
            "difficulty",
            ""
        )

        try:

            trek.duration = int(
                request.form.get(
                    "duration",
                    "0"
                )
            )

            trek.available_slots = int(
                request.form.get(
                    "available_slots",
                    "0"
                )
            )

        except ValueError:

            flash(
                "Duration and available slots "
                "must be numbers."
            )

            return redirect(
                url_for(
                    "admin_edit_trek",
                    trek_id=trek_id
                )
            )

        try:

            trek.start_date = datetime.strptime(
                request.form.get("start_date"),
                "%Y-%m-%d"
            ).date()

            trek.end_date = datetime.strptime(
                request.form.get("end_date"),
                "%Y-%m-%d"
            ).date()

        except ValueError:

            flash(
                "Please enter valid dates."
            )

            return redirect(
                url_for(
                    "admin_edit_trek",
                    trek_id=trek_id
                )
            )

        trek.description = request.form.get(
            "description",
            ""
        ).strip()

        trek.status = request.form.get(
            "status",
            "Pending"
        )

        if trek.end_date < trek.start_date:

            flash(
                "End date cannot be before start date."
            )

            return redirect(
                url_for(
                    "admin_edit_trek",
                    trek_id=trek_id
                )
            )

        if trek.available_slots < 0:

            flash(
                "Available slots cannot be negative."
            )

            return redirect(
                url_for(
                    "admin_edit_trek",
                    trek_id=trek_id
                )
            )

        db.session.commit()

        flash(
            "Trek updated successfully."
        )

        return redirect(
            url_for("admin_treks")
        )

    return render_template(
        "admin/edit_trek.html",
        trek=trek
    )


# ============================================================
# ADMIN - DELETE TREK
# ============================================================

@app.route(
    "/admin/treks/delete/<int:trek_id>",
    methods=["POST"]
)
@login_required
def admin_delete_trek(trek_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek, Booking, TrekStaff

    trek = db.session.get(
        Trek,
        trek_id
    )

    if trek is None:

        flash("Trek not found.")

        return redirect(
            url_for("admin_treks")
        )

    TrekStaff.query.filter_by(
        trek_id=trek.id
    ).delete()

    Booking.query.filter_by(
        trek_id=trek.id
    ).delete()

    db.session.delete(trek)

    db.session.commit()

    flash(
        "Trek deleted successfully."
    )

    return redirect(
        url_for("admin_treks")
    )


# ============================================================
# ADMIN - MANAGE STAFF
# ============================================================

@app.route("/admin/staff")
@login_required
def admin_staff():

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import User, StaffRequest

    pending_requests = StaffRequest.query.filter_by(
        status="Pending"
    ).order_by(
        StaffRequest.request_date.desc()
    ).all()

    pending_staff = []

    for staff_request in pending_requests:

        staff = db.session.get(
            User,
            staff_request.user_id
        )

        if staff:

            pending_staff.append(
                {
                    "request": staff_request,
                    "staff": staff
                }
            )

    staff_members = User.query.filter_by(
        role="staff"
    ).order_by(
        User.id.desc()
    ).all()

    return render_template(
        "admin/staff.html",
        pending_requests=pending_staff,
        staff_members=staff_members
    )


# ============================================================
# ADMIN - APPROVE STAFF
# ============================================================

@app.route(
    "/admin/staff/approve/<int:request_id>",
    methods=["POST"]
)
@login_required
def admin_approve_staff(request_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import StaffRequest, User

    staff_request = db.session.get(
        StaffRequest,
        request_id
    )

    if staff_request is None:

        flash("Staff request not found.")

        return redirect(
            url_for("admin_staff")
        )

    staff = db.session.get(
        User,
        staff_request.user_id
    )

    if staff is None:

        flash("Staff user not found.")

        return redirect(
            url_for("admin_staff")
        )

    staff.status = "active"

    staff_request.status = "Approved"

    db.session.commit()

    flash(
        f"{staff.name} has been approved."
    )

    return redirect(
        url_for("admin_staff")
    )


# ============================================================
# ADMIN - REJECT STAFF
# ============================================================

@app.route(
    "/admin/staff/reject/<int:request_id>",
    methods=["POST"]
)
@login_required
def admin_reject_staff(request_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import StaffRequest, User

    staff_request = db.session.get(
        StaffRequest,
        request_id
    )

    if staff_request is None:

        flash("Staff request not found.")

        return redirect(
            url_for("admin_staff")
        )

    staff = db.session.get(
        User,
        staff_request.user_id
    )

    if staff:

        staff.status = "blacklisted"

    staff_request.status = "Rejected"

    db.session.commit()

    flash(
        "Staff registration rejected."
    )

    return redirect(
        url_for("admin_staff")
    )


# ============================================================
# ADMIN - BLACKLIST STAFF
# ============================================================

@app.route(
    "/admin/staff/blacklist/<int:staff_id>",
    methods=["POST"]
)
@login_required
def admin_blacklist_staff(staff_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import User

    staff = db.session.get(
        User,
        staff_id
    )

    if staff is None or staff.role != "staff":

        flash("Staff member not found.")

        return redirect(
            url_for("admin_staff")
        )

    staff.status = "blacklisted"

    db.session.commit()

    flash(
        f"{staff.name} has been blacklisted."
    )

    return redirect(
        url_for("admin_staff")
    )


# ============================================================
# ADMIN - ASSIGN STAFF TO TREK
# ============================================================

@app.route(
    "/admin/treks/assign-staff/<int:trek_id>",
    methods=["GET", "POST"]
)
@login_required
def admin_assign_staff(trek_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import User, Trek, TrekStaff

    trek = db.session.get(
        Trek,
        trek_id
    )

    if trek is None:

        flash("Trek not found.")

        return redirect(
            url_for("admin_treks")
        )

    staff_members = User.query.filter_by(
        role="staff",
        status="active"
    ).order_by(
        User.name.asc()
    ).all()

    assignments = TrekStaff.query.filter_by(
        trek_id=trek.id
    ).all()

    assigned_staff_ids = [
        assignment.staff_id
        for assignment in assignments
    ]

    if request.method == "POST":

        staff_id = request.form.get(
            "staff_id"
        )

        try:

            staff_id = int(staff_id)

        except (TypeError, ValueError):

            flash(
                "Please select a valid staff member."
            )

            return redirect(
                url_for(
                    "admin_assign_staff",
                    trek_id=trek_id
                )
            )

        staff = db.session.get(
            User,
            staff_id
        )

        if (
            staff is None
            or staff.role != "staff"
            or staff.status != "active"
        ):

            flash(
                "Only approved active staff can be assigned."
            )

            return redirect(
                url_for(
                    "admin_assign_staff",
                    trek_id=trek_id
                )
            )

        existing_assignment = TrekStaff.query.filter_by(
            trek_id=trek.id,
            staff_id=staff.id
        ).first()

        if existing_assignment:

            flash(
                "This staff member is already assigned."
            )

            return redirect(
                url_for(
                    "admin_assign_staff",
                    trek_id=trek_id
                )
            )

        assignment = TrekStaff(
            trek_id=trek.id,
            staff_id=staff.id
        )

        db.session.add(assignment)
        db.session.commit()

        flash(
            f"{staff.name} assigned to {trek.name}."
        )

        return redirect(
            url_for(
                "admin_assign_staff",
                trek_id=trek_id
            )
        )

    assigned_staff = User.query.join(
        TrekStaff,
        TrekStaff.staff_id == User.id
    ).filter(
        TrekStaff.trek_id == trek.id
    ).all()

    return render_template(
        "admin/assign_staff.html",
        trek=trek,
        staff_members=staff_members,
        assigned_staff=assigned_staff,
        assigned_staff_ids=assigned_staff_ids
    )


# ============================================================
# ADMIN - REMOVE STAFF
# ============================================================

@app.route(
    "/admin/treks/remove-staff/<int:trek_id>/<int:staff_id>",
    methods=["POST"]
)
@login_required
def admin_remove_staff(trek_id, staff_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import TrekStaff

    assignment = TrekStaff.query.filter_by(
        trek_id=trek_id,
        staff_id=staff_id
    ).first()

    if assignment is None:

        flash("Assignment not found.")

        return redirect(
            url_for(
                "admin_assign_staff",
                trek_id=trek_id
            )
        )

    db.session.delete(assignment)

    db.session.commit()

    flash(
        "Staff removed from trek."
    )

    return redirect(
        url_for(
            "admin_assign_staff",
            trek_id=trek_id
        )
    )


# ============================================================
# ADMIN - MANAGE USERS
# ============================================================

@app.route("/admin/users")
@login_required
def admin_users():

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import User

    search = request.args.get(
        "search",
        ""
    ).strip()

    if search:

        users = User.query.filter(
            User.role == "user",
            or_(
                User.name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%")
            )
        ).order_by(
            User.id.desc()
        ).all()

    else:

        users = User.query.filter_by(
            role="user"
        ).order_by(
            User.id.desc()
        ).all()

    return render_template(
        "admin/user.html",
        users=users,
        search=search
    )


# ============================================================
# ADMIN - BLACKLIST USER
# ============================================================

@app.route(
    "/admin/users/blacklist/<int:user_id>",
    methods=["POST"]
)
@login_required
def admin_blacklist_user(user_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import User

    user = db.session.get(
        User,
        user_id
    )

    if user is None or user.role != "user":

        flash("User not found.")

        return redirect(
            url_for("admin_users")
        )

    user.status = "blacklisted"

    db.session.commit()

    flash(
        f"{user.name} has been blacklisted."
    )

    return redirect(
        url_for("admin_users")
    )


# ============================================================
# ADMIN - ACTIVATE USER
# ============================================================

@app.route(
    "/admin/users/activate/<int:user_id>",
    methods=["POST"]
)
@login_required
def admin_activate_user(user_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import User

    user = db.session.get(
        User,
        user_id
    )

    if user is None or user.role != "user":

        flash("User not found.")

        return redirect(
            url_for("admin_users")
        )

    user.status = "active"

    db.session.commit()

    flash(
        f"{user.name} has been activated."
    )

    return redirect(
        url_for("admin_users")
    )


# ============================================================
# ADMIN - VIEW ALL BOOKINGS
# ============================================================

@app.route("/admin/bookings")
@login_required
def admin_bookings():

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Booking

    search = request.args.get(
        "search",
        ""
    ).strip()

    bookings = Booking.query.order_by(
        Booking.booking_date.desc()
    ).all()

    if search:

        filtered_bookings = []

        search_lower = search.lower()

        for booking in bookings:

            user_name = booking.user.name.lower()
            user_email = booking.user.email.lower()
            trek_name = booking.trek.name.lower()

            if (
                search_lower in user_name
                or search_lower in user_email
                or search_lower in trek_name
            ):

                filtered_bookings.append(
                    booking
                )

        bookings = filtered_bookings

    return render_template(
        "admin/booking.html",
        bookings=bookings,
        search=search
    )


# ============================================================
# ADMIN - CANCEL BOOKING
# ============================================================

@app.route(
    "/admin/bookings/cancel/<int:booking_id>",
    methods=["POST"]
)
@login_required
def admin_cancel_booking(booking_id):

    if current_user.role != "admin":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Booking, Trek

    booking = db.session.get(
        Booking,
        booking_id
    )

    if booking is None:

        flash("Booking not found.")

        return redirect(
            url_for("admin_bookings")
        )

    if booking.status == "Booked":

        booking.status = "Cancelled"

        trek = db.session.get(
            Trek,
            booking.trek_id
        )

        if trek:

            trek.available_slots += 1

        db.session.commit()

        flash(
            "Booking cancelled successfully."
        )

    else:

        flash(
            "This booking cannot be cancelled."
        )

    return redirect(
        url_for("admin_bookings")
    )


# ============================================================
# USER - DASHBOARD
# ============================================================

@app.route("/user/dashboard")
@login_required
def user_dashboard():

    if current_user.role != "user":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek, Booking

    available_treks = Trek.query.filter_by(
        status="Open"
    ).order_by(
        Trek.start_date.asc()
    ).limit(6).all()

    booked_count = Booking.query.filter_by(
        user_id=current_user.id
    ).count()

    active_bookings = Booking.query.filter_by(
        user_id=current_user.id,
        status="Booked"
    ).count()

    completed_bookings = Booking.query.filter_by(
        user_id=current_user.id,
        status="Completed"
    ).count()

    return render_template(
        "user/dashboard.html",
        available_treks=available_treks,
        booked_count=booked_count,
        active_bookings=active_bookings,
        completed_bookings=completed_bookings
    )


# ============================================================
# USER - VIEW AVAILABLE TREKS
# ============================================================

@app.route("/user/treks")
@login_required
def user_treks():

    if current_user.role != "user":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek

    search = request.args.get(
        "search",
        ""
    ).strip()

    difficulty = request.args.get(
        "difficulty",
        ""
    ).strip()

    query = Trek.query.filter(
        Trek.status == "Open"
    )

    if search:

        query = query.filter(
            or_(
                Trek.name.ilike(
                    f"%{search}%"
                ),
                Trek.location.ilike(
                    f"%{search}%"
                )
            )
        )

    if difficulty:

        query = query.filter(
            Trek.difficulty == difficulty
        )

    treks = query.order_by(
        Trek.start_date.asc()
    ).all()

    return render_template(
        "user/treks.html",
        treks=treks,
        search=search,
        difficulty=difficulty
    )


# ============================================================
# USER - TREK DETAILS
# ============================================================

@app.route("/user/trek/<int:trek_id>")
@login_required
def user_trek_details(trek_id):

    if current_user.role != "user":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek, Booking

    trek = db.session.get(
        Trek,
        trek_id
    )

    if trek is None:

        flash("Trek not found.")

        return redirect(
            url_for("user_treks")
        )

    existing_booking = Booking.query.filter_by(
        user_id=current_user.id,
        trek_id=trek.id
    ).filter(
        Booking.status.in_(
            ["Booked", "Completed"]
        )
    ).first()

    return render_template(
        "user/trek_details.html",
        trek=trek,
        existing_booking=existing_booking
    )


# ============================================================
# USER - BOOK TREK
# ============================================================

@app.route(
    "/user/book/<int:trek_id>",
    methods=["POST"]
)
@login_required
def user_book_trek(trek_id):

    if current_user.role != "user":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek, Booking

    trek = db.session.get(
        Trek,
        trek_id
    )

    if trek is None:

        flash("Trek not found.")

        return redirect(
            url_for("user_treks")
        )

    if trek.status != "Open":

        flash(
            "This trek is not open for booking."
        )

        return redirect(
            url_for(
                "user_trek_details",
                trek_id=trek.id
            )
        )

    if trek.available_slots <= 0:

        flash(
            "Sorry, this trek is fully booked."
        )

        return redirect(
            url_for(
                "user_trek_details",
                trek_id=trek.id
            )
        )

    existing_booking = Booking.query.filter_by(
        user_id=current_user.id,
        trek_id=trek.id,
        status="Booked"
    ).first()

    if existing_booking:

        flash(
            "You have already booked this trek."
        )

        return redirect(
            url_for(
                "user_trek_details",
                trek_id=trek.id
            )
        )

    booking = Booking(
        user_id=current_user.id,
        trek_id=trek.id,
        status="Booked"
    )

    trek.available_slots -= 1

    if trek.available_slots == 0:

        trek.status = "Closed"

    db.session.add(booking)

    db.session.commit()

    flash(
        "Trek booked successfully!"
    )

    return redirect(
        url_for("user_bookings")
    )


# ============================================================
# USER - MY BOOKINGS
# ============================================================

@app.route("/user/bookings")
@login_required
def user_bookings():

    if current_user.role != "user":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Booking

    bookings = Booking.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Booking.booking_date.desc()
    ).all()

    return render_template(
        "user/bookings.html",
        bookings=bookings
    )


# ============================================================
# USER - CANCEL BOOKING
# ============================================================

@app.route(
    "/user/bookings/cancel/<int:booking_id>",
    methods=["POST"]
)
@login_required
def user_cancel_booking(booking_id):

    if current_user.role != "user":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Booking, Trek

    booking = db.session.get(
        Booking,
        booking_id
    )

    if booking is None:

        flash("Booking not found.")

        return redirect(
            url_for("user_bookings")
        )

    if booking.user_id != current_user.id:

        flash("You cannot cancel this booking.")

        return redirect(
            url_for("user_bookings")
        )

    if booking.status != "Booked":

        flash(
            "This booking cannot be cancelled."
        )

        return redirect(
            url_for("user_bookings")
        )

    booking.status = "Cancelled"

    trek = db.session.get(
        Trek,
        booking.trek_id
    )

    if trek:

        trek.available_slots += 1

        if (
            trek.status == "Closed"
            and trek.available_slots > 0
        ):

            trek.status = "Open"

    db.session.commit()

    flash(
        "Booking cancelled successfully."
    )

    return redirect(
        url_for("user_bookings")
    )


# ============================================================
# STAFF - DASHBOARD
# ============================================================

@app.route("/staff/dashboard")
@login_required
def staff_dashboard():

    if current_user.role != "staff":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek, TrekStaff, Booking

    assignments = TrekStaff.query.filter_by(
        staff_id=current_user.id
    ).all()

    assigned_treks = []

    for assignment in assignments:

        trek = db.session.get(
            Trek,
            assignment.trek_id
        )

        if trek is not None:

            participant_count = Booking.query.filter_by(
                trek_id=trek.id,
                status="Booked"
            ).count()

            assigned_treks.append(
                {
                    "trek": trek,
                    "participant_count": participant_count
                }
            )

    return render_template(
        "staff/dashboard.html",
        assigned_treks=assigned_treks
    )


# ============================================================
# STAFF - TREK DETAILS / PARTICIPANTS
# ============================================================

@app.route("/staff/trek/<int:trek_id>")
@login_required
def staff_trek_details(trek_id):

    if current_user.role != "staff":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek, TrekStaff, Booking

    assignment = TrekStaff.query.filter_by(
        trek_id=trek_id,
        staff_id=current_user.id
    ).first()

    if assignment is None:

        flash(
            "You are not assigned to this trek."
        )

        return redirect(
            url_for("staff_dashboard")
        )

    trek = db.session.get(
        Trek,
        trek_id
    )

    if trek is None:

        flash("Trek not found.")

        return redirect(
            url_for("staff_dashboard")
        )

    bookings = Booking.query.filter_by(
        trek_id=trek.id
    ).order_by(
        Booking.booking_date.asc()
    ).all()

    active_participants = Booking.query.filter_by(
        trek_id=trek.id,
        status="Booked"
    ).count()

    return render_template(
        "staff/trek.html",
        trek=trek,
        bookings=bookings,
        active_participants=active_participants
    )


# ============================================================
# STAFF - UPDATE TREK
# ============================================================

@app.route(
    "/staff/trek/<int:trek_id>/update",
    methods=["POST"]
)
@login_required
def staff_update_trek(trek_id):

    if current_user.role != "staff":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek, TrekStaff, Booking

    assignment = TrekStaff.query.filter_by(
        trek_id=trek_id,
        staff_id=current_user.id
    ).first()

    if assignment is None:

        flash(
            "You are not assigned to this trek."
        )

        return redirect(
            url_for("staff_dashboard")
        )

    trek = db.session.get(
        Trek,
        trek_id
    )

    if trek is None:

        flash("Trek not found.")

        return redirect(
            url_for("staff_dashboard")
        )

    try:

        available_slots = int(
            request.form.get(
                "available_slots",
                "0"
            )
        )

    except ValueError:

        flash(
            "Available slots must be a number."
        )

        return redirect(
            url_for(
                "staff_trek_details",
                trek_id=trek_id
            )
        )

    if available_slots < 0:

        flash(
            "Available slots cannot be negative."
        )

        return redirect(
            url_for(
                "staff_trek_details",
                trek_id=trek_id
            )
        )

    status = request.form.get(
        "status",
        trek.status
    )

    allowed_statuses = [
        "Open",
        "Closed",
        "Completed"
    ]

    if status not in allowed_statuses:

        flash(
            "Invalid trek status."
        )

        return redirect(
            url_for(
                "staff_trek_details",
                trek_id=trek_id
            )
        )

    booked_count = Booking.query.filter_by(
        trek_id=trek.id,
        status="Booked"
    ).count()

    if available_slots < booked_count:

        flash(
            f"Available slots cannot be less than "
            f"the {booked_count} currently booked participant(s)."
        )

        return redirect(
            url_for(
                "staff_trek_details",
                trek_id=trek_id
            )
        )

    trek.available_slots = available_slots
    trek.status = status

    if status == "Completed":

        active_bookings = Booking.query.filter_by(
            trek_id=trek.id,
            status="Booked"
        ).all()

        for booking in active_bookings:

            booking.status = "Completed"

    db.session.commit()

    flash(
        "Trek details updated successfully."
    )

    return redirect(
        url_for(
            "staff_trek_details",
            trek_id=trek_id
        )
    )


# ============================================================
# STAFF - MARK TREK COMPLETED
# ============================================================

@app.route(
    "/staff/trek/<int:trek_id>/complete",
    methods=["POST"]
)
@login_required
def staff_complete_trek(trek_id):

    if current_user.role != "staff":

        flash("Access denied.")

        return redirect(url_for("login"))

    from models import Trek, TrekStaff, Booking

    assignment = TrekStaff.query.filter_by(
        trek_id=trek_id,
        staff_id=current_user.id
    ).first()

    if assignment is None:

        flash(
            "You are not assigned to this trek."
        )

        return redirect(
            url_for("staff_dashboard")
        )

    trek = db.session.get(
        Trek,
        trek_id
    )

    if trek is None:

        flash("Trek not found.")

        return redirect(
            url_for("staff_dashboard")
        )

    trek.status = "Completed"

    active_bookings = Booking.query.filter_by(
        trek_id=trek.id,
        status="Booked"
    ).all()

    for booking in active_bookings:

        booking.status = "Completed"

    db.session.commit()

    flash(
        f"{trek.name} has been marked as completed."
    )

    return redirect(
        url_for(
            "staff_trek_details",
            trek_id=trek_id
        )
    )

# ============================================================
# USER - PROFILE
# ============================================================

@app.route(
    "/user/profile",
    methods=["GET", "POST"]
)
@login_required
def user_profile():

    if current_user.role != "user":

        flash("Access denied.")

        return redirect(
            url_for("login")
        )

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()

        email = request.form.get(
            "email",
            ""
        ).strip()

        contact = request.form.get(
            "contact",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        from models import User

        # Check whether another user already
        # uses this email

        existing_user = User.query.filter(
            User.email == email,
            User.id != current_user.id
        ).first()

        if existing_user:

            flash(
                "This email is already registered."
            )

            return redirect(
                url_for("user_profile")
            )

        if not name or not email or not contact:

            flash(
                "Name, email and contact are required."
            )

            return redirect(
                url_for("user_profile")
            )

        current_user.name = name

        current_user.email = email

        current_user.contact = contact

        # Change password only if
        # user entered a new password

        if password:

            current_user.password = (
                generate_password_hash(password)
            )

        db.session.commit()

        flash(
            "Profile updated successfully."
        )

        return redirect(
            url_for("user_profile")
        )

    return render_template(
        "user/profile.html"
    )


# ============================================================
# USER - TREKKING HISTORY
# ============================================================

@app.route("/user/history")
@login_required
def user_history():

    if current_user.role != "user":

        flash("Access denied.")

        return redirect(
            url_for("login")
        )

    from models import Booking

    history = Booking.query.filter(
        Booking.user_id == current_user.id,
        Booking.status.in_(
            ["Completed", "Cancelled"]
        )
    ).order_by(
        Booking.booking_date.desc()
    ).all()

    return render_template(
        "user/history.html",
        history=history
    )    
# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def initialize_database():

    from models import (
        User,
        Trek,
        Booking,
        StaffRequest,
        TrekStaff
    )

    with app.app_context():

        db.create_all()

        create_admin()


initialize_database()


# ============================================================
# RUN APPLICATION
# ============================================================

if __name__ == "__main__":

    app.run(
        debug=True
    )
