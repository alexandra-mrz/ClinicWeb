from django.db.models import Q
from django.shortcuts import render

from .models import Doctor, Patient, Service, ServiceCategory, Specialty
from .forms import AppointmentSearchForm
from .models import Appointment
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth

from .forms import ReportPeriodForm
from .models import Payment
from .decorators import clinic_roles_required
from django.http import HttpResponse

from .report_data import ReportDataError, build_report_data
from .report_details import build_report_details

@clinic_roles_required("Оператор БД")
def patient_list(request):
    query = request.GET.get("q", "").strip()
    patients = Patient.objects.all()

    if query:
        for word in query.split():
            patients = patients.filter(
                Q(last_name__icontains=word)
                | Q(first_name__icontains=word)
                | Q(patronymic__icontains=word)
                | Q(policy_number__icontains=word)
            )

    return render(
        request,
        "clinic/patients.html",
        {
            "patients": patients,
            "query": query,
        },
    )

@clinic_roles_required("Оператор БД")
def doctor_list(request):
    query = request.GET.get("q", "").strip()
    specialty_id = request.GET.get("specialty", "").strip()

    specialties = Specialty.objects.all()
    doctors = Doctor.objects.select_related("specialty").all()

    if query:
        for word in query.split():
            doctors = doctors.filter(
                Q(last_name__icontains=word)
                | Q(first_name__icontains=word)
                | Q(patronymic__icontains=word)
            )

    selected_specialty = next(
        (
            specialty
            for specialty in specialties
            if str(specialty.pk) == specialty_id
        ),
        None,
    )

    if selected_specialty is not None:
        doctors = doctors.filter(specialty=selected_specialty)
    elif specialty_id:
        doctors = doctors.none()

    return render(
        request,
        "clinic/doctors.html",
        {
            "doctors": doctors,
            "specialties": specialties,
            "query": query,
            "selected_specialty": specialty_id,
            "has_filters": bool(query or specialty_id),
        },
    )

@clinic_roles_required("Оператор БД")
def service_list(request):
    query = request.GET.get("q", "").strip()
    category_id = request.GET.get("category", "").strip()

    categories = ServiceCategory.objects.prefetch_related("services").all()
    services = Service.objects.select_related("category").all()

    if query:
        services = services.filter(name__icontains=query)

    selected_category = next(
        (
            category
            for category in categories
            if str(category.pk) == category_id
        ),
        None,
    )

    if selected_category is not None:
        services = services.filter(category=selected_category)
    elif category_id:
        services = services.none()

    return render(
        request,
        "clinic/services.html",
        {
            "services": services,
            "categories": categories,
            "query": query,
            "selected_category": category_id,
            "has_filters": bool(query or category_id),
        },
    )

@clinic_roles_required("Оператор БД")
def appointment_list(request):
    form = AppointmentSearchForm(request.GET, label_suffix="")
    appointments = Appointment.objects.select_related(
        "patient",
        "schedule__doctor__specialty",
        "service",
        "diagnosis",
    )

    has_filters = any(
        request.GET.get(name, "").strip()
        for name in form.fields
    )

    if form.is_valid():
        data = form.cleaned_data

        if data["patient"]:
            for word in data["patient"].split():
                appointments = appointments.filter(
                    Q(patient__last_name__icontains=word)
                    | Q(patient__first_name__icontains=word)
                    | Q(patient__patronymic__icontains=word)
                )

        if data["policy_number"]:
            appointments = appointments.filter(
                patient__policy_number__icontains=data["policy_number"]
            )

        if data["doctor"]:
            for word in data["doctor"].split():
                appointments = appointments.filter(
                    Q(schedule__doctor__last_name__icontains=word)
                    | Q(schedule__doctor__first_name__icontains=word)
                    | Q(schedule__doctor__patronymic__icontains=word)
                )

        if data["specialty"]:
            appointments = appointments.filter(
                schedule__doctor__specialty=data["specialty"]
            )

        if data["service"]:
            appointments = appointments.filter(
                service=data["service"]
            )

        if data["diagnosis"]:
            appointments = appointments.filter(
                diagnosis=data["diagnosis"]
            )

        if data["date"]:
            appointments = appointments.filter(
                schedule__start__date=data["date"]
            )

        if data["text"]:
            appointments = appointments.filter(
                Q(notes__icontains=data["text"])
                | Q(conclusion__icontains=data["text"])
            )
    else:
        appointments = appointments.none()

    return render(
        request,
        "clinic/appointments.html",
        {
            "form": form,
            "appointments": appointments,
            "has_filters": has_filters,
        },
    )
@clinic_roles_required("Оператор БД")
def report_view(request):
    form = ReportPeriodForm(request.GET, label_suffix="")
    valid_period = form.is_valid()

    context = {
        "form": form,
        "valid_period": valid_period,
    }

    if valid_period:
        start_date = form.cleaned_data["start_date"]
        end_date = form.cleaned_data["end_date"]

        try:
            report_data = build_report_data(
                start_date=start_date,
                end_date=end_date,
            )

            report_details = build_report_details(
                start_date=start_date,
                end_date=end_date,
            )
        except ReportDataError as exc:
            return HttpResponse(
                str(exc),
                status=503,
                content_type="text/plain; charset=utf-8",
            )

        context.update(report_data)
        context["report_details"] = report_details

    return render(
        request,
        "clinic/report.html",
        context,
    )