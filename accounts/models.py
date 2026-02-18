from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


# ===============================
# EMPLOYEE PROFILE (unchanged)
# ===============================
class EmployeeProfile(models.Model):
    ROLE_CHOICES = [
        ('supervisor', 'Supervisor'),
        ('operator', 'Operator'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    employee_id = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    user_type = models.CharField(max_length=20, choices=ROLE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    def __str__(self):
        return self.employee_id



# ======================================================
# SINGLE SOURCE OF TRUTH → rm_table_
# USED FOR:
# ✔ Load
# ✔ Unload
# ✔ Part Reallocation
# ✔ Search
# ======================================================

# models.py

from django.db import models


class DummyLoad(models.Model):
    id = models.AutoField(primary_key=True)

    transaction_id = models.CharField(
        max_length=20,
        null=True,
        blank=True,
        db_column="transaction_id"
    )

    transaction_date = models.DateField(
        db_column="transaction_date"
    )

    transaction_type = models.IntegerField(
        db_column="transaction_type"
    )

    plant_code = models.IntegerField(
        db_column="plant_code"
    )

    partcode = models.CharField(
        max_length=12,
        db_column="partcode"
    )

    quantity = models.IntegerField(
        db_column="quantity"
    )

    uom = models.CharField(
        max_length=10,
        db_column="uom"
    )

    lot_no = models.CharField(
        max_length=10,
        null=True,
        blank=True,
        db_column="lot_no"
    )

    unit_rate = models.IntegerField(
        db_column="unit_rate"
    )

    added_datetime = models.DateTimeField(
        db_column="added_datetime"
    )

    shop_order_number = models.CharField(
        max_length=10,
        db_column="shop_order_number"
    )

    shop_order_barcode = models.CharField(
        max_length=15,
        db_column="shop_order_barcode"
    )

    class Meta:
        managed = False
        db_table = "dummy_table"

    def __str__(self):
        return self.shop_order_barcode



class RMTable(models.Model):

    # 🔑 Primary key
    row_id = models.AutoField(primary_key=True)

    # ⚠️ Computed column (SQL handles this)
    

    # 📄 Document info
    transaction_id = models.CharField(max_length=20)
    document_description = models.CharField(max_length=100)
    document_prefix = models.CharField(max_length=20)
    serial_number = models.IntegerField()

    # 🏭 Plant & transaction
    plant_code = models.IntegerField()
    transaction_date = models.DateField()
    transition_type = models.CharField(max_length=20)

    # 🔩 Part info
    partcode = models.CharField(max_length=50)
    quantity = models.IntegerField()
    uom = models.CharField(max_length=10)

    # 📦 Barcodes
    shop_order_barcode = models.CharField(max_length=15)
    box_barcode = models.CharField(max_length=10)

    # 💰 Rate
    unit_rate = models.IntegerField()

    # 🏬 Warehouse
    warehouse_code = models.CharField(max_length=5, null=True)
    warehouse_description = models.CharField(max_length=100)

    # 🏗 Line
    line_no = models.CharField(max_length=5, null=True)
    line_description = models.CharField(max_length=50, null=True)

    # 📍 Location (used in reallocation)
    location_code = models.CharField(max_length=50, null=True)
    location_description = models.CharField(max_length=100, null=True)
    location_barcode = models.CharField(max_length=100, null=True)

    # 👤 Audit
    added_by = models.CharField(max_length=50)
    added_date_time = models.DateTimeField(default=timezone.now)

    last_modified_by = models.CharField(max_length=100, null=True)
    last_modified_by_date_time = models.DateTimeField(null=True)

    class Meta:
        managed = False              # 🔥 CRITICAL (existing MSSQL table)
        db_table = 'dummy_table_unload_newww'       # 🔥 SINGLE TABLE

    def __str__(self):
        return f"{self.shop_order_barcode} | {self.partcode} | {self.quantity}"


# ======================================================
# CUMULATIVE DOCUMENT SERIAL MASTER TABLE (NEW)
# USED ONLY FOR:
# ✔ FG Shopping Pick (FSHP)
# ✔ Inter Location Movement (TRF)
# ======================================================
class RMCumulative(models.Model):
    row_id = models.AutoField(primary_key=True)
    document_description = models.CharField(max_length=50)
    document_prefix = models.CharField(max_length=10)
    serial_number = models.IntegerField(null=True, blank=True)

    added_by = models.CharField(max_length=20, null=True, blank=True)
    added_date_time = models.DateTimeField(null=True, blank=True)

    last_modified_by = models.CharField(max_length=10, null=True, blank=True)
    last_modified_by_date_time = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False   # ⚠️ MSSQL existing table
        db_table = "rm_table_cummulative"

    def __str__(self):
        return f"{self.document_prefix} → {self.serial_number}"
