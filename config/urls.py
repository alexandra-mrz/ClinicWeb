"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.urls import path

from clinic.views import doctor_list, patient_list, service_list, appointment_list, report_view
from clinic.auth_views import login_view, logout_view
from clinic.security_views import audit_log_list, user_list, user_create, user_update, user_password_change
from clinic.patient_views import patient_create, patient_update, patient_delete
from clinic.doctor_views import (
    doctor_create,
    doctor_delete,
    doctor_update,
)
from clinic.service_views import (
    service_create,
    service_delete,
    service_update,
)
from clinic.schedule_views import (
    schedule_create,
    schedule_delete,
    schedule_list,
    schedule_update,
)
from clinic.appointment_views import (
    appointment_create,
    appointment_delete,
    appointment_update,
)
from clinic.payment_views import (
    payment_create,
    payment_delete,
    payment_list,
    payment_update,
)
from clinic.reference_views import (
    reference_delete,
    reference_list,
    reference_save,
)
from clinic.role_views import (
    role_create,
    role_delete,
    role_list,
    role_update,
)
from clinic.archive_views import archive_detail, archive_list
from clinic.db_admin_views import db_admin_dashboard, db_structure, db_backup_create

urlpatterns = [
    path("", patient_list, name="patient_list"),
    path("doctors/", doctor_list, name="doctor_list"),
    path("services/", service_list, name="service_list"),
    path("appointments/", appointment_list, name="appointment_list"),
    path("report/", report_view, name="report"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("security/logs/", audit_log_list, name="audit_log_list"),
    path("security/users/", user_list, name="user_list"),
    path("security/users/add/", user_create, name="user_create"),
    path(
        "security/users/<int:user_id>/edit/",
        user_update,
        name="user_update",
    ),
    path(
        "security/users/<int:user_id>/password/",
        user_password_change,
        name="user_password_change",
    ),
    path("patients/add/", patient_create, name="patient_create"),
    path(
        "patients/<int:patient_id>/edit/",
        patient_update,
        name="patient_update",
    ),
    path(
        "patients/<int:patient_id>/delete/",
        patient_delete,
        name="patient_delete",
    ),
    path("doctors/add/", doctor_create, name="doctor_create"),
    path(
        "doctors/<int:doctor_id>/edit/",
        doctor_update,
        name="doctor_update",
    ),
    path(
        "doctors/<int:doctor_id>/delete/",
        doctor_delete,
        name="doctor_delete",
    ),
    path("services/add/", service_create, name="service_create"),
    path(
        "services/<int:service_id>/edit/",
        service_update,
        name="service_update",
    ),
    path(
        "services/<int:service_id>/delete/",
        service_delete,
        name="service_delete",
    ),
    path(
        "schedule/add/",
        schedule_create,
        name="schedule_create",
    ),
    path(
        "schedule/",
        schedule_list,
        name="schedule_list",
    ),
    path(
        "schedule/<int:schedule_id>/edit/",
        schedule_update,
        name="schedule_update",
    ),
    path(
        "schedule/<int:schedule_id>/delete/",
        schedule_delete,
        name="schedule_delete",
    ),
    path(
        "appointments/add/",
        appointment_create,
        name="appointment_create",
    ),
    path(
        "appointments/<int:appointment_id>/edit/",
        appointment_update,
        name="appointment_update",
    ),
    path(
        "appointments/<int:appointment_id>/delete/",
        appointment_delete,
        name="appointment_delete",
    ),
    path(
        "payments/",
        payment_list,
        name="payment_list",
    ),
    path(
        "payments/add/",
        payment_create,
        name="payment_create",
    ),
    path(
        "payments/<int:payment_id>/edit/",
        payment_update,
        name="payment_update",
    ),
    path(
        "payments/<int:payment_id>/delete/",
        payment_delete,
        name="payment_delete",
    ),
    path(
        "references/<str:reference>/",
        reference_list,
        name="reference_list",
    ),
    path(
        "references/<str:reference>/add/",
        reference_save,
        name="reference_create",
    ),
    path(
        "references/<str:reference>/<int:record_id>/edit/",
        reference_save,
        name="reference_update",
    ),
    path(
        "references/<str:reference>/<int:record_id>/delete/",
        reference_delete,
        name="reference_delete",
    ),
    path(
        "security/roles/",
        role_list,
        name="role_list",
    ),
    path(
        "security/roles/add/",
        role_create,
        name="role_create",
    ),
    path(
        "security/roles/<int:role_id>/edit/",
        role_update,
        name="role_update",
    ),
    path(
        "security/roles/<int:role_id>/delete/",
        role_delete,
        name="role_delete",
    ),
    path(
        "archives/",
        archive_list,
        name="archive_list",
    ),
    path(
        "archives/<int:archive_id>/",
        archive_detail,
        name="archive_detail",
    ),
    path(
        "db-admin/",
        db_admin_dashboard,
        name="db_admin_dashboard",
    ),
    path(
        "db-admin/structure/",
        db_structure,
        name="db_structure",
    ),
    path("db-admin/backup/create/", db_backup_create, name="db_backup_create"),
]