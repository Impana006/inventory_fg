from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from .models import RMTable, EmployeeProfile
from django.http import JsonResponse
from django.db.models.functions import Trim
from django.utils import timezone
# Create your views here.


from django.db.models import Max
from django.db.models.functions import Substr, Cast
from django.db.models import IntegerField

from django.db import connection, transaction
from .models import RMCumulative

from django.db import connection, transaction

def get_logged_username(request):
    """
    Always return Django username (not employee_id)
    """
    return str(request.user.username)



def get_next_cumulative_serial(prefix, username, start=17083):
    """
    Updates rm_table_cummulative serial_number AND last_modified_by
    Returns new serial number
    """

    with transaction.atomic():
        cursor = connection.cursor()

        # Lock the row to prevent duplicate serial numbers
        cursor.execute("""
            SELECT serial_number
            FROM rm_table_cummulative WITH (UPDLOCK, ROWLOCK)
            WHERE document_prefix = %s
        """, [prefix])

        row = cursor.fetchone()
        current = row[0] if row and row[0] is not None else start
        next_serial = current + 1

        # Update serial + username + datetime
        cursor.execute("""
            UPDATE rm_table_cummulative
            SET serial_number = %s,
                last_modified_by = %s,
                last_modified_by_date_time = GETDATE()
            WHERE document_prefix = %s
        """, [next_serial, username, prefix])

        return next_serial



def get_next_transition_type( prefix):
    """
    prefix = 'FSHP' or 'TRF'
    returns FSHP001, FSHP002, TRF001, TRF002 etc
    (per shop_order_barcode)
    """

    qs = (
        RMTable.objects
        .filter(transition_type__startswith=prefix)
        .annotate(
            num_part=Cast(
                Substr('transition_type', len(prefix) + 1),
                IntegerField()
            )
        )
        .aggregate(max_num=Max('num_part'))
    )

    next_num = (qs['max_num'] or 0) + 1
    return f"{prefix}{next_num:04d}"


from django.db.models import Max


def get_next_serial_number(prefix, start=17083):
    """
    prefix = 'FSHP' or 'TRF'
    Returns next serial number per type
    """

    last = (
        RMTable.objects
        .filter(transition_type__startswith=prefix)
        .aggregate(max_serial=Max("serial_number"))
    )

    if last["max_serial"] is None:
        return start

    return last["max_serial"] + 1



from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login
from django.shortcuts import render, redirect
from .models import EmployeeProfile


def login_view(request):

    if request.method == "GET":
        return render(request, "auth.html", {
            "login_failed": "false"
        })

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        # 1️⃣ Check if user exists
        try:
            user_obj = User.objects.get(username=username)
        except User.DoesNotExist:
            # Only new user should slide
            return render(request, "auth.html", {
                "login_failed": "true"
            })

        # 2️⃣ VERY IMPORTANT — Check pending BEFORE authenticate
        profile = EmployeeProfile.objects.get(user=user_obj)

        if profile.status.lower() == "pending":
            # Stay on login, show green text
            return render(request, "auth.html", {
                "login_failed": "not_approved"
            })

        # 3️⃣ Now check password
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect("dashboard")

        # 4️⃣ Wrong password → slide (your original behavior)
        return render(request, "auth.html", {
            "login_failed": "true"
        })





def register_view(request):

    if request.method == "POST":
        employee_id = request.POST.get("employee_id")
        name = request.POST.get("name")
        email = request.POST.get("email")
        user_type = request.POST.get("user_type")
        password = request.POST.get("password")

        user = User.objects.create_user(
            username=employee_id,
            email=email,
            password=password
        )

        EmployeeProfile.objects.create(
            user=user,
            employee_id=employee_id,
            name=name,
            user_type=user_type,
            status='pending'
        )

        return render(request, "auth.html", {
            "register_success": "true",
            "login_failed": "false"
        })

    return render(request, "auth.html", {
        "login_failed": "false"
    })

from django.contrib.auth.decorators import login_required

@login_required
def dashboard(request):
    try:
        role = request.user.employeeprofile.user_type.strip().lower()
    except:
        role = ""

    show_user_data = role in ['admin', 'supervisor']

    return render(request, 'dashboard.html', {
        'show_user_data': show_user_data
    })



@login_required
def load_data(request):
    record = None
    error = None
    success = None

    # 🔍 GET → search by shop order barcode
    barcode = request.GET.get("barcode", "").strip()
    if barcode:
        record = RMTable.objects.filter(
            shop_order_barcode=barcode
        ).first()

    if request.method == "POST":
        barcode = request.POST.get("barcode", "").strip()
        location_barcode = request.POST.get("location_barcode", "").strip()
        box_barcode = request.POST.get("box_barcode", "").strip()

        record = RMTable.objects.filter(
            shop_order_barcode=barcode
        ).first()

        if not record:
            error = "Invalid Shop Order Barcode"

        elif record.location_barcode and record.box_barcode:
            error = "Location and Box Barcode already located"

        else:
            # 🔥 BOX MUST BE UNIQUE
            if RMTable.objects.filter(
                box_barcode=box_barcode
            ).exclude(row_id=record.row_id).exists():
                error = "Box barcode already allocated"


            else:
                parts = location_barcode.split(":")
                line_no = parts[1] if len(parts) > 1 else None
                location_code = parts[3] if len(parts) > 3 else None

                record.location_barcode = location_barcode
                record.box_barcode = box_barcode

                record.line_no = line_no
                record.line_description = f"Line {line_no}" if line_no else None

                record.location_code = location_code
                record.location_description = location_code

                

                

                record.last_modified_by = request.user.employeeprofile.name
                record.last_modified_by_date_time = timezone.localtime()

                record.transition_type = get_next_transition_type("FSHP")
                next_serial = get_next_cumulative_serial("FSHP", request.user.username)
                record.serial_number = next_serial

                record.transaction_id = f"{record.document_prefix}{next_serial}"
                record.document_description = "FG Shopping pick"


                


                record.save(update_fields=[
                    "location_barcode",
                    "box_barcode",
                    "line_no",
                    "line_description",
                    "location_code",
                    "location_description",
                    "transition_type",
                    "serial_number",
                    "transaction_id",
                    "document_description",
                    "last_modified_by",
                    "last_modified_by_date_time",
                ])


                

                success = "Part located successfully"
                record = RMTable.objects.get(row_id=record.row_id)

    return render(request, "load_data.html", {
        "record": record,
        "error": error,
        "success": success,
    })



@login_required
def unload_data(request):
    record = None
    error = None
    success = None

    if request.method == 'POST':
        search = request.POST.get('search', '').strip()
        remove_qty = request.POST.get('remove_qty')
        record_id = request.POST.get('record_id')

        # 🔍 SEARCH MODE
        if search and not remove_qty:
            if search.isdigit():
                if len(search) != 10:
                    error = "Invalid Shop Order Number"
                else:
                    record = RMTable.objects.filter(
                        shop_order_barcode__endswith=search
                    ).first()
                    if not record:
                        error = "Invalid Shop Order Number"
            else:
                record = RMTable.objects.filter(
                    location_barcode=search
                ).first()
                if not record:
                    error = "Invalid Location Barcode"

        # 🔄 UPDATE MODE
        elif remove_qty and record_id:
            try:
                remove_qty = int(remove_qty)
            except ValueError:
                error = "Invalid quantity"
                record = None
            else:
                record = RMTable.objects.filter(row_id=record_id).first()

                if not record:
                    error = "Record not found"

                elif remove_qty <= 0:
                    error = "Invalid quantity"

                elif remove_qty > record.quantity:
                    error = "Remove quantity cannot be greater than available quantity"

                else:
                    record.quantity = record.quantity - remove_qty

                    profile = EmployeeProfile.objects.get(user=request.user)
                    record.last_modified_by = request.user.employeeprofile.name
                    record.last_modified_by_date_time = timezone.localtime()

                    record.save(update_fields=[
                        "quantity",
                        "last_modified_by",
                        "last_modified_by_date_time"
                    ])

                    success = "Quantity updated successfully"
                    record = None


    return render(request, "unload_data.html", {
        "record": record,
        "error": error,
        "success": success
    })


from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render
from django.http import HttpResponseForbidden
from django.db.models import Q
from accounts.models import EmployeeProfile
from django.contrib.auth.decorators import login_required

@login_required
def user_data(request):
    role = request.user.employeeprofile.user_type.strip().lower()

    if role not in ['admin', 'supervisor']:
        return HttpResponseForbidden("Not allowed")

    query = request.GET.get('q')
    message = None

    # 🔍 SEARCH
    if query:
        users = EmployeeProfile.objects.filter(
            Q(name__icontains=query) |
            Q(employee_id__icontains=query)
        )
        if not users.exists():
            message = "Invalid Username or Employee ID"
    else:
        users = EmployeeProfile.objects.all()

    # 💾 SAVE
    # 💾 SAVE
    if request.method == "POST":
        for u in users:
            status_val = request.POST.get(f"status_{u.id}")
            user_type_val = request.POST.get(f"user_type_{u.id}")

            if status_val is not None:
                u.status = status_val

            if user_type_val is not None:
                u.user_type = user_type_val

            u.save()

        message = "Saved data successfully"


    # 🚨 THIS MUST BE OUTSIDE ALL IF BLOCKS
    return render(request, 'user_data.html', {
        'users': users,
        'message': message
    })




def logout_view(request):
    logout(request)
    return redirect('login')

@login_required
def load_autofill(request):
    barcode = request.GET.get("barcode", "").strip()

    if not barcode:
        return JsonResponse({"error": "empty"}, status=400)

    record = (
        RMTable.objects
        .annotate(clean_barcode=Trim("shop_order_barcode"))
        .filter(clean_barcode=barcode)
        .first()
    )

    if not record:
        return JsonResponse({"error": "not_found"}, status=404)

    shop_order_number = record.shop_order_barcode[-10:]  # 🔥 LAST 10 DIGITS

    return JsonResponse({
        "shop_order_number": shop_order_number,
        "shop_order_barcode": record.shop_order_barcode,
        "quantity": record.quantity,
        "partcode": record.partcode,
        "plant_code": record.plant_code,
    })


@login_required
def part_relocation(request):
    success = None
    from_location_error = None
    from_box_error = None
    to_box_error = None

    if request.method == "POST":
        from_location = request.POST.get("from_location_barcode", "").strip()
        from_box = request.POST.get("from_box_barcode", "").strip()

        to_location = request.POST.get("to_location_barcode", "").strip()
        to_box = request.POST.get("to_box_barcode", "").strip()

        # 🔍 Find source record (FROM location + box)
        record = RMTable.objects.filter(
            location_barcode=from_location,
            box_barcode=from_box
        ).first()

        if not record:
            from_box_error = "Box barcode does not belong to this location"

        else:
            # 🔥 GLOBAL DUPLICATE CHECK FOR NEW BOX BARCODE
            duplicate_box = RMTable.objects.filter(
                box_barcode=to_box
            ).exclude(row_id=record.row_id).exists()

            if duplicate_box:
                to_box_error = (
                    "Box barcode already assigned to another Shop Order. "
                    "Please use a different box barcode."
                )

            else:
                # 🔥 Parse location barcode (same logic as before)
                parts = to_location.split(":")
                line_no = parts[1] if len(parts) > 1 else None
                location_code = parts[3] if len(parts) > 3 else None

                # 🔄 Update location + box
               

                record.location_barcode = to_location
                record.box_barcode = to_box

                record.line_no = line_no
                record.line_description = f"Line {line_no}" if line_no else None
                record.location_code = location_code
                record.location_description = location_code

                

                
                profile = EmployeeProfile.objects.get(user=request.user)

                record.transition_type = get_next_transition_type("TRF")
                next_serial = get_next_cumulative_serial("TRF", request.user.username)
                record.serial_number = next_serial

                record.transaction_id = f"{record.document_prefix}{next_serial}"
                record.document_prefix = "TRF000"
                record.document_description = "Inter Location Movement"

                record.last_modified_by = request.user.employeeprofile.name
                record.last_modified_by_date_time = timezone.localtime()

            

                record.save(update_fields=[
                    "location_barcode",
                    "box_barcode",
                    "line_no",
                    "line_description",
                    "document_prefix",
                    "location_code",
                    "location_description",
                    "transition_type",
                    "serial_number",
                    "transaction_id",
                    "document_description",
                    "last_modified_by",
                    "last_modified_by_date_time",
                ])


                success = "Part relocated successfully"

    return render(
        request,
        "part_relocation.html",
        {
            "success": success,
            "from_location_error": from_location_error,
            "from_box_error": from_box_error,
            "to_box_error": to_box_error,
        }
    )

from django.shortcuts import redirect
from django.http import HttpResponseForbidden

@login_required
def update_user(request, id):
    role = request.user.employeeprofile.user_type.lower()

    if role != 'supervisor':
        return HttpResponseForbidden("Not allowed")

    profile = EmployeeProfile.objects.get(id=id)
    profile.status = request.POST.get('status')
    profile.user_type = request.POST.get('user_type')
    profile.save()

    return redirect('user_data')

from django.http import JsonResponse, HttpResponseForbidden
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db import connection


@login_required
def reports_page(request):
    role = request.user.employeeprofile.user_type.strip().lower()
    if role not in ['admin', 'supervisor']:
        return HttpResponseForbidden("Not allowed")

    return render(request, "reports.html")


@login_required
def reports_data(request):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT transaction_id
            FROM dummy_table_unload_newww
            ORDER BY transaction_id ASC
        """)
        rows = cursor.fetchall()

    fshp = fgdrp = trf = 0
    serials, lf, lg, lt = [], [], [], []

    for (tid,) in rows:
        number = ''.join(filter(str.isdigit, tid))

        if tid.startswith('FGDRP'):
            fgdrp += 1
        elif tid.startswith('TRF'):
            trf += 1
        else:
            fshp += 1   # default state

        serials.append(number)
        lf.append(fshp)
        lg.append(fgdrp)
        lt.append(trf)

    return JsonResponse({
        "pie": [fshp, fgdrp, trf],
        "line": {
            "serials": serials,
            "fshp": lf,
            "fgdrp": lg,
            "trf": lt
        },
        "bar": [fshp, fgdrp, trf]
    })
